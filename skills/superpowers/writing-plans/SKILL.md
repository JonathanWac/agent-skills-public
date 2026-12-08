---
name: writing-plans
description: Use when you have a spec or requirements for a multi-step task, before touching code
---

# Writing Plans

## Overview

Write implementation plans for an engineer who has not seen this codebase or this spec. Assume they write idiomatic code in the project's language once they know the exact interface and the exact test, and that they will make a reasonable choice wherever the plan leaves one open. What they cannot know is what you decided: which files, which names and signatures, which values from the spec, which tests prove each task. Document those. Give them the whole plan as bite-sized tasks. DRY. YAGNI. TDD. Frequent commits.

**Announce at start:** "I'm using the writing-plans skill to create the implementation plan."

**Context:** If working in an isolated worktree, it should have been created via the `superpowers:using-git-worktrees` skill at execution time.

**Save plans to:** `docs/superpowers/plans/YYYY-MM-DD-<feature-name>.md`
- (User preferences for plan location override this default)

## Scope Check

If the spec covers multiple independent subsystems, it should have been broken into sub-project specs during brainstorming. If it wasn't, suggest breaking this into separate plans — one per subsystem. Each plan should produce working, testable software on its own.

## Proportional planning depth (local adaptation)

Use this same procedure for implementation work at every risk level. Ordinary work needs bounded context, exact files/interfaces, acceptance criteria and executable checks. Complex, cross-system, high-risk, ticketed, unclear-pattern or expensive-to-reverse work additionally needs named integration seams, evidence-backed unknowns, ordering/dependencies, migrations or rollback where relevant, failure cases and risk-based validation. Research relevant code and direct dependency seams; preserve inherited product/architecture decisions and stop for material gaps. Risk changes depth, not planner ownership; do not invoke a second heavyweight planner or mandatory template.

## File Structure

Before defining tasks, map out which files will be created or modified and what each one is responsible for. This is where decomposition decisions get locked in.

- Design units with clear boundaries and well-defined interfaces. Each file should have one clear responsibility.
- You reason best about code you can hold in context at once, and your edits are more reliable when files are focused. Prefer smaller, focused files over large ones that do too much.
- Files that change together should live together. Split by responsibility, not by technical layer.
- In existing codebases, follow established patterns. If the codebase uses large files, don't unilaterally restructure - but if a file you're modifying has grown unwieldy, including a split in the plan is reasonable.

This structure informs the task decomposition. Each task should produce self-contained changes that make sense independently.

## Task Right-Sizing

A task is the smallest unit that carries its own test cycle and is worth a
fresh reviewer's gate. When drawing task boundaries: fold setup,
configuration, scaffolding, and documentation steps into the task whose
deliverable needs them; split only where a reviewer could meaningfully
reject one task while approving its neighbor. Each task ends with an
independently testable deliverable.

## Step Granularity

**Each step is one action with a checkable result:**
- "Write the failing test" - step
- "Run it to make sure it fails" - step
- "Implement the minimal code to make the test pass" - step
- "Run the tests and make sure they pass" - step
- "Commit" - step

## Plan Document Header

**Every plan MUST start with this header:**

```markdown
# [Feature Name] Implementation Plan

> **For agentic workers:** Follow the selected executor after plan approval. Prefer `agent-team-t3` when working T3 cross-provider delegation is available (`dynamic-plan-execution-t3` remains available when explicitly requested); otherwise use the user's chosen native executor (`subagent-driven-development` or `executing-plans`). Do not layer executors. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** [One sentence describing what this builds]

**Architecture:** [2-3 sentences about approach]

**Tech Stack:** [Key technologies/libraries]

**Spec:** [path to the spec/design doc this plan implements — the plan
argues from the spec, so the spec travels with it; executors read both]

## Global Constraints

[The spec's project-wide requirements — version floors, dependency limits,
naming and copy rules, platform requirements — one line each, with exact
values copied verbatim from the spec. Every task's requirements implicitly
include this section.]

## Review Focus

[The five input classes or failure modes the spec implies but no task's
tests exercise that are most likely to bite a person using this software
— one line each, naming the input or condition and the behavior a
reasonable person would expect, most likely first. The spec is a vision
document: it says what the software must do, not everything it will
meet, and its silence on an input is not permission for that input to
break the program. Write the list here, once, with the spec in front of
you. Then, for each line, add the test that pins it to the task that
owns the code, in that task's own step style.]

## Verification Plan

[Check for `.agents/skills/verify-app/SKILL.md`. If it is present and
the `verify-app-setup` skill is available, first run its
`check-verify-app.py <repo> --json` and read `status`. On `CURRENT` or
`OUTDATED`, read the file by path and follow its commands, surfaces,
fixtures and cleanup; for `OUTDATED`, note the schema lag and `breaking`
value here. If the validator is unavailable or cannot run, use the file
and state here that it was not validated. If the file is absent
(`MISSING`) or `INVALID`, don't follow it; ground this in
`docs/agent/verification-map.md` and the repo's manifests and CI.]

- **Level 0 (Unit — always required):** [exact automated test, lint,
  typecheck and build commands, with passing output; if the repo has
  none, a `Gap:` naming the check to add, never an invented command]
- **Live behavioral checks:** [`V1`, `V2`, … each with action, expected
  result and the lowest viable level:
  **Level 1 (CLI)**,
  **Level 2 (Browser — localhost UI)** or
  **Level 3 (Native Desktop UI — computer use)**.
  L1/L2 checks must exercise the changed flow end-to-end and observe the
  real outcome — never treat a disabled/missing-runtime fallback as proof
  of a live feature, and never downgrade a localhost UI route to Level 3
  because a verify fixture or local sidecar is unprovisioned (treat that
  as an L2 fixture gap).
  Level 3 also states `reasonCategory` (`no-localhost-renderer`,
  `os-level-ui`, `native-shell-only` or `external-auth-or-hardware`) +
  `browserNotViableReason`. Write `None` when L0 alone suffices.]

---
```

## Task Structure

````markdown
### Task N: [Component Name]

**Files:**
- Create: `exact/path/to/file.py`
- Modify: `exact/path/to/existing.py:123-145`
- Test: `tests/exact/path/to/test.py`

**Interfaces:**
- Consumes: [what this task uses from earlier tasks — exact signatures]
- Produces: [what later tasks rely on — exact function names, parameter
  and return types. A task's implementer sees only their own task; this
  block is how they learn the names and types neighboring tasks use.]

- [ ] **Step 1: Write the failing test**

```python
def test_specific_behavior():
    result = function(input)
    assert result == expected
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/path/test.py::test_name -v`
Expected: FAIL with "function not defined"

- [ ] **Step 3: Implement `function(input: InputType) -> ResultType` in `exact/path/to/file.py`**

One line on the approach when the signature and the test leave a choice
(which library call, which data structure); a code block only for an
algorithm they do not determine.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/path/test.py::test_name -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add tests/path/test.py src/path/file.py
git commit -m "feat: add specific feature"
```
````

## What a Step Contains

A step is done when the implementer can write exactly one reasonable thing
from it. That is the whole requirement: unambiguous, not complete. Each kind
of step carries what makes it unambiguous and nothing more:

- **A test step:** the test's name and its assertions, as code, with the
  spec's exact values in them.
- **A code step:** the exact signature (name, parameters, return type), the
  file it lives in, and the specific values the spec pins. The implementer
  writes the body. A body appears only for an algorithm the signature and
  tests do not determine, or for exact copy the spec fixes.
- **A verification step:** the command to run and the output that means it
  passed.
- **A reference to another task:** that task's Interfaces block says what
  to use; the plan does not repeat that task's code.

A plan is the set of decisions the implementer cannot make alone. A plan
longer than the code it describes has written the code instead. Lines that
decide nothing ("TBD", "handle edge cases", "add appropriate validation",
"write tests for the above", a type or function no task defines) are the
opposite failure, and the self-review catches both.

## Self-Review

After writing the complete plan, look at the spec with fresh eyes and check the plan against it. This is a checklist you run yourself — not a subagent dispatch.

**1. Spec coverage:** Skim each section/requirement in the spec. Can you point to a task that implements it? List any gaps.

**2. Step scan:** Every step must let the implementer write exactly one reasonable thing, and no step may carry more than that: a line that decides nothing is a gap, a function body the signature and tests already determine is a transcript. Fix both.

**3. Type consistency:** Do the types, method signatures, and property names you used in later tasks match what you defined in earlier tasks? A function called `clearLayers()` in Task 3 but `clearFullLayers()` in Task 7 is a bug.

**4. Review Focus:** For each input class or failure mode the spec implies, is there a task whose tests exercise it? The five uncovered ones most likely to bite a person go in the Review Focus section, and each line there gets its test added to the owning task. An empty section means you checked and found none, not that you skipped the check.

**5. Proportion:** Compare the plan's length to the spec's. A plan several times longer than the spec it implements is a transcript of the program, not a plan. If code blocks are most of the document, replace bodies with signatures, test names and assertions, and check that each step is still unambiguous.

**6. Verification coverage:** Does the Verification Plan give exact L0 commands (or the `Gap:`), and an L1–L3 check for each behavior L0 cannot prove? Ground them in `.agents/skills/verify-app/SKILL.md` when it is present and not `INVALID`.

If you find issues, fix them inline. No need to re-review — just fix and move on. If you find a spec requirement with no task, add the task.

## Execution Handoff

After saving and self-reviewing the plan, link it for user review. Confirm it captures the intended work and obtain approval before implementation, reusing valid approval already supplied. Preserve an explicit supported execution choice. Otherwise prefer `agent-team-t3` when working T3 cross-provider delegation tools are available (`dynamic-plan-execution-t3` remains available when explicitly requested); outside T3 use the user's chosen native executor (`subagent-driven-development` or `executing-plans`). The selected executor owns configuration, review, persistence, verification and commit policy; never layer two executors on the same run. Missing selected-executor mechanics stops with a blocker; inline execution requires the user's separate choice.

This is a narrow local adaptation of the shared obra/superpowers 7.0.2 skill at commit `22f0b463e7a5e579904dd6211a520321035526f7`: proportional planning depth, shared execution handoff, and the L0–L3 Verification Plan header block with its Self-Review check. Original source/version/commit/hash baseline remains in `skills/superpowers/upstream.json`. The planning procedure/template remains upstream-derived; selected executor/user commit policy overrides illustrative commit steps.
