---
name: writing-plans
description: Use when turning an approved spec or multi-step requirement into a concise, verifiable implementation plan before touching code.
---

# Writing Plans

Write a lean, unambiguous implementation plan that a fresh engineer or agent team can execute without guessing your design decisions—and without drowning in boilerplate code transcripts.

**Save plans to:** `docs/agents/plans/YYYY-MM-DD-<slug>.md` *(plural `docs/agents/` for specs/plans, distinct from `docs/agent/verification-map.md`; user preferences override this default, and keep plans out of public repos that forbid local planning docs).*

## Proportional Depth

Match plan depth to risk:
- **Ordinary work:** bounded context, exact files, interfaces/signatures, concrete checks, and task order.
- **High-risk or cross-system work:** add explicit integration seams, evidence-backed unknowns, ordering/wave dependencies, migration/rollback notes, and failure cases.

If the spec spans genuinely independent subsystems, suggest splitting into separate plans so each delivers working, testable software on its own.

## Required Plan Header

Every plan starts with this header:

```markdown
# <Feature Name> Implementation Plan

> **For agentic workers:** Follow the selected executor after plan approval. Prefer `agent-team-t3` when T3 cross-provider delegation is available (`dynamic-plan-execution-t3` remains available when explicitly requested); outside T3 use the user's chosen native executor. Never layer two executors on the same run.

**Goal:** <One sentence describing what this builds>
**Architecture:** <2–3 sentences on structure and decomposition>
**Tech Stack:** <Key languages, frameworks, tools>
**Spec:** <Path to the approved spec file, if one exists>

## Global Constraints
- <Project-wide invariants, repo boundaries, naming/hygiene rules, version floors — one line each>

## Review Focus
- <Up to 5 failure modes or edge inputs the spec implies that could bite a real user — each pinned by a named test in the owning task>

## Execution Strategy
- **Recommended Mode:** `<solo-se | lead-builder | full-team>` — <1-line rationale based on coupling and independent tracks>
- **Foundation / Wave 0 (optional):** <Shared types, contracts, schemas, central registrations, or 1 golden exemplar to commit first before fanning out; write `None` if unnecessary>
- **Tracks / Work Packets:** <Group related tasks into cohesive 2–5 task execution slices (or continuous tracks) with `Depends On`, disjoint `Owned Paths`, suggested tier (`se-direct` | `cheap` | `mid`), and parallel `Local Check Policy` (`scoped-unit` | `syntax-only` | `deferred-to-merge`); write `Single cohesive track` for small plans>

## Verification Plan
- **Level 0 (Unit — always required):** <Exact automated test, typecheck, lint, or build commands + pass criteria; or a `Gap:` naming what to add>
- **Live behavioral checks:** <`V1`, `V2`, ... each with action, expected outcome, and lowest viable level: Level 1 (CLI), Level 2 (Browser — localhost UI), or Level 3 (Native Desktop UI — include `reasonCategory` + `browserNotViableReason`). Write `None` when L0 alone suffices.>
```

### Grounding the Verification Plan

1. Check for `.agents/skills/verify-app/SKILL.md`.
2. If present and `verify-app-setup`'s `check-verify-app.py` is available, run `check-verify-app.py <repo> --json` and inspect `status`.
   - `CURRENT` or `OUTDATED`: read `.agents/skills/verify-app/SKILL.md` by path and use its L0–L3 commands, fixtures, and cleanup rules (for `OUTDATED`, note schema lag and `breaking`).
   - Validator unavailable: still use the file and state it was not validated.
   - `MISSING` or `INVALID`: fall back to `docs/agent/verification-map.md` or the repo's real test/CI commands.
3. L1/L2 checks must exercise the changed flow end-to-end and observe the real outcome—never treat a disabled/missing-runtime fallback as proof of a live feature, and never downgrade a localhost UI route to L3 because a fixture is unprovisioned (treat that as an L2 fixture gap).

## Task Structure

Keep each task a clear, verifiable deliverable—and fold scaffolding and docs into the task whose deliverable needs them. Separate **task granularity** (logical checkpoints in the plan) from **execution batching** (cohesive 2–5 task slices or continuous tracks worth a builder turn and reviewer gate, declared in `## Execution Strategy`).

```markdown
### Task N: <Component or Deliverable Name>

**Files:**
- Create: `exact/path/to/file`
- Modify: `exact/path/to/existing`
- Test: `exact/path/to/test`

**Interfaces:**
- Consumes: <Exact signatures/artifacts from earlier tasks>
- Produces: <Exact signatures/contracts later tasks rely on>

**Wave / Dependencies:** <Independent or depends on Task X>

- [ ] **Step 1:** Write failing test `<test_name>` asserting `<exact expected behavior>`.
- [ ] **Step 2:** Run `<exact test command>` → confirm FAIL for the expected reason.
- [ ] **Step 3:** Implement `<exact function/contract>` in `<file>` (state approach choices; include code only when signatures + tests leave an algorithm or exact copy undetermined).
- [ ] **Step 4:** Run `<exact test command>` → confirm PASS.
- [ ] **Step 5:** Commit locally (if authorized by selected executor/user commit policy; never push unless explicitly requested).
```

### Keep Plans Lean

A plan records the decisions an implementer cannot make alone (files, names, signatures, pinned values, test assertions, wave boundaries). **Do not paste full implementation code blocks** when signatures and assertions already determine the code—a plan longer than the code it describes wastes context across every downstream agent. Avoid vague filler (`"handle edge cases"`, `"add appropriate tests"`).

## Self-Review Before Presenting

Before sharing the plan, verify yourself (no subagent needed):
1. **Spec coverage:** Every spec requirement maps to a task.
2. **Unambiguity & proportion:** Every step determines one clear outcome without turning into a code transcript.
3. **Consistency & Execution Topology:** File paths, symbol names, and signatures match across tasks; parallel tracks have non-overlapping `Owned Paths`, shared-file setup is pulled into Foundation / Wave 0, and each parallel track states its `Local Check Policy`.
4. **Review Focus:** Each listed failure mode is pinned by a test in its owning task.
5. **Verification coverage:** Exact L0 commands and real L1–L3 checks are grounded in `.agents/skills/verify-app/SKILL.md` (when present) or real repo commands.

Fix gaps inline before presenting.

## Execution Handoff

Link the saved plan for user review and obtain approval before implementation. Honor any explicit execution choice; otherwise prefer `agent-team-t3` in T3 (`dynamic-plan-execution-t3` when explicitly requested), or the user's chosen native executor outside T3. Never layer two executors on the same run.
