---
name: how
description: Use only when explicitly invoked via /how to get a read-only architectural walkthrough of how a subsystem works, where logic lives, or which layer owns a responsibility. Use /why for historical motivation.
disable-model-invocation: true
---

# How

Explore the codebase read-only to answer "how does X work?" and ownership/layering questions.

If the scope is ambiguous, state your interpretation up front and explore—the user can redirect.

## Process

1. **Explore read-only:** Inspect the relevant entrypoints, call paths, data flow, and module ownership directly (or dispatch a single read-only research subagent when the subsystem is large to keep main-thread context clean). Do not edit files.
2. **Explain for a senior engineer:** Write a crisp, grounded mental model with real `file:line` citations so an engineer unfamiliar with this area understands how it works end-to-end and can start working in it confidently.
