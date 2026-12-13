#!/usr/bin/env python3
"""Tests for cost_meter.py — run: python3 test_cost_meter.py"""
import json, subprocess, sys, tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cost_meter as cm

NOW = datetime(2026, 12, 12, 20, 36, tzinfo=timezone.utc)
fails = []

def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)

def item(id, kind, age_h, status="open"):
    return {"id": id, "kind": kind, "title": id, "status": status,
            "since": (NOW - timedelta(hours=age_h)).isoformat()}

# 1. Escalation is superlinear: hour 100->101 hurts more than hour 1->2.
d_early = cm.discomfort(2, "collection") - cm.discomfort(1, "collection")
d_late = cm.discomfort(101, "collection") - cm.discomfort(100, "collection")
check("escalation superlinear (late hour > early hour)", d_late > d_early > 0)

# 2. Kind weights: staged > collection > decision at equal age.
check("kind weights staged>collection>decision",
      cm.discomfort(10, "staged") > cm.discomfort(10, "collection")
      > cm.discomfort(10, "decision") > 0)

# 3. Burn modeled: age x rate, rate scales with open count.
m = cm.measure([item("a", "collection", 10), item("b", "staged", 2)], NOW)
check("burn tokens = age x per-item rate",
      m["items"][0]["burn_tokens_modeled"] == 10 * cm.BURN_TOKENS_PER_ITEM_HOUR)
check("burn rate scales with open items",
      m["burn_rate_tokens_per_hour"] == 2 * cm.BURN_TOKENS_PER_ITEM_HOUR)
check("idle item-hours sum", m["idle_item_hours_total"] == 12.0)

# 4. Closed items score zero / are excluded.
m2 = cm.measure([item("a", "collection", 100, status="closed")], NOW)
check("closed item resets to zero", m2["discomfort"] == 0 and m2["open"] == 0
      and m2["tier"] == "CALM")

# 5. Future-dated item does not go negative.
m3 = cm.measure([item("a", "staged", -5)], NOW)
check("future item not yet burning", m3["discomfort"] == 0 and m3["open"] == 0
      and m3["burn_rate_tokens_per_hour"] == 0)

# 6. Tier ladder.
check("tiers", cm.tier_for(0) == "CALM" and cm.tier_for(10) == "ITCH"
      and cm.tier_for(50) == "UNCOMFORTABLE" and cm.tier_for(150) == "SEVERE"
      and cm.tier_for(500) == "EMERGENCY")

# 7. Receipt line carries score, tier, burn, top item.
line = cm.receipt_line(cm.measure([item("x", "collection", 174)], NOW))
check("receipt line format", line.startswith("DRIVE-COST discomfort=")
      and "tier=SEVERE" in line and "top=x(" in line
      and "finish-to-reset" in line)

# CLI tests in a temp dir.
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    ledger, state = td / "items.jsonl", td / "state.jsonl"
    ledger.write_text("".join(json.dumps(x) + "\n" for x in
                        [item("old", "collection", 174), item("fma", "decision", 104)]))
    script = str(Path(__file__).with_name("cost_meter.py"))
    def run(*a):
        return subprocess.run([sys.executable, script, *a, "--now", NOW.isoformat(),
                               "--ledger", str(ledger), "--state", str(state)],
                              capture_output=True, text=True)
    r = run("check")
    check("CLI check exit 1 above alert", r.returncode == 1 and "EMERGENCY" in r.stdout)
    r = run("receipt-line")
    check("CLI receipt-line one line", r.returncode == 1
          and len(r.stdout.strip().splitlines()) == 1)
    # Finish without receipt refused.
    r = run("finish", "old")
    check("finish without receipt refused exit 2", r.returncode == 2)
    # Finish with receipt resets that item; relief reported; score drops.
    r = run("finish", "old", "--receipt", "verbatim collected, filed hash abc")
    check("finish resets item + relief", r.returncode in (0, 1)
          and "FINISHED old relief=" in r.stdout)
    r2 = run("check", "--json")
    data = json.loads(r2.stdout)
    check("finished item excluded after reset",
          all(i["id"] != "old" for i in data["items"]) and data["open"] == 1)
    # Double-finish cannot claim relief twice.
    r = run("finish", "old", "--receipt", "again")
    check("double finish refused exit 2", r.returncode == 2)
    # Snapshot delta: second snapshot an hour later shows growth.
    r = run("snapshot")
    check("snapshot first", "delta=" in r.stdout)
    r = subprocess.run([sys.executable, script, "snapshot",
                        "--now", (NOW + timedelta(hours=1)).isoformat(),
                        "--ledger", str(ledger), "--state", str(state)],
                       capture_output=True, text=True)
    check("snapshot delta positive while waiting", "delta=+" in r.stdout)
    # Missing ledger never silent.
    r = subprocess.run([sys.executable, script, "check", "--ledger", str(td / "nope.jsonl")],
                       capture_output=True, text=True)
    check("missing ledger exit 2", r.returncode == 2 and "ERROR" in r.stdout)

print(f"\n{'ALL PASS' if not fails else 'FAILURES: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
