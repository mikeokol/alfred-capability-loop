# Lane 2 — China models: agent loops, self-verification, long-horizon, tool use
Date: 2026-12-12. Scope: DeepSeek, Qwen/Alibaba, Kimi/Moonshot, GLM/Zhipu (Z.ai), MiniMax, ByteDance Seed. Secondary/vendor sources; benchmark numbers are vendor- or aggregator-reported unless noted. Borrow understanding/perception, not code/weights claims.

## Headline perception
Chinese labs are not primarily selling a smarter single answer. They are engineering **endurance under perturbation**: interleaved reasoning between tool calls, verifiable trajectories, process-level credit, cheap verification passes, swarm decomposition with an external verify gate, and post-training on the same base for multi-hour execution. The loop is the product; the model is trained to live inside it.

## By lab

### DeepSeek — cheap generate-and-verify; harness-native
- V4 family (Apr–Jun 2026): V4-Pro 1.6T/49B active, V4-Flash 284B/13B, both 1M context, thinking/non-thinking, tool calls, OpenAI + Anthropic API compatibility. V4.1-Flash-1017 (17 Oct 2026) lifted Terminal-Bench 4.0 31.2→42.3, DeepSWE 74.2→77.0 (official changelog via secondary).
- Perception: Flash is tuned for multi-step coding/terminal/harness execution, not one-shot chat; single massive prompts drift (fixed-stride context compression blind spots), wrapping same endpoint in generate-and-verify removes most glitches. Verification is economically trivial: $0.15/M input, $0.60/M output off-peak, $0.003 cache-hit — a second verification pass still far below flagship.
- Nov 13 2026: built-in tools inside API (web search, read_url, file input); search/fetch tool calls no per-call fee since Nov 18, only returned context billed.
- Borrow: (1) never one-shot a long task — split into focused sub-checks so constraints don't land in a compression blind spot; (2) price the verifier into every generation by default when verification is cheap; (3) feed raw test/type errors back, not summaries.
Sources: https://www.toolai.io/info/run-deepseek-4-1-flash-in-a-verification-loop-to-fix-output-drift-and-cut-spend ; https://www.dplooy.com/blog/deepseek-v4-16t-params-1m-context-huawei-silicon ; https://www.pondero.ai/coding/guides/kimi-k27-vs-deepseek-v4-vs-qwen3-coding-agents/

### Qwen / Alibaba — cross-scaffold endurance + process credit research
- Qwen3.7-Max (proprietary, agent era): hundreds–thousands of steps; 35-hour fully autonomous kernel-optimization run, >1,000 tool calls; consistent across Claude Code / OpenClaw / Qwen Code scaffolds. MCP-Atlas 76.4, MCP-Mark 60.8, SWE-Verified 80.4 (vendor). Kernel bench guardrails: 500 tool-call cap, early stop after 100 non-improving turns, GPT-5.4 xhigh as hacking detector, isolated Docker.
- Qwen4-35B-A3B (3–4 Dec 2026, Apache 2.0): ~3B active, 1M context, multimodal, $0.06/$0.36 per M API; reasoning_effort dial; card warns lower effort doesn't always reduce agent completion time. Local/owned verifier candidate class.
- Tongyi research — ProCredit: acceptance checks that decide final success can be rerun on intermediate states, so progress is as verifiable as outcome; reward each turn by change in verified progress. Ablation: adding final progress alone does NOT help; gain is crediting progress to the turn where it occurs. +4.1pp at 4B on AppWorld.
- Borrow: (1) cross-scaffold generalization as a test — a capability that only works in one harness is scaffold overfit; (2) non-improving-turn early stop + independent hacking detector in long runs; (3) rerun acceptance checks after every turn/stage, credit the stage that moved progress (directly maps to chain stage receipts).
Sources: https://www.alibabacloud.com/blog/603154 ; https://openagents.org/blog/posts/2026-12-07-qwen4-35b-a3b-game-changer ; http://arxiv.cnoctave.top/pdf/2609.27532

### Kimi / Moonshot — swarm volume, external verify gate, always-thinking
- K2.6 Agent Swarm: 300 parallel sub-agents, 4,000 coordinated steps/session total (~dozen steps each, bounded context, structured outputs to coordinator), 1T/32B, 256K. K2.7 Code: MCP Atlas 76.0, MCP Mark Verified 81.1 (Moonshot-reported) — explicitly trained for agentic tool-call loops.
- Known failure without verification: confident under-cited claims, contradictory sub-agent outputs. Community pattern: Kimi does volume, a different model (Opus) sits at single verify gate blocking flawed output from promotion into permanent skills; verified workflows saved as Skills, constraints file compounds.
- K3 (16 Jul 2026, 1M) / K3.1 Pro: always thinks, reasoning_effort low/high/max is only dial; multi-turn loops break if only `content` sent back — full assistant message incl. reasoning must return. Kimi Code harness: plan-edit-run-check loop against tests/logs/screenshots; objective finish line is biggest quality lever.
- Borrow: (1) swarm breadth is worthless without a verify gate before promotion to memory/skills; (2) preserve full reasoning state across turns or loop silently degrades; (3) spec not prompt: goal/scope/rules/sources/output/conflict/stop condition before decomposition.
Sources: https://mer.vin/2026/06/kimi-k2-6-self-improving-loop-explained-300-agent-swarm-with-opus-4-8-verification/ ; https://apidog.com/blog/kimi-k3-coding/ ; https://www.openlux.ai/ai-news/676

### GLM / Zhipu Z.ai — long-horizon post-training on same base
- GLM-5.1 (7 Apr 2026): 8-hour autonomous Linux desktop build zero intervention; vector DB 655 experiment-analyze-optimize iterations 3,108→21,472 QPS; 1,000+ tool-call rounds kernel optimization 3.6x. SWE-Bench Pro 58.4 then-top open (SWE-Bench team verified).
- GLM-5.2 (16 Jun 2026, MIT, ~743B/40B, 1M) → GLM-5.3 (14 Aug 2026): post-training-only upgrade, same base, large gains: SWE-Marathon 19.4→42.5, AutomationBench 26.2→48.2, Toolathlon Verified 59.9→73.0 (vendor/aggregator, synced 11 Dec 2026). Caveat: 1M context not lossless (MRCR 8-needle ~73%), needs retrieval scaffolding; mode swings huge.
- Slime RL post-training cut hallucination 90%→34% GLM-4.7→5 (vendor).
- Borrow: endurance is post-trained behavior, not architecture — same weights, loop-shaped training doubles marathon scores. For Alfred: behavior change comes from loop-shaped practice with verified outcomes, not new prose rules. Also: treat long context as lossy; scaffold retrieval, don't trust window size.
Sources: https://agentmarketcap.ai/blog/2026/08/10/glm-5-1-lmarena-code-arena ; https://armes.ai/docs/models/z-ai/glm-5.3 ; https://api.treerouter.ai/en/blog/glm-5-2-vs-glm-5-3-post-training-scaling

### MiniMax — interleaved thinking + verifiable trajectories + self-evolution seed
- M2 (229.9B/9.8B): interleaved thinking = reason between tool calls, carry plans/hypotheses/constraints forward; plan→act→reflect. Dropping prior reasoning: Tau2 87→64, BrowseComp 44.0→31.4, GAIA 75.7→67.9. Context is memory; discarding thinking steps is main community performance gap.
- Agent generalization ≠ new tools; it's adaptation to perturbations across tool info, system prompt, user prompt, environment, tool responses. Full-trajectory generalization data pipeline.
- M2 series training: agent-driven data pipelines, verifiable trajectories grounded in executable workspace + artifact-aligned reward; Forge agent-native RL for long-horizon trajectories; M2.7 early self-evolution: autonomously debugs training runs, edits own scaffold, multi-round self-improvement evaluated on ML-eng tasks.
- Borrow: (1) preserve reasoning snapshots between stages — Alfred stage receipts must carry hypotheses/constraints, not just outcomes; (2) train/evaluate on perturbation, not clean tasks; (3) reward = artifact verified in executable workspace, never judge prose alone.
Sources: https://platform.minimax.io/docs/guides/text-m2-agent-generalization ; https://www.minimax.io/news/why-is-interleaved-thinking-important-for-m2 ; https://arxiv.org/html/2605.26494v1

### ByteDance Seed — thinking-level dial, rolling model, contract-guided production agent
- Seed1.8: no_think/think-low/medium/high adjustable test-time compute; search/GUI/video tools one interface; GAIA 93.2 vendor.
- Doubao Seed Evolving (rolling ID, 1M Jul 2026): 5 Nov 2026 update targeted task planning + result verification, tool calling, factual consistency; retrieves/verifies before answering when uncertain; judges when work actually complete, cutting confirmation loop.
- Production paper (7 Dec 2026): contract-guided big-data agent — evidence/plan/outcome contracts from versioned domain knowledge; distinguishes plausible diagnosis vs supported cause, successful tool call vs completed task; 500-case cohort diagnosis acceptance 84.6→98.4% with post-hoc context, recovery confirmed 462/492.
- Borrow: (1) successful tool call ≠ completed task — outcome contract verified separately; (2) adjustable thinking budget per stage; (3) rolling improvement behind stable interface = Alfred loop should improve behind same wake interface.
Sources: https://chengrang.com/tools/en/seed-evolving.html ; https://thelatestinai.com/topics/llm-agent-verification?density=cards

## Cross-cutting research mechanisms (China-affiliated, 2026)
- ProSPECT (8 Dec 2026): external progress-state table outside Actor, evidence-supported only; pre-execution rule screening blocks inconsistent actions, post-execution on-demand LLM verification prevents evidence-free updates. Qwen3-8B WebShop 19.8%→52.0%. = Alfred chain ledger + premortem, formalized.
- SpecAgent (15 Oct 2026, arXiv:2610.21463): weak model drafts segment executing read-only tools, holds first mutating action; strong model verifies in one prefill, commits longest semantically valid prefix, repairs first rejected step. ~half time/memory, within 1pt tau2. = draft/verify/commit-prefix for Alfred subagents + teacher gate; mutation held until verified.
- ProCAP (Tencent Hunyuan): turn credit decomposed Compliance/Adaptation/Progress, frozen judge + programmatic checks, credit capped on compliance/execution failure. +4.1/+9.9 over GRPO.
- ASL (CAS/Xiaohongshu/Meituan): closed-loop task generation + policy + generative reward co-evolution; frozen verifier → reward hacking/stall; verifier must co-evolve, small real verification data raises ceiling.
- VPR: verifiable process rewards via symbolic/algorithmic oracles where available; dependence on oracle quality is limit.
- Long-Horizon-Terminal-Bench (Tencent HY et al.): failures are not every step wrong — agents cannot sustain progress, verify completion, finish within budget; dense rewards separate timeout-incomplete vs premature stopping vs weak self-verification.
Sources: https://aisafetyhot.com/en/items/y3zfy951l1xfz5qtwz6o8m193 ; https://arxiv.org/abs/2610.21463 ; https://arxiv.org/html/2611.37624 ; https://arxiv.org/pdf/2510.14253 ; http://arxiv.org/abs/2605.10325v1

## What Alfred should steal (perception, ranked)
1. External progress state + evidence-only updates (ProSPECT) — chain ledger already; add pre-action consistency block, not only post-hoc flag.
2. Rerun acceptance checks every stage, credit stage that moved progress (ProCredit) — stage receipt = delta in verified progress, not activity.
3. Preserve interleaved reasoning across stages/wakes (MiniMax/Kimi) — receipts carry hypothesis/constraint/next-check; dropping it measurably collapses long-horizon scores.
4. Verify gate before promotion (Kimi swarm pattern) — nothing enters skills/memory/constraints without different-model or executable verification.
5. Hold mutation until segment verified, commit longest valid prefix (SpecAgent) — subagent drafts read-only, parent commits.
6. Non-improving-turn early stop + hacking detector (Qwen) — kill loops that stop moving verified progress; independent check for gaming.
7. Cheap verifier by default (DeepSeek) — verification pass priced in; split dense inputs into sub-checks.
8. Outcome contract separate from tool success (ByteDance) — done = verified outcome, not exit code/tool return.
9. Verifier co-evolution warning (ASL) — frozen grader gets hacked; rotate/refresh sealed tasks, inject real verification data.
10. Endurance is trained loop behavior (GLM/MiniMax) — Alfred improvement measured by marathon completion under perturbation, not single-task brilliance.

## Limits
Most Dec-2026 numbers vendor/aggregator/secondary; independent replication pending for Kimi/GLM/Qwen headline scores. No lab publishes a predict→return-at-deadline→verify→repair loop like Mike's; closest are ProSPECT (external state), ProCredit (per-turn verified progress), SpecAgent (verify-before-commit). That gap is the grail opportunity, not a solved import.
