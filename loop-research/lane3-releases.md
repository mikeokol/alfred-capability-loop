# Lane 3 — Anthropic/OpenAI releases Dec 2026, loop relevance
Date: 2026-12-12. Sources secondary reporting of vendor announcements unless noted primary changelog.

## Verdicts
- **ChatGPT/GPT 6.4: NOT RELEASED as of Dec 12, 2026.** Latest OpenAI flagship is GPT-6.3 Astra, Dec 11, 2026. "Next Astra (6.4)" listed unannounced/armed on cadence, no OpenAI word (artificialwatch). Release trackers checked Dec 12 list 6.3 as newest, no successor date. Mike's "ChatGPT's 6.4 that just came out" = 6.3 Astra (Dec 11) misremembered by one increment, or picker label unverified. Use 6.3 for abstract-reasoning teacher work; verify picker label in thread before citing model.
- **Claude Duet out of preview Dec 10, 2026** — confirmed multiple sources citing Anthropic announcement/changelog.
- **GPT-6.3 Astra Dec 11, 2026** — confirmed MacRumors/9to5Mac/WSJ + system card same day.

## Anthropic
### Claude Duet (Oct 21 preview → Dec 10 GA-ish)
- Proactive agent app: checks connected email/calendar/docs/tools throughout day, picks up tasks unasked, drafts for review; morning brief; scheduled check-ins every few hours, follows quiet threads.
- Plans Pro/Max/Ultra/Team, 153 billing countries, EEA/UK/Switzerland excluded; Team auto-on Dec 17 unless owner disables; Enterprise private beta. iOS/Android/Mac/web claude.ai/duet. Included in subscription, shares 5h/weekly limits; background brief/check-ins count weekly not 5h (per help-center reporting).
- Default model Claude Opus 5.5; own cloud computer/browser, Mac optional computer use; can start/message Claude Code sessions.
- Connectors: conflicting counts in secondary sources — 6,000+ marketplace (launch article via NYC guide) vs 15,000+ tools (product page via dev.to). Cite range/conflict, not one number.
- Approval design (loop-relevant): asks before send/pay/delete; ~1/3 fewer approval asks vs preview; standing rules pre-approve routine (e.g. Slack channel post); payments/deletions still approval; **scheduled tasks may run without fresh approval — schedule = standing approval** (Anthropic caveat). Takeover: watch browser, take control, hand back. Shows more of what it's doing.
- Verification/safety: intent classifier (Claude Code auto-mode lineage) checks important action vs user intent, **can be swayed by hidden page text** — Anthropic says one safeguard among several, no injection success rate published; second classifier blocks credentials/full card numbers in drafts; prompt injection named, no perfect defense; refuses some actions even approved (securities trading, moving money, others' accounts).

### Dec 9 platform bundle (primary changelog/platform notes)
- Async tools GA Messages API, beta Managed Agents: app replies "still running", Claude keeps working, result later; new wait tool. Directly anti-waiting primitive.
- Managed Agents custom-tool permission policies (auto/always_ask); workload authorization grants beta self-hosted (agent identity); pause self-hosted agents.
- Security Center GA Enterprise; CMEK unified Claude; IP allowlist API beta; Compliance connectors API.
- Dec 10 Claude Code 2.1.345: auto Explore/Plan decision, plan-mode suggestion only when unclear; hooks approvals in skills/commands/agents ignored for auto mode (secondary summary).

## OpenAI
### GPT-6.3 Astra (Dec 11, 2026; predecessor 6.2 Astra Nov 17; 6 Astra Sep)
- ChatGPT Work/Codex rollout Plus/Pro/Business/Edu/Enterprise; API `gpt-6.3-astra`; $8 in / $0.40 cached / $40 out per 1M, unchanged; 3x usage Plus/Pro/Business vs 6.2; API serving +25%.
- Native audio/video perception (sound as tokens, frames encoded together; video_read tool, re-examine segment higher fps).
- **Persistent mode/reasoning (loop-central):** Codex toggle + Responses API beta; deadline replaces effort dial — `reasoning.experimental.persistent.deadline:"24h"` + hosted clock tool, effort unset; response carries reasoning_deadline UTC + current_time_reminder; model runs tools, checks failures, revises assumptions up to 24h/turn, chain turns past a day. Beta, API may change; not with Conversations/truncation; background mode for client timeouts. System card: more willing to press on without asking. Artificial Analysis persistent ~63 index, ~3x max cost, deadlines matched eval limits — day-long value unproven, not smarter per dollar automatically.
- Preparedness: Critical cyber, High bio/chem/AI self-improvement (same as 6.2). Vendor benchmarks vs Opus 5.5/Fable 5.2/Gemini 4 Neon — vendor-reported.
- Note Dec 8 GPT-6 Chat rollout/Intelligent UI reporting conflicts in dates vs Sep/Oct family timeline in other sources — treat that dev.to item cautiously; not needed for loop.

## Loop extraction (predict→act→return-verify→fix→predict)
1. **Deadline as first-class parameter** (OpenAI persistent): our premortem/chain already stamps completion appointment; borrow clock-tool pattern — every stage carries absolute deadline + current-time reminder injected, not relative durations. Test: stage worker must read deadline and self-report time-to-deadline before advance.
2. **Async tools** (Anthropic Dec 9): never block on slow tool/teacher; "still running" is a state, work continues parallel lane. Apply teacher collection: send, mark running, next stage prep proceeds, verdict joins when lands — kills waiting-as-progress.
3. **Standing rules vs approval tiers** (Duet): pre-approve routine reversible, approval for send/pay/delete, schedule=standing approval made explicit. Our mandates S15/S17 same shape; Duet validates tiering and warns scheduled autonomy needs named scope per job.
4. **Intent classifier is swayable** (Duet safety): verification cannot be same-context model checking itself; keep locked grader/sealed holdout/teacher outside artifact (RSI pattern) — vendor admission strengthens our design.
5. **Proactive check-ins + morning brief** (Duet): table stakes now; edge is not proactivity but return-verify at predicted time + fix built same wake + calibration. Duet shows work; does not publish prediction-vs-outcome. That's our grail differentiator.
6. **Persistent ≠ verified:** 24h grind without checkable finish line concentrates bill/risk; pair persistent teacher runs only with sealed grader + budget cap + deadline appointment.

## Teacher assignment implication
- GPT teacher = GPT-6.3 Astra (verify picker), persistent mode candidate for overnight abstract reasoning with deadline+budget; Claude teacher = Opus 5.5 (Duet default; thread showed Opus 5.5 Max Dec 12). Neither is 6.4.

## Sources
- https://dev.to/paullovelace/claude-duet-is-out-of-preview-a-proactive-agent-on-pro-max-ultra-and-team-3c1k
- https://www.datastudios.org/post/claude-duet-leaves-research-preview-pro-max-ultra-team-plans
- https://nycdatascience.com/learn/claude-duet-explained/
- https://feeds.northlight.ai/f/coding-agents/claude-duet-opens-to-all-paid-plans-and-asks-you-less-566b643e
- https://claude.com/changelog?stage=ga
- https://platform.claude.com/docs/en/release-notes/overview
- https://www.macrumors.com/2026/12/11/openai-gpt-6-3-astra/
- https://9to5mac.com/2026/12/11/openai-gpt-6-3-astra-announcement/
- https://dev.to/epifive/gpt-63-astra-persistent-mode-what-it-is-and-how-to-use-it-in-the-api-2ao4
- https://artificialwatch.com/next/openai
- https://www.belltowerdigital.com/resources/chatgpt-release-tracker/
