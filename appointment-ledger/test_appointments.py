import json,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import appointments as A
from datetime import datetime,timezone
def fresh(): return Path(tempfile.mkdtemp())/"l.jsonl"
def rec(pid="p1",p=0.6): return {"id":pid,"action":"x","starts_at":"2026-12-13T04:50:00-05:00",
 "completes_by":"2026-12-13T07:00:00-05:00","p_success":p,"filed_at":"2026-12-12T20:30:00-05:00"}
fails=[]
def t(name,cond):
    print(("PASS" if cond else "FAIL"),name)
    if not cond: fails.append(name)
path=fresh(); rows=[]
t("predict creates appointment", "FILED" in A.predict(rows,rec(),path) and
  any(r["kind"]=="appointment" and r["wake_at"].endswith("07:00:00-05:00") for r in A.load(path)))
rows=A.load(path)
t("duplicate refused", "REFUSED" in A.predict(rows,rec(),path))
t("p=1 refused", "REFUSED" in A.predict(rows,rec("p2",1.0),path))
late=rec("p3"); late["filed_at"]="2026-12-13T05:00:00-05:00"
t("late filing refused", "REFUSED" in A.predict(rows,late,path))
t("verify no evidence refused", "REFUSED" in A.verify(rows,"p1",True,[],path=path))
t("fail w/o break refused", "REFUSED" in A.verify(rows,"p1",False,["ledger:xyz"],"",path=path))
t("verify fail ok", "FIX REQUIRED" in A.verify(rows,"p1",False,["ledger:xyz"],"teacher stage",path=path))
rows=A.load(path)
t("next predict blocked unfixed I4", "REFUSED" in A.predict(rows,rec("p4"),path))
prose=path.parent/"prose.py"; prose.write_text("we will try harder next time\n")
t("prose fix refused", "REFUSED" in A.fix(rows,"p1","teacher","waiting",str(prose),"pytest","pass",path))
code=path.parent/"fix.py"; code.write_text("def fix():\n    assert True\n")
t("fix test fail refused", "REFUSED" in A.fix(rows,"p1","teacher","waiting",str(code),"pytest","fail",path))
t("real fix ok", "FIX FILED" in A.fix(rows,"p1","teacher","waiting",str(code),"pytest","pass",path))
rows=A.load(path)
t("predict unblocked after fix", "FILED" in A.predict(rows,rec("p4"),path))
rows=A.load(path)
t("check overdue flags", A.check(rows,datetime(2026,12,13,13,0,tzinfo=timezone.utc))==1)
t("check before deadline pass", A.check(rows,datetime(2026,12,13,11,0,tzinfo=timezone.utc))==0)
print("ALL PASS" if not fails else f"FAILURES {fails}"); sys.exit(1 if fails else 0)
