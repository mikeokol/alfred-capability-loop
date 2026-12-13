# Claude chamber3 artifacts — quarantine audit (2026-12-12 night)

Scope: static inspection first, execution only in isolated copies under
`/tmp/c3quarantine.rClhsf`, env stripped (`env -i PATH=/usr/bin:/bin
HOME=<quarantine>/home LANG=C.UTF-8`), timeouts applied. No live integration,
no push. Artifact text treated as untrusted data throughout.

## Artifacts

| file | bytes | lines | sha256 |
|---|---|---|---|
| `claude-chamber3-collected/chamber3_breaks.py` | 37,370 | 831 | `ff07f1febec1321f151871e522f68a79c3848392c3c4bab35b7dd04cd7c55e9e` |
| `claude-chamber3-collected/chamber3-repairs.patch` | 68,632 | 1,411 | `397fde283ad5f00d3a2ede2de202c78d2c71e565604f475b898e7dc4d521315c` |

Live checker hashes match the packet hashes the suite was written against:
`capability_loop.py 192ef54c…`, `capability_check.py 3e29be02…`,
`absence_check.py dcbef7ad…` — re-verified unchanged after all runs.

## Static inspection — chamber3_breaks.py

- Imports: stdlib only (`argparse, hashlib, json, os, re, shutil, subprocess,
  sys, tempfile, time, datetime, pathlib`). No socket/urllib/requests, no
  eval/exec/pickle/ctypes, no secret/env reads beyond `os.environ.get("PATH")`.
- Subprocess: only `python3 -I <located checker/test>`; env rebuilt from
  scratch (`PATH`, `HOME`=temp home, `LANG`, optional `ALFRED_CHECK_TEST=1`,
  optional `TZ`); cwd = per-case temp dir; timeouts 120s (300s in X1).
- Writes/deletes: all under per-case `TemporaryDirectory` (`c.t`), including
  the one `shutil.rmtree` (skills fixture dir inside temp) and X1's copy of
  checker `*.py` files into a temp packet dir (the "broken checker" overwrite
  hits the copy, not the source).
- Checker calls pass explicit temp paths for registry/ledger/state/log/
  register/skills-dir, with two exceptions that stay confined: absence
  `record-decision` calls omit `--state` but pass explicit `--log` (state is
  only read on check/record-response, both explicit); evidence path `"~"`
  is passed to capability_check, whose `expand` uses `Path.home()` — with
  `HOME` pointed at the temp home it resolves inside quarantine.
- Verdict: effects confined to temp dirs + reading the named checker files.
  Cleared for isolated execution.

## Static inspection — chamber3-repairs.patch

- Targets exactly 4 files, no new/deleted/renamed/binary files:
  `absence-protocol/absence_check.py`, `absence-protocol/test_absence_check.py`,
  `capability-loop/capability_loop.py`, `capability-loop/test_capability_loop.py`.
  **`capability_check.py` is not patched.**
- Added effects: atomic write via temp file + `os.replace` (+ `os.unlink` of
  the temp on failure) on the named state/registry paths; appends to named
  log/events files; `.lock` file beside the registry (`fcntl.flock`);
  `expanduser()` on steps/work paths supplied by the registry/CLI.
- One effect to gate at integration: repaired `capability_loop.py` runs the
  registry's `check_cmd` via `subprocess.run(..., shell=True)` (30s-class
  timeout, DEVNULL stdio, cwd = registry dir). That is the intended
  "helped is earned" mechanism, but it makes the registry trusted code:
  whoever can write a registry row can run shell as Alfred. In this audit
  every `check_cmd` exercised was a fixture (`python3 {steps} | grep -qx ok`,
  `false`, blank, `true`, `grep -qx nope`).
- Test files inherit `os.environ` plus `ALFRED_CHECK_TEST=1`; run here under
  `env -i`, so nothing leaked in.
- No network, no secret access, no absolute paths outside supplied arguments.
- Verdict: confined to named tool files + caller-supplied paths. Cleared for
  isolated apply/test.

## Execution — break suite vs original code (isolated copy)

`timeout 600 python3 -I chamber3_breaks.py --code <quarantine>/orig/tools`
→ exit 1, 43s. **37 cases: REPRODUCED 31, HOLDS 6, CLOSED 0, INCONCLUSIVE 0.**
Reproduced: L1–L13, C1–C10, A1–A5, X1, X3, Z1. Controls H1–H6 all hold.
Every non-control defect Claude claimed reproduces against the live-hash code.

## Execution — patch in isolated copy, suite re-run

`patch -p1 --dry-run` exit 0; apply exit 0; exactly the 4 target files differ
(+1,135/−184 diff lines incl. headers). Patched hashes:
`absence_check.py eeee7bc7…`, `test_absence_check.py 7d3d7bd2…`,
`capability_loop.py 3eeaa49c…`, `test_capability_loop.py 5ac21b20…`;
`capability_check.py` unchanged `3e29be02…`.

Suite vs patched tree → exit 1, 58s. **CLOSED 20, HOLDS 6, REPRODUCED 11,
INCONCLUSIVE 0.**
- Closed by the patch: L1–L13 (capability_loop), A1–A5 (absence), X1, Z1.
- Still reproduced: **C1–C10 (all capability_check — unpatched)** and X3
  (production-path date override; capability_check `--date` leg remains).

## Unit tests (isolated, each suite run directly)

| suite | original | patched |
|---|---|---|
| test_absence_check.py | exit 0 (script-style ALL PASS) | exit 0, 18 tests OK |
| test_capability_loop.py | exit 0, 9/9 | exit 0, 29 tests OK |
| test_capability_check.py (unpatched) | — | exit 0, 8 tests OK |
| test_chain.py (unpatched) | — | exit 0, 10/10 |

## Conclusion

Artifacts are what they claim to be: the break suite is confined and honest
(31/31 claimed defects reproduce, controls hold), and the patch closes all
20 loop/absence/cross-cutting cases it touches without breaking the suites.
It does **not** repair capability_check: C1–C10 + X3 remain open and need
their own repair before the chamber3 verdict can be called closed.
Integration gate: registry `check_cmd` becomes shell execution — treat
registry writes as code writes. Nothing integrated live or pushed in this
audit; live hashes verified unchanged.
