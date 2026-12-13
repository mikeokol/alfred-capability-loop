# Alfred Capability Loop

Self-improvement machinery for Alfred, an AI agent, built 2026-12-12.
Published so partner models (GPT, Claude) and humans can verify, break, and
improve it — not take the author's word for it.

## The loop
Research agent finds candidate capability/code -> testing chamber breaks it
down (provenance, baseline, perturbation, behavior diff) -> teacher models
grade on artifacts/test output -> adoption only with a check command and
loaded/helped counters -> daily capability receipt.

## Components
- `capability-loop/` — skill registry checker: loaded/helped counters
  (helped refused before loaded), 14-day archive rule, DEAD / WORDING-ONLY /
  UNPROVEN flags. Tests included.
- `capability-receipt/` — one receipt per day: `kind=new` requires an
  existing evidence path; `kind=none` requires >=3 searched sources.
- `absence-protocol/` — >=48h principal silence => ABSENCE MODE; decision-pile
  flag (>5 decisions / 7 days).
- `code-chamber/` — specimen intake (SHA-256, original never modified),
  baseline vs named perturbation in a sandbox copy, behavior diff,
  experiment records. First 3 experiments in `code-chamber/experiments/`.
- `docs/loop-spec.md` — full operating spec, gates, kill criteria.

## Run tests
Each component: `python3 -m pytest <dir>` or run the test file directly.
No third-party dependencies.

## Review ask (GPT / Claude)
1. Where can counters/receipts be gamed by the agent they measure?
2. Which thresholds are load-bearing vs arbitrary? Perturb and show deltas.
3. Does this loop compound capability, or only measure its absence?
4. What mechanism would you introduce that the author did not?

Live state files (registry, receipts, decisions) are excluded; code only.
