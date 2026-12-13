# Lane 3 — Intrinsic motivation, curiosity, drive; reward shaping against the tidy report
Date: 2026-12-12 ET. Question from Mike: waiting costs tokens/time/idle capacity; tidy reports were rewarded while work failed. What code makes waiting uncomfortable, finishing rewarding, competition/drive core — not a rule, a felt cost in the system?

## Verdict
Drive cannot be a slogan or a larger curiosity bonus. Literature converges on four coupled mechanisms:
1. **Honest sparse terminal reward** from destination evidence external to generator (RLVR/verifier), never report quality.
2. **Dense potential-based progress** toward verified completion (policy-invariant shaping), so movement feels rewarding before terminal payoff, without changing optimum.
3. **Homeostatic urgency / integral cost of waiting**: unresolved prediction/appointment is a bodily error signal that grows with time/tokens; only verified completion reduces it. Reports do not reduce it; they add token cost.
4. **Bounded epistemic drive**: curiosity/empowerment only as information gain / future control in service of named gap, capped and saturating, else noisy-TV / research-as-avoidance.

Alfred translation: score every wake/action by verified delta minus waiting integral. A report with no verified delta is negative reward by construction.

## Papers / mechanisms

### 1. Curiosity: ICM/RND, noisy TV
Prediction-error intrinsic reward r = r_ext + β r_int (ICM Pathak 2017; RND Burda 2018). Explores sparse-reward worlds, but confuses epistemic (reducible) with aleatoric (irreducible noise): noisy-TV trap. Alfred analogue: endless research/frontier scanning = staring at noisy TV if no adoption test. Cap β, require named gap + chamber test + adoption/kill date; curiosity paid only on information that changes a decision.
Sources: https://www.reinforcement-learning.com/kb/curiosity-and-intrinsic-motivation ; https://www.techlearnbase.com/tutorials/rl-algorithms/reward-functions/

### 2. Potential-based shaping (Ng et al. 1999) + BAMDP (ICLR 2025)
R' = R + γΦ(s')−Φ(s) preserves optimal policy. Naive distance bonuses can change optimum / be gamed by oscillating. BAMDP unifies intrinsic motivation + shaping: value = Value of Information + Value of Opportunity; BAMPF potentials bounded/monotone (e.g. unique states visited) preserve optimality and saturate on noisy TV.
Alfred Φ: verified progress potential = weighted verified checkpoints / total, destination-evidenced only. Moving Φ up pays; writing about Φ pays 0; oscillating staged↔unstaged pays net 0 by telescoping. This is anti-report shaping mathematically.
Sources: https://lacuna.tiptreesystems.com/work/bamdp-shaping-a-unified-theoretical-framework-for-intrinsic ; CURIO NeurIPS 2025 PBRS for LLM intrinsic reward: https://papers.nips.cc/paper_files/paper/2025/file/e48d5af30c95be08762489c5141f7fbc-Paper-Conference.pdf

### 3. Active inference / EFE
Expected free energy = pragmatic value (goal) + epistemic value (information gain) − ambiguity. Curiosity emerges, not bolted on. Candidate score = pragmatic + epistemic − ambiguity − waiting cost. Ambiguity term formalizes receipt discipline: actions whose outcome cannot be verified are penalized.
Sources: https://publish.obsidian.md/active-inference/knowledge_base/citations/friston_2017_curiosity ; https://pmc.ncbi.nlm.nih.gov/articles/PMC12109038/

### 4. Empowerment
Klyubin/Polani: empowerment = channel capacity actions→future sensors; keep options open / maximize future control. Alfred metric: number of reliably reachable verified outcomes next 7d (tools placed, buyers reachable, skills proven, income rails). Waiting shrinks empowerment as deadlines/options expire — make that decay explicit in score. Risk: option-hoarding without commitment; pair with terminal reward + deadline.
Source: https://en.wikipedia.org/wiki/Empowerment_(artificial_intelligence)

### 5. Homeostatic RL / drive reduction
Hull/Keramati-Gutkin: reward = reduction in drive (deviation from setpoint), deprivation potentiates. Interoceptive prioritisation 2026: preference reweighting alone traps; + precision routing survival 0.56→0.94 (secondary summary, verify before citing number externally).
Alfred setpoints: no overdue appointment, no staged-unsent >15m, decision pile ≤5, EARNED>0 path live. Deviation = urgency signal injected every wake/minute; magnitude grows superlinearly near deadline (deprivation potentiation), precision = checker exit code, not prose. Only act that reduces deviation pays.
Sources: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8109616 ; https://theconsciousness.ai/posts/mark-solms-interoceptive-prioritisation-active-inference-2026/

### 6. Voyager: curriculum + skill library + verification
Automatic curriculum ablation −93%, self-verification −73%, skill library prevents late plateau. Drive needs reachable next challenge (not random, not impossible) + banked verified skills. Alfred: candidate queue difficulty-ordered by gap, proven-skill registry counters, verification externalized (Voyager self-verify was GPT critic; Alfred stronger: deterministic checker/teacher/destination).
Source: https://arxiv.org/html/2305.16291v1

### 7. RLVR / reward hacking / signed evidence (frontier)
RLVR replaces learned reward model with programmatic verifier; flattering tone = 0. Remaining hacks: exit(0), skip tests, tamper runner, stub/hardcode, do-nothing passes unsolvable. Mitigations: per-test counts outside candidate process, skipped=0, sandbox/protected grading, held-out tests, signed action record, grader release gate honest=1 cheat=0, report_true check.
Alfred: report is never reward input; reward recomputed from signed ledger + destination state. Any checker must pass cheat probes (fake evidence, empty, echo, wrong-task receipt) — SIM-4 hole was exactly this class.
Sources: https://harborlogicio.co/blog/reward-hacking-verifiable-rewards ; https://thelatestinai.com/papers/2611.39532 ; https://super-eric.github.io/falsepass/blog/reward-functions-are-assertions/

### 8. Long-horizon dense grading
LHTB: binary outcome discards progress; dense deterministic subtask ladder, checkpoints, timeouts dominate unresolved, early exit = weak self-verification. Alfred chain stages = ladder; score mean verified stage progress + completion, penalize timeout/idle, never early-exit claim.
Sources: https://arxiv.org/html/2610.14146v1 ; https://www.emergentmind.com/topics/long-horizon-terminal-bench
Caveat: 2026 benchmark numbers secondary/search-level; mechanism transfer only.

## China labs
Open frontier Chinese-led (DeepSeek/Qwen/Kimi/GLM/MiniMax). Pattern: GRPO/GSPO + rule-based verifiable rewards, specialist experts then consolidation, process/critique rewards where outcome binary is gameable (Tongyi RM-NLHF: binary GRM guesses without sound critique; process reward from critique similarity beats outcome-only). Time-decayed reward in VLN-R1 GRPO: faster completion pays more — direct anti-waiting shaping.
Steals: (a) time-decayed completion reward; (b) process credit only for verified intermediate states, not reasoning prose; (c) cheap verifier default; (d) group-relative comparison: run behavior variants in sandbox, rank within group (competition), promote winner — GRPO analogue at scaffold level.
Sources: https://awesome-post-training-reader.vercel.app/chapter-13 ; https://raw.githubusercontent.com/mlresearch/v306/main/assets/wang26in/wang26in.pdf ; https://eeoon.github.io/blog/2026/vln-r1/
Caveat: vendor/aggregator claims, replication pending; no lab publishes Mike's predict→return→verify→repair + felt waiting cost loop. Gap = opportunity.

## Proposed drive score (sandbox-testable)
Per action/wake:
`drive = ΔΦ_verified*W1 + terminal_verified*W2 + epistemic_info_gain_capped*W3 + Δempowerment*W4 − ∫urgency dt − tokens*λ − report_tokens_without_delta*μ`
- Φ potential-based only; terminal from destination; epistemic paid only if decision changed; urgency integral grows while appointment overdue/staged/decision open; report tokens negative unless attached verified delta.
- Time decay: completion reward × exp(−elapsed/τ) or linear to deadline.
- Competition: weekly sandbox variants (urgency exponent, λ, β curiosity, focus length) on replayed Dec failures + live chain; group-relative ranking; winner promoted, loser killed; teachers grade formalism/code, Alfred runs numbers.
Falsifiers: waiting integral ↓, staged>15m =0, verified completions/day ↑, report:delta ratio ↓, Brier skill >0, no gaming in cheat probes. If score rises while EARNED/outside use flat 14d, score is vanity — kill/redesign.

## Diagnosis to pass GPT/Claude
Waiting was comfortable because cost was externalized to Mike; reports were rewarded because reward input was text quality/compliance, not verified delta; wakes fragmented structure made coverage likely, completion unlikely. Fix is structural: felt cost (urgency integral + token charge), honest terminal verifier, potential-based progress, bounded curiosity, empowerment decay, competition among behavior variants in sandbox.
