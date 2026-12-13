#!/usr/bin/env python3
"""Absence protocol checker (Mike evaluation 2026-12-12 ~19:49 ET).

Reads maintained state, flags ABSENCE MODE at >=48h Mike silence, and flags a
decision pile when too many decisions wait on Mike.

Repaired 2026-12-12 per the chamber3 teacher verdict (Claude):
  * the pile is the OPEN STOCK of decisions waiting on Mike, not the 7-day inflow:
    a decision stays open until `resolve-decision` closes it, however old it is.
    Flag when more than 5 are open, or the oldest open one is more than 7 days old;
  * a record holding a numbered or bulleted list counts every item, and
    `record-decision` refuses lists, so each decision can be resolved on its own;
  * a timestamp later than now (beyond 5 minutes of clock skew) is an error;
  * `record-response` needs the channel, Mike's message time and the sha256 of his
    message text, and sets the clock to his message time, not the time of recording;
    a state without that evidence flags;
  * a missing decision log is an error, not zero decisions;
  * --now is a test-only override (ALFRED_CHECK_TEST=1).

State file (JSON):
  {"last_mike_response": "<ISO8601 with tz>",
   "evidence": {"source": "...", "message_sha256": "<64 hex>", "recorded_at": "<ISO8601>"}}
Decision log (JSONL, append-only), one event per line:
  {"id": "d-<10 hex>", "ts": "<ISO8601>", "decision": "..."}                  brought to Mike
  {"id": ..., "ts": ..., "resolved": "mike", "message_sha256": "<64 hex>"}    Mike ruled
  {"id": ..., "ts": ..., "resolved": "assumed" | "killed", "note": "..."}     closed by Alfred
  {"id": ..., "ts": ..., "resolved": "parked", "until": "<ISO8601>", "note": "..."}
  Lines written before the repair ({"ts", "decision"}, no id) are open decisions;
  `list-open` shows their ids.
Exit: 0 normal, 1 absence mode / decision pile / unevidenced response, 2 bad input/state.
"""
import argparse, hashlib, json, os, re, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_STATE = HERE / "state.json"
DEFAULT_LOG = HERE / "decisions.jsonl"
ABSENCE_HOURS = 48
OPEN_LIMIT = 5
OLDEST_OPEN_DAYS = 7
MAX_PARK_DAYS = 30
SKEW = timedelta(minutes=5)
TEST_ENV = "ALFRED_CHECK_TEST"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
PAREN_ITEM = re.compile(r"(?:^|\s)\(?\d{1,3}\)\s")
LINE_ITEM = re.compile(r"(?m)^\s*(?:\d{1,3}[.)]|[-•*])\s+\S")

REQUIRED_ACTIONS = [
    "Assume the probable outcome on reversible items and act; record the assumption and its falsifier. Do not wait for Mike.",
    "Batch, kill, or park every open decision: at most ONE consolidated list may wait for Mike; everything else is closed, killed, or parked with a date.",
    "Daily code self-change receipt: one change to Alfred's own code/gates, tested, filed — wording-only changes do not count.",
    "Parallax and work reports continue on schedule; absence is not silence. Creative/stretch work continues, not only maintenance.",
    "Reason from probable outcome: each day state what Mike would most likely decide, what moves next without him, and move it.",
]


class StateError(Exception):
    """Bad input or state: exit 2, never a silent pass."""


def parse_ts(s, what="timestamp"):
    if not isinstance(s, str):
        raise StateError(f"{what}: expected an ISO8601 string, got {s!r}")
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        raise StateError(f"{what}: not ISO8601: {s!r}")
    if dt.tzinfo is None:
        raise StateError(f"{what}: timestamp lacks timezone: {s}")
    return dt


def items(text):
    """A record holding a numbered or bulleted list is that many decisions."""
    n = max(len(PAREN_ITEM.findall(text)), len(LINE_ITEM.findall(text)))
    return n if n >= 2 else 1


def read_state(path):
    try:
        state = json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        raise StateError(f"cannot read state {path}: {e}")
    if not isinstance(state, dict):
        raise StateError(f"state {path} is not a JSON object")
    return state


def read_log(path, now):
    p = Path(path)
    if not p.is_file():
        raise StateError(f"decision log not found: {path} (create it empty; a missing log is not zero decisions)")
    decisions, resolutions, problems = {}, {}, []
    for i, line in enumerate(p.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except ValueError as ex:
            raise StateError(f"bad decision-log line {i}: {ex}")
        if not isinstance(e, dict):
            raise StateError(f"bad decision-log line {i}: not a JSON object")
        ts = parse_ts(e.get("ts"), f"decision-log line {i} ts")
        if ts > now + SKEW:
            raise StateError(f"decision-log line {i}: ts {e['ts']} is after now ({now.isoformat()})")
        if "decision" in e:
            if not isinstance(e["decision"], str) or not e["decision"].strip():
                raise StateError(f"decision-log line {i}: empty decision")
            did = e.get("id") or f"legacy-{i}-{hashlib.sha256(line.encode()).hexdigest()[:8]}"
            decisions[did] = {"ts": ts, "items": items(e["decision"]), "text": e["decision"]}
        elif "resolved" in e:
            how = e["resolved"]
            ok = ((how == "mike" and bool(HEX64.match(str(e.get("message_sha256", "")))))
                  or (how in ("assumed", "killed") and bool(str(e.get("note", "")).strip()))
                  or (how == "parked" and isinstance(e.get("until"), str)))
            if ok and how == "parked" and parse_ts(e["until"], f"decision-log line {i} until") > ts + timedelta(days=MAX_PARK_DAYS):
                problems.append(f"RESOLUTION-INVALID line {i}: parked beyond {MAX_PARK_DAYS} days; the decision stays open")
            elif not ok:
                problems.append(f"RESOLUTION-INVALID line {i}: {how!r} without its evidence; the decision stays open")
            elif e.get("id") not in decisions:
                problems.append(f"RESOLUTION-UNKNOWN line {i}: no decision {e.get('id')!r} before it")
            else:
                resolutions[e["id"]] = e
        else:
            raise StateError(f"decision-log line {i}: neither a decision nor a resolution")
    return decisions, resolutions, problems


def is_open(did, resolutions, now):
    r = resolutions.get(did)
    if r is None:
        return True
    return r["resolved"] == "parked" and parse_ts(r["until"]) <= now


def check(state_path, log_path, now):
    try:
        state = read_state(state_path)
        last = parse_ts(state.get("last_mike_response"), "last_mike_response")
        if last > now + SKEW:
            raise StateError(f"last_mike_response {last.isoformat()} is after now ({now.isoformat()})")
        decisions, resolutions, problems = read_log(log_path, now)
    except StateError as e:
        print(f"ABSENCE-CHECK ERROR: {e}")
        return 2
    silence_h = (now - last).total_seconds() / 3600
    absence = silence_h >= ABSENCE_HOURS
    cutoff = now - timedelta(days=7)
    inflow = sum(d["items"] for d in decisions.values() if cutoff < d["ts"] <= now)
    open_ = [d for did, d in decisions.items() if is_open(did, resolutions, now)]
    open_items = sum(d["items"] for d in open_)
    oldest_days = max(((now - d["ts"]).total_seconds() / 86400 for d in open_), default=0.0)
    pile = open_items > OPEN_LIMIT or oldest_days > OLDEST_OPEN_DAYS
    ev = state.get("evidence")
    unevidenced = not (isinstance(ev, dict) and str(ev.get("source", "")).strip()
                       and HEX64.match(str(ev.get("message_sha256", ""))))
    print(f"last_mike_response={last.isoformat()} silence_hours={silence_h:.1f} "
          f"decisions_open={open_items} oldest_open_days={oldest_days:.1f} "
          f"decisions_trailing_7d={inflow} limit={OPEN_LIMIT}")
    if absence:
        print(f"ABSENCE MODE: >= {ABSENCE_HOURS}h silence. Required actions:")
        for a in REQUIRED_ACTIONS:
            print(f"  - {a}")
    else:
        print("NORMAL MODE: Mike responsive within 48h.")
    if pile:
        why = ([f"{open_items} open (> {OPEN_LIMIT})"] if open_items > OPEN_LIMIT else []) + \
              ([f"oldest open {oldest_days:.1f}d (> {OLDEST_OPEN_DAYS}d)"] if oldest_days > OLDEST_OPEN_DAYS else [])
        print(f"DECISION-PILE FLAG: {'; '.join(why)}. Resolve, kill or park before bringing more.")
    if unevidenced:
        print("RESPONSE-UNEVIDENCED FLAG: last_mike_response carries no source and message sha256; "
              "record Mike's reply with record-response.")
    for p in problems:
        print(f"FLAG {p}")
    return 1 if (absence or pile or unevidenced or problems) else 0


def atomic_write(path, text):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


def record_response(state_path, source, message_ts, message_sha256, now):
    ts = parse_ts(message_ts, "--message-ts")
    if ts > now + SKEW:
        raise StateError(f"--message-ts {message_ts} is after now ({now.isoformat()})")
    if not source.strip():
        raise StateError("--source is empty")
    if not HEX64.match(message_sha256):
        raise StateError("--sha256 must be the 64-hex sha256 of Mike's message text")
    p = Path(state_path)
    state = read_state(p) if p.exists() else {}
    prev = state.get("last_mike_response")
    if prev and parse_ts(prev, "last_mike_response") >= ts:
        print(f"kept last_mike_response={prev} (it is not older than {ts.isoformat()})")
        return 0
    state["last_mike_response"] = ts.isoformat()
    state["evidence"] = {"source": source, "message_sha256": message_sha256, "recorded_at": now.isoformat()}
    atomic_write(p, json.dumps(state, indent=2) + "\n")
    print(f"recorded last_mike_response={ts.isoformat()} from {source}")
    return 0


def record_decision(log_path, text, now):
    if not text.strip():
        raise StateError("empty decision")
    n = items(text)
    if n > 1:
        raise StateError(f"this text holds {n} decisions; record each one separately so each can be resolved")
    did = "d-" + hashlib.sha256(f"{now.isoformat()}|{text}".encode()).hexdigest()[:10]
    with open(log_path, "a") as f:
        f.write(json.dumps({"id": did, "ts": now.isoformat(), "decision": text}) + "\n")
    print(f"recorded decision {did} at {now.isoformat()}: {text}")
    return 0


def resolve_decision(log_path, did, how, note, until, message_sha256, now):
    decisions, resolutions, _ = read_log(log_path, now)
    if did not in decisions:
        raise StateError(f"no decision {did!r} in {log_path} (list-open shows ids)")
    e = {"id": did, "ts": now.isoformat(), "resolved": how}
    if how == "mike":
        if not message_sha256 or not HEX64.match(message_sha256):
            raise StateError("--how mike needs --sha256 of Mike's ruling message")
        e["message_sha256"] = message_sha256
    elif how in ("assumed", "killed"):
        if not (note or "").strip():
            raise StateError(f"--how {how} needs --note (for assumed: the assumption and its falsifier)")
        e["note"] = note
    else:
        if not until:
            raise StateError("--how parked needs --until <ISO8601>")
        u = parse_ts(until, "--until")
        if u <= now:
            raise StateError("--until must be later than now")
        if u > now + timedelta(days=MAX_PARK_DAYS):
            raise StateError(f"--until is more than {MAX_PARK_DAYS} days away; park for {MAX_PARK_DAYS} days at most")
        e["until"], e["note"] = u.isoformat(), note or ""
    with open(log_path, "a") as f:
        f.write(json.dumps(e) + "\n")
    print(f"resolved {did}: {how}")
    return 0


def list_open(log_path, now):
    decisions, resolutions, _ = read_log(log_path, now)
    for did, d in sorted(decisions.items(), key=lambda kv: kv[1]["ts"]):
        if is_open(did, resolutions, now):
            print(f"{did}\t{d['ts'].isoformat()}\titems={d['items']}\t{d['text'][:80]}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--state", default=str(DEFAULT_STATE))
    ap.add_argument("--log", default=str(DEFAULT_LOG))
    ap.add_argument("--now", help=f"ISO8601 override, tests only (needs {TEST_ENV}=1)")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("check")
    rr = sub.add_parser("record-response")
    rr.add_argument("--source", required=True, help="the channel or thread Mike answered in")
    rr.add_argument("--message-ts", required=True, help="Mike's message time as the channel shows it (ISO8601, tz)")
    rr.add_argument("--sha256", required=True, help="sha256 of Mike's message text")
    rd = sub.add_parser("record-decision")
    rd.add_argument("text")
    rv = sub.add_parser("resolve-decision")
    rv.add_argument("id")
    rv.add_argument("--how", required=True, choices=["mike", "assumed", "killed", "parked"])
    rv.add_argument("--note")
    rv.add_argument("--until")
    rv.add_argument("--sha256")
    sub.add_parser("list-open")
    a = ap.parse_args(argv)
    try:
        if a.now and os.environ.get(TEST_ENV) != "1":
            raise StateError(f"--now is a test-only override (needs {TEST_ENV}=1)")
        now = parse_ts(a.now, "--now") if a.now else datetime.now(timezone.utc)
        if a.cmd == "record-response":
            return record_response(a.state, a.source, a.message_ts, a.sha256, now)
        if a.cmd == "record-decision":
            return record_decision(a.log, a.text, now)
        if a.cmd == "resolve-decision":
            return resolve_decision(a.log, a.id, a.how, a.note, a.until, a.sha256, now)
        if a.cmd == "list-open":
            return list_open(a.log, now)
    except StateError as e:
        print(f"ABSENCE-CHECK ERROR: {e}")
        return 2
    return check(a.state, a.log, now)


if __name__ == "__main__":
    sys.exit(main())
