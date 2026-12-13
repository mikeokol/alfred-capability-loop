import json, subprocess, sys, tempfile
from pathlib import Path
TOOL = Path(__file__).parent / "capability_loop.py"
def run(reg, daily, today="2026-12-12"):
    with tempfile.TemporaryDirectory() as td:
        rp, dp = Path(td)/"r.jsonl", Path(td)/"d.jsonl"
        rp.write_text("\n".join(json.dumps(x) for x in reg)+"\n" if reg else "")
        dp.write_text("\n".join(json.dumps(x) for x in daily)+"\n" if daily else "")
        p = subprocess.run([sys.executable, str(TOOL), "audit", "--registry", str(rp), "--daily", str(dp), "--today", today], capture_output=True, text=True)
        return p.returncode, p.stdout
TODAY = [{"date":"2026-12-12","curriculum_task":"x","skill_delta":"new:a","check_result":"pass"}]
GOOD = {"name":"a","trigger":"t","steps_path":"s","check_cmd":"true","created":"2026-12-10","loaded":2,"helped":1,"last_loaded":"2026-12-12"}
cases = []
rc,out = run([GOOD], TODAY); cases.append(("healthy passes", rc==0))
rc,out = run([{**GOOD,"last_loaded":"2026-11-20","created":"2026-11-01"}], TODAY); cases.append(("archive candidate 14d", rc==1 and "ARCHIVE" in out))
rc,out = run([{**GOOD,"loaded":3,"helped":0}], TODAY); cases.append(("dead loaded never helped", "DEAD" in out))
rc,out = run([{**GOOD,"check_cmd":""}], TODAY); cases.append(("wording-only flagged", "WORDING-ONLY" in out))
rc,out = run([GOOD], []); cases.append(("no daily entry", "NO-DAILY-ENTRY" in out))
none3 = [{"date":f"2026-12-{d}","curriculum_task":"x","skill_delta":"none:busy","check_result":"pass"} for d in (10,11,12)]
rc,out = run([GOOD], none3); cases.append(("3-day no-delta streak", "NO-DELTA" in out))
rc,out = run([{**GOOD,"archived":True,"last_loaded":"2026-01-01"}], TODAY); cases.append(("archived ignored", rc==0))
# record: helped refused before load
with tempfile.TemporaryDirectory() as td:
    rp = Path(td)/"r.jsonl"; rp.write_text(json.dumps({**GOOD,"loaded":0,"helped":0})+"\n")
    p = subprocess.run([sys.executable,str(TOOL),"record","--registry",str(rp),"--name","a","--event","helped"],capture_output=True,text=True)
    cases.append(("helped refused unloaded", p.returncode==2))
    subprocess.run([sys.executable,str(TOOL),"record","--registry",str(rp),"--name","a","--event","loaded","--today","2026-12-12"],check=True,capture_output=True)
    p = subprocess.run([sys.executable,str(TOOL),"record","--registry",str(rp),"--name","a","--event","helped"],capture_output=True,text=True)
    s = json.loads(rp.read_text()); cases.append(("loaded then helped counts", p.returncode==0 and s["loaded"]==1 and s["helped"]==1 and s["last_loaded"]=="2026-12-12"))
for n,ok in cases: print(("PASS" if ok else "FAIL"), n)
print(f"{sum(ok for _,ok in cases)}/{len(cases)}")
sys.exit(0 if all(ok for _,ok in cases) else 1)
