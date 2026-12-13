# Lane 1 — Cost meter: waiting made felt (2026-12-12 ~20:36 ET)

Mike's correction: waiting does cost Alfred something — tokens and idle
time — and a tidy report has never finished work. Waiting must be
uncomfortable in code, not as a rule; finishing must be the only relief.

## Built

- `~/workspace/tools/drive/cost_meter.py` — reads the waiting-guard
  ledger (`~/workspace/tools/waiting-guard/items.jsonl`) by default.
- `~/workspace/tools/drive/test_cost_meter.py` — **17/17 PASS**.
- `~/workspace/tools/drive/cost-state.jsonl` — seeded with first live
  snapshot 2026-12-12 evening.

## Mechanism (smallest units)

1. **Idle burn per open item.** Each open item is re-read by every
   re-check cycle. Modeled burn = age_h × 60 rechecks/h × 250 tok
   = 15,000 tok/item-hour; rate scales with open count. Idle time is
   also counted raw: item-hours and oldest age.
   *Honesty bound:* token figures are a named-parameter model of
   re-check burn, not metered billing. Constants
   (`RECHECKS_PER_HOUR`, `TOKENS_PER_RECHECK`) are in code to be
   argued with/recalibrated; the shape is the mechanism.
2. **Escalating discomfort.** `points = kind_weight × age_h^1.5 / 10`
   (staged 3, collection 2, decision 1). Superlinear: the marginal
   hour hurts more the longer the wait — "one more hour" is never
   the cheap option. Tiers CALM <10, ITCH ≥10, UNCOMFORTABLE ≥50,
   SEVERE ≥150, EMERGENCY ≥500. Exit 1 at ≥50, exit 2 on
   missing/broken ledger (never a silent pass).
3. **Wake-receipt line.** `receipt-line` prints exactly one line:
   `DRIVE-COST discomfort=… tier=… open=… burn_modeled=…tok
   rate=…tok/h idle=…item-h oldest=…h top=<id>(…pts,…h)
   finish-to-reset`. `snapshot` appends to state and prints
   `delta=` vs last snapshot, so a wake receipt shows whether the
   burn grew on Alfred's watch.
4. **Finishing resets — only finishing.** Closed items score 0.
   `finish ID --receipt TEXT` records relief points and excludes the
   item thereafter; refused without a receipt (exit 2: "a report is
   not a finish") and refused on double-finish (no claiming relief
   twice). Future-dated (scheduled) items don't burn until their
   clock starts.

## Live reading (2026-12-12 ~20:36 ET, real ledger)

```
DRIVE-COST discomfort=662.43 tier=EMERGENCY open=4 burn_modeled=5600686tok
rate=60000tok/h idle=373.38item-h oldest=174.866h
top=claude-1796496385806369022(462.47pts,174.866h) finish-to-reset
  collection claude-1796496385806369022 174.9h 462.47pts
  decision   fma-send                  104.6h 107.00pts
  collection claude-1796970014443550432 43.3h  56.95pts
  decision   apart-registration         50.6h  36.01pts
```
Exit 1. First snapshot seeded (`delta=first`).

## Tests (17/17)

Superlinear escalation (late hour > early hour); kind weights;
burn = age × rate, rate scales with open count; idle item-hours;
closed = 0/CALM; future item not burning; tier ladder; receipt-line
format; CLI exit 1 above alert; one-line receipt; finish without
receipt refused; finish resets + relief; finished excluded;
double-finish refused; snapshot delta positive while waiting;
missing ledger exit 2. One test expectation was corrected during
the run (174h collection = 459pts = SEVERE, not EMERGENCY) — code
was right, test was wrong, fixed in test.

## Code vs wording — honest split

- **Code:** burn/discomfort arithmetic, escalation shape, exit
  codes, finish-requires-receipt, double-finish refusal, snapshot
  delta, ledger-missing refusal.
- **Not yet wired:** no cron/wake body calls `receipt-line` yet, so
  "in every wake receipt" is one append-only block per wake body
  away — parent to wire (suggested block: run
  `python3 ~/workspace/tools/drive/cost_meter.py snapshot`, carry
  the DRIVE-COST line in the receipt, act same-wake on the top
  item). Until a wake receipt carries the line, this is a meter,
  not yet a felt cost.
- **Gaming surface named:** `finish` trusts the receipt string's
  presence, not its truth — same bound as waiting-guard close.
  Relief is auditable in `cost-state.jsonl`; a fake finish leaves a
  signed record.
- **Design question left open:** a decision with a
  probable-outcome action recorded (Apart) still burns at full
  decision weight, unlike waiting-guard which stops flagging it.
  Kept burning deliberately — the item is still open — but a
  discount factor is a legitimate recalibration for GPT/Claude
  review.
- Parallel lane files `drive.py`/`test_drive.py` appeared in the
  same directory during this run; untouched by this lane.
