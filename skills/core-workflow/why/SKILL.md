---
name: why
description: Use only when explicitly invoked via /why to investigate design rationale, regressions, or historical decisions from git history, PRs, and project records. Use /how for current runtime behavior.
disable-model-invocation: true
---

# Why

Answer from the historical record, not by guessing from current code alone:

1. Inspect the commits (`git log`, `git blame`, `git show`), PR discussions, issues, ADRs, and comments that introduced the target and each meaningful later change.
2. Cite what the authors actually wrote (commit SHAs, PR/issue references, or quotes).
3. Clearly separate **record** (verified facts) from **inference** (your own reasoning).
4. Explicitly state what the record does not answer instead of inventing rationale.
