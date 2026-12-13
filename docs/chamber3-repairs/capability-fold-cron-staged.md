# Capability fold — staged cron body replacements (2026-12-12 night)

Cron definition files under `~/workspace/goals/wake-schedule-v1/crons/` are
read-only copies; edits there do not update scheduled jobs (verified: edit
refused). Parent applies these exact block replacements via cron.update.
No live cron body was edited by this lane.

## Grep before (2026-12-12, `rg -n "capability_check|capability_loop" ~/workspace/goals/wake-schedule-v1/crons/`)
- `daily/alfred-first__daily@04:40:00.md:67` — `capability_check.py --date <yesterday>` (production --date: now refused exit 2)
- `daily/alfred-first__daily@04:40:00.md:73` — capability_loop curriculum/record guidance
- `daily/evening-close__daily@21:00:00.md:103,105` — `capability_check.py record-new …` / run `capability_check.py`
- `daily/evening-close__daily@21:00:00.md:109` — `capability_loop.py audit` (no args: now needs --registry/--daily; add --receipts)
- chain-1..6 files mention capability-loop/chain.py only (no capability_check) — unchanged.
After (staged): alfred-first 0 production --date, audit --receipts route;
evening-close daily-entry receipt + record-* transition + audit --receipts.

## alfred-first: replace CAPABILITY RECEIPT GATE paragraph with

CAPABILITY RECEIPT GATE (Mike 2026-12-12; folded 2026-12-12 night, chamber3
C1-C10/X3 repair): the daily receipt lives in the capability_loop daily entry
(`~/workspace/tools/capability-loop/daily.jsonl`, skill_delta
new:/improved:/none: + check_result), cross-checked against the receipt
ledger. Before staging, run
`python3 ~/workspace/tools/capability-loop/capability_loop.py audit --registry ~/workspace/tools/capability-loop/registry.jsonl --daily ~/workspace/tools/capability-loop/daily.jsonl --receipts ~/workspace/tools/capability-receipt/receipts.jsonl`
and read yesterday's lines in both files (exactly one receipt + one daily
entry, agreeing). NEVER pass --date/--today in production (test-only override,
refused without ALFRED_CHECK_TEST=1). Carry the audit output line into the day
file. If yesterday's receipt/entry is missing or they disagree, yesterday's
capability work is recorded as NONE-UNFILED and today's origination must be a
capability find (new tool/research adopted with evidence), not maintenance.
Research signal alone is not a receipt: it goes to the chamber candidate queue
(`~/workspace/capability-finder-2026-12-12/candidate-queue.md`) until built
and verified.

## evening-close: replace CAPABILITY RECEIPT GATE + CAPABILITY LOOP AUDIT paragraphs with

CAPABILITY RECEIPT GATE (Mike 2026-12-12; folded 2026-12-12 night, chamber3
C1-C10/X3 repair): before closing, file today's receipt INTO the
capability_loop daily entry (`~/workspace/tools/capability-loop/daily.jsonl`:
{date, curriculum_task, skill_delta: new:<skill registered today> |
improved:<skill improved today> | none:<reason>, check_result}) and, during
the fold transition, the matching receipt-ledger line —
`python3 ~/workspace/tools/capability-receipt/capability_check.py record-new --capability … --evidence-path <non-empty regular file, not the ledger/checker, not reused from another day>`
or `record-none --searched <≥3 distinct sources> --reason …` (a 3rd consecutive
none day is refused). NEVER pass --date/--today in production (test-only
override, refused without ALFRED_CHECK_TEST=1). Research signal alone is not a
receipt: it goes to the chamber candidate queue
(`~/workspace/capability-finder-2026-12-12/candidate-queue.md`) until built
and verified. Then run `capability_check.py` (no --date) and carry the output
line into the close. A FLAG (stale register, counter decay, ledger
disagreement) names the repair enqueued for tomorrow; it is never carried
silently two days running.

CAPABILITY LOOP AUDIT (Mike 2026-12-12, lane2-mechanisms spec; --receipts
cross-check added 2026-12-12 night, chamber3 C10): before closing, run `python3 ~/workspace/tools/capability-loop/capability_loop.py audit --registry ~/workspace/tools/capability-loop/registry.jsonl --daily ~/workspace/tools/capability-loop/daily.jsonl --receipts ~/workspace/tools/capability-receipt/receipts.jsonl` and carry its output line (live/proven/helped_total/loaded_total + flags) into the close. Exit 1 flags (NO-DAILY-ENTRY, NO-DELTA 3d, ARCHIVE-CANDIDATE 14d, DEAD, WORDING-ONLY, UNPROVEN, RECEIPT-DISAGREE) name tomorrow's repair; headline metric is proven skills and helped_total, never skill count.

## Notes for parent
- `~/workspace/tools/capability-loop/daily.jsonl` does not exist yet; first
  evening-close under the folded route creates it by filing today's entry.
  Until then audit exits 2 (daily log not found) — fail-closed, expected.
- Today's receipts.jsonl already holds TWO 2026-12-12 receipts, the first with
  evidence_path = capability_check.py itself; production check will FLAG
  (duplicate + self-evidence + SKILL.md-vs-registry counter disagreement).
  That is the repaired checker telling the truth, not a regression.
- capability_check.py is NOT retired (per task); retire only after one
  ordinary wake runs the folded route and its receipt is read back (plan Step 4).
