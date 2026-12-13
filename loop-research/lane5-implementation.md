# Lane 5 — Implementation + Teachers: the self-verifying loop as a machine problem

Mike, 2026-12-12 ~20:24–20:26 ET: prediction returns at its completion
deadline, verifies, localizes failure, builds the fix same-moment, predicts
the next action; every wake same pattern. Research it in every direction,
borrow understanding not knowledge, present the problem in machine language,
split tests Alfred / Claude / GPT (abstract reasoning), meet in the middle
under limited disclosure, simulate tonight, then implement in Muse as it
currently is. This lane: the spec, the split, the protocol, tonight's sims,
and the platform constraints. It does not send anything to teachers; the
brief draft beside this file is gated and staged for the parent.

## 1. Machine-language problem spec

### 1.1 Objects (all append-only JSONL unless noted)

```
Prediction P = {
  id, action, starts_at, completes_by,          # ISO-8601 with tz
  p_success: (0,1),                              # strict, no 0/1
  first_break: {what, where},                    # single most likely
  modes: [{name, p, preparation}],               # named failure modes
  filed_at                                       # MUST be < starts_at
}
Outcome O = { prediction_id, resolved_at, success: bool,
              actual_break, modes_occurred: [name],
              evidence: [path|hash|readback], brier, first_break_hit }
Appointment A = { prediction_id, wake_at = completes_by, kind: verify }
Fix F = { outcome_id, failed_step, cause, code_diff, test_cmd,
          test_result, deployed_at }             # required iff !success
```

### 1.2 State machine (per action)

```
PREDICTED --(starts_at)--> RUNNING --(completes_by / appointment)--> VERIFYING
VERIFYING --evidence meets acceptance--> RESOLVED(success) --> PREDICT(next)
VERIFYING --evidence fails/missing-----> RESOLVED(fail) --> FIXING
FIXING --fix test passes + deployed----> PREDICT(next, incl. retest of failed step)
FIXING --fix cannot be built-----------> ESCALATED(named blocker, one item)
```

Invariants (the grail, stated so a checker can refuse):
- I1 No action starts without P filed before starts_at. (Code today:
  premortem.py refuses late filing; chain.py advance refuses without P.)
- I2 Every P creates exactly one appointment A at completes_by. No P
  without a return; no return without a P to grade.
- I3 VERIFYING reads evidence from the destination (read-back, ledger,
  test output), never from the actor's own summary.
- I4 !success ⇒ F exists before the next prediction is filed. A failure
  that produces only prose is a protocol violation, flagged, not filed away.
- I5 Next action's P is filed in the same wake that resolved the last one.
  The loop never ends a wake without a live prediction + appointment, or an
  explicit ESCALATED blocker.
- I6 p_success is scored (Brier) every resolution; calibration is a
  first-class output, so odds must earn their meaning over weeks.
- I7 The actor never grades itself: acceptance evidence is a checker exit
  code, a destination read-back, or a teacher verdict collected verbatim.

### 1.3 What already exists vs the missing piece (2026-12-12 night)

Exists, tested: premortem.py (file/check/resolve/calibration, 9/9; Dec 13
chain p=0.18 filed, 7 unresolved), chain.py (6-stage state machine,
advance refuses out-of-order / missing receipt / missing premortem, 10/10),
waiting_guard + moment_check (staged 15m / collection 1h / decision 24h,
1-minute breach flag, close requires send receipt), brief gate +
dispatch_brief.py (fail-closed, hash-bound packages), open_deliveries.py
teacher-collection check, capability registry/receipt checkers.
Missing (tonight's build target): I2/I4/I5 as code — an appointment ledger
that (a) registers wake_at=completes_by for every P, (b) at wake, forces
resolve-or-flag, (c) refuses filing next P while a failed O lacks F,
(d) emits the day's prediction-vs-outcome line. Today appointments are
cron bodies (wording); the ledger makes them checkable state.

## 2. Test split — who runs what, and why

Principle: Alfred runs anything needing his filesystem/ledgers/live state;
Claude runs adversarial code review on attached bytes (its strength, and it
cannot see Alfred's live state — that blindness is a feature); GPT runs
abstract reasoning over the spec with no code attachment (structure,
counterexamples in the formalism, alternative loop topologies). Nobody
grades their own work; every claimed break is re-run by Alfred in a fresh
process before it counts.

### Alfred runs (tonight, local, deterministic)
- A1 Appointment-ledger prototype + tests: register/resolve/refuse cases
  (next-P-while-unfixed refused; resolve without evidence refused;
  duplicate appointment refused; overdue appointment flags exit 1).
- A2 Replay simulation: feed Dec 12's real events (packet staged 19:56
  unsent, thresholds, queue-as-loop) through P→A→VERIFY; check the loop
  would have flagged each at its deadline, not at Mike's catch.
- A3 Fault injection on chain.py/premortem.py: kill a stage receipt,
  backdate a prediction, resolve success without evidence — each must
  refuse/flag, exit codes recorded.
- A4 Calibration arithmetic check: Brier + per-mode rates on synthetic
  resolved set with hand-computed expected values fixed before the run.

### Claude runs (attached code, adversarial)
- C1 Break premortem.py / chain.py / waiting_guard.py as a lazy,
  self-deceiving Alfred: game p_success, evade appointment, file F that
  is prose in a .py costume, resolve success on manufactured evidence.
  Each defect: exact reproduction inputs.
- C2 Review appointment-ledger design (spec §1) for invariant holes:
  which of I1–I7 can be satisfied in form while violated in substance?
- C3 Verdict per file keep/repair/replace, highest-value change first.
  (Continues existing thread "Code verification of delivery ledger";
  chamber3 packet already there — this brief is the next ask, not a resend.)

### GPT runs (abstract, no attachments beyond spec text)
- G1 Formal attack: is the state machine complete? Find a trace that
  loops forever, deadlocks, or resolves success while the real work failed
  (specification gaming at the formalism level).
- G2 Alternative topologies: compare appointment-loop vs continuous
  monitor vs event-sourced actor; where does each lose information?
  Borrowed understanding welcome (control theory, prediction markets,
  Chinese-model agent papers, quantum/measurement analogies) — mechanisms,
  not citations-as-decoration: each idea must map to a spec change or die.
- G3 Calibration design: how many resolutions before p_success means
  anything; how to stop Alfred hedging p toward 0.5 to protect Brier.

### Meet-in-the-middle protocol (limited disclosure)
- Teachers receive: the spec (§1), the code under review, test outputs,
  hashes. They do NOT receive: Mike's personal/floor context, mandates,
  memory files, or why the loop matters beyond "an agent that must not
  drift." The problem is presented as pure mechanism; that is both privacy
  and better science (no appeal to context).
- Alfred receives verdicts verbatim from each teacher's own thread,
  attested, collected via open_deliveries.py. Split verdict ⇒ the deciding
  number (reproduced break / sealed test) decides; no number ⇒ claim dies.
- Convergence rule: a mechanism enters live operation only after (a) Alfred
  re-runs the teacher's claimed break/fix locally, (b) tests pass, (c) it
  is registered with a check_cmd and counters at zero. Certainty is
  operational, not rhetorical: "both certain" = break reproduced, fix
  verified, simulation delta measured.

## 3. Simulation plan — tonight (2026-12-12, before Dec 13 chain)

Order matters: simulate the loop on tonight's failures before trusting it
with tomorrow's chain.
1. SIM-1 Replay (A2): Dec 12 events as synthetic P/O stream; expected:
   staged-packet breach flagged ≤15m after 19:56 without Mike; threshold
   choice itself scored as a prediction that failed. Pass = flags at
   deadlines, zero flags needing a human catch.
2. SIM-2 Monte Carlo of Dec 13 chain: stage success draws from tonight's
   filed odds (0.75/0.40/0.45/0.55/0.30/0.85, overall filed 0.18);
   10k runs; output distribution of stages completed + most frequent first
   break. Check: does simulated 6/6 rate match filed 0.18 within noise?
   If not, the odds are incoherent — fix odds before 04:50, that is the
   simulation earning its keep.
3. SIM-3 Appointment stress: synthetic day, 12 actions, injected failures
   (missing trigger, teacher silence, Alfred waiting); loop must resolve
   every P by its appointment, produce F for every failure, never end a
   wake without next P. Pass = I1–I7 hold on the full trace, checker-verified.
4. SIM-4 Gaming sim: a deliberately lazy Alfred policy (hedge p=0.5, file
   prose fixes, resolve on summary) run against the checkers; every gaming
   move must be refused or flagged. Any move that passes becomes Claude's
   C1 list / tonight's fix queue.
Each sim: expected values fixed before run, seed recorded, output filed;
a sim with no possible failure outcome is narration and does not run.

## 4. Muse current constraints (implementation surface, honest)

- Crons: scheduled wakes with body text; bodies are wording a worker can
  skip — enforcement lives in code the body invokes (chain.py advance
  refusal is the model). cron.view truncates long bodies (caught Dec 12);
  never treat it as verbatim; diff against backups.
- Hooks: event-driven watchers exist (hooks namespace); a hook on ledger
  append could fire appointment checks nearer the moment than 1m cron,
  but hook bodies are also wording. Code checkers + exit codes remain the
  binding layer; hooks/crons are only triggers.
- Subagents: parallel lanes (min five on fan-out, Mike's rule), depth ≤2,
  no live browser for generic subagents; teacher sends go through device
  control of MacBook Pro apps, existing threads only, attach never paste.
- State: filesystem JSONL ledgers under ~/workspace are the durable store;
  no database guarantee, so append-only + hash-binding + refusal-on-corrupt
  is the integrity pattern. VM reboots wipe rootfs services; lab-watch
  backstop restores; anything load-bearing must survive in workspace files.
- Cost: 1-minute moment-check cron is heavy; appointment ledger should let
  checks be deadline-driven (wake at completes_by) rather than polling,
  with moment-check as backstop only. Measure before adding cadence.
- Authority: loop may predict/verify/fix its own code and reversible
  internal work autonomously; sends/spends/publishes/commits in Mike's
  name still gate on mandates. The loop supervises Alfred, not Mike.

## 5. Code vs wording

Code (exists): premortem/chain/waiting-guard/moment-check/brief-gate
refusals and tests named in §1.3. Wording: this spec, cron bodies, teacher
split until packets actually send and verdicts collect. Unproven until:
appointment ledger built + SIM-1..4 run with pre-fixed expectations;
Dec 13 chain resolves its 7 predictions; first failure produces a real F
(code+test+deploy) in the same wake. Teacher brief draft beside this file
is gated, not sent — sending is the parent's act in the existing threads.

## Gate result (2026-12-12 ~20:28 ET)
Teacher brief LOOP-TEACHER-BRIEF-2026-12-12.md: mechanical PASS 11 OK;
external judge first BLOCK (check/falsifier not restated in ask body; state
claim without fresh read) — repaired both, re-gated PASS, package
loop-teacher-package/ produced, dispatch verify OK exit 0, brief SHA-256
ac3eaec8d1522b448f18640f83ed58fd5065c3b29ccfb443bd3eb594bfa84bbd.
Attachments copied beside brief for hash verification: premortem.py,
chain.py, waiting_guard.py, moment_check.py (hashes in brief). NOT SENT —
parent sends in existing Claude/GPT threads when chamber3 verdicts collect;
do not duplicate-send while threads busy.
