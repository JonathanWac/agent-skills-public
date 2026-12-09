# Host Compatibility

Use real current-host tools rather than assuming another harness's tool names or plugins are present.

## Tool Mapping Across Harnesses

- **Question cards:** Cursor `AskQuestion`, Claude Code `AskUserQuestion`, Antigravity `ask_question`, Codex `request_user_input_async` / `request_user_input`, and `t3-code` MCP `ask_user_question` serve as the structured question card path. For `dynamic-plan-execution-t3`, follow [question-ui.md](../../t3-orchestration/dynamic-plan-execution-t3/references/question-ui.md) and do not fall through to a chat quiz while a supported card tool exists.
- **Planning & task tracking:** `CreatePlan` maps to the host's supported plan workflow or a local plan artifact; `TodoWrite` maps to the host's progress/checklist tool or durable task records.
- **File / browser opening:** Map host-specific open tools (such as `cursor-app-control/open_resource` or T3 `preview_*`) to the active host's real equivalent. If an integration is unavailable, state the missing dependency rather than claiming an equivalent ran.
- **MCP & credentials:** MCP server registrations and credentials are host configuration and are never supplied by skill files.

## Delegation & Provider Boundaries

- **Native subagents:** Do not pass provider-specific model or agent-profile identifiers (e.g., Cursor model IDs) to another harness's native subagent API.
- **T3 cross-provider delegation:** T3 delegation is a separate provider-aware boundary (`delegate_task` + `orchestrator_capabilities`). Resolve `{providerInstanceId, model, options}` from live capabilities; Cursor IDs may be sent only to a live Cursor target through T3, never to native Codex or Claude APIs. Missing required mechanics stops the selected route with a blocker rather than silently falling back inline.

## Shared Skill Discovery

- Shared skills live under the user's configured shared skills root (commonly `~/.agents/skills`) and are discovered across harnesses (Codex, Cursor, Claude Code, Antigravity, T3 Code).
- When an upstream Superpowers instruction writes `superpowers:<skill-name>`, resolve it to the discovered standalone `<skill-name>` in the shared library; a native plugin namespace is not required.
- Standalone skill files do not install plugin lifecycle hooks; user/workspace instructions (`AGENTS.md`, `CLAUDE.md`, etc.) govern bootstrap routing.
