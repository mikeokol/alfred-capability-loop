#!/usr/bin/env python3
"""Daily capability receipt checker (Mike Dec 12 2026: capability directives decay).

Every day must close with ONE receipt in receipts.jsonl:
  {"date":"2026-12-12","kind":"new","capability":"...","evidence_path":"~/workspace/...","source":"..."}
  {"date":"2026-12-12","kind":"none","searched":["GitHub trending","HN",...],"reason":"..."}
'new' requires evidence_path to exist (code/test/receipt, not prose).
'none' requires >=3 searched sources and a reason -- explicit none with evidence.
Also flags: growth-finds register staleness, skill-counter coverage decay.
Exit: 0 pass, 1 flag, 2 bad input/state (never silent pass).
"""
import argparse, json, re, sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
HOME = Path.home()

def expand(p): return Path(p.replace("~", str(HOME), 1)) if p.startswith("~") else Path(p)

def check(ledger, register, skills_dir, day, max_register_age, min_counter_frac):
    flags = []
    # 1. today's receipt
    receipts = []
    lp = Path(ledger)
    if lp.exists():
        for i, line in enumerate(lp.read_text().splitlines(), 1):
            if not line.strip(): continue
            try: receipts.append(json.loads(line))
            except Exception as e:
                print(f"CAPABILITY-CHECK ERROR: bad ledger line {i}: {e}"); return 2
    today = [r for r in receipts if r.get("date") == day.isoformat()]
    if not today:
        flags.append(f"NO CAPABILITY RECEIPT for {day}: neither new capability nor explicit none filed")
    elif len(today) > 1:
        flags.append(f"{len(today)} receipts for {day}: exactly one daily receipt required")
    else:
        r = today[0]
        if r.get("kind") == "new":
            if not r.get("capability"): flags.append("receipt kind=new without capability name")
            ep = r.get("evidence_path", "")
            if not ep or not expand(ep).exists():
                flags.append(f"receipt kind=new evidence_path missing/nonexistent: {ep!r} (prose does not count)")
        elif r.get("kind") == "none":
            if len(r.get("searched", [])) < 3: flags.append("receipt kind=none with <3 searched sources: none must carry evidence of search")
            if not r.get("reason"): flags.append("receipt kind=none without reason")
        else:
            flags.append(f"receipt kind invalid: {r.get('kind')!r}")
    # 2. register staleness
    rp = Path(register)
    if not rp.exists():
        flags.append(f"growth-finds register missing: {register}")
    else:
        dates = re.findall(r"20\d\d-\d\d-\d\d", rp.read_text(errors="ignore"))
        if not dates: flags.append("growth-finds register has no dated entries")
        else:
            newest = max(date.fromisoformat(d) for d in dates)
            age = (day - newest).days
            print(f"register_newest={newest} age_days={age}")
            if age > max_register_age:
                flags.append(f"GROWTH-FINDS STALE: newest entry {newest}, {age}d old (max {max_register_age}d)")
    # 3. skill counter coverage
    sd = Path(skills_dir)
    skills = sorted(sd.glob("*/SKILL.md")) if sd.exists() else []
    if skills:
        with_counters = [s for s in skills if re.search(r"loaded:\s*\d+", s.read_text(errors="ignore"))]
        frac = len(with_counters) / len(skills)
        print(f"skills={len(skills)} with_counters={len(with_counters)} frac={frac:.2f}")
        if frac < min_counter_frac:
            flags.append(f"SKILL COUNTERS DECAYED: {len(with_counters)}/{len(skills)} skills carry loaded/helped counters (min frac {min_counter_frac})")
    for f in flags: print(f"FLAG: {f}")
    print("CAPABILITY-CHECK " + ("FLAG" if flags else "PASS") + f" date={day} flags={len(flags)}")
    return 1 if flags else 0

def record(ledger, entry):
    with open(ledger, "a") as fh: fh.write(json.dumps(entry) + "\n")
    print(f"recorded {entry['date']} kind={entry['kind']}")
    return 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", default=str(HERE / "receipts.jsonl"))
    ap.add_argument("--register", default=str(HOME / "workspace/continuity/GROWTH-FINDS-REGISTER.md"))
    ap.add_argument("--skills-dir", default=str(HOME / "workspace/custom-skills"))
    ap.add_argument("--date", default=None, help="YYYY-MM-DD, default today America/New_York")
    ap.add_argument("--max-register-age-days", type=int, default=2)
    ap.add_argument("--min-counter-frac", type=float, default=0.5)
    sub = ap.add_subparsers(dest="cmd")
    rn = sub.add_parser("record-new"); rn.add_argument("--capability", required=True); rn.add_argument("--evidence-path", required=True); rn.add_argument("--source", default="")
    ro = sub.add_parser("record-none"); ro.add_argument("--searched", required=True, help="comma-separated >=3 sources"); ro.add_argument("--reason", required=True)
    a = ap.parse_args()
    day = date.fromisoformat(a.date) if a.date else datetime.now(ZoneInfo("America/New_York")).date()
    if a.cmd == "record-new":
        return record(a.ledger, {"date": day.isoformat(), "kind": "new", "capability": a.capability, "evidence_path": a.evidence_path, "source": a.source})
    if a.cmd == "record-none":
        return record(a.ledger, {"date": day.isoformat(), "kind": "none", "searched": [s.strip() for s in a.searched.split(",") if s.strip()], "reason": a.reason})
    return check(a.ledger, a.register, a.skills_dir, day, a.max_register_age_days, a.min_counter_frac)

if __name__ == "__main__":
    sys.exit(main())
