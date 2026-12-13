#!/usr/bin/env python3
import json, subprocess, sys, tempfile
from pathlib import Path
TOOL = Path(__file__).parent / "absence_check.py"
NOW = "2026-12-12T19:49:00-05:00"
fails = []
def run(state, decisions):
    with tempfile.TemporaryDirectory() as d:
        sp, lp = Path(d)/"state.json", Path(d)/"decisions.jsonl"
        sp.write_text(json.dumps(state))
        lp.write_text("".join(json.dumps(x)+"\n" for x in decisions))
        r = subprocess.run([sys.executable, str(TOOL), "--state", str(sp), "--log", str(lp),
                            "--now", NOW, "check"], capture_output=True, text=True)
        return r.returncode, r.stdout
def expect(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f" :: {detail}"))
    if not cond: fails.append(name)

# 1 normal: responded 1h ago, 2 decisions -> exit 0, NORMAL
rc, out = run({"last_mike_response": "2026-12-12T18:49:00-05:00"},
              [{"ts": "2026-12-11T10:00:00-05:00", "decision": "a"}]*2)
expect("normal mode exit 0", rc == 0 and "NORMAL MODE" in out, out)
# 2 absence: 7 days silence -> exit 1, ABSENCE MODE + required actions
rc, out = run({"last_mike_response": "2026-12-05T19:49:00-05:00"}, [])
expect("absence mode exit 1", rc == 1 and "ABSENCE MODE" in out and "probable outcome" in out
       and "ONE consolidated list" in out and "Parallax" in out, out)
# 3 boundary: exactly 48h -> absence; 47.9h -> normal
rc, out = run({"last_mike_response": "2026-12-10T19:49:00-05:00"}, [])
expect("exactly 48h is absence", rc == 1, out)
rc, out = run({"last_mike_response": "2026-12-10T19:55:00-05:00"}, [])
expect("under 48h is normal", rc == 0, out)
# 4 decision pile: 6 in 7d, Mike responsive -> exit 1 pile flag, no absence
rc, out = run({"last_mike_response": "2026-12-12T18:49:00-05:00"},
              [{"ts": "2026-12-10T10:00:00-05:00", "decision": str(i)} for i in range(6)])
expect("pile >5 flags", rc == 1 and "DECISION-PILE FLAG" in out and "NORMAL MODE" in out, out)
# 5 old decisions outside 7d don't count
rc, out = run({"last_mike_response": "2026-12-12T18:49:00-05:00"},
              [{"ts": "2026-12-01T10:00:00-05:00", "decision": str(i)} for i in range(9)])
expect("stale decisions ignored", rc == 0, out)
# 6 missing state -> exit 2, never silent pass
with tempfile.TemporaryDirectory() as d:
    r = subprocess.run([sys.executable, str(TOOL), "--state", f"{d}/nope.json",
                        "--log", f"{d}/x.jsonl", "--now", NOW, "check"],
                       capture_output=True, text=True)
    expect("missing state exit 2", r.returncode == 2 and "ERROR" in r.stdout, r.stdout)
print(f"{'ALL PASS' if not fails else 'FAILURES: '+str(fails)}")
sys.exit(1 if fails else 0)
