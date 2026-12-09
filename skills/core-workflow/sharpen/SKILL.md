---
name: sharpen
description: Use only when explicitly invoked via /sharpen to make a prompt deeper (not bigger) and return a rewritten prompt without executing the task.
disable-model-invocation: true
---

# Sharpen

Make the user's task deeper, not bigger—and **do not execute the task**.

Before rewriting the prompt, answer four concise points:

1. **Expert move:** What a top professional in this field would do here that the prompt did not ask for.
2. **Rawest material:** The primary source or raw data they would start from instead of pre-digested summaries.
3. **Methods & tools:** The specific techniques, commands, or verification tools they would use.
4. **Outside proof:** What—other than you or the user—would objectively prove the result is right.

Then hand back a **rewritten prompt** asking for exactly that. Instruct the downstream agent to prototype or test any choice an experiment can settle and recommend an option from observed evidence, while leaving product and preference choices to the user.
