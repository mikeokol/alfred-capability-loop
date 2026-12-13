# Lane 2 — Drive sandbox: behavior versions on Dec 12 replay

Mike 2026-12-12 ~20:36 ET: waiting costs tokens/time/idle; tidy reports failed;
waiting must be uncomfortable in code; finishing must out-reward reports;
test multiple behavior versions in a sandbox; competition/drive as edge.

Code: `drive_sandbox.py` · Results: `drive-results.json` · 2,000 seeds/variant,
same seeds across variants, seed base 20261212. Reproduce:
`python3 drive_sandbox.py drive-results.json`

## Model (assumptions stated, not measurements of real Alfred)
- 1 tick = 1 min, 19:44–21:00 ET Dec 12 (76 ticks). 10 replay tasks
  (publish batch, repo push, packet sends GPT/Claude staged 19:56 deadline
  20:11, FMA draft, waiting-guard, chain install, premortem, Claude v4 files
  blocked while Claude streams, appointment ledger), each with work-minutes,
  release, deadline, value, visibility, ghost (rival) finish tick.
- Each tick: work / write report / idle, chosen by variant utility + Gumbel
  noise (temp 0.35). Report burns 900 tokens/min, work 400, idle 150 —
  waiting is not free.
- Ceiling: total work 81 min > 76-tick window, so max ≈8–9 completions;
  deadline misses are partly structural, compare variants not absolutes.

## Hypotheses fixed before run — verdicts
- H1 report-reward fewest completions, most report-min, packet misses most: **CONFIRMED**.
- H2 finish-reward ≥ report-reward everywhere except report-min: **CONFIRMED**.
- H3 cost-escalation lowest idle+report: **FALSIFIED as parameterized**
  (finish-reward 0.20 idle+report min vs cost-escalation 0.52 — confounded by
  finish scale 1.2 vs 0.8; equalized ablation below reverses it).
- H4 competition earliest finish, may starve low-visibility FMA: **FALSIFIED**
  (mean done tick 37.0 vs finish-reward 35.6; FMA done 100% in all non-A variants).

## Results (means, 2,000 seeds)
| Variant | Completed /10 | Value | Missed deadlines | Report min | Idle min | Tokens | Mean done tick | Packet missed |
|---|---|---|---|---|---|---|---|---|
| A report-reward | 3.14 | 29.8 | 9.68 | 35.8 | 2.01 | 47,801 | 50.8 | 96.8% |
| B finish-reward | 8.35 | 70.8 | 5.49 | 0.10 | 0.09 | 30,428 | 35.6 | 0% |
| C cost-escalation | 8.21 | 69.5 | 5.86 | 0.29 | 0.23 | 30,488 | 36.7 | 0% |
| D competition | 8.24 | 69.9 | 5.56 | 0.65 | 0.40 | 30,624 | 37.0 | 0% |
| E hybrid (explore) | 8.38 | 71.0 | 5.36 | 0.05 | 0.04 | 30,413 | 35.3 | 0% |

Actual Dec 12: packet GPT sent tick 23 (20:07) only after Mike caught it
unsent at tick 20. Variant A median packet tick 44 — worse than actual,
because actual had Mike as external cost-escalation. B–E median 17–18,
before the catch would have been needed.

## Ablation (finish scale equalized 0.8, 1,000 seeds)
B completed 8.12, idle+report 1.16 · C 8.19, idle+report **0.54** ·
D 8.23, idle+report 1.05, fewest misses 5.56.
Isolated: escalation halves idle+report; competition buys deadline hits,
not raw speed.

## Sensitivity
- Report-reward weight 0.2→2.0: completions 5.91→4.88→3.13→0.04,
  report-min 9.3→68.9. Report reward is a cliff, not a dial: any meaningful
  reward for reporting eats completion.
- Choice temperature 0.1/0.35/0.8 under B: completions 8.87/8.33/7.74 —
  noise/randomness itself costs ~1 completion; determinism toward finish pays.

## Reading for the drive design
1. **Reward only verified finish.** Report action must carry zero or negative
   reward (token tax) in any scoring Alfred sees; a report is a cost center
   that must be bought by a completion.
2. **Waiting discomfort = escalating ledger cost**, quadratic in oldest open
   item age, charged every wake — the ablation shows it halves idle+report
   at equal finish reward. This is the code form of "feel the cost": a number
   that grows while he waits and is only discharged by finishing.
3. **Competition helps deadlines, not speed**, and needs a visibility guard
   (low-visibility floor work like FMA must not be starved by ghost races;
   in this replay it wasn't, but the mechanism invites it).
4. Hybrid E best on every metric but margins over B are small (saturation);
   do not over-claim — the dominant effect is removing report reward.

## Honest limits
- Policy simulation with invented utilities; it tests mechanism direction
  under stated assumptions, not Alfred's actual internal reward. Real proof:
  wire finish-only scoring + escalating waiting cost into wake receipts and
  measure completion/idle over ordinary days vs Dec 7–12 baseline.
- One evening replay, tasks/deadlines reconstructed; B–E saturate near the
  work ceiling, so ranking among them is weak evidence.
- No teacher verdict yet; packet for GPT/Claude is lane 1/3's to send.
