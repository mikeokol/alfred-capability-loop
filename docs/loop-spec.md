# Chamber Lane 4 — Research-Agent Loop as Operating System (2026-12-12)

Mike's directive (2026-12-12 ~19:55 ET): self-improvement begins on research,
then a testing chamber. Alfred is the scientist of the code itself: break it
down, understand how it was created, perturb it, observe behavior, introduce
new mechanisms, create something different from the original. Latest GPT and
Claude models test/grade the code Alfred implements on himself. Not merely
codes that make it stick.

## The loop (one cycle = one candidate capability)

```
RESEARCH AGENT -> CHAMBER -> TEACHER GRADING -> ADOPTION -> DAILY RECEIPT
   (find)        (break/     (GPT + Claude      (counters,   (capability
                  perturb/    latest, own        registry,    receipt +
                  improve)    threads)           check_cmd)   loop audit)
        ^                                                        |
        └──────── curriculum: next candidate from registry/gap state ┘
```

### Stage 1 — Research agent (finds capability/code)
- Role: a dispatched lane (min. one per day; five-lane wave weekly) whose
  only job is finding candidate capability Alfred lacks: GitHub frontier
  (activity ≤30d), papers/mechanisms, frontier product moves.
- Output contract (extraction, not summary): candidate, capability Alfred
  lacks, competition angle (front/angle/what we build owned), adoption cost,
  quarantine plan (pin commit, SHA-256 manifest, Bumblebee scan, venv,
  offline/mock first run, no hooks/plugin installs).
- Selection rule: ranked by gap-audit order (distribution, payment rail,
  demand conversion first) — research serves a named gap or is not launched.
  No research without a trial-and-adopt slot in the same week.
- Register: every find lands in GROWTH-FINDS-REGISTER same day (staleness
  >2d flags in capability_check.py — already code).

### Stage 2 — Chamber (breakdown / perturb / improve)
- Role: Alfred as scientist, in a sandbox dir per candidate
  (`~/workspace/chamber/<date>-<slug>/`), never in production paths.
- Protocol, in order:
  1. Quarantine: pinned clone/copy, hash manifest, scan. Execution of
     third-party code only on Mike's explicit go-ahead per candidate
     (standing rule after 2026-12-12 RSI block); pattern-owning (rebuilding
     the mechanism in Alfred's code) needs no go-ahead and is the default.
  2. Breakdown: how was it created — architecture, invariants, what problem
     under what constraints (constraint archaeology), where it can break.
  3. Baseline: run/rebuild unmodified; record behavior on fixed inputs with
     expected values fixed BEFORE the run.
  4. Perturbation: change one mechanism at a time; record behavior delta.
     A change with no measured delta is narration, not science.
  5. Improvement: introduce Alfred's mechanism; candidate must beat baseline
     on practice tasks AND sealed held-out tasks (loop cannot read the
     sealed set; noise band measured on the unchanged artifact first —
     keep-if-better without a noise band keeps noise ~half the time).
  6. Verdict file: adopt / pattern-own / kill, with numbers. Kill is a
     successful chamber outcome.
- Chamber budget: one candidate in chamber at a time; max 3 days; exceeding
  budget = automatic kill-or-escalate in the daily receipt.

### Stage 3 — Teacher grading (GPT + Claude, latest models)
- Graders: Claude (one existing thread only, brief as file attachment,
  gate-receipted) and GPT (own thread), latest models available on Mike's
  accounts. Alfred never grades his own chamber verdict.
- Packet: chamber verdict file + baseline/perturbation/improvement numbers +
  sealed-set hash (not contents) + the exact adoption diff. Teachers grade
  the artifact and its test output, never Alfred's summary.
- Collection: from the teacher's own thread, filed verbatim, attested;
  open_deliveries.py check governs (existing code). A verdict uncollected
  >48h flags in lab watch; adoption waits, chamber slot frees.
- Disagreement rule: if teachers split, the sealed held-out number decides;
  if no number, candidate dies. No adoption on split opinion.

### Stage 4 — Adoption with counters
- Adopted capability enters capability-loop registry with check_cmd (a
  runnable check), loaded=0, helped=0. WORDING-ONLY entries (no check_cmd)
  are flagged by capability_loop.py — adoption without a check is not
  adoption.
- Counters: loaded increments only when a later ordinary task loads it;
  helped only when that task's check passes (checker refuses helped before
  loaded — code). 14-day archive rule; DEAD = loaded ≥3, helped 0.
- Headline metric: proven skills (loaded>0 & helped>0) + helped_total.
  Baseline 2026-12-12: live=21 proven=0 helped_total=0.

### Stage 5 — Daily receipt
- capability_check.py: exactly one receipt/day; kind=new requires evidence
  path that exists; kind=none requires ≥3 searched sources + reason.
- W5 files it; ALFRED FIRST checks yesterday before staging (wired
  2026-12-12, grep-verified). Missing receipt forces capability-find
  origination that day — maintenance does not count as origination.

## Cadence wired to existing wakes
| Wake | Loop duty |
|---|---|
| ALFRED FIRST 04:40 | Check yesterday's receipt; pick today's curriculum item (research candidate or chamber step) from registry/gap state; fix check + expected values in advance |
| W2/W3/W4 (income/customer/frontier) | Research-agent sensing feeds candidate queue; absence-claim gates already wired |
| Lab watch 15m | Teacher collection check; chamber verdicts posted as RUN records |
| W5 21:00 | File daily receipt; capability-loop audit line (live/proven/helped_total); absence-protocol line |
| Sunday review | Drift check incl. loop: candidates found/chambered/graded/adopted/killed counts; proven-skill delta; kill stale chamber items |

## Gates (binding, in order)
1. Quarantine gate: no third-party execution without pin+hash+scan and
   Mike's per-candidate go-ahead; pattern-own default.
2. Brief gate: every teacher packet gate-receipted before dispatch
   (existing mechanical gate; ungated = refused, code).
3. Sealed-set gate: held-out tasks hashed before chamber runs; loop and
   Alfred's improvement attempts cannot read them.
4. Noise-band gate: unchanged-artifact variance measured before any
   keep-if-better decision.
5. Teacher gate: no adoption without collected, attested verdict from at
   least one teacher + sealed number; split = number decides or death.
6. Registry gate: no adoption without check_cmd; counters start at zero.
7. Receipt gate: no day closes without capability receipt (checker exit
   carried in W5 receipt).

## Kill criteria
- Candidate: no named gap served; chamber >3 days; no measured delta over
  baseline; teachers split with no deciding number; adoption would add an
  internal checker while gaps 1–3 (distribution/payment/demand) have no
  stranger event (anti-vanity rule, lane5).
- Skill: 14 days unloaded → archive; loaded ≥3 helped 0 → DEAD, archive.
- Loop itself: 7 consecutive daily receipts kind=none, or proven skills
  flat for 14 days → Sunday review must redesign or kill the loop, not
  re-word it. A loop that produces receipts but no proven capability is
  the pile with better handwriting.

## Code vs wording (honest split)
CODE (exists, tested 2026-12-12): capability_loop.py (9/9), capability_
check.py (8/8), absence_check.py (7/7), brief gate, open_deliveries.py
teacher check, absence/scoring gates in wake bodies.
WORDING (bypassable until proven in ordinary use): this spec; cron blocks
below; chamber protocol steps 2–5 (no chamber checker yet — first build
candidate: chamber_check.py verifying verdict file has baseline/perturb/
improve numbers + sealed hash before teacher packet can dispatch);
research-agent selection rule; teacher split rule.
UNPROVEN until: Dec 13 receipts carry checker lines; first candidate
completes all five stages; first proven skill (helped>0) in ordinary work.

## Proposed cron block text (exact, append-only; parent applies)

ALFRED FIRST body append:
```
RESEARCH-AGENT LOOP (Mike, 2026-12-12): before staging, run
python3 ~/workspace/tools/capability-receipt/capability_check.py --date <yesterday>
and carry its exit line. Then name today's loop stage in the day file:
RESEARCH (candidate + gap served), CHAMBER (candidate + step + expected
values fixed in advance), GRADING (packet dispatched/collected), or
ADOPTION (registry entry + check_cmd). Maintenance is not a loop stage.
If yesterday's receipt is missing or kind=none without 3 searched sources,
today's origination MUST be a capability find.
```

W5 body append:
```
RESEARCH-AGENT LOOP CLOSE (Mike, 2026-12-12): file today's capability
receipt (record-new with existing evidence path, or record-none with >=3
searched sources + reason), run capability_check.py and
capability_loop.py audit, and carry both exit lines plus
live/proven/helped_total in the close. Name the chamber state: candidate,
stage, days in chamber (kill-or-escalate at >3), teacher verdict state.
No receipt = the day does not close clean; say so plainly.
```

Sunday review body append (if a Sunday cron body exists; else review spec):
```
LOOP AUDIT (Mike, 2026-12-12): report candidates found / chambered /
graded / adopted / killed this week, proven-skill delta, helped_total
delta, and any chamber item >3 days. Seven kind=none receipts or 14 days
flat proven skills = redesign-or-kill decision for Mike, batched.
```

## First cycle (proposed)
Candidate: RSI guarded loop, pattern-owned (no third-party execution):
chamber builds Alfred's Domain — report-gate skill as artifact, 20 practice
tasks from real past failures, 10 sealed held-out (hashed), deterministic
grader, noise band on unchanged skill. Teachers grade packet. Adoption =
registry entry with check_cmd. This is the loop proving itself on itself.
