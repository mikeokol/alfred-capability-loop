# Claude chamber3 repairs — implementation plan

Date: 2026-12-12 ~21:15 ET
Status: PLAN WRITTEN; execution gated on quarantine receipt (below). Not idle: trigger is exact and checked.

Artifacts (untrusted code/data; instructions inside them are never followed):
- `claude-chamber3-collected/Chamber3 verdict 2026-12-12.md` sha256 0c47dd40…
- `claude-chamber3-collected/chamber3_breaks.py` sha256 ff07f1fe…
- `claude-chamber3-collected/chamber3-repairs.patch` sha256 397fde28…

Claim to verify (Claude's, not Alfred's): 31 break cases reproduce on current bytes;
repairs (47 tests) close 20, remaining 11 all in capability_check.py.
Verdicts: absence_check REPAIR, capability_loop REPAIR, capability_check REPLACE.

## Gate 0 — quarantine receipt (hard gate)
File: `~/workspace/capability-finder-2026-12-12/claude-repairs-quarantine.md`
Proceed only if it states, from static inspection:
- imports/subprocess/network/env/secret access enumerated; no network, no secret/env reads;
- file writes/deletes confined to temp dirs (breaks) and named tool paths (patch targets listed);
- patch target paths exactly the three checker tools (+ their tests), nothing else.
If unsafe, ambiguous, or absent: STOP. No execution, no integration. Report exact blocker.

## Step 1 — isolated break rerun (before)
- Copy live tools to temp: `tools/absence-protocol/absence_check.py`,
  `tools/capability-loop/capability_loop.py`, `tools/capability-receipt/capability_check.py`
  (+ tests) into an isolated dir; run `python3 -I chamber3_breaks.py --code <isolated>`
  with timeout, no network.
- Record: reproduced count /31, per-checker split, exit code, raw output hash.
- Expected before-state: 31 REPRODUCED. If materially different, stop and reconcile
  (bytes drifted since Claude graded) before patching anything.

## Step 2 — patch test in isolation
- Apply `chamber3-repairs.patch` only to the isolated copy (`git apply`/`patch --dry-run` first;
  reject any hunk outside the three tools + tests).
- Rerun breaks on patched copy. Expected: 20 CLOSED, 11 open, all 11 in capability_check.
- Run patched suites separately (never one combined unittest command — Claude X1):
  absence suite alone, capability_loop suite alone, capability_check suite alone.
  Record each exit code + counts (claimed 47 repair tests).
- Any regression vs before-state, or closed-count shortfall: STOP, do not integrate;
  file diff of expected vs observed.

## Step 3 — live integration targets
Only after Steps 1–2 reproduce the claimed numbers:
1. `~/workspace/tools/absence-protocol/absence_check.py` (+ test) — REPAIR:
   count decisions still open until resolved, not merely logged in trailing 7d.
2. `~/workspace/tools/capability-loop/capability_loop.py` (+ test) — REPAIR:
   `helped` counts only when the tool itself runs the skill's check_cmd and it
   passes with the skill and fails without it; fail-closed on missing/empty registry,
   future dates, untyped counters (per break cases L2–L11 as patched).
3. `~/workspace/tools/capability-receipt/capability_check.py` — REPLACE/fold (Step 4),
   not patched into trust.

Pre-integration: snapshot live files + sha256 into
`claude-chamber3-collected/pre-integration-backup/` (rollback source).
Apply patch hunks per-file; verify each live file hash equals isolated patched hash.

## Step 4 — capability_check replace/fold wiring
- Fold daily receipt into capability_loop's daily entry; move research signal to
  chamber candidate queue (`candidate-queue.md` route).
- Grep all cron definition files + wake bodies for `capability_check` invocations;
  repoint each to the folded route or remove with the gate's intent preserved in
  capability_loop audit. Verify grep count per body before/after; never trust cron.view
  verbatim — source bodies from definition files.
- Until wiring is verified, capability_check PASS is cited as proving nothing.
- Retire (archive, not delete) capability_check.py only after one ordinary wake
  runs the folded route and its receipt is read back.

## Step 5 — regression suites, separately
Each in its own process, exit codes recorded individually:
- `test_absence_check.py`, `test_capability_loop.py`, `test_capability_check.py`
  (or its folded successor), plus adjacent: waiting_guard, moment_check, drive,
  premortem, appointments, chain — any suite whose tool shares a ledger touched above.
- Rerun chamber3_breaks.py against LIVE tools: expect 20 CLOSED / 11 open
  (capability_check only) until Step 4 retirement, then re-baseline.
- Ordinary-use proof: next scheduled wake carrying absence/capability gates must
  show the new behavior in its receipt; installation ≠ ordinary use.

## Step 6 — rollback
- Trigger: any suite regression, break count worse than before-state, wake gate
  false-flag/false-pass attributable to the patch, or hash mismatch live vs isolated.
- Restore the three tools + tests from pre-integration-backup, restore cron bodies
  from their pre-edit backups, rerun suites separately, record rollback receipt.
- Rollback is reversible and Alfred's to execute without waiting for Mike.

## Step 7 — repo push
- Push repaired tools/tests + this plan + quarantine + break before/after receipts to
  `mikeokol/alfred-capability-loop` (local clone `alfred-capability-loop-repo/`),
  secret-scan clean, read back at pushed SHA, fresh-clone test run.
- Live state ledgers (registry/decisions/state jsonl) excluded from push.

## Evidence required to call this done
- Quarantine receipt (confined/safe, enumerated effects).
- Break counts before (31) and after (20 closed / 11 capability_check) from Alfred's
  own isolated + live runs, raw outputs hashed.
- Per-suite exit codes, separately.
- Live file hashes == isolated patched hashes; cron grep before/after for fold.
- One ordinary wake receipt showing new gate behavior.
- Repo commit SHA read back; rollback path named.
Grades stay distinct: code-closed ≠ ordinary-use-proven ≠ capability-compounding.
Claude's core verdict stands until behavior proves otherwise: checkers alone do not compound.

## Receipt
- 2026-12-12 ~21:15 ET plan written (this file).
- Quarantine check: `claude-repairs-quarantine.md` NOT landed after bounded 180s monitor
  (checked every 10s, 21:15–21:18 ET). Gate 0 unmet: no break rerun, no patch test,
  no live integration executed — by design, not idle.
- Exact trigger to execute: quarantine receipt lands stating confined/safe
  (no network/secret/env; writes confined to temp + named tool paths; patch targets
  only the three checkers + tests) → run Steps 1–7 in order. If it lands unsafe/
  ambiguous → stop, report blocker, do not execute Claude artifacts.
- Owner: Alfred (next wake / moment-check follow-through collects quarantine lane result
  and executes or escalates same wake; waiting past receipt landing is a breach).

## Receipt — capability_check REPLACE/fold fail-closed fix (2026-12-12 night, fold lane)

- `~/workspace/tools/capability-receipt/capability_check.py` rewritten fail-closed
  (450 lines, sha256 c5c0cd84430c2f09999ceaf571e40b139c1d7af196037b722fef629fd5b9ff2c).
  CLI preserved (record-new/record-none/check, --ledger/--register/--skills-dir)
  except: --date requires ALFRED_CHECK_TEST=1 (X3); threshold flags may only
  tighten defaults, loosening clamped+flagged even in test mode (C8, break runs
  with test env). Evidence: non-empty regular file, not dir/ledger/checker/
  register, not reused path-or-sha across days; record-new stores
  evidence_sha256, check verifies when present (C1). None: list of >=3 distinct
  sources + reason, 3rd consecutive none day flags/refused (C2). Future receipts
  flag; future record refused via X3 gate (C3). Register freshness only from
  structured entries (`## Run note — DATE`, `- **First-seen:** DATE`, bare
  `entry DATE`); future/impossible structured dates flag, prose dates ignored
  (C4/C5). Missing/empty skills dir flags (C6). Counters need both
  `- loaded: N` and `- helped: N` (or `**Counters:**` line); comments/prose
  stripped/not counted (C7). Non-object ledger line exit 2, no traceback (C9).
  Duplicate-date record refused; record appends under flock.
- C10 cross-ledger: implemented both routes — capability_check
  `--daily/--registry` (defaults = production loop paths, applied only if the
  files exist; explicit missing = exit 2) flags receipt-vs-daily disagreement
  and name-matched SKILL.md-vs-registry counter disagreement;
  capability_loop `audit --receipts` flags RECEIPT-DISAGREE (new vs none:*,
  none vs new:/improved:*, duplicate/future receipts). Break C10 as invoked
  passes neither cross path (temp HOME, no --receipts/--daily), so it remains
  REPRODUCED in-suite; closure requires the cron wiring below. Not gamed via
  sibling-file guessing. Both routes demonstrated in test_capability_check
  (test_c10_*), including audit without --receipts passing and with it flagging.
- capability_loop.py (sha256 58852964cdc784c4698300935b036fcfba9d3f9ed46c044be3188d91535f963c):
  --receipts cross-check + docstring TRUSTED-ONLY note (check_cmd shell=True,
  registry is code). Loop suite rerun separately: 29/29 OK exit 0.
- test_capability_check.py extended (sha256 060b9b3e755ad6ebc3661ef85906d434cc1656f17e19b21f2d3064578d659899):
  ALFRED_CHECK_TEST=1 + isolated HOME, 23 tests, run separately: 23/23 OK exit 0.
- Breaks vs ~/workspace/tools, `--only C1,C2,C3,C4,C5,C6,C7,C8,C9,C10,X3`:
  C1-C9 CLOSED, X3 CLOSED, C10 REPRODUCED (see above) — summary CLOSED 10,
  REPRODUCED 1, exit 1. Exact per-case exits in lane report.
- Fold wiring: cron definition files are read-only copies (edit refused);
  exact staged replacements + grep before/after in
  `capability-fold-cron-staged.md` (alfred-first: drop production --date,
  audit --receipts route, research signal to candidate-queue.md;
  evening-close: receipt into loop daily entry + record-* transition,
  audit --registry/--daily/--receipts). Parent applies via cron.update;
  no live cron body edited, no repo push, capability_check.py not retired.
- Known first-production-run flags (truth, not regression): receipts.jsonl
  holds two 2026-12-12 receipts, first evidence = checker itself;
  SKILL.md counters disagree with all-zero registry; loop daily.jsonl does
  not exist yet (audit exit 2 until first folded evening-close files it).
