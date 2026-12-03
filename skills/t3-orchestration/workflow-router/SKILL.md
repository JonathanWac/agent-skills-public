---
name: workflow-router
description: Route a material user goal to one appropriate shared Cursor or Codex workflow and optional context or domain skill after using-superpowers.
---

# Workflow Router

For material planning or implementation, select the route once after considering applicable skills. When available, Superpowers `using-superpowers` supplies its normal skill-use guidance. This router owns the next workflow selection in both Cursor and Codex; it is not a second procedure manual.

For approved-plan execution, honor an explicit supported executor first. Otherwise prefer `dynamic-plan-execution-t3` when working T3 cross-provider delegation tools are exposed. Outside T3 retain `dynamic-plan-execution`. This includes approved existing PIV artifacts. Do not layer executors. The selected executor owns its configuration, review, persistence, verification, and commit policies; the old seven-axis gate applies only to the old executor. Read [host compatibility](references/host-compatibility.md) when translating tools or locating shared skills.

## Required references

- [Routing map](references/routing-map.md) — ownership and allowed compositions
- [Model routing](references/model-routing.md) — subject-aware planning/builder/reviewer/verifier recommendations
- [Context profiles](references/context-profiles.md) — bounded backend/frontend attachments, not standalone skills
- [Routing scenarios](references/routing-scenarios.md) — positive, negative, collision, and safety cases
- [Adoption manifest](references/adoption-manifest.md) — inventory, sources, validation, rollback
- [Integrated validation](references/integrated-validation.md) — checks, repairs, limitations

## Hard stops and precedence

Apply this order; later steps do not override earlier ones:

1. **Explicit route:** honor the named skill, command, file, model, and constraints.
2. **Authorization:** external writes, destructive actions, commits, pushes, PRs, comments, messages, and tracker mutations require explicit authorization.
3. **Diagnosis/safety:** diagnose an unproven failure before proposing implementation. Do not invent evidence.
4. **Maturity:** idea, product requirements, architecture, epic/backlog, ordinary plan, complex plan, approved plan, active implementation, validation, review, or shipping.
5. **Domain:** general software, backend, frontend, issue/RCA, rules, process/reporting, structural search, or creative/media/platform. Attach at most one context profile (`backend` or `frontend`) when it narrows exploration. Profiles are orientation attachments, not standalone skills or priming reports.
6. **Verification/reporting:** the route is complete only after the selected workflow's own verification and reporting.

Also:

- If this is a subagent with a specific assignment, skip this router and do not invoke `using-superpowers`; follow that assignment.
- Do not invoke `using-superpowers` or this router recursively. Route once per material goal; re-route only when the goal materially changes.

## Route table

- Vague idea → Superpowers `brainstorming`.
- Settled product intent → `plan-create-prd`; unresolved architecture → `plan-architecture`.
- Epic decomposition → `piv-slice-epic` when the artifact is an epic slice; `plan-create-stories` when the artifact is a local story backlog.
- All implementation planning, ordinary or complex: Superpowers `writing-plans`; scale depth to risk.
- Explicit deprecated `piv-plan-implementation` request: announce deprecation and redirect once to `writing-plans`; do not recurse through this router.
- Approved Superpowers or legacy PIV implementation plan: selected executor under the T3/native policy above.
- Explicit inline execution, or unavailable subagent execution after the user chooses the fallback → Superpowers `executing-plans`. Never switch silently.
- Unproven issue: Superpowers `systematic-debugging` for in-session diagnosis; `investigate-issue` when the goal is a durable local RCA. Do not run both for the same goal.
- Small, approved, tightly coupled RCA: `implement-issue`; large or risky RCA: `writing-plans`, then approved execution under the T3/native policy above.
- Rule/config drift → `rules-check-drift`; opportunity scan → `opportunity-scan`; second-brain audit → `second-brain-audit`.
- Direct generation: matching existing domain skill. Substantial creative-system implementation: `writing-plans`, then approved selected execution plus exactly one matching domain skill.
- Execution evidence → `system-execution-report`; non-trivial feature process learning → `system-evolution-review`.
- Structural syntax search → `ast-grep`; use `rg` for simple text search.
- Local-only PR preparation → `prepare-pr`. Superpowers `finishing-a-development-branch` only when the user explicitly wants that shipping workflow and has authorized remote mutation.

The route is complete only after the selected workflow's own verification and reporting. Do not select dropped or duplicate process skills.

For implementation planning at every risk/complexity level, use `writing-plans` and scale evidence, dependencies, detail, rollback considerations, and validation to the work. Do not select `piv-plan-implementation` as a separate default tier. Preserve product, architecture, decomposition, and diagnosis boundaries.

After the process workflow is selected, classify the assigned planning or execution subject and complexity. Refer to [model routing](references/model-routing.md) for role-specific recommendations. Explicit named model, provider, and skill choices still win. Direct domain skills remain owners for actual media generation. A model recommendation is not a tool-capability, billing, or authentication claim.

## Dynamic execution gate

Use `dynamic-plan-execution` only for an approved Superpowers or PIV implementation plan (including an approved plan for a substantial creative-system implementation composed with one matching domain skill) or a qualifying large/risky RCA after it has an approved execution plan. It must preserve the plan's task order, validation evidence, deviation ledger, review scope, and explicit commit policy. The seven-axis configuration applies only to the old `dynamic-plan-execution`; T3 and explicit native V2 use their own gates. If selected T3 mechanics fail preflight, stop and report the blocker; no silent inline fallback. No Fast model, parallel implementers against one working tree, silent fallback, or unauthorized commit is allowed.

## Output

State the selected route, attached profile/domain skill if any, authorization boundary, recommended role model routes when the selected workflow uses models, and the verification/reporting handoff. If material ambiguity changes the route, ask one focused question rather than starting multiple workflows.
