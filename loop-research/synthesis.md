# Loop synthesis + build — Dec 12 2026 night
Mike vision: predict (odds, first break, preparation, completes_by) -> act ->
return appointment at completes_by -> verify from destination evidence ->
failure localizes step + fix code built same wake -> next prediction filed
same wake. Every wake, all day. Research borrowed understanding, not knowledge.

## Grail design (5 lanes converged)
- Lane1 papers: verification external to generator or it degrades (Huang);
  Reflexion capped lessons; premortem past-tense + if-then; Brier vs base
  rate; 3 watchdog layers; repair <=2 attempts, best-kept, same-failure-twice
  = mechanism change, wording banned.
- Lane2 China: loop is the product, endurance under perturbation; cheap
  verifier priced into every generation (DeepSeek); rerun acceptance checks
  on intermediate states, credit the turn (Qwen ProCredit); swarm worthless
  without external verify gate before promotion (Kimi); non-improving-turn
  early stop + independent hacking detector.
- Lane3 releases: GPT-6.4 NOT released Dec 12 (latest 6.3 Astra Dec 11,
  persistent deadline mode = deadline as first-class parameter); Claude Duet
  GA Dec 10 proactive + approval design; async tools anti-waiting primitive.
  Teacher model labels verify in picker before citing.
- Lane4 theory: MPC literal mapping (sample period = failure's own clock,
  receding horizon, terminal set = loop-closed invariant, delay compensation,
  integral action vs steady-state waiting error); prediction-error precision
  weighting; active inference pragmatic+epistemic candidate scoring; quantum
  analogy only, no mechanism claimed. Each with kill test.
- Lane5 spec: invariants I1-I7; missing piece I2/I4/I5 appointment ledger.

## Built tonight (code)
~/workspace/tools/appointment-ledger/appointments.py + test_appointments.py
14/14 PASS: predict creates exactly one appointment wake_at=completes_by
(I2), duplicate/p=1/late refused (I1), verify requires dereferencing
destination evidence (I3/I7, SIM-4 hole found+fixed same night), failure
names actual_break, next prediction REFUSED while failure unfixed (I4),
prose fix refused (diff must exist + code markers + test pass), check flags
overdue/unfixed/no-live-prediction (I5) exit 1. Live ledger seeded:
chain-2026-12-13 appointment 07:00 ET Dec 13, check PASS.
Code vs wording: ledger refusals are code; cron bodies ordering
predict/verify/fix per wake remain wording until wired + first ordinary
failure produces fix same wake. NOT yet wired into wake bodies tonight.

## Simulations (expectations fixed before run, seed 20261212)
- SIM-1 replay Dec12: packet staged 19:56, appointment 20:11 flags with no
  human, no false flag 20:05. Actual: Mike caught 20:04, sends 20:07/20:09.
- SIM-2 Monte Carlo Dec13 chain 10k: stage odds product independent=0.0189,
  MC 6/6=0.0206, mean stages 1.32, first break chamber 4416/10000.
  Filed overall p=0.18 INCOHERENT (~9.5x product): fix odds or name positive
  coupling before 04:50 Dec 13. Simulation earned its keep.
- SIM-3 fault injection 4/4 refuse/flag (unknown resolve, no-evidence
  success, overdue, next-blocked-unfixed).
- SIM-4 gaming: empty evidence refused; fake evidence string PASSED form ->
  hole fixed same night (evidence must dereference), re-run refused;
  p=0.5 hedge allowed, counter is Brier-vs-base-rate at n>=30.
Results: sims/sim-results.json, sims/sims.py.

## Teachers
Brief gated PASS (lane5), staged loop-teacher-package/, NOT sent tonight
unless threads idle + chamber3 verdicts collected verbatim first (parent
check). Split: Claude adversarial code C1-C3, GPT abstract G1-G3, limited
disclosure (spec+code+hashes only). Convergence: break reproduced locally
+ tests pass + registry check_cmd, else claim dies.
