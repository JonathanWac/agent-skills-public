---
name: brainstorming
description: Use when exploring an unsettled feature idea, multi-file change, or architectural design before planning. Skip for clear small edits, route bugs and failing tests to diagnosing-bugs first, and yield when the user explicitly invokes another workflow skill.
---

# Brainstorming

Turn an unsettled idea into a clear, verified design spec before writing a plan or code.

## When to Skip

- **Clear, small task** (single-file tweak, explicit mechanical edit): skip brainstorming and proceed directly.
- **Bugs or test failures:** route to `diagnosing-bugs` first to isolate root cause before designing a fix.
- **Explicit workflow skill invoked** (`/sharpen`, `/how`, `/why`, `/diagnosing-bugs`, `/improve-codebase-architecture`, etc.): let that skill own the turn.

## Process

### 1. Ground Yourself First

Before asking anything, inspect the relevant code, docs, configs, and recent git context until you can explain how the affected area works today and what this change will touch. On large or multi-subsystem codebases, you may fan out 2–4 cheap read-only scouts in parallel (each returning a compact summary with file paths, seams, and constraints) so your planning context stays lean. Never ask questions the repository already answers, and never reopen already-settled decisions.

### 2. Grill Until Every Branch Is Resolved

Walk down each unresolved branch of the design tree until no load-bearing ambiguity remains:

- Focus on **goal, constraints, non-goals, interfaces, edge cases, and failure modes**.
- Ask either one high-leverage question or a short numbered batch of tightly related questions per turn.
- Always state your **recommended answer** with a 1-line rationale so the user can accept quickly or redirect.
- If a question can be settled by reading code or running a quick read-only check, answer it yourself instead of asking.
- If the user has already supplied a detailed request, echo back your understanding concisely (what, who, why, what exists today, and any hidden constraint or cheaper path you spotted) and ask only what remains genuinely open.

### 3. Compare Approaches (When Choices Are Non-Obvious)

When more than one viable shape exists, present 2–3 concrete approaches with tradeoffs (complexity, seams, reversibility, maintenance cost) and give a clear recommendation. Wait for the user to confirm the direction before writing the spec.

### 4. Write the Local Spec

Once the design is settled, save a compact, high-signal spec to:

```text
docs/agents/specs/YYYY-MM-DD-<slug>.md
```

*(Honor any user-specified path override. Keep specs out of public repositories that forbid local planning docs.)*

Scale spec depth to risk. Every spec covers:

- **Problem & Goals / Non-Goals:** What this solves and what stays out of scope.
- **Design & Interfaces:** Core modules, data shapes, boundaries/seams, and key contracts.
- **Edge Cases & Failure Modes:** Important invariants, error handling, and rollback/migration notes where relevant.
- **Verification Criteria:** What concrete behavior proves the change works (tests, CLI/UI outcomes).

### 5. Confirm and Hand Off

Link the saved spec file for the user to review. Once they confirm it captures their intent (or if they already approved writing both spec and plan together), hand off directly to `writing-plans`. Do not start implementing before plan approval.
