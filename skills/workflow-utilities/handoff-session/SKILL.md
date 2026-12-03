---
name: handoff-session
description: Use when the user wants to end, pause, or hand off the current chat to a fresh session, asks for a copy-pasteable context summary to continue work in a new window, or invokes handoff-session.
---

# Handoff Session

## Overview

Synthesize the current conversation into a detailed, self-contained handoff prompt so a fresh chat session can pick up seamlessly with zero prior history. Anchor the handoff on the **most recent work right before invocation**, tracing back only the prior context that explains how we reached the current state.

## Guardrails

- **Read-only and chat-only:** Do not edit, create, rename, or delete files, do not run shell commands or git operations, and do not spawn subagents or open new sessions.
- **Evidence-grounded:** Report only what is established in this conversation. Never fabricate file contents, command outputs, or verification states—explicitly label unverified hypotheses or assumptions.
- **Honor user focus:** If the user includes extra direction alongside invoking this skill (for example, narrowing the handoff to one topic or branch of work), center the handoff on that focus while still capturing its causal history.

## How to Synthesize

1. **Anchor on the latest work:** Identify the exact task, problem, or question actively being worked on right before the user invoked `handoff-session`.
2. **Trace causal history:** Walk backward through the chat and pull in all prior context needed to understand *why* we are at the current state—overarching goal, key decisions and their rationale, constraints or preferences stated by the user, and concrete findings.
3. **Preserve concrete details:** Retain exact file paths, symbol names, commands, config keys, error messages, and values discussed in the chat rather than vague summaries.
4. **Capture dead ends:** Explicitly list approaches already tried or ruled out (and why) so the next session does not repeat them.
5. **Prune noise:** Exclude unrelated tangents, superseded speculation, and conversational filler that have no bearing on continuing the current work.

## Output Format

Respond with minimal or no framing outside the fence so the user can copy-paste immediately. Wrap the entire handoff prompt in `~~~` tilde fences (use `~~~~` if the handoff content itself contains `~~~`).

Write the text inside the fence **directly as a ready-to-paste prompt addressed to the next assistant**, using the exact structure below:

```markdown
~~~
Continue the work below from a prior session. Start from the **Exact Next Step** once you have oriented yourself.

## Overarching Goal
<High-level purpose or objective we were trying to achieve that led to the current work.>

## Immediate Task
<The exact task, problem, or question actively being worked on right before this handoff.>

## Relevant Context & Path to Current State
- **How we got here:** <Concise causal arc connecting the overarching goal to the immediate task.>
- **Key decisions & constraints:** <User requirements, architectural/design choices made, and why.>
- **Key files, symbols & findings:** <Concrete file paths, functions/classes, commands, error messages, or discoveries inspected in the prior session.>
- **Tried or ruled out:** <Approaches attempted or rejected, with reasons, so they are not repeated.>

## Current State
- **Completed / verified:** <What is done and confirmed (noting branch/uncommitted work if discussed).>
- **In progress / open / blocked:** <What remains unfinished, unresolved, or waiting on input/approval.>

## Exact Next Step
<The concrete first action to take immediately in this new session, plus any open question that must be confirmed before proceeding.>
~~~
```

## Quality Check Before Responding

- Could an assistant with **zero prior chat history** execute the next step without re-asking settled questions or repeating failed attempts?
- Is the **most recent work** front and center rather than buried under an undifferentiated chronological log?
- Are concrete identifiers (paths, symbols, errors, constraints) preserved accurately, with verified facts separated from assumptions?
- Is the entire copy-paste block cleanly enclosed in matching tilde fences (`~~~` or `~~~~`)?
