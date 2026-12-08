---
name: workflow-router
description: Route a material user goal to one appropriate workflow skill and optional context profile after using-superpowers.
---

# Workflow Router

For material planning, debugging, implementation, or git/review work, select the route once after considering applicable skills. When available, Superpowers `using-superpowers` supplies general skill-use guidance; this router selects the single owning workflow without acting as a second procedure manual.

For approved-plan execution, honor an explicit supported executor first. Otherwise prefer `agent-team-t3` when working T3 cross-provider delegation tools are exposed (`dynamic-plan-execution-t3` remains available when explicitly requested); outside T3, use the user's chosen native executor (`subagent-driven-development` or `executing-plans`). Never layer two executors on the same run or silently switch executors.

## References

- [Context profiles](references/context-profiles.md) — bounded `backend` / `frontend` orientation attachments, not standalone skills
- [Host compatibility](references/host-compatibility.md) — cross-host tool mapping and T3 delegation boundaries

## Hard stops and precedence

Apply in order; later rules do not override earlier ones:

1. **Explicit route:** honor the user's explicitly named skill, file, model, and constraints.
2. **Authorization:** external writes, destructive actions, commits, pushes, PRs, comments, messages, and tracker mutations require explicit authorization.
3. **Diagnosis/safety:** diagnose an unproven failure before proposing implementation. Do not invent evidence.
4. **Single owning workflow:** pick one primary workflow per material goal; attach at most one bounded context profile (`backend` or `frontend`) when it narrows exploration.
5. **Verification/reporting:** the route is complete only after the selected workflow's own verification and reporting.

Also:
- If this is a subagent with a specific assignment, skip this router and do not invoke `using-superpowers`; follow that assignment.
- Do not invoke `using-superpowers` or this router recursively. Route once per material goal; re-route only when the goal materially changes.

## Route table

| Goal | Primary workflow | Notes |
| --- | --- | --- |
| Vague idea or unsettled design | `brainstorming` | Settle intent and design before planning |
| Implementation planning (any risk level) | `writing-plans` | Scale depth, seams, rollback, and validation to risk |
| Approved implementation plan (in T3 — default) | `agent-team-t3` | Product Owner proxy + adaptive sizing (`solo-se` mid-tier SE + fresh cross-harness reviewer for cohesive plans, `full-team` parallel Git-worktree waves for large multi-module builds, or `inline-po` escape hatch for tiny plans) backed by `t3-team-board` MCP; missing T3 mechanics stops rather than falling back silently |
| Explicit `/dynamic-plan-execution-t3` (in T3) | `dynamic-plan-execution-t3` | Single-writer milestone executor with durable `metrics.json`/evidence artifacts and optional Observe/Guided modes when explicitly requested |
| Approved implementation plan (outside T3) | `subagent-driven-development` or `executing-plans` | Honor explicit choice; inline execution requires the user's choice |
| Unproven bug, test failure, or unexpected behavior | `systematic-debugging` | Diagnose root cause before proposing fixes |
| Incoming code review feedback | `receiving-code-review` | Technical verification before implementing suggestions |
| Completed work needing code review | `requesting-code-review` | Dispatch independent review before merge |
| Organize uncommitted changes into logical commits | `group-pending-commits` | Propose split plan first; commit only after explicit approval |
| Integrate/ship a completed development branch | `finishing-a-development-branch` | Only when explicitly requested and authorized |
| Independent high-intelligence second opinion | `intelligent-critique` | Read-only fresh critic subagent |
| Pause or transfer chat context to a fresh session | `handoff-session` | Read-only, chat-only copy-paste prompt |
| Create or refine a skill | `writing-skills` | Follow TDD-for-skills workflow |
| Create, migrate, or upgrade a repo's verification skill | `verify-app-setup` | Scaffolds or upgrades `.agents/skills/verify-app/SKILL.md` with schema version check |
| Run project-specific L0–L3 app verification | `.agents/skills/verify-app/SKILL.md` | When present, first run `verify-app-setup`'s `check-verify-app.py <repo> --json` if available and inspect `status`. `CURRENT`/`OUTDATED`: use the file; validator unavailable or cannot run: note it as unvalidated and you may use the file. If absent, `MISSING` or `INVALID`, use `docs/agent/verification-map.md` or the repo's own checks. Read by path (all harnesses); pair with `verification-before-completion` |
| Specialized domain work | Matching domain skill | Domain skill owns execution; do not layer generic process |

## Output

State the selected workflow, any attached context profile, the authorization boundary, and the verification/reporting handoff. If material ambiguity changes the route, ask one focused question rather than starting multiple workflows.
