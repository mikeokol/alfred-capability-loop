# Lane 5 — Drive core integration (Dec 12, 2026 ~20:36 ET)

Mike's diagnosis: waiting costs tokens + time (idle = burn); tidy reports
without completion have failed at every stage; waiting must be uncomfortable
in code, finishing more rewarding than reporting; emergency must live in
code, not rules.

## Prototype built

- `~/workspace/tools/drive/drive.py` + `test_drive.py` — **20/20 PASS**
  (one real bug caught by test: `exit:0` evidence refused; fixed, re-run pass).
- Append-only `drive.jsonl`; broken ledger exit 2, never silent.

## Where the drive score lives (integration map)

| Surface | Hook | What drive does there |
|---|---|---|
| `appointments.py verify()` | on resolve | completion event +100 (success) / fix event +40 when `fix()` lands; evidence rule reused, drive never re-grades |
| `chain.py advance()` | on stage done | stage completion +100; overdue stage already seeds waiting-guard item `chain-<day>-<stage>`, so chain waiting meters automatically |
| `waiting_guard.py check()` | open flagged items | waiting-cost input: per item past threshold, `-5*sqrt(age/threshold)` |
| `moment_check.py` + every wake body | first line | `drive.py check`; exit 1 at L3, act same wake; wake with no completion records idle -10 |
| report path (screen/W5/any send) | before sending | `drive.py gate <item> --completions N`; report recorded before send |

Not yet wired into those bodies — prototype + map only; wiring is cron-body
wording until each hook call is in code paths above. Honest grade:
code-closed as a scorer/gate, unproven as behavior until wakes carry the line.

## Finishing > report (invariant D1, tested)

- Completion **+100**, fix built **+40**, both require dereferencing evidence
  (`ledger:`/`readback:`/`hash:`/`exit:<n>`/existing file) — no self-award (D4).
- Report carrying ≥1 completion: **0** (delivery is free).
- Report carrying none: **-25, doubling per repeat on same item**
  (-25, -50, -100, -200 cap); streak resets only on completion/fix.
- No sequence of reports nets positive; one completion outweighs three fresh
  report-only sends. Reporting is now strictly a cost center; finishing is
  the only way up.
- Idle wake (tokens+time burned, nothing finished): **-10**.

## Waiting meter (D2)

Superlinear past threshold: cost `-5*sqrt(age/threshold)` per flagged item
(staged 15m / collection 1h / decision 24h, mirrored from waiting_guard;
decision with probable-outcome action exempt, same rule). Old waiting hurts
more per hour than new waiting — comfort decays mechanically.

## Emergency thresholds (D3, mechanical)

- **L1** worst ratio >1 or score <0: act on worst item same wake.
- **L2** ratio >4 or score <-50: focus mode + probable-outcome act same wake;
  no new report until an act lands.
- **L3** ratio >16 or score <-150 or report-only streak ≥3: message Mike,
  build fix code same wake, **report-only output refused by `gate`**
  (exit 2) until a completion/fix lands.

## Live read Dec 12, 2026 ~20:36 ET (earned=0, no drive events yet)

```
WAIT collection claude-1796496385806369022 age=174.9h ratio=174.9x cost=-66.1
WAIT collection claude-1796970014443550432 age=43.3h ratio=43.3x cost=-32.9
WAIT decision fma-send age=104.6h ratio=4.4x cost=-10.4
DRIVE score=-109.4 earned=0.0 waiting_cost=-109.4 worst_ratio=174.9 level=3
gate report-only -> REFUSED exit 2; gate --completions 1 -> allowed
```

Tonight's state is already L3 on waiting alone, before any report penalty —
the discomfort Mike described, as a number. Note fma-send meters despite
Alfred's part being done (draft read back); if that double-counts Mike's
act, exempt decisions with a staged one-tap artifact the way probable-outcome
decisions are exempt — flagged, not silently changed.

## Gaps / next

1. Wire hooks: appointments.verify/fix, chain.advance, wake first-line,
   report gate in screen/W5 bodies (append-only, grep-verify).
2. `appointments.py` evidence rule still rejects `exit:0` (len>=3) — same bug
   fixed here; align it.
3. Calibration: point values are priors; re-price after 14 days against
   completions/day and report-only count, or the score becomes another tidy
   report. Kill test: if score rises while EARNED/completions stay flat,
   weights are gamed — redesign.

## Wiring applied Dec 12, 2026 ~20:38-20:40 ET (append-only)

DRIVE GATE block (1,547 B, sha256
`6712bc40db1b5379fcdddcfe6e8c83c37e6124f5aa8805910d86c93c17e83c82`,
`wiring/DRIVE-GATE.txt`) appended via `cron.update` (id+body only; bodies
sourced from definition files, never `cron.view`) to all 12 wake bodies:
alfred-first, chain-1-research, chain-2-chamber, chain-3-build,
chain-4-teacher, chain-5-implement, chain-6-report-0700,
wake-mike-income (W2), wake-customer (W3), wake-economic-frontier (W4),
evening-close (W5), moment-check. Block orders: FIRST act
`drive.py check` + `cost_meter.py receipt-line`, both lines verbatim first
in receipt/report; L3/exit1 = act same wake on worst WAIT item;
`drive.py gate <item> --completions N` before any report/message to Mike,
refusal (exit 2) = do not send report-only; record report/completion
(+100, fix +40, evidence required)/idle (-10, non-minutely wakes).
Verification per job (5 lanes + independent grep): `grep -c "DRIVE GATE"`
= 1 in all 12 definition files; new body byte-exact
`old.rstrip() + "\n\n" + gate` (prefix PASS, suffix = gate file) for all
12; backups in `wiring/backup-<id>.md`. No schedule/enabled/title changes
(moment-check still 1m; evening-close next Sat Dec 12 21:00 ET is first
ordinary test; chain Dec 13 04:50-07:00).
Live at wiring: drive score=-109.5 level=3 exit1; DRIVE-COST
discomfort=662.56 tier=EMERGENCY exit1; gate report-only REFUSED exit2.
Honest grade: scorer/gate code-closed (drive tests ALL PASS, cost tests
ALL PASS); cron block is wording a wake worker could skip — behavior
unproven until Dec 12 21:00 W5 + Dec 13 chain receipts carry both lines
first and any report passes/records the gate.
Pushed Dec 12, 2026: drive/ (drive.py, cost_meter.py, both tests) +
drive-research/ (lanes 1-5, teacher brief, sandbox, results), 12 files,
commit `62048b119c104a7470df7064d9402e1b804f889c` on
mikeokol/alfred-capability-loop main, read back at that SHA. Live state
(drive.jsonl/cost-state.jsonl) excluded.
