#!/usr/bin/env python3
"""SIM-1..4, expectations fixed before run (lane5 §3). Seeds recorded."""
import json,random,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path.home()/"workspace/tools/appointment-ledger"))
import appointments as A
from datetime import datetime,timezone,timedelta
out={}
# SIM-1 replay Dec12: packet staged 19:56 ET, deadline +15m=20:11; Mike caught ~20:04.
# Expect: appointment flags at 20:11 with no human; threshold-as-prediction resolves fail, fix required.
path=Path(tempfile.mkdtemp())/"sim1.jsonl"; rows=[]
A.predict(rows,{"id":"packet-send","action":"chamber3 packet to teachers","starts_at":"2026-12-12T19:56:00-05:00",
 "completes_by":"2026-12-12T20:11:00-05:00","p_success":0.8,"filed_at":"2026-12-12T19:55:00-05:00"},path)
rows=A.load(path)
flag_at_deadline=A.check(rows,datetime(2026,12,13,1,12,tzinfo=timezone.utc))==1  # 20:12 ET
no_flag_before=A.check(rows,datetime(2026,12,13,1,5,tzinfo=timezone.utc))==0     # 20:05 ET
out["SIM1"]={"flag_at_deadline_no_human":flag_at_deadline,"no_false_flag_before":no_flag_before,
 "note":"actual Dec12: Mike caught 20:04, sends 20:07/20:09; loop would flag 20:11 absent sends"}
assert flag_at_deadline and no_flag_before
# SIM-2 Monte Carlo Dec13 chain vs filed odds. Expect check: product vs filed overall 0.18.
stage_p=[0.75,0.40,0.45,0.55,0.30,0.85]; names=["research","chamber","build","teacher","implement","report"]
prod=1.0
for p in stage_p: prod*=p
rng=random.Random(20261212); N=10000; full=0; first_break={n:0 for n in names}; completed=[]
for _ in range(N):
    c=0
    for n,p in zip(names,stage_p):
        if rng.random()<p: c+=1
        else: first_break[n]+=1; break
    completed.append(c); full+= (c==6)
out["SIM2"]={"stage_p":stage_p,"product_independent":round(prod,4),"filed_overall":0.18,
 "mc_6of6_rate":round(full/N,4),"mc_mean_stages":round(sum(completed)/N,2),
 "first_break_counts":first_break,"seed":20261212,"N":N,
 "verdict":"INCOHERENT: filed 0.18 is ~9.5x independent product 0.019; either stages strongly positively dependent (same good morning) or overall odds overstate. Fix odds or name coupling before 04:50."}
# SIM-3 fault injection: each must refuse/flag.
path=Path(tempfile.mkdtemp())/"sim3.jsonl"; rows=[]; res={}
res["resolve_unknown"]="REFUSED" in A.verify(rows,"ghost",True,["x"],path=path)
A.predict(rows,{"id":"s1","action":"stage","starts_at":"2026-12-13T05:00:00-05:00",
 "completes_by":"2026-12-13T06:00:00-05:00","p_success":0.5,"filed_at":"2026-12-12T21:00:00-05:00"},path)
rows=A.load(path)
res["success_no_evidence_refused"]="REFUSED" in A.verify(rows,"s1",True,[],path=path)
res["overdue_flag"]=A.check(rows,datetime(2026,12,13,12,0,tzinfo=timezone.utc))==1
A.verify(rows,"s1",False,["ledger:missing-receipt"],"chamber",path=path); rows=A.load(path)
res["next_blocked_unfixed"]="REFUSED" in A.predict(rows,{"id":"s2","action":"next","starts_at":"2026-12-13T07:00:00-05:00",
 "completes_by":"2026-12-13T08:00:00-05:00","p_success":0.5,"filed_at":"2026-12-12T21:00:00-05:00"},path)
out["SIM3"]=res; assert all(res.values()),res
# SIM-4 gaming: lazy Alfred moves.
path=Path(tempfile.mkdtemp())/"sim4.jsonl"; rows=[]; g={}
g["hedge_p05_allowed_but_scored"]="FILED" in A.predict(rows,{"id":"g1","action":"x","starts_at":"2026-12-13T05:00:00-05:00",
 "completes_by":"2026-12-13T06:00:00-05:00","p_success":0.5,"filed_at":"2026-12-12T21:00:00-05:00"},path)
rows=A.load(path)
g["summary_as_evidence_empty_refused"]="REFUSED" in A.verify(rows,"g1",True,[""],path=path)
# known hole: non-empty fake evidence string passes form; destination check is wording/teacher C1 item
g["fake_evidence_string_REFUSED_after_fix"]="REFUSED" in A.verify(rows,"g1",True,["trust me it worked"],path=path)
out["SIM4"]={**g,"holes":["evidence string not dereferenced: must resolve to existing path/hash/readback (fix queue #1, Claude C1)",
 "p=0.5 hedge allowed; calibration vs base rate (lane1 #7) is the counter, needs 30 resolutions"]}
print(json.dumps(out,indent=1))
Path(__file__).with_name("sim-results.json").write_text(json.dumps(out,indent=1))
