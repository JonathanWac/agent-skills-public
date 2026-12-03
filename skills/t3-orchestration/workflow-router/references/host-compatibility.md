# Host compatibility

Maintain personal workflow content in `~/.agents/skills`.
Cursor slash commands are thin aliases to these files. Codex invokes the same
skills through its skill selector or explicit skill name. Do not copy these
skills into another discovery root or re-install them as another active plugin.

Use real current-host tools. Cursor `AskQuestion` maps to an available question
tool or a concise chat question. In T3, lock-form questions for
`dynamic-plan-execution-t3` use that host's question card (`AskQuestion`,
`AskUserQuestion`, `ask_question`, `request_user_input*`, or `ask_user_question`) per
`dynamic-plan-execution-t3/references/question-ui.md` as two-axis family then
intelligence questions (not an 8-row model menu); they do not fall through
to a chat option list while a card path exists. `CreatePlan` maps to a supported plan workflow or
a local plan artifact; `TodoWrite` maps to progress tools or durable task records.
In Codex, `cursor-app-control/open_resource` maps to the app's file/browser opening
tool. If an integration is unavailable, state the missing dependency rather than
claiming an equivalent was run. MCP server registrations and credentials are
host configuration, not supplied by moving skill files.

For subagent model and API translation, read
[Codex execution mechanics](../../dynamic-plan-execution/references/codex.md) in
Codex. This reference supplies mechanics only; reading it does not invoke dynamic
execution for a different workflow. Keep the selected workflow's own scope and
review rules. Do not pass Composer, Grok, Task, or Cursor agent-profile identifiers
to Codex. User-selected unavailable models need a new supported choice.

T3 delegation is a separate provider-aware API boundary. With working T3 cross-provider tools, prefer `dynamic-plan-execution-t3` for approved plans unless an explicit supported executor is selected. Resolve provider/model/options from live capabilities; Cursor IDs may be sent only to a selected Cursor target through T3, never to native Codex APIs. Examples are provider-specific catalog entries, not universal aliases. Outside T3 retain native execution and its adapter. Missing required mechanics stops the selected route; no silent inline fallback.

Superpowers skills are centrally installed in `~/.agents/skills`
alongside the personal workflows. Codex and Cursor discover that shared root;
Claude's user skills directory contains per-skill junctions to the same files,
and Antigravity's `~/.gemini/config/skills` is a directory junction to the same
shared root so both Antigravity and T3 Code's skill picker discover them.
Use this canonical source, including `using-superpowers/SKILL.md` and its host
references. Do not activate a second Superpowers plugin copy or edit a stale
plugin cache. Installation provenance is recorded in
`~/.agents/installations/superpowers.json`.
The shared router and dynamic executor retain the user's workflow overrides.
When an upstream instruction spells `superpowers:<skill-name>`, resolve it to
the discovered standalone `<skill-name>` in the shared library; a native plugin
namespace is not required for these files.
Standalone skills do not install plugin lifecycle hooks; the existing AGENTS
workflow-routing instruction remains the bootstrap for material goals.

`hf-cli` and `huggingface-best` are owned by the installed Cursor Hugging Face
plugin. Codex-only directory links expose those same upstream files without
adding a second Cursor discovery entry. The links are version-pinned; after a
Cursor plugin update, check their targets against the current installed package
before changing them. Do not edit the upstream cache as personal source.

The shared folder is local-machine discovery, not cloud synchronization.
Project asset directories named `.cursor` remain project dependencies and were
not renamed. Historical adoption and validation records describe earlier layouts.
