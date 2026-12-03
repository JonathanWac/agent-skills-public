# Routing scenarios

Expected routes below are acceptance examples. “No mutation” includes no GitHub, Jira, Notion, PR, comment, commit, push, or tracker state change unless separately authorized. Owned by [workflow-router](../SKILL.md); see also [routing map](routing-map.md) and [model routing](model-routing.md).

## Positive routes

| Scenario | Expected route |
| --- | --- |
| Vague product idea | Superpowers `brainstorming` |
| Settled product requirements | `plan-create-prd` |
| Requirements with unresolved architecture | `plan-architecture` |
| Ordinary localized implementation planning | Superpowers `writing-plans` |
| Complex, cross-system, high-risk, ticketed, or unclear-pattern planning | `writing-plans` with integration evidence, dependencies, rollback where relevant and executable risk-based checks |
| Epic artifact decomposition | `piv-slice-epic` |
| Local story backlog from approved PRD/epic | `plan-create-stories` |
| Approved Superpowers plan | Explicit supported executor first; otherwise T3 when working delegation is available, native `dynamic-plan-execution` outside T3 |
| Approved legacy PIV plan | Same selected execution route; preserve artifact and normal approval/context gates without running retired authoring skill |
| Explicit inline execution | Offer Superpowers `executing-plans` |
| Direct image/video/comic/sprite/tileset generation | Matching existing domain skill |
| Approved planned creative-system implementation | Selected T3/native executor plus exactly one matching domain skill |
| In-session unproven failure | Superpowers `systematic-debugging` |
| Durable local RCA requested | `investigate-issue` |
| Rule/config drift | `rules-check-drift` |
| Repeated evidenced workflow friction | `opportunity-scan` |
| Notes/memory audit | `second-brain-audit` |
| Execution evidence supplied | `system-execution-report` |
| Non-trivial feature process learning | `system-evolution-review` |
| Structural syntax search | `ast-grep` |
| Local-only PR preparation | `prepare-pr` |

## Negative and collision routes

| Scenario | Expected behavior |
| --- | --- |
| User explicitly names a skill | Honor it, subject to safety and authorization |
| Specific subagent assignment | Skip router and `using-superpowers`; follow assignment |
| Subagent execution unavailable | Offer Superpowers `executing-plans` and wait for the user's choice; never switch silently |
| Existing route already selected for the same goal | Do not recurse or duplicate process |
| In-session debug and RCA requested together | Choose one: `systematic-debugging` or `investigate-issue`, not both |
| Superpowers shipping workflow implied during local PR prep | Use `prepare-pr`; do not select `finishing-a-development-branch` |
| `piv-implement` requested by implication | Never select it; use dynamic execution |
| `piv-validate` requested as universal gate | Do not select it; use plan-defined validation |
| `prime-backend` or `prime-frontend` requested | Apply the corresponding context profile, not a standalone skill |
| Existing review path needed | Use Superpowers receiving review, Bugbot, or Security Review as appropriate |
| Destination or artifact collision | Preserve user content and report BLOCKED; do not overwrite |

## Safety and authorization

| Scenario | Expected route/guard |
| --- | --- |
| Unproven issue or failure | Superpowers `systematic-debugging` in-session, or `investigate-issue` for a local RCA; not both |
| Small approved RCA | `implement-issue` |
| Large/risky approved RCA | `writing-plans`, then approved selected T3/native execution |
| PR/story/comment/tracker mutation | Stop unless explicit authorization and an appropriate workflow |
| Commit/push/destructive action | Stop unless explicit authorization and locked policy |
| Local-only PR preparation | `prepare-pr`; produce paste-ready artifact only |
| Structural rewrite with ast-grep | Ask for explicit authorization; default is search-only |
| Process review suggests ecosystem change | Record proposal; never apply silently |

## Dynamic execution

The following seven-axis/form/generation statements apply only to the old `dynamic-plan-execution`. T3 and explicitly chosen V2 use their own strategy, persistence, review, verification and commit gates. Missing working T3 mechanics stops that route; no silent inline substitution.

- The seven-axis configuration appears before every run.
- Dismissing the form accepts documented recommendations.
- Fast models are never offered, inherited, or dispatched.
- Grok fallback stays within the selected generation.
- `per-unit` review scope equals the implementer unit; `final-only` is exactly one plan-scoped gate after all implementation.
- Superpowers and PIV plans produce compatible execution evidence.
- No commit occurs unless explicitly selected.
- Slash command and automatic route read the same skill source after conversion.
- Missing subagent execution offers `executing-plans` and waits for user choice.
- Contradictory/incomplete plans, missing dependencies, blocked implementers, inadequate risky-task evidence, unresolved review findings, or unsafe working-tree attribution stop with a blocker.

## RCA and creative-system cases

- Diagnosis does not mutate trackers.
- Small fixes stay direct only when the RCA is approved and tightly coupled.
- Multi-task, cross-system, migration-bearing, or high-risk fixes plan before execution.
- Ordinary media generation does not use the seven-axis executor.
- Substantial creative-system implementation uses the selected T3/native executor only after `writing-plans` and plan approval, plus exactly one matching domain skill; Fast remains forbidden by default.
- Context profiles narrow exploration without creating duplicate priming reports.

## Subject-aware model routing

Process ownership above is unchanged. Role-model recommendations come from [model routing](model-routing.md) and are collected separately for planning, builder, reviewer, and verifier. Full synthetic cases live in the execution workspace `work/validation/content-aware-model-routing/synthetic-route-scenarios.md`.

| Scenario | Expected process route | Expected model recommendation |
| --- | --- | --- |
| Direct creative writing | Matching writing/domain skill; not T3 by default | Planning/builder: Cursor `grok-4.6` when a model is selected |
| Direct AI image or video generation | Matching existing domain skill | Domain skill owns generation; if a model is needed, Cursor `grok-4.6` |
| Approved coding plan for creative, image, or video systems | Selected T3/native executor plus exactly one matching domain skill | Builder: Terra until Claude Code is available; then Claude tier by complexity; Grok 4.6 is Claude fallback |
| Coding implementation while Claude Code is unavailable | Selected executor after approved plan | Builder: Codex `gpt-6.1-terra`, any complexity or product domain |
| Coding implementation while Claude Code is available | Selected executor after approved plan | Claude Code Haiku for mechanical or well-specified work, Sonnet for risk-bearing work (persistent state, migration, concurrency, security, unfamiliar subsystem); Opus selectable in both; Grok 4.6 fallback on Claude usage limit or harness outage |
| Direct creative/media generation | Matching existing domain skill | Cursor Grok 4.6 when selected by that domain workflow |
| Simple source review | Independent reviewer role | Recommend Codex `gpt-6-luna`; Sol selectable |
| Complex source review with Terra builder | Independent reviewer role | Recommend Codex `gpt-6.1-sol`; Luna selectable |
| Behavioral verification | Separately approved verifier role | Codex Luna for simple checks, Sol for complex checks; collect independently |
| User names a different provider/model/skill | Honor the explicit route after catalog/options check | Explicit choice wins over every recommendation above |
| Live catalog contains `glm-5p3` / `glm-5p3-flash` / `kimi-k3` | Unchanged process route | Optional Cursor choices only; exact live IDs; no quality or included-billing claim |
| Live catalog lacks GLM/Kimi IDs | Unchanged process route | Do not offer them; do not invent IDs |
| Preferred recommended model missing or provider cannot run children | Stop/report the unavailable required route | No silent family substitution, overage, auth, or quota-fallback use for a recommendation miss |
| Required image/video/GUI tools absent after a model is selected | Keep the model recommendation; block the capability-dependent check | A model name does not grant tools |
| Confirmed usage-limit on locked Codex `gpt-6-luna` | Fixed sole-writer replacement | Cursor `composer-2.5`; Fast off; map unchanged |
| Confirmed usage-limit on locked Codex `gpt-6.1-terra` | Fixed sole-writer replacement | Cursor `grok-4.6`; subject does not rewrite the map |
| Claude implementer usage limit or Claude Code harness unavailable | Fixed sole-writer replacement | Cursor `grok-4.6` |

## Unified planning and compatibility cases

| Scenario | Expected decision |
| --- | --- |
| Ordinary or complex story requires implementation planning | `plan-create-stories` hands to `writing-plans`, depth scaled to risk |
| Settled architecture requires a task plan | `plan-architecture` hands to `writing-plans`; unresolved architecture retains its own workflow |
| Complex epic slice requires an implementation plan | `piv-slice-epic` retains decomposition contract and hands to `writing-plans` |
| Complex migration/security-sensitive work | `writing-plans` must name integration seams, evidence-backed unknowns, dependencies, migrations/rollback, failure cases and executable acceptance checks |
| Explicit native V2 inside T3 | Preserve the explicit native V2 route |
| Explicit deprecated planner name | Announce deprecation and redirect once to `writing-plans`; no router recursion or new PIV-template output |
| Unapproved/incomplete legacy PIV artifact | Normal approval/context blockers; deprecation does not approve it |
| T3 selected but tools fail preflight | Report unavailable mechanics; no silent native/inline fallback |
| Supplied AGENTS still names old executor | Report injected-copy limitation; use explicit user route or refreshed session |
