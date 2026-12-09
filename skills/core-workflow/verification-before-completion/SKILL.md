---
name: verification-before-completion
description: Use before claiming work is complete, fixed, passing, or ready to commit/PR. Requires running fresh verification commands and confirming real output before making any success claim.
---

# Verification Before Completion

**Core principle:** Evidence before claims, always.

## The Iron Law

```text
NO COMPLETION CLAIMS WITHOUT FRESH VERIFICATION EVIDENCE
```

If you have not run the verification command after your latest edit and read its full output, you cannot claim it passes.

## The 5-Step Gate

Before making any status, fix, pass, or completion claim:

1. **IDENTIFY:** Which command(s) prove this claim?
   - If the repo has `.agents/skills/verify-app/SKILL.md`, consult it (and validate with `check-verify-app.py <repo> --json` if available) for the project's real L0–L3 checks, fixtures, and cleanup boundaries.
2. **RUN:** Execute the full command fresh after your final edit.
3. **READ:** Inspect the full output, exit code, and failure/skip counts.
4. **VERIFY:** Does the observed output actually confirm the claim?
   - If NO: report the exact failure or gap with evidence.
   - If YES: state the claim together with the observed evidence.
5. **ONLY THEN:** Make the completion claim, commit, or open a PR.

## What Counts as Proof

| Claim | Requires | Not Sufficient |
| :--- | :--- | :--- |
| Tests pass | Fresh test command output: 0 failures, exit 0 | Earlier run, "should pass", skipped tests |
| Build / typecheck / lint clean | Fresh tool output: exit 0, 0 errors | Linter passing as proxy for build |
| Bug fixed | Original symptom repro now passes + regression test verified red→green | Code edited and assumed fixed |
| Requirements met | Every requirement checked against actual diff & output | "Tests pass, so done" |
| Subagent work complete | Inspected git diff / status and verified checks independently | Trusting subagent self-report |
| Live CLI / UI behavior | Exercised the real changed flow end-to-end and observed the outcome | Disabled/missing-runtime fallback or compile-only check |

## Red Flags — Stop Immediately

Catch and reject these before sending your reply:
- Hedging words in place of running a check: `"should"`, `"probably"`, `"seems to"`, `"looks good"`.
- Premature celebration (`"Done!"`, `"Fixed!"`, `"All set!"`) before the final verification command ran.
- Citing output from *before* your last edit.
- Reporting a `PARTIAL`, `SKIPPED`, or unrun check as a pass.
