#!/usr/bin/env python3
"""Absence protocol checker (Mike evaluation 2026-12-12 ~19:49 ET).

Reads maintained state, flags ABSENCE MODE at >=48h Mike silence, and
flags decision-piling when >5 decisions were brought to Mike in trailing 7d.

State file (JSON): {"last_mike_response": "<ISO8601 with tz>", ...}
Decision log (JSONL): {"ts": "<ISO8601>", "decision": "..."} per line.
Exit: 0 normal, 1 absence mode and/or decision-pile flag, 2 bad input/state.
"""
import argparse, json, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_STATE = HERE / "state.json"
DEFAULT_LOG = HERE / "decisions.jsonl"
ABSENCE_HOURS = 48
DECISION_LIMIT_7D = 5

REQUIRED_ACTIONS = [
    "Assume the probable outcome on reversible items and act; record the assumption and its falsifier. Do not wait for Mike.",
    "Batch, kill, or park every open decision: at most ONE consolidated list may wait for Mike; everything else is closed, killed, or parked with a date.",
    "Daily code self-change receipt: one change to Alfred's own code/gates, tested, filed — wording-only changes do not count.",
    "Parallax and work reports continue on schedule; absence is not silence. Creative/stretch work continues, not only maintenance.",
    "Reason from probable outcome: each day state what Mike would most likely decide, what moves next without him, and move it.",
]

def parse_ts(s):
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError(f"timestamp lacks timezone: {s}")
    return dt

def check(state_path, log_path, now):
    try:
        state = json.loads(Path(state_path).read_text())
        last = parse_ts(state["last_mike_response"])
    except Exception as e:
        print(f"ABSENCE-CHECK ERROR: cannot read last_mike_response from {state_path}: {e}")
        return 2
    silence_h = (now - last).total_seconds() / 3600
    absence = silence_h >= ABSENCE_HOURS
    decisions_7d = 0
    log = Path(log_path)
    if log.exists():
        cutoff = now - timedelta(days=7)
        for line in log.read_text().splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                ts = parse_ts(json.loads(line)["ts"])
            except Exception as e:
                print(f"ABSENCE-CHECK ERROR: bad decision-log line: {e}")
                return 2
            if cutoff < ts <= now:
                decisions_7d += 1
    pile = decisions_7d > DECISION_LIMIT_7D
    print(f"last_mike_response={last.isoformat()} silence_hours={silence_h:.1f} "
          f"decisions_trailing_7d={decisions_7d} limit={DECISION_LIMIT_7D}")
    if absence:
        print(f"ABSENCE MODE: >= {ABSENCE_HOURS}h silence. Required actions:")
        for a in REQUIRED_ACTIONS:
            print(f"  - {a}")
    else:
        print("NORMAL MODE: Mike responsive within 48h.")
    if pile:
        print(f"DECISION-PILE FLAG: {decisions_7d} decisions brought to Mike in trailing 7d "
              f"(> {DECISION_LIMIT_7D}). Batch/kill/park before bringing more.")
    return 1 if (absence or pile) else 0

def record_response(state_path, ts):
    p = Path(state_path)
    state = json.loads(p.read_text()) if p.exists() else {}
    state["last_mike_response"] = ts.isoformat()
    p.write_text(json.dumps(state, indent=2) + "\n")
    print(f"recorded last_mike_response={ts.isoformat()}")

def record_decision(log_path, ts, text):
    with open(log_path, "a") as f:
        f.write(json.dumps({"ts": ts.isoformat(), "decision": text}) + "\n")
    print(f"recorded decision at {ts.isoformat()}: {text}")

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--state", default=str(DEFAULT_STATE))
    ap.add_argument("--log", default=str(DEFAULT_LOG))
    ap.add_argument("--now", help="ISO8601 override (tests)")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("check")
    sub.add_parser("record-response")
    rd = sub.add_parser("record-decision"); rd.add_argument("text")
    a = ap.parse_args(argv)
    now = parse_ts(a.now) if a.now else datetime.now(timezone.utc)
    if a.cmd == "record-response":
        record_response(a.state, now); return 0
    if a.cmd == "record-decision":
        record_decision(a.log, now, a.text); return 0
    return check(a.state, a.log, now)

if __name__ == "__main__":
    sys.exit(main())
