#!/usr/bin/env python3
"""Code chamber — scientist-of-the-code testing chamber (Mike, 2026-12-12 ~19:55 ET).

Loop: research -> specimen intake (provenance + hash, original never modified)
-> baseline behavior in sandbox -> named perturbation on a COPY -> re-run
-> behavior diff -> experiment record (hypothesis, perturbation, observed
delta, mechanism introduced, verdict). The point is not to learn from code
received, but to understand how it was created, what a slight change does,
and what new mechanism can be introduced to make something different/better.

Sandbox: fresh temp dir per run, specimen copied in as specimen.py, setup
files written, subprocess with scrubbed env (PATH + PYTHONDONTWRITEBYTECODE),
timeout, stdout/stderr captured and sandbox paths normalized. This is
process isolation for Alfred's own / quarantined-and-approved specimens,
NOT a security boundary for hostile code — hostile specimens still need
Mike's go-ahead and stronger isolation before execution.

Experiment spec (JSON):
{
  "specimen": "~/path/to/file.py",
  "provenance": "where it came from, who wrote it, why",
  "hypothesis": "what the perturbation should do, stated before the run",
  "perturbation": {"name": "...", "find": "exact text", "replace": "new text",
                   "mechanism": "mechanism this introduces/tests"},
  "cases": [{"name": "...", "argv": ["{specimen}", "--flag", "setup.json"],
             "setup": {"setup.json": "<content>"}, "stdin": "..."}]
}
{specimen} in argv expands to the sandbox copy path. Setup paths are
relative to the sandbox and passed as-is in argv.

Commands:
  chamber.py run <spec.json>     intake + baseline + perturb + diff + record
  chamber.py list                experiment index
Exit: 0 experiment recorded (delta or not — both are results),
      2 bad spec / perturbation anchor not found exactly once.
"""
import difflib, hashlib, json, os, shutil, subprocess, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPECIMENS = HERE / "specimens"
EXPERIMENTS = HERE / "experiments"
INDEX = EXPERIMENTS / "index.jsonl"
TIMEOUT_S = 30

def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def intake(specimen_path: str, provenance: str) -> dict:
    src = Path(specimen_path.replace("~", str(Path.home()), 1)) \
        if specimen_path.startswith("~") else Path(specimen_path)
    data = src.read_bytes()
    h = sha256(data)
    dest_dir = SPECIMENS / f"{src.stem}-{h[:8]}"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / ("original" + src.suffix)
    if not dest.exists():
        dest.write_bytes(data)
    meta = {"source_path": str(src), "provenance": provenance,
            "sha256": h, "bytes": len(data), "stored": str(dest),
            "intake_ts": datetime.now(timezone.utc).isoformat()}
    (dest_dir / "provenance.json").write_text(json.dumps(meta, indent=2) + "\n")
    return meta

def run_case(specimen_bytes: bytes, case: dict) -> dict:
    with tempfile.TemporaryDirectory(prefix="chamber-") as td:
        box = Path(td)
        spec = box / "specimen.py"
        spec.write_bytes(specimen_bytes)
        for rel, content in case.get("setup", {}).items():
            p = box / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
        argv = [sys.executable if a == "{python}" else
                str(spec) if a == "{specimen}" else a
                for a in case["argv"]]
        if argv[0] != sys.executable:
            argv = [sys.executable] + argv
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
               "PYTHONDONTWRITEBYTECODE": "1", "HOME": td}
        try:
            r = subprocess.run(argv, cwd=td, env=env, input=case.get("stdin"),
                               capture_output=True, text=True, timeout=TIMEOUT_S)
            out, err, code = r.stdout, r.stderr, r.returncode
        except subprocess.TimeoutExpired as e:
            out, err, code = (e.stdout or ""), (e.stderr or "") + "\nTIMEOUT", -9
        norm = lambda s: s.replace(td, "<sandbox>")
        return {"case": case["name"], "exit": code,
                "stdout": norm(out), "stderr": norm(err)}

def diff_runs(baseline: list, perturbed: list) -> list:
    deltas = []
    for b, p in zip(baseline, perturbed):
        if b == p:
            deltas.append({"case": b["case"], "changed": False})
            continue
        d = {"case": b["case"], "changed": True,
             "exit": [b["exit"], p["exit"]]}
        for field in ("stdout", "stderr"):
            if b[field] != p[field]:
                d[field + "_diff"] = "\n".join(difflib.unified_diff(
                    b[field].splitlines(), p[field].splitlines(),
                    "baseline", "perturbed", lineterm=""))
        deltas.append(d)
    return deltas

def run_experiment(spec: dict) -> dict:
    meta = intake(spec["specimen"], spec.get("provenance", ""))
    original = Path(meta["stored"]).read_bytes()
    pert = spec["perturbation"]
    text = original.decode()
    n = text.count(pert["find"])
    if n != 1:
        print(f"CHAMBER ERROR: perturbation anchor found {n}x (need exactly 1): {pert['find']!r}")
        return {"error": "anchor", "count": n}
    perturbed = text.replace(pert["find"], pert["replace"]).encode()
    baseline = [run_case(original, c) for c in spec["cases"]]
    after = [run_case(perturbed, c) for c in spec["cases"]]
    deltas = diff_runs(baseline, after)
    changed = [d for d in deltas if d["changed"]]
    exp_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + \
        Path(spec["specimen"]).stem + "-" + pert["name"].replace(" ", "-")
    record = {
        "id": exp_id, "ts": datetime.now(timezone.utc).isoformat(),
        "specimen": meta, "hypothesis": spec["hypothesis"],
        "perturbation": pert,
        "perturbed_sha256": sha256(perturbed),
        "baseline": baseline, "perturbed_runs": after, "deltas": deltas,
        "observed_delta": (f"{len(changed)}/{len(deltas)} case(s) changed: "
                           + ", ".join(d["case"] for d in changed)) if changed
                          else "no behavior change observed on these cases",
        "mechanism_introduced": pert.get("mechanism", ""),
        "verdict": spec.get("verdict", "pending scientist review"),
    }
    EXPERIMENTS.mkdir(parents=True, exist_ok=True)
    (EXPERIMENTS / f"{exp_id}.json").write_text(json.dumps(record, indent=2) + "\n")
    with open(INDEX, "a") as fh:
        fh.write(json.dumps({"id": exp_id, "specimen": meta["source_path"],
                             "sha256": meta["sha256"][:12],
                             "perturbation": pert["name"],
                             "observed_delta": record["observed_delta"]}) + "\n")
    # original untouched proof
    assert sha256(Path(meta["source_path"]).read_bytes()) == meta["sha256"], \
        "ORIGINAL MODIFIED — chamber invariant broken"
    print(f"experiment {exp_id}")
    print(f"  specimen {meta['source_path']} sha256={meta['sha256'][:12]}… bytes={meta['bytes']}")
    print(f"  hypothesis: {spec['hypothesis']}")
    print(f"  perturbation: {pert['name']}: {pert['find']!r} -> {pert['replace']!r}")
    print(f"  observed: {record['observed_delta']}")
    for d in changed:
        print(f"  case {d['case']}: exit {d['exit'][0]} -> {d['exit'][1]}")
        for k, v in d.items():
            if k.endswith("_diff"):
                print("\n".join("    " + l for l in v.splitlines()))
    print(f"  record: {EXPERIMENTS / (exp_id + '.json')}")
    return record

def main(argv=None):
    argv = argv or sys.argv[1:]
    if not argv:
        print(__doc__); return 2
    if argv[0] == "list":
        if INDEX.exists():
            print(INDEX.read_text(), end="")
        else:
            print("no experiments yet")
        return 0
    if argv[0] == "run" and len(argv) == 2:
        spec = json.loads(Path(argv[1]).read_text())
        rec = run_experiment(spec)
        return 2 if "error" in rec else 0
    print(__doc__); return 2

if __name__ == "__main__":
    sys.exit(main())
