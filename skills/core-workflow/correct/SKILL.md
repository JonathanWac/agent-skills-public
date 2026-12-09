---
name: correct
description: Use only when explicitly invoked via /correct to mine recent history for mistakes agents keep repeating in a repo and make each mistake class impossible via architecture, types, lints, or tests.
disable-model-invocation: true
---

# Correct

When you keep correcting agents for the same mistakes in a repo, fix the repo so the next agent cannot repeat them.

Assume every future contributor sees only the files it opened, copies the nearest example, and takes the shortest path that compiles. Design the repo so a locally reasonable edit is globally right.

## 1. Find Mistake Classes

Inspect recent commits, reverts, review comments, agent instruction files, and workaround comments. Group recurring issues into classes. A class qualifies once it has happened **twice** (or when the user explicitly names a repeated mistake).

## 2. Fix at the Highest Level That Works

Rank solutions strictly from strongest to weakest:

1. **Architecture:** Give each piece of state one owner and each task one supported path. Hide internals so the wrong import fails. Replace hand-synced lists with one source of truth. Delete legacy patterns an agent would copy.
2. **Types, lint, or CI:** Make the bad state unrepresentable in types. Where bad code still compiles, add a lint or CI check whose error message names the exact file, type, or function to use instead.
3. **Behavior tests:** Add or tighten tests that fail when the behavior breaks (not tests coupled to internals).
4. **Docs / agent rules (last resort):** Only for genuine judgment calls—nothing fails mechanically when an agent skips prose.

## 3. Prove & Record

- Implement the highest-impact fixes (one focused commit per class if committing).
- **Prove every new check fails on a real past mistake** before trusting it, and run the same command locally and in CI.
- Keep a compact table in the repo's agent instruction file pairing each rule with what enforces it; drop prose rules once a mechanical check eliminates the class.

**Reply:** List each mistake class with its evidence, the enforcement level chosen, proof the check catches it, and why a higher level did not apply.
