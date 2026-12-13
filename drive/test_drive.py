#!/usr/bin/env python3
import sys, tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import drive

NOW = datetime(2026, 12, 12, 20, 36, tzinfo=timezone.utc)
fails = []
def t(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

with tempfile.TemporaryDirectory() as d:
    led = Path(d) / "drive.jsonl"
    # D4 evidence-free completion refused, nothing appended
    msg = drive.record_completion("x", "trust me, done", path=led)
    t("evidence-free completion refused", "REFUSED" in msg and drive.load(led) == [])
    msg = drive.record_completion("x", "readback:msg21", path=led)
    t("completion +100 with evidence", "+100" in msg)
    # D1 report carrying completion free; report-only negative, doubling
    t("report with completion = 0", "+0" in drive.record_report("x", 1, path=led))
    pts = [drive.record_report("y", 0, path=led) for _ in range(5)]
    t("report-only doubles -25..-200 cap",
      pts == ["DRIVE -25 report y completions=0", "DRIVE -50 report y completions=0",
              "DRIVE -100 report y completions=0", "DRIVE -200 report y completions=0",
              "DRIVE -200 report y completions=0"])
    t("streak resets after completion",
      "REFUSED" not in drive.record_completion("y", "exit:0", path=led)
      and "-25" in drive.record_report("y", 0, path=led))
    # D1 invariant: any reports-only sequence nets negative; 1 completion > 3 fresh reports
    ev = drive.load(led)
    t("finishing > reporting invariant", drive.COMPLETION > 3 * abs(drive.REPORT_ONLY)
      and drive.REPORT_ONLY < 0)
    # idle wake burns
    t("idle wake -10", "-10" in drive.record_idle_wake("W2", path=led))

# D2 waiting meter: superlinear, threshold-gated, probable-action exempt
def item(kind, age_h, probable=None):
    return {"kind": kind, "id": f"{kind}-{age_h}", "status": "open",
            "since": (NOW - timedelta(hours=age_h)).isoformat(),
            "probable_outcome_action": probable}
cost, worst, det = drive.waiting_cost([item("staged", 0.2)], NOW)
t("under threshold free", cost == 0 and worst == 0)
c1, _, _ = drive.waiting_cost([item("collection", 4)], NOW)    # ratio 4
c2, _, _ = drive.waiting_cost([item("collection", 16)], NOW)   # ratio 16
t("superlinear: 4x age >2x cost, sqrt exact", c1 == -10.0 and c2 == -20.0)
cost, _, _ = drive.waiting_cost([item("decision", 100, probable="assumed")], NOW)
t("probable-outcome decision exempt", cost == 0)
cost, worst, det = drive.waiting_cost([item("collection", 174.6)], NOW)
t("174h collection ratio/cost", worst == 174.6 and abs(cost + 5 * 174.6 ** .5) < 1e-9)

# D3 emergency thresholds
t("L0 clean", drive.emergency(10, 0.5, 0)[0] == 0)
t("L1 ratio>1", drive.emergency(10, 2, 0)[0] == 1)
t("L2 ratio>4", drive.emergency(10, 5, 0)[0] == 2)
t("L2 score<-50", drive.emergency(-51, 0, 0)[0] == 2)
t("L3 ratio>16", drive.emergency(10, 17, 0)[0] == 3)
t("L3 score<-150", drive.emergency(-151, 0, 0)[0] == 3)
t("L3 streak>=3", drive.emergency(10, 0, 3)[0] == 3)

# D3 gate: report-only refused at L3, completion-carrying allowed
old = [item("collection", 174.6)]
ok, msg = drive.gate_report([], old, NOW, "z", 0)
t("gate refuses report-only at L3", not ok and "REFUSED" in msg)
ok, _ = drive.gate_report([], old, NOW, "z", 1)
t("gate allows completion-carrying report", ok)
ok, _ = drive.gate_report([], [], NOW, "z", 0)
t("gate allows report when clean", ok)

print(f"\n{'ALL PASS' if not fails else 'FAILURES: ' + str(fails)}")
sys.exit(1 if fails else 0)
