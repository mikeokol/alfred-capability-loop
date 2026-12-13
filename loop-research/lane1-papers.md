# Lane 1 — Papers: predict → act → return → verify → repair loop
Date: 2026-12-12. Borrow understanding, not knowledge. Each mechanism ends in a testable design choice for Alfred's loop (chain + premortem gate + moment-check, built Dec 12).

## Verdict first
Literature converges on one load-bearing fact: **the loop works only when verification is external to the generator** — execution, tools, environment state, a different model, or a clock. Intrinsic self-correction (same model re-reading itself) degrades performance. Alfred's design already has the right external anchors (cron return appointments, deterministic checkers, teacher threads, sealed holdouts); the research says protect those anchors and never let a stage self-certify.

## 1. Self-verification / reflection
- **Reflexion** (Shinn et al., NeurIPS 2023, arXiv:2303.11366): Actor + Evaluator + Self-reflection; verbal post-mortem stored in episodic memory (last 1–3), next trial conditioned on it. HumanEval 80→91% pass@1, ALFWorld +22pp. Mechanism: language feedback carries diagnosis, not just verdict. Limit: evaluator is bottleneck; false-positive tests cause premature termination.
- **Huang et al., "LLMs Cannot Self-Correct Reasoning Yet"** (ICLR 2024, arXiv:2310.01798): intrinsic self-correction without external feedback degrades (GPT-4 GSM8K 95.5→91.5→89.0 over rounds); prior gains traced to oracle labels. Equal-inference-cost baselines required.
- **CRITIC** (Gou et al., ICLR 2024, arXiv:2305.11738): verify-then-correct with tools (search, interpreter, classifier); ~3 rounds capture gain; removing search tool → QA gains vanish/reverse. Gains come from tool, not metacognition.
- **Voyager** (Wang et al., arXiv:2305.16291): automatic curriculum + executable skill library + iterative prompting (env feedback, execution errors, self-verification). Ablations: no curriculum −93% items, no self-verification −73%, library matters late (plateau without it at 80+ iters). Self-verification worked because success was binary/unambiguous in Minecraft.
- **Blind to What They Can Fix** (Nov 2026, via secondary report): agent-written runtime checks missed ≥50% of failures in 4/5 domains; same agents repaired most failures once called (69/77, 37/37, 55/55). Checks aimed at imagined mechanism breaks; outcome statistics caught what mechanism checks missed (random outcome stats cut misses to 4–15%).

Design choices (testable):
1. Every stage verdict requires an external signal: exit code, read-back, teacher verdict, or clock breach — never model self-assessment alone. Test: audit 14 days of stage receipts; % verdicts with external signal = 100% or loop is Reflexion-without-evaluator.
2. Reflection memory capped 1–3 entries per failure class, injected at next same-class action (not whole history). Test: A/B next 20 failures, capped vs full history, repeat-failure rate.
3. Verification checks must include outcome statistics (counts, ages, rates), not only mechanism relations. Test: seed 10 synthetic failures (staged-unsent, stale collection, silent cron); detection rate ≥9/10 within one moment-check cycle.

## 2. Premortem / prospective hindsight
- Mitchell, Russo & Pennington (1989): imagining outcome as already happened → ~30% more reasons generated (quantity, not measured accuracy — Klein's HBR 2007 "correctly identify +30%" overstates). Veinott et al. (2010): imagining failure reduced confidence more than pros/cons.
- Klein premortem: past-tense failure narrative, independent generation before discussion, trace each cause to a lever + early-warning sign in current plan.
- Implementation intentions (Gollwitzer & Sheeran 2006, 94 tests d=.65; 2024 correction d≈.15–.36): if-then plans specifying when/where/how automate initiation and shielding; effect real, smaller than first claimed.

Design choices:
4. Premortem prompt in past tense ("it is 07:00, chain failed, because…"), generated before stage start, each mode tied to preparation + early-warning observable. Already wired Dec 12; test: first-break hit rate over 30 predictions vs base rate of most-common mode.
5. Every premortem mode gets an if-then: "If [warning sign] by [time], then [repair act] same run." Test: % breaches where if-then fired without Mike prompt; target ≥80% in 14 days.
6. Independent generation: teacher premortem (GPT/Claude) collected before seeing Alfred's, for weekly chain. Test: modes teacher names that Alfred missed; if zero in 4 weeks, drop cost.

## 3. Calibration
- Brier score = mean squared error probability vs binary outcome; proper scoring rule, minimized by true probability. Murphy decomposition: reliability / resolution / uncertainty — separate "probabilities match frequencies" from "probabilities discriminate."
- Outcome-grounded calibration in agents (Hathidara, arXiv:2610.18614 — future-dated ID, treat as unverified preprint): per-step confidence scored against episode outcome; ECE 0.42→<0.12, AUROC 0.69→0.79; agent learns which tasks it will fail early, attempt-level discrimination harder.
- LLM forecasting (Li et al., COLM 2026 workshop): Claude Brier 0.183–0.192 vs base-rate improvement 0.024–0.033; tier upgrades no significant gain. Lesson: always score against base-rate reference, not raw Brier.
- RLVR calibration warning: rewarding single noisy outcome corrupts reasoning; use state-conditioned empirical rates / aggregate windows.

Design choices:
7. Report Brier skill vs base rate (stage historical success rate), Murphy split monthly. Test: 30+ resolved predictions; skill >0 or probabilities are decoration — then shrink toward base rate automatically (p' = 0.5p + 0.5 base).
8. Predict per-stage and overall separately (already filed Dec 13: overall p=0.18). Test: overall ≈ product of stages within ±0.15 or dependence is unmodeled — name the coupling.
9. Calibration feedback into planning: stage with p<0.4 gets preparation budget doubled or scope cut before start. Test: low-p stages' success rate before/after rule, 4 weeks.

## 4. Scheduled self-check / watchdog
- MAPE-K (Kephart & Chess 2003; IBM 2005): Monitor-Analyze-Plan-Execute over shared Knowledge. Division of labor, not algorithm; K is operational memory making stages mutually intelligible. Compositional assurance is open problem: locally correct stages, unsafe loop (delay, wrong model, inconsistent goals).
- External watchdog necessity: no process detects own termination; heartbeat + external cron restart is structural, not optional. Hierarchy: termination (heartbeat) < ghost-state (behavioral absence) < procedural hollowing (loop runs, outputs plausible, coherence degraded — hardest).
- Konark/autonomic monitoring: continuous periodic detection until repair, checkpointed configuration, failure-detector + recovery agents separate from monitored agents.

Design choices:
10. Three watchdog layers mapped to Alfred: liveness (moment-check 1m), behavioral absence (waiting-guard ages, decision pile), hollowing (weekly teacher grade of ordinary work + outside-event count: stranger use/payment). Test: each layer fires on seeded fault within its cadence.
11. Knowledge base = chain.jsonl + premortem.jsonl + breach-log, single ledger all stages read/write; no stage keeps private state. Test: kill a stage mid-run; next stage reconstructs state from ledger alone.
12. Return appointment = predicted completion time creates cron wake (Mike's rule). Test: % predictions resolved within 15 min of predicted completion; unresolved >1h flags as loop failure itself.

## 5. Repair synthesis
- SEIDR (Grishina et al. 2025): Synthesize-Execute-Instruct-Debug-Repair; near-miss syndrome; balance repair vs regenerate; ranking selects best program.
- Iterative self-repair (Arimbur 2026, arXiv:2604.10508): +4.9–17.1pp HumanEval, +16–30pp MBPP over ≤5 attempts; gains front-loaded first 2 attempts; assertion/logic errors hardest (~45% repair), syntax/name easy; CoT repair +5.5pp for capable models.
- Rapid Fixes, Gradual Failures (ICML 2026): 53% of gain at attempt 1; recovery is task-level (36× if another seed passed); ~38–49% non-recovered reproduce same wrong program 10 attempts; full history degrades harder benchmarks (−7.5pp). Select best across trajectory, never last state.

Design choices:
13. Repair budget: max 2 repair attempts same approach, then regenerate different approach or escalate to teacher. Test: repair success by attempt number logged; if attempt 3+ success <10%, cap holds.
14. Keep best-so-far artifact, never overwrite with later worse attempt (checkpoint + score). Test: zero regressions where final < best recorded.
15. Repair context = critique + failing evidence only, not full history. Test: A/B repair success critique-only vs full-history on next 20 repairs.
16. Same-failure-twice rule: identical failure signature twice → mechanism change required (code), wording fix banned. Test: repeat-signature count weekly, target zero third occurrences.

## Synthesis — the grail shape from papers
Predict (premortem past-tense + probability + if-then) → Act (external anchors armed) → Return (clock appointment, watchdog layers) → Verify (external signal + outcome stats, Brier vs base rate) → Repair (≤2 attempts, best-kept, critique-only, then regenerate/teacher) → Reflect (1–3 capped lessons) → Predict next. Every arrow has a number; every number has a falsifier above.

## Honest limits
Search-result level reading, not full-text for all; 2026-dated items (2610.18614, Blind to What They Can Fix, ICML 2026) secondary/unverified — mechanisms used, numbers flagged. Human premortem/implementation-intention effects transfer to agents by analogy, unproven; tests 4–6 decide. Calibration n=0 until Dec 13 resolves.
