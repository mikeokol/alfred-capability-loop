#!/usr/bin/env python3
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import chamber

fails = 0
def check(name, cond):
    global fails
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails += 1

with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    # redirect chamber storage into temp
    chamber.SPECIMENS = td / "specimens"; chamber.EXPERIMENTS = td / "experiments"
    chamber.INDEX = chamber.EXPERIMENTS / "index.jsonl"
    spec_file = td / "toy.py"
    spec_file.write_text("import sys\nprint('threshold', 10)\nsys.exit(0 if 5 < 10 else 1)\n")
    before = spec_file.read_bytes()

    rec = chamber.run_experiment({
        "specimen": str(spec_file), "provenance": "test toy",
        "hypothesis": "lowering threshold below 5 flips exit and label",
        "perturbation": {"name": "threshold-10-to-3", "find": "10", "replace": "3",
                         "mechanism": "tighter gate"},
        "cases": [{"name": "run", "argv": ["{specimen}"]}]})
    # anchor '10' appears 2x -> must refuse
    check("ambiguous anchor refused", rec.get("error") == "anchor")

    rec = chamber.run_experiment({
        "specimen": str(spec_file), "provenance": "test toy",
        "hypothesis": "exit condition flip changes exit code only",
        "perturbation": {"name": "flip-exit", "find": "0 if 5 < 10 else 1",
                         "replace": "1 if 5 < 10 else 0", "mechanism": "inverted gate"},
        "cases": [{"name": "run", "argv": ["{specimen}"]},
                  {"name": "run2", "argv": ["{specimen}"]}]})
    check("delta observed", "2/2" in rec["observed_delta"])
    check("exit delta recorded", rec["deltas"][0]["exit"] == [0, 1])
    check("original untouched", spec_file.read_bytes() == before)
    check("provenance hash recorded", len(rec["specimen"]["sha256"]) == 64)
    check("record filed", (chamber.EXPERIMENTS / (rec["id"] + ".json")).exists())
    check("index appended", chamber.INDEX.exists() and rec["id"] in chamber.INDEX.read_text())

    # no-delta perturbation: comment change
    rec2 = chamber.run_experiment({
        "specimen": str(spec_file), "provenance": "test toy",
        "hypothesis": "label change does not change exit",
        "perturbation": {"name": "label", "find": "'threshold'", "replace": "'limit'",
                         "mechanism": "cosmetic"},
        "cases": [{"name": "run", "argv": ["{specimen}"]}]})
    check("stdout-only delta", rec2["deltas"][0]["changed"] and rec2["deltas"][0]["exit"] == [0, 0])

    # setup files + stdin reach sandbox
    spec2 = td / "reader.py"
    spec2.write_text("import json,sys\nprint(json.load(open('cfg.json'))['v'], sys.stdin.read().strip())\n")
    rec3 = chamber.run_experiment({
        "specimen": str(spec2), "provenance": "test reader",
        "hypothesis": "setup+stdin delivered",
        "perturbation": {"name": "noop-anchor", "find": "['v']", "replace": "['v']",
                         "mechanism": "none"},
        "cases": [{"name": "read", "argv": ["{specimen}"],
                   "setup": {"cfg.json": '{"v": 42}'}, "stdin": "hello"}]})
    check("setup+stdin in sandbox", rec3["baseline"][0]["stdout"].strip() == "42 hello")
    check("no-delta reported honestly", "no behavior change" in rec3["observed_delta"])

print(f"{'ALL PASS' if fails == 0 else str(fails) + ' FAIL'}")
sys.exit(1 if fails else 0)
