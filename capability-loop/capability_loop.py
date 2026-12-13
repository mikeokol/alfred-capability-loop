#!/usr/bin/env python3
"""Alfred capability loop checker — Voyager skill library + DGM archive discipline, as code.

Mechanism (from lane2 research): capability compounds only when (a) a verified
executable skill is stored, (b) it is retrieved/loaded in later ordinary work,
(c) that work's check passes (helped), and (d) dead skills are archived.
A skill counts ONLY when loaded>0 and helped>0. Wording-only entries are flagged.

Registry: JSONL, one skill per line:
  {name, trigger, steps_path, check_cmd, created, loaded, helped, last_loaded, archived}
Daily log: JSONL {date, curriculum_task, skill_delta, check_result}
  skill_delta: "new:<name>" | "improved:<name>" | "none:<reason>"
  check_result: "pass" | "fail"  (the day's capability check, fixed before run)

Commands:
  audit --registry R --daily D [--today YYYY-MM-DD]   exit 1 on any flag
  record --registry R --name N --event loaded|helped [--today ...]
Flags: ARCHIVE-CANDIDATE (not loaded in 14d, not archived), DEAD (loaded>=3, helped=0),
  WORDING-ONLY (no check_cmd), NO-DAILY-ENTRY (no entry for today),
  NO-DELTA (3 consecutive days skill_delta none), UNPROVEN (helped=0, age>7d)
"""
import argparse, json, sys
from datetime import date, timedelta
from pathlib import Path

def load_jsonl(p):
    if not p or not Path(p).exists(): return []
    return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]

def d(s): return date.fromisoformat(s)

def audit(reg, daily, today):
    flags = []
    for s in reg:
        if s.get("archived"): continue
        name = s["name"]; created = d(s["created"]); age = (today - created).days
        last = d(s["last_loaded"]) if s.get("last_loaded") else created
        if not s.get("check_cmd"): flags.append(f"WORDING-ONLY {name}: no check_cmd — cannot count as capability")
        if (today - last).days >= 14: flags.append(f"ARCHIVE-CANDIDATE {name}: not loaded in {(today-last).days}d (14d rule)")
        if s.get("loaded",0) >= 3 and s.get("helped",0) == 0: flags.append(f"DEAD {name}: loaded {s['loaded']}x, helped 0 — fix or archive")
        elif s.get("helped",0) == 0 and age > 7: flags.append(f"UNPROVEN {name}: {age}d old, never helped a passing check")
    entries = {e["date"]: e for e in daily}
    if today.isoformat() not in entries:
        flags.append(f"NO-DAILY-ENTRY {today}: daily capability loop did not run/record")
    else:
        streak = 0
        for i in range(3):
            e = entries.get((today - timedelta(days=i)).isoformat())
            if e and str(e.get("skill_delta","")).startswith("none"): streak += 1
            else: break
        if streak >= 3: flags.append("NO-DELTA: 3 consecutive days with no new/improved skill — loop is spinning")
    live = [s for s in reg if not s.get("archived")]
    proven = [s for s in live if s.get("loaded",0)>0 and s.get("helped",0)>0]
    metric = f"skills live={len(live)} proven(loaded&helped)={len(proven)} helped_total={sum(s.get('helped',0) for s in live)} loaded_total={sum(s.get('loaded',0) for s in live)}"
    return flags, metric

def record(reg_path, name, event, today):
    reg = load_jsonl(reg_path); hit = False
    for s in reg:
        if s["name"] == name:
            hit = True
            if event == "loaded": s["loaded"] = s.get("loaded",0)+1; s["last_loaded"] = today.isoformat()
            elif event == "helped":
                if s.get("loaded",0) == 0: print(f"REFUSED helped for {name}: never loaded — helped requires a load first"); return 2
                s["helped"] = s.get("helped",0)+1
    if not hit: print(f"REFUSED: unknown skill {name}"); return 2
    Path(reg_path).write_text("\n".join(json.dumps(s) for s in reg) + "\n")
    print(f"recorded {event} {name}"); return 0

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("audit"); a.add_argument("--registry", required=True); a.add_argument("--daily"); a.add_argument("--today")
    r = sub.add_parser("record"); r.add_argument("--registry", required=True); r.add_argument("--name", required=True)
    r.add_argument("--event", choices=["loaded","helped"], required=True); r.add_argument("--today")
    args = ap.parse_args()
    today = d(args.today) if getattr(args,"today",None) else date.today()
    if args.cmd == "record": return record(args.registry, args.name, args.event, today)
    flags, metric = audit(load_jsonl(args.registry), load_jsonl(args.daily), today)
    print(metric)
    for f in flags: print("FLAG", f)
    print("PASS" if not flags else f"FAIL {len(flags)} flag(s)")
    return 0 if not flags else 1

if __name__ == "__main__": sys.exit(main())
