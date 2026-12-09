---
name: diagnosing-bugs
description: Use when encountering any bug, test failure, unexpected behavior, or performance regression, before proposing fixes. Builds a tight repro loop, isolates root cause, and verifies the fix with a regression test.
---

# Diagnosing Bugs

No fixes without root-cause evidence first. Skip phases only when explicitly justified.

If the repo has a `GLOSSARY.md` or ADRs in the affected area, skim them first for mental models and prior constraints.

## Redact Secrets

Whenever you show commands, outputs, or captured artifacts, redact every secret (`<REDACTED>`). Pass credentials via environment variables rather than inline commands, and quote only the lines that carry signal.

## Phase 1: Build a Tight Feedback Loop

Everything else is mechanical once you have a **tight, red-capable command** that fails on this exact bug and passes once fixed. Spend disproportionate effort here before theorising.

Check recent changes (`git diff`, recent commits, config/dependency shifts) and construct a loop using the fastest viable seam:

1. Failing unit, integration, or e2e test
2. HTTP / `curl` script against a local server
3. CLI invocation with a fixture input diffing stdout
4. Headless browser script asserting on DOM, console, or network
5. Replay of a captured trace, payload, or event log in isolation
6. Throwaway minimal harness calling the affected path directly
7. Property / fuzz loop over many inputs (for intermittent wrong outputs)
8. Automated `git bisect run` harness (when a known-good commit exists)
9. Differential loop comparing old vs. new behavior or two configs

**Tighten the loop:** make it fast (seconds, not minutes), sharp (asserts the exact user symptom, not just "didn't crash"), and deterministic (pin time, seed RNG, isolate temp paths).

**Non-deterministic bugs:** raise the reproduction rate first (loop 100x, parallelize, stress timing windows). A 50% flake is debuggable; a 1% flake is not.

**If you genuinely cannot build a loop:** stop, list what you tried, and ask the user for environment access, a redacted captured artifact, or permission to add temporary instrumentation. Do not guess without a loop.

**Gate:** Do not enter Phase 2 until you have run one concrete command at least once and observed the exact failure.

## Phase 2: Reproduce & Minimise

1. Confirm the loop reproduces the **user's exact symptom**, not a nearby unrelated error.
2. Shrink the repro to the smallest scenario that still fails—cut inputs, callers, config, and steps one at a time, re-running after each cut until every remaining element is load-bearing.

A minimal repro shrinks the hypothesis space and becomes a clean regression test.

## Phase 3: Hypothesise

Generate **3–5 ranked, falsifiable hypotheses** before testing any of them (single-hypothesis debugging anchors on the first plausible guess).

> Format: *"If `<X>` is the cause, then `<changing Y>` will make the symptom disappear / `<changing Z>` will worsen it."*

Discard any hypothesis that makes no testable prediction. Show the ranked list to the user—domain knowledge often re-ranks instantly—but proceed without blocking if they are away.

## Phase 4: Instrument & Isolate

Test one hypothesis and change one variable at a time:

1. **Multi-component systems:** instrument each boundary (data entering/exiting, env/config propagation, state at each layer) in one pass to locate which component fails, then trace backward through the call stack to where the bad value originates.
2. **Tool preference:** debugger / REPL breakpoint first, then targeted boundary logs. Never "log everything and grep".
3. **Tag every temporary debug log** with a unique prefix such as `[DEBUG-a4f2]` so cleanup is a single grep.
4. **Performance regressions:** measure before fixing—establish a repeatable timing baseline (`performance.now()`, profiler, CPU/heap trace, query plan), then bisect.

## Phase 5: Fix & Regression Test

Fix the root cause, not the symptom. Make one focused change—no bundled refactors.

Check whether a **correct seam** exists where a test exercises the real bug pattern as callers hit it:
- **If a correct seam exists:**
  1. Turn the minimised repro into a failing test at that seam and watch it fail.
  2. Apply the minimal root-cause fix and watch the test pass.
  3. Re-run the Phase 1 loop against the original (un-minimised) scenario.
- **If no correct seam exists:** explicitly report the missing seam as an architectural finding rather than writing a brittle test that gives false confidence.

### 3-Strike Architecture Circuit Breaker

Count fix attempts. If **3 or more fixes fail**—or if each fix reveals new coupling or creates symptoms elsewhere—**STOP immediately**. Do not attempt Fix #4. Question the underlying architecture and discuss fundamentals with the user before making further edits.

## Phase 6: Cleanup

Before declaring fixed:
- [ ] Original un-minimised repro loop now passes
- [ ] Regression test passes (or missing seam is explicitly reported)
- [ ] All `[DEBUG-...]` instrumentation removed (verified via grep/search)
- [ ] Throwaway debug scripts/artifacts deleted
- [ ] Proven root cause stated clearly in the reply (and commit/PR message if committing)
