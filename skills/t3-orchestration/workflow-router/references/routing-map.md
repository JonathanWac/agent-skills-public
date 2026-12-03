# Workflow routing map

This map defines ownership for the shared Cursor and Codex ecosystem. The router selects; the selected workflow performs its own procedure. Companion files: [SKILL.md](../SKILL.md), [model routing](model-routing.md), [context profiles](context-profiles.md), [routing scenarios](routing-scenarios.md), [adoption manifest](adoption-manifest.md), [integrated validation](integrated-validation.md).

## Ownership

| Concern | Owner | Boundary |
| --- | --- | --- |
| Skill-use enforcement | Superpowers `using-superpowers` | First consideration; canonical shared skill under `.agents/skills` |
| Ideas | Superpowers `brainstorming` | Settle intent before planning |
| Implementation planning at every risk level | Superpowers `writing-plans` | Scale evidence, interfaces, dependencies, integration/rollback and validation to risk |
| Architecture | `plan-architecture` | Resolve architectural uncertainty |
| Product definition | `plan-create-prd` | Settled product intent to local PRD |
| Epic/story decomposition | `piv-slice-epic`, `plan-create-stories` | Local artifacts; no tracker mutations |
| Approved plan execution, including legacy PIV | T3 executor when working delegation is available; `dynamic-plan-execution` outside T3 | Explicit supported choices win; selected executor owns all gates |
| Issue diagnosis | Superpowers `systematic-debugging`; `investigate-issue` | In-session debug versus durable local RCA; never both for one goal |
| Small issue implementation | `implement-issue` | Approved, tightly coupled fixes only |
| Drift, opportunity, and notes audit | `rules-check-drift`, `opportunity-scan`, `second-brain-audit` | Analysis and local findings; read-only defaults |
| Process evidence/review | `system-execution-report`, `system-evolution-review` | Reporting and controlled learning |
| PR preparation | `prepare-pr` | Local, paste-ready output; no push or PR creation. Superpowers `finishing-a-development-branch` is explicit shipping only |
| Structural search | `ast-grep` | Search-only by default; rewrites require authorization |
| Specialized generation | Existing image, video, UI/UX, and related domain skills | Domain authority; no duplicate generic process |
| Subject-aware model recommendations | [model routing](model-routing.md) | Router classifies subject and complexity; T3 validates catalog/options and applies separate role routes; explicit user choice wins |
| Context | `backend`, `frontend` profiles | Reusable bounded exploration contracts, not standalone skills |

## Allowed compositions

`using-superpowers → workflow-router → one process workflow → optional context profile → optional domain skill → dynamic execution when an approved implementation plan exists → verification/reporting`

- `brainstorming → plan-create-prd → plan-architecture (only if unresolved) → piv-slice-epic or plan-create-stories → plan`
- `plan-create-prd → plan-architecture` is allowed when product decisions expose architectural uncertainty.
- `writing-plans` then approved selected executor, `system-execution-report`, and `system-evolution-review`. Prefer `dynamic-plan-execution-t3` with working T3 delegation; explicit supported choices win; retain native execution outside T3.
- Explicit deprecated `piv-plan-implementation` requests redirect once to `writing-plans`; approved legacy artifacts go directly to the selected executor with normal approval/context gates.
- Superpowers `systematic-debugging` for in-session unproven failures; `investigate-issue` when a local RCA artifact is the goal.
- `investigate-issue → implement-issue` for small approved fixes.
- `investigate-issue`, then `writing-plans`, then approved selected execution for large or risky fixes.
- A substantial creative system uses `writing-plans` to produce an approved plan, then the selected executor with exactly one matching domain skill.
- Direct creative generation uses only the matching domain skill.
- Model recommendations are not a workflow. After process selection, the router classifies subject; `dynamic-plan-execution-t3` consumes [model routing](model-routing.md), checks live catalog/options, and applies planning/builder/reviewer/verifier routes independently.

Do not compose multiple competing planning workflows for the same goal. `dynamic-plan-execution` is not a PRD, architecture, diagnosis, backlog, validation, or media-generation workflow.

## Intentionally dropped

The router must never select these:

- `piv-validate` — validation is defined by the plan and recorded by execution.
- `piv-fix-review-findings` — Superpowers `receiving-code-review` owns review feedback.
- `piv-review-pr` — existing Bugbot, Security Review, and Superpowers review paths own review.
- `ablate-ai-layer` — not justified for this ecosystem.
- `piv-implement` — absorbed by `dynamic-plan-execution`.
- `prime-backend`, `prime-frontend` — converted to context profiles, not standalone skills.
