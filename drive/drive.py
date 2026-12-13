#!/usr/bin/env python3
"""Drive score (Mike 2026-12-12 ~20:36 ET): waiting costs tokens+time;
a tidy report without completion is failure, not reward. This module makes
that cost a number every wake must carry, and finishing the only way up.

Where it lives (integration map, lane5-core):
  appointments.py verify()  -> record completion/failure event (destination
                               evidence already required there; drive never
                               re-grades, it prices)
  chain.py advance()        -> record stage completion; chain check overdue
                               feeds waiting cost via waiting-guard items
                               chain-<day>-<stage> already seeded
  waiting_guard.py check()  -> open flagged items are the waiting-cost input
  moment_check.py / wakes   -> run `drive.py check` first line of wake;
                               exit 1 at EMERGENCY, act same wake
  report path (any wake)    -> record report event BEFORE sending; a report
                               naming no completion since last report scores
                               negative and escalates on repeat

Invariants (tested):
  D1 finishing > reporting: completion >= +100; report-only <= -25, repeat
     report-only on same item doubles: -25,-50,-100,-200 cap. No number of
     reports can net positive; one completion outweighs <=3 fresh reports.
  D2 waiting is a meter, not a state: cost grows superlinearly past each
     item's threshold (age/threshold ratio, sqrt-scaled, per item), so old
     waiting hurts more per hour than new waiting. Idle wake (no completion
     recorded that wake) = -10 token/time burn.
  D3 emergency is mechanical: level from worst ratio + score + report streak.
     L1 ratio>1 act same wake. L2 ratio>4 or score<-50: focus mode + probable-
     outcome act, no new reports until an act lands. L3 ratio>16 or
     score<-150 or report-streak>=3: message Mike + fix code same wake;
     reporting-only output refused by gate_report().
  D4 actor never self-awards: completion event requires evidence string that
     dereferences (same rule as appointments.verify); drive.py refuses
     evidence-free completion. Score is computed from ledgers, never declared.
Append-only drive.jsonl beside this file; broken ledger exit 2, never silent.
"""
import argparse, json, math, sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
LEDGER = HERE / "drive.jsonl"
WAITING = HERE.parent / "waiting-guard" / "items.jsonl"
THRESHOLDS = {"staged": 0.25, "decision": 24.0, "collection": 1.0}  # mirror waiting_guard
COMPLETION = 100.0
FIX_BUILT = 40.0
REPORT_ONLY = -25.0
IDLE_WAKE = -10.0

def parse(ts):
    dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

def load(path):
    if not Path(path).exists(): return []
    rows = []
    for i, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line.strip(): continue
        try: rows.append(json.loads(line))
        except json.JSONDecodeError as e:
            print(f"DRIVE ERROR {path} line {i}: {e}"); sys.exit(2)
    return rows

def append(row, path=LEDGER):
    with open(path, "a") as f: f.write(json.dumps(row) + "\n")

def evidence_ok(ev):
    ev = str(ev or "")
    if ev.startswith("exit:") and ev[5:].strip().lstrip("-").isdigit():
        return True
    if ev.startswith(("ledger:", "readback:", "hash:")) and len(ev.split(":", 1)[1]) >= 3:
        return True
    return Path(ev).expanduser().exists()

def record_completion(item, evidence, kind="completion", path=LEDGER, ts=None):
    if kind not in ("completion", "fix"): return f"DRIVE REFUSED unknown kind {kind}"
    if not evidence_ok(evidence):
        return "DRIVE REFUSED completion requires dereferencing evidence (D4: no self-award)"
    pts = COMPLETION if kind == "completion" else FIX_BUILT
    append({"kind": kind, "item": item, "evidence": evidence, "points": pts,
            "ts": ts or datetime.now(timezone.utc).isoformat()}, path)
    return f"DRIVE +{pts:.0f} {kind} {item}"

def report_streak(events, item):
    """Consecutive report-only events for item since last completion/fix."""
    n = 0
    for e in reversed(events):
        if e.get("item") != item: continue
        if e.get("kind") in ("completion", "fix"): break
        if e.get("kind") == "report": n += 1
    return n

def record_report(item, completions_since_last=0, path=LEDGER, ts=None):
    """A report that carries >=1 completion is free (0, it is delivery).
    A report carrying none is negative and doubles per repeat (D1)."""
    events = load(path)
    if completions_since_last > 0:
        pts = 0.0
    else:
        pts = max(REPORT_ONLY * (2 ** report_streak(events, item)), -200.0)
    append({"kind": "report", "item": item, "completions": completions_since_last,
            "points": pts, "ts": ts or datetime.now(timezone.utc).isoformat()}, path)
    return f"DRIVE {pts:+.0f} report {item} completions={completions_since_last}"

def record_idle_wake(wake, path=LEDGER, ts=None):
    append({"kind": "idle_wake", "item": wake, "points": IDLE_WAKE,
            "ts": ts or datetime.now(timezone.utc).isoformat()}, path)
    return f"DRIVE {IDLE_WAKE:+.0f} idle wake {wake} (tokens+time burned, nothing finished)"

def waiting_cost(items, now):
    """Superlinear meter (D2): per flagged open item, -5*sqrt(ratio) where
    ratio=age/threshold, only past threshold. Decision with probable-outcome
    action recorded is not waiting (same rule as waiting_guard)."""
    total, worst, detail = 0.0, 0.0, []
    for it in items:
        if it.get("status") != "open" or it.get("kind") not in THRESHOLDS: continue
        if it["kind"] == "decision" and it.get("probable_outcome_action"): continue
        age_h = (now - parse(it["since"])).total_seconds() / 3600
        ratio = age_h / THRESHOLDS[it["kind"]]
        if ratio <= 1: continue
        cost = -5.0 * math.sqrt(ratio)
        total += cost; worst = max(worst, ratio)
        detail.append((it["id"], it["kind"], round(age_h, 1), round(ratio, 1), round(cost, 1)))
    return total, worst, detail

def score(events, items, now):
    earned = sum(float(e.get("points", 0)) for e in events)
    cost, worst, detail = waiting_cost(items, now)
    return earned + cost, earned, cost, worst, detail

def emergency(total, worst_ratio, max_streak):
    if worst_ratio > 16 or total < -150 or max_streak >= 3:
        return 3, "EMERGENCY L3: message Mike now, build fix code same wake, report-only output refused until an act lands"
    if worst_ratio > 4 or total < -50:
        return 2, "EMERGENCY L2: focus mode, probable-outcome act same wake, no new report until an act lands"
    if worst_ratio > 1 or total < 0:
        return 1, "EMERGENCY L1: act on worst item same wake; waiting meter running"
    return 0, "DRIVE OK: no flagged waiting, score non-negative"

def gate_report(events, items, now, item, completions_since_last=0):
    """Refuse a report-only send at L3 (D3). Returns (allowed, message)."""
    total, _, _, worst, _ = score(events, items, now)
    streak = report_streak(events, item) if completions_since_last == 0 else 0
    lvl, _ = emergency(total, worst, streak)
    if lvl >= 3 and completions_since_last == 0:
        return False, (f"DRIVE REFUSED report-only send on {item} at L3 "
                       f"(score={total:.1f} worst_ratio={worst:.1f} streak={streak}) -- finish or fix first")
    return True, f"DRIVE report allowed level={lvl} score={total:.1f}"

def check(now=None, drive_path=LEDGER, waiting_path=WAITING):
    now = now or datetime.now(timezone.utc)
    events, items = load(drive_path), load(waiting_path)
    total, earned, cost, worst, detail = score(events, items, now)
    streaks = {}
    for e in events:
        if e.get("kind") == "report":
            streaks[e["item"]] = report_streak(events, e["item"])
    lvl, action = emergency(total, worst, max(streaks.values(), default=0))
    for d in detail:
        print(f"  WAIT {d[1]} {d[0]} age={d[2]}h ratio={d[3]}x cost={d[4]}")
    print(f"DRIVE score={total:.1f} earned={earned:.1f} waiting_cost={cost:.1f} "
          f"worst_ratio={worst:.1f} level={lvl} :: {action}")
    return 1 if lvl >= 3 else 0

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("complete"); q.add_argument("item"); q.add_argument("--evidence", required=True)
    q.add_argument("--kind", default="completion", choices=["completion", "fix"])
    q = sub.add_parser("report"); q.add_argument("item"); q.add_argument("--completions", type=int, default=0)
    q = sub.add_parser("idle"); q.add_argument("wake")
    q = sub.add_parser("gate"); q.add_argument("item"); q.add_argument("--completions", type=int, default=0)
    sub.add_parser("check")
    a = ap.parse_args()
    if a.cmd == "complete": msg = record_completion(a.item, a.evidence, a.kind)
    elif a.cmd == "report": msg = record_report(a.item, a.completions)
    elif a.cmd == "idle": msg = record_idle_wake(a.wake)
    elif a.cmd == "gate":
        ok, msg = gate_report(load(LEDGER), load(WAITING), datetime.now(timezone.utc), a.item, a.completions)
        print(msg); return 0 if ok else 2
    else: return check()
    print(msg); return 2 if "REFUSED" in msg else 0

if __name__ == "__main__":
    sys.exit(main())
