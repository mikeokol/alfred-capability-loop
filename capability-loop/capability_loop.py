#!/usr/bin/env python3
"""Alfred capability loop checker - Voyager skill library + DGM archive discipline, as code.

Mechanism (from lane2 research): capability compounds only when (a) a verified
executable skill is stored, (b) it is retrieved/loaded in later ordinary work,
(c) that work's check passes (helped), and (d) dead skills are archived.
A skill counts ONLY when loaded>0 and helped>0. Wording-only entries are flagged.

Repaired 2026-12-12 per the chamber3 teacher verdict (Claude):
  * 'helped' is earned, not typed. `record --event helped` runs the skill's check itself:
    the check must pass on the real steps file and FAIL on two stand-ins (an empty file
    and a comment-only file). A check that passes without the skill tests nothing.
    Each help also needs its own prior load and its own --work file.
  * 'new:' and 'improved:' days need a `registered` / `improved` event, which runs the
    same check. A typed daily line cannot claim a skill the tool never verified.
  * Every event goes to an append-only, hash-chained log next to the registry; counters
    are derived from it, and typed registry counters must agree with it.
  * Missing or malformed state is exit 2, never PASS. An empty registry flags.
  * 'today' is the America/New_York date. --today is a test-only override
    (ALFRED_CHECK_TEST=1). Dates after today are flagged.
  * Today's daily entry is read: canonical skill_delta, check_result must be 'pass'.
    NO-DELTA counts a missing day as 'none'.

Registry: JSONL, one skill per line:
  {name, trigger, steps_path, check_cmd, created, loaded, helped, last_loaded, archived}
  check_cmd is a shell template that must contain {steps}; the checker substitutes the
  steps file (or a stand-in) for it. Relative steps_path is relative to the registry.
  TRUSTED-ONLY: check_cmd runs via shell=True, so the registry is code, not data -
  only registry entries Alfred himself wrote/reviewed may ever be recorded/audited;
  never run this tool on a registry or check_cmd from an untrusted source.
Events: JSONL at <registry>.events.jsonl, written only by `record`:
  {ts, as_of, name, event, evidence, prev}   prev = sha256 of the previous line
Daily log: JSONL {date, curriculum_task, skill_delta, check_result}
  skill_delta: "new:<name>" | "improved:<name>" | "none:<reason>"
  check_result: "pass" | "fail"  (the day's capability check, fixed before run)

Commands:
  audit  --registry R --daily D [--receipts P] [--today YYYY-MM-DD]
                                                           exit 0 pass, 1 flags, 2 error
  --receipts cross-checks the capability_check receipt ledger against the daily
  entry (chamber3 C10): receipt kind=new vs daily none:*, kind=none vs
  new:/improved:*, duplicate/future receipts all flag RECEIPT-DISAGREE.
  record --registry R --name N --event registered|improved|loaded|helped
         [--work FILE] [--today YYYY-MM-DD]                 exit 0 recorded, 2 refused
Flags: WORDING-ONLY, ARCHIVE-CANDIDATE, DEAD, UNPROVEN, LOW-YIELD, NO-LIVE-SKILLS, CHURN,
  NO-DAILY-ENTRY, INVALID-ENTRY, DAY-CHECK-FAILED, NO-DELTA, FUTURE-DATE, FUTURE-ENTRY,
  DUPLICATE-NAME, DUPLICATE-ENTRY, COUNTER-MISMATCH, EVENTS-CHAIN-BROKEN, RECEIPT-DISAGREE
"""
import argparse, fcntl, hashlib, json, os, re, shlex, subprocess, sys, tempfile, traceback
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/New_York")
TEST_ENV = "ALFRED_CHECK_TEST"
CHECK_TIMEOUT_S = 120
GENESIS = "0" * 64
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
DELTA_RE = re.compile(r"^(?:(new|improved):(\S+)|none:(\S.*))$")
TEETH_EVENTS = ("registered", "improved", "helped")


class StateError(Exception):
    """Bad input or state: exit 2, never PASS."""


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def parse_date(s, what):
    if not isinstance(s, str) or not DATE_RE.match(s):
        raise StateError(f"{what}: expected a YYYY-MM-DD string, got {s!r}")
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise StateError(f"{what}: not a real date: {s!r}")


def as_of(override):
    if override is None:
        return datetime.now(TZ).date(), False
    if os.environ.get(TEST_ENV) != "1":
        raise StateError(f"--today is a test-only override (needs {TEST_ENV}=1); "
                         "production runs use today's America/New_York date")
    return parse_date(override, "--today"), True


def read_jsonl(path, what):
    p = Path(path)
    if not p.is_file():
        raise StateError(f"{what} not found: {path}")
    rows = []
    for i, line in enumerate(p.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except ValueError as e:
            raise StateError(f"{what} line {i}: not JSON ({e})")
        if not isinstance(obj, dict):
            raise StateError(f"{what} line {i}: not a JSON object")
        rows.append(obj)
    return rows


def count(s, key):
    v = s.get(key, 0)
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise StateError(f"skill {s['name']!r}: {key} must be a non-negative integer, got {v!r}")
    return v


def load_registry(path):
    reg = read_jsonl(path, "registry")
    for i, s in enumerate(reg, 1):
        if not isinstance(s.get("name"), str) or not s["name"].strip():
            raise StateError(f"registry line {i}: missing name")
        n = s["name"]
        parse_date(s.get("created"), f"skill {n!r} created")
        for k in ("last_loaded", "archived_on"):
            if s.get(k) is not None:
                parse_date(s[k], f"skill {n!r} {k}")
        if "archived" in s and not isinstance(s["archived"], bool):
            raise StateError(f"skill {n!r}: archived must be true or false, got {s['archived']!r}")
        for k in ("check_cmd", "steps_path"):
            if k in s and not isinstance(s[k], str):
                raise StateError(f"skill {n!r}: {k} must be a string")
        count(s, "loaded")
        count(s, "helped")
    return reg


def events_path(reg_path):
    return Path(str(reg_path) + ".events.jsonl")


def load_events(path):
    """Events are written only by `record`. A missing file means no events yet."""
    p = Path(path)
    if not p.exists():
        return [], [], GENESIS
    events, problems, prev = [], [], GENESIS
    lines = [l for l in p.read_text().splitlines() if l.strip()]
    for i, line in enumerate(lines, 1):
        try:
            e = json.loads(line)
        except ValueError as ex:
            raise StateError(f"events line {i}: not JSON ({ex})")
        if not isinstance(e, dict):
            raise StateError(f"events line {i}: not a JSON object")
        if e.get("prev") != prev:
            problems.append(f"EVENTS-CHAIN-BROKEN line {i}: does not chain to the line before it; "
                            "the event log was edited by hand")
        prev = sha256(line.encode())
        events.append(e)
    return events, problems, prev


def teeth_ok(ev):
    """The check passed on the skill file and failed on both stand-ins."""
    ev = ev if isinstance(ev, dict) else {}
    stubs = ev.get("stub_exits")
    return (ev.get("check_exit") == 0 and isinstance(stubs, list) and len(stubs) == 2
            and all(isinstance(x, int) and not isinstance(x, bool) and x != 0 for x in stubs)
            and isinstance(ev.get("steps_sha256"), str) and bool(HEX64.match(ev["steps_sha256"])))


def blank():
    return {"loaded": 0, "helped": 0, "last_loaded": None, "registered": set(), "improved": set(),
            "shas": [], "works": set()}


def tally(events):
    """Counters derived from the event log. Typed registry counters are only compared to these."""
    t = {}
    for e in events:
        d = t.setdefault(e.get("name"), blank())
        kind, ev, day = e.get("event"), e.get("evidence"), e.get("as_of")
        if kind == "loaded":
            d["loaded"] += 1
            if isinstance(day, str) and (d["last_loaded"] is None or day > d["last_loaded"]):
                d["last_loaded"] = day
        elif kind in TEETH_EVENTS and teeth_ok(ev):
            if kind == "helped":
                w = ev.get("work_sha256")
                if isinstance(w, str) and HEX64.match(w) and w not in d["works"]:
                    d["helped"] += 1
                    d["works"].add(w)
            else:
                d[kind].add(day)
                d["shas"].append(ev["steps_sha256"])
    return t


def audit_receipts(receipts, daily, today):
    """C10 cross-ledger check: capability_check receipts vs the daily entry."""
    flags = []
    future = sorted({r["date"] for r in receipts
                     if isinstance(r.get("date"), str) and DATE_RE.match(r["date"])
                     and date.fromisoformat(r["date"]) > today})
    if future:
        flags.append(f"RECEIPT-DISAGREE future receipt(s) dated after {today}: {', '.join(future)}")
    todays = [r for r in receipts if r.get("date") == today.isoformat()]
    if len(todays) > 1:
        flags.append(f"RECEIPT-DISAGREE {len(todays)} receipts for {today}: exactly one required")
    entries = [e for e in daily if e.get("date") == today.isoformat()]
    if todays and entries:
        delta = str(entries[-1].get("skill_delta", ""))
        kind = todays[0].get("kind")
        if kind == "new" and delta.startswith("none:"):
            flags.append(f"RECEIPT-DISAGREE {today}: receipt says kind=new, daily says {delta!r}")
        elif kind == "none" and (delta.startswith("new:") or delta.startswith("improved:")):
            flags.append(f"RECEIPT-DISAGREE {today}: receipt says kind=none, daily says {delta!r}")
        elif kind not in ("new", "none"):
            flags.append(f"RECEIPT-DISAGREE {today}: receipt kind invalid: {kind!r}")
    return flags


def audit(reg, events, problems, head, daily, today, receipts=None):
    flags = list(problems)
    t = tally(events)
    by_name = {}
    for s in reg:
        by_name.setdefault(s["name"], []).append(s)
    for n, lst in by_name.items():
        if len(lst) > 1:
            flags.append(f"DUPLICATE-NAME {n}: {len(lst)} registry lines for one skill")
    for n in t:
        if n not in by_name:
            flags.append(f"COUNTER-MISMATCH {n}: the event log has events for a skill the registry lacks (deleted?)")
    live, loaded_total, helped_total, proven = [], 0, 0, 0
    for s in reg:
        n = s["name"]
        d = t.get(n, blank())
        typed = (s.get("loaded", 0), s.get("helped", 0), s.get("last_loaded"))
        if typed != (d["loaded"], d["helped"], d["last_loaded"]):
            flags.append(f"COUNTER-MISMATCH {n}: registry says loaded={typed[0]} helped={typed[1]} "
                         f"last_loaded={typed[2]}; the event log says loaded={d['loaded']} "
                         f"helped={d['helped']} last_loaded={d['last_loaded']}")
        if d["registered"] and s["created"] not in d["registered"]:
            flags.append(f"COUNTER-MISMATCH {n}: registry says created {s['created']}, but the skill was "
                         f"registered on {', '.join(sorted(d['registered']))}")
        future = [f"{k} {s[k]}" for k in ("created", "last_loaded", "archived_on")
                  if s.get(k) and date.fromisoformat(s[k]) > today]
        if future:
            flags.append(f"FUTURE-DATE {n}: {', '.join(future)} is after {today}")
        if s.get("archived"):
            continue
        live.append(s)
        lo, he = d["loaded"], d["helped"]
        loaded_total += lo
        helped_total += he
        proven += lo > 0 and he > 0
        created = date.fromisoformat(s["created"])
        if created > today:
            continue
        age = (today - created).days
        last = date.fromisoformat(d["last_loaded"]) if d["last_loaded"] else created
        if "{steps}" not in (s.get("check_cmd") or "") or not s.get("steps_path"):
            flags.append(f"WORDING-ONLY {n}: check_cmd must run the skill file through {{steps}} "
                         "- cannot count as capability")
        if (today - last).days >= 14:
            flags.append(f"ARCHIVE-CANDIDATE {n}: not loaded in {(today - last).days}d (14d rule)")
        if lo >= 3 and he == 0:
            flags.append(f"DEAD {n}: loaded {lo}x, helped 0 - fix or archive")
        elif he == 0 and age > 7:
            flags.append(f"UNPROVEN {n}: {age}d old, never helped a passing check")
        if lo >= 10 and he * 10 < lo:
            flags.append(f"LOW-YIELD {n}: helped {he} of {lo} loads")
    if not live:
        flags.append("NO-LIVE-SKILLS: the registry has no live skill")
    churn = [s["name"] for s in reg if s.get("archived") and t.get(s["name"], blank())["helped"] == 0
             and 0 <= (today - date.fromisoformat(s["created"])).days <= 30]
    if len(churn) >= 3:
        flags.append(f"CHURN: {len(churn)} skills created and archived unproven within 30d: {', '.join(churn)}")
    flags += audit_daily(daily, t, today)
    if receipts is not None:
        flags += audit_receipts(receipts, daily, today)
    metric = (f"skills live={len(live)} proven(loaded&helped)={proven} helped_total={helped_total} "
              f"loaded_total={loaded_total} events_head={head[:12]}")
    return flags, metric


def audit_daily(daily, t, today):
    flags, by_day = [], {}
    for i, e in enumerate(daily, 1):
        by_day.setdefault(parse_date(e.get("date"), f"daily line {i} date"), []).append(e)
    future = sorted(d for d in by_day if d > today)
    if future:
        flags.append(f"FUTURE-ENTRY: {len(future)} daily entr{'y' if len(future) == 1 else 'ies'} "
                     f"dated after {today} ({future[0]} .. {future[-1]})")
    dups = sorted(d for d, lst in by_day.items() if len(lst) > 1)
    if dups:
        flags.append(f"DUPLICATE-ENTRY: more than one entry for {', '.join(map(str, dups))}")

    def delta(e, day):
        m = DELTA_RE.match(str(e.get("skill_delta", "")))
        if not m:
            return None
        if m[3] is not None:
            return "none"
        kind, name = m[1], m[2]
        verified_days = t.get(name, blank())["registered" if kind == "new" else "improved"]
        return kind if day.isoformat() in verified_days else None

    if today not in by_day:
        flags.append(f"NO-DAILY-ENTRY {today}: daily capability loop did not run/record")
    else:
        e = by_day[today][-1]
        if delta(e, today) is None:
            flags.append(f"INVALID-ENTRY {today}: skill_delta {e.get('skill_delta')!r} - needs "
                         "new:<skill registered today> or improved:<skill improved today> (both through "
                         "`record`), or none:<reason>")
        if e.get("check_result") == "fail":
            flags.append(f"DAY-CHECK-FAILED {today}: the day's capability check failed")
        elif e.get("check_result") != "pass":
            flags.append(f"INVALID-ENTRY {today}: check_result {e.get('check_result')!r} - must be 'pass' or 'fail'")
    past = [d for d in by_day if d <= today]
    window = [today - timedelta(days=i) for i in range(3)]
    if past and min(past) <= window[-1] and not any(
            d in by_day and delta(by_day[d][-1], d) in ("new", "improved") for d in window):
        flags.append("NO-DELTA: no tool-verified new/improved skill in the last 3 days "
                     "(a missing day counts as none) - loop is spinning")
    return flags


def stub_text(suffix):
    if suffix.lower() in (".js", ".mjs", ".ts", ".c", ".h", ".cc", ".cpp", ".go", ".rs", ".java", ".kt", ".swift"):
        return "// stand-in: no skill here\n"
    if suffix.lower() in (".sql", ".lua"):
        return "-- stand-in: no skill here\n"
    return "# stand-in: no skill here\n"


def run_check(cmd, path, cwd):
    try:
        return subprocess.run(cmd.replace("{steps}", shlex.quote(str(path))), shell=True, cwd=str(cwd),
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=CHECK_TIMEOUT_S).returncode
    except subprocess.TimeoutExpired:
        return 124


def teeth(s, reg_path):
    """Run the skill's check on its steps file (must pass) and on two stand-ins (must fail)."""
    cmd = s.get("check_cmd") or ""
    if "{steps}" not in cmd:
        return False, "check_cmd does not run the skill file through {steps}"
    if not s.get("steps_path"):
        return False, "no steps_path"
    base = Path(reg_path).resolve().parent
    steps = Path(s["steps_path"]).expanduser()
    steps = steps if steps.is_absolute() else base / steps
    if not steps.is_file():
        return False, f"steps file not found: {steps}"
    real = run_check(cmd, steps, base)
    if real != 0:
        return False, f"the check fails on the real skill file (exit {real})"
    with tempfile.TemporaryDirectory(prefix="teeth-") as td:
        stubs = []
        for i, body in enumerate(("", stub_text(steps.suffix))):
            p = Path(td) / f"stand-in{i}{steps.suffix}"
            p.write_text(body)
            stubs.append(run_check(cmd, p, base))
    if any(x == 0 for x in stubs):
        return False, (f"the check also passes on a stand-in with no skill in it (exits {stubs}); "
                       "it does not test the skill")
    return True, {"check_cmd": cmd, "steps_sha256": sha256(steps.read_bytes()), "check_exit": 0, "stub_exits": stubs}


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


def refuse(msg):
    print(f"REFUSED {msg}")
    return 2


def record(reg_path, name, event, work, today):
    reg_path = Path(reg_path)
    with open(str(reg_path) + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        reg = load_registry(reg_path)
        hits = [s for s in reg if s["name"] == name]
        if len(hits) != 1:
            return refuse(f"{'unknown skill' if not hits else 'duplicate registry lines for'} {name}")
        s = hits[0]
        if s.get("archived"):
            return refuse(f"{name} is archived")
        if today < date.fromisoformat(s["created"]):
            return refuse(f"{name} was created {s['created']}, after {today}")
        ep = events_path(reg_path)
        events, problems, head = load_events(ep)
        if problems:
            return refuse("the event log chain is broken: " + problems[0])
        d = tally(events).get(name, blank())
        evidence = {}
        if work:
            wp = Path(work).expanduser().resolve()
            if not wp.is_file() or wp.stat().st_size == 0:
                return refuse(f"--work {work}: not a non-empty file")
            evidence.update(work=str(wp), work_sha256=sha256(wp.read_bytes()))
        if event == "helped":
            if not work:
                return refuse("helped needs --work <a file produced by the work the skill helped>")
            if d["helped"] >= d["loaded"]:
                return refuse(f"helped for {name}: {d['helped']} help(s) already for {d['loaded']} load(s); "
                              "each help needs its own load")
            if evidence["work_sha256"] in d["works"]:
                return refuse(f"helped for {name}: this work file was already counted")
        if event == "registered" and (any(e.get("name") == name for e in events)
                                      or today.isoformat() != s["created"]):
            return refuse(f"registered for {name}: must be the skill's first event, on its created date {s['created']}")
        if event == "improved" and not d["registered"]:
            return refuse(f"improved for {name}: no registered event yet")
        if event in TEETH_EVENTS:
            ok, info = teeth(s, reg_path)
            if not ok:
                return refuse(f"{event} for {name}: {info}")
            if event == "improved" and d["shas"] and info["steps_sha256"] == d["shas"][-1]:
                return refuse(f"improved for {name}: the steps file is unchanged since its last verified version")
            if event == "helped" and evidence["work_sha256"] == info["steps_sha256"]:
                return refuse(f"helped for {name}: the work file is the skill file itself, not work it helped")
            evidence.update(info)
        line = json.dumps({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           "as_of": today.isoformat(), "name": name, "event": event,
                           "evidence": evidence, "prev": head}, sort_keys=True)
        with open(ep, "a") as f:
            f.write(line + "\n")
            f.flush()
            os.fsync(f.fileno())
        nd = tally(events + [json.loads(line)])[name]
        s["loaded"], s["helped"] = nd["loaded"], nd["helped"]
        if nd["last_loaded"]:
            s["last_loaded"] = nd["last_loaded"]
        atomic_write(reg_path, "".join(json.dumps(x) + "\n" for x in reg))
    print(f"recorded {event} {name}: loaded={s['loaded']} helped={s['helped']}")
    return 0


def main():
    ap = argparse.ArgumentParser(description="Alfred capability loop checker (repaired 2026-12-12)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("audit")
    a.add_argument("--registry", required=True)
    a.add_argument("--daily", required=True)
    a.add_argument("--receipts", help="capability_check receipt ledger to cross-check (C10)")
    a.add_argument("--today", help=f"test-only as-of date (needs {TEST_ENV}=1)")
    r = sub.add_parser("record")
    r.add_argument("--registry", required=True)
    r.add_argument("--name", required=True)
    r.add_argument("--event", choices=["registered", "improved", "loaded", "helped"], required=True)
    r.add_argument("--work", help="file produced by the work the skill helped (required for helped)")
    r.add_argument("--today", help=f"test-only as-of date (needs {TEST_ENV}=1)")
    args = ap.parse_args()
    try:
        today, overridden = as_of(args.today)
        print(f"as-of {today} ({'TEST OVERRIDE' if overridden else 'America/New_York'})")
        if not Path(args.registry).is_file():
            raise StateError(f"registry not found: {args.registry}")
        if args.cmd == "record":
            return record(args.registry, args.name, args.event, args.work, today)
        with open(str(args.registry) + ".lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_SH)
            reg = load_registry(args.registry)
            events, problems, head = load_events(events_path(args.registry))
        receipts = read_jsonl(args.receipts, "receipt ledger") if args.receipts else None
        flags, metric = audit(reg, events, problems, head, read_jsonl(args.daily, "daily log"),
                              today, receipts)
    except StateError as e:
        print(f"ERROR {e}")
        return 2
    except Exception as e:
        traceback.print_exc()
        print(f"ERROR internal {type(e).__name__}: {e}")
        return 2
    print(metric)
    for f in flags:
        print("FLAG", f)
    print("PASS" if not flags else f"FAIL {len(flags)} flag(s)")
    return 0 if not flags else 1


if __name__ == "__main__":
    sys.exit(main())
