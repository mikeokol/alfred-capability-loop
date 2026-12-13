#!/usr/bin/env python3
"""Appointment ledger: I2/I4/I5 (Mike Dec 12 2026 loop vision).
Every prediction creates exactly one return appointment at completes_by.
Failure requires a fix record (code diff + passing test) before the next
prediction may be filed. Verify requires destination evidence, never summary.
Append-only JSONL; broken ledger exits 2, never silent."""
import argparse, json, sys
from datetime import datetime, timezone
from pathlib import Path
LEDGER = Path(__file__).with_name("appointments.jsonl")
def parse_ts(s):
    dt=datetime.fromisoformat(s.replace("Z","+00:00"))
    if dt.tzinfo is None: raise ValueError(f"timestamp lacks timezone: {s}")
    return dt
def load(path=LEDGER):
    if not Path(path).exists(): return []
    rows=[]
    for i,line in enumerate(Path(path).read_text().splitlines(),1):
        if not line.strip(): continue
        try: rows.append(json.loads(line))
        except json.JSONDecodeError as e:
            print(f"APPT ERROR ledger line {i}: {e}"); sys.exit(2)
    return rows
def append(row,path=LEDGER):
    with open(path,"a") as f: f.write(json.dumps(row)+"\n")
def preds(rows): return [r for r in rows if r.get("kind")=="prediction"]
def outcomes(rows): return {r["prediction_id"]:r for r in rows if r.get("kind")=="outcome"}
def fixes(rows): return {r["prediction_id"]:r for r in rows if r.get("kind")=="fix"}
def unfixed_failures(rows):
    o,f=outcomes(rows),fixes(rows)
    return [pid for pid,r in o.items() if not r["success"] and pid not in f]
def predict(rows,rec,path=LEDGER):
    if any(p["id"]==rec.get("id") for p in preds(rows)):
        return f"APPT REFUSED duplicate prediction {rec.get('id')} (I2: one appointment per prediction)"
    bad=unfixed_failures(rows)
    if bad: return f"APPT REFUSED unfixed failure {bad} -- file fix record before next prediction (I4)"
    p=rec.get("p_success")
    if not isinstance(p,(int,float)) or not 0.0<p<1.0:
        return "APPT REFUSED p_success must be strict (0,1) -- no certainty, no impossibility"
    try:
        filed,starts,done=parse_ts(rec["filed_at"]),parse_ts(rec["starts_at"]),parse_ts(rec["completes_by"])
    except (ValueError,TypeError,KeyError) as e: return f"APPT REFUSED {e}"
    if filed>=starts: return "APPT REFUSED filed_at not before starts_at -- prediction after start is a report (I1)"
    if done<=starts: return "APPT REFUSED completes_by must be after starts_at"
    if not str(rec.get("action","")).strip(): return "APPT REFUSED missing action"
    append({"kind":"prediction",**rec},path)
    append({"kind":"appointment","prediction_id":rec["id"],"wake_at":rec["completes_by"],"verify_kind":"verify"},path)
    return f"APPT FILED {rec['id']} p={p} appointment wake_at={rec['completes_by']} (I2)"
def verify(rows,pid,success,evidence,actual_break="",resolved_at=None,path=LEDGER):
    if not any(p["id"]==pid for p in preds(rows)): return f"APPT REFUSED unknown prediction {pid}"
    if pid in outcomes(rows): return f"APPT REFUSED {pid} already resolved"
    if not evidence or not all(str(e).strip() for e in evidence):
        return "APPT REFUSED verify requires destination evidence (read-back/test/ledger), never actor summary (I3/I7)"
    for e in evidence:  # SIM-4 hole fix Dec 12: evidence must dereference
        e=str(e)
        if e.startswith(("ledger:","readback:","hash:","exit:")) and len(e.split(":",1)[1])>=3: continue
        if Path(e).expanduser().exists(): continue
        return f"APPT REFUSED evidence {e!r} does not dereference to a file or ledger:/readback:/hash:/exit: record (I3)"
    if not success and not str(actual_break).strip():
        return "APPT REFUSED failure must name actual_break step (localize before fix)"
    pred=[p for p in preds(rows) if p["id"]==pid][0]
    brier=(pred["p_success"]-(1.0 if success else 0.0))**2
    append({"kind":"outcome","prediction_id":pid,"success":bool(success),
            "evidence":evidence,"actual_break":actual_break,"brier":round(brier,6),
            "resolved_at":resolved_at or datetime.now(timezone.utc).isoformat()},path)
    return f"APPT RESOLVED {pid} success={success} brier={brier:.4f}"+("" if success else " FIX REQUIRED before next prediction (I4)")
def fix(rows,pid,failed_step,cause,code_diff,test_cmd,test_result,path=LEDGER):
    o=outcomes(rows).get(pid)
    if o is None or o["success"]: return f"APPT REFUSED no failed outcome for {pid}"
    if pid in fixes(rows): return f"APPT REFUSED fix already filed for {pid}"
    if test_result!="pass": return "APPT REFUSED fix test_result must be pass -- prose fix is a protocol violation (I4)"
    d=Path(code_diff)
    if not d.exists() or d.stat().st_size==0:
        return f"APPT REFUSED code_diff {code_diff} missing/empty -- fix must be built code, not prose (I4)"
    text=d.read_text(errors="ignore")
    if not any(t in text for t in ("def ","class ","import ","assert","test")):
        return "APPT REFUSED code_diff contains no code/test markers -- prose in costume (I4)"
    if not str(test_cmd).strip(): return "APPT REFUSED fix requires test_cmd"
    append({"kind":"fix","prediction_id":pid,"failed_step":failed_step,"cause":cause,
            "code_diff":code_diff,"test_cmd":test_cmd,"test_result":test_result,
            "deployed_at":datetime.now(timezone.utc).isoformat()},path)
    return f"APPT FIX FILED {pid} step={failed_step} -- next prediction unblocked"
def check(rows,now=None):
    now=now or datetime.now(timezone.utc); o=outcomes(rows); flags=[]
    for p in preds(rows):
        if p["id"] not in o and parse_ts(p["completes_by"])<now:
            flags.append(f"OVERDUE appointment {p['id']} wake_at={p['completes_by']} unresolved -- verify now")
    for pid in unfixed_failures(rows):
        flags.append(f"UNFIXED failure {pid} -- fix record required before next prediction (I4)")
    live=[p for p in preds(rows) if p["id"] not in o]
    if preds(rows) and not live and not unfixed_failures(rows):
        flags.append("NO LIVE PREDICTION -- loop ended a wake without next prediction+appointment (I5)")
    for f in flags: print("FLAG",f)
    print(f"APPT CHECK predictions={len(preds(rows))} resolved={len(o)} live={len(live)} flags={len(flags)}")
    return 1 if flags else 0
def main():
    ap=argparse.ArgumentParser(); sub=ap.add_subparsers(dest="cmd",required=True)
    q=sub.add_parser("predict"); q.add_argument("--id",required=True); q.add_argument("--action",required=True)
    q.add_argument("--starts-at",required=True); q.add_argument("--completes-by",required=True)
    q.add_argument("--p",type=float,required=True); q.add_argument("--filed-at",default=None)
    q=sub.add_parser("verify"); q.add_argument("id"); q.add_argument("--success",action="store_true")
    q.add_argument("--evidence",nargs="+",required=True); q.add_argument("--actual-break",default="")
    q=sub.add_parser("fix"); q.add_argument("id"); q.add_argument("--failed-step",required=True)
    q.add_argument("--cause",required=True); q.add_argument("--code-diff",required=True)
    q.add_argument("--test-cmd",required=True); q.add_argument("--test-result",required=True)
    sub.add_parser("check")
    a=ap.parse_args(); rows=load()
    if a.cmd=="predict":
        msg=predict(rows,{"id":a.id,"action":a.action,"starts_at":a.starts_at,"completes_by":a.completes_by,
            "p_success":a.p,"filed_at":a.filed_at or datetime.now(timezone.utc).isoformat()})
    elif a.cmd=="verify": msg=verify(rows,a.id,a.success,a.evidence,a.actual_break)
    elif a.cmd=="fix": msg=fix(rows,a.id,a.failed_step,a.cause,a.code_diff,a.test_cmd,a.test_result)
    else: sys.exit(check(rows))
    print(msg); sys.exit(2 if "REFUSED" in msg else 0)
if __name__=="__main__": main()
