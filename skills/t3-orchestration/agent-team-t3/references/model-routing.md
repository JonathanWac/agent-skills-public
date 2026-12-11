# Model Routing & Harness Capability Matrix (`agent-team-t3`)

## 1. Core Philosophy & Hard Model Policy

High-tier models are primarily for **planning and architecture** (usually already completed in the PO thread). **Implementation defaults to Mid-tier and Low-tier models diversified across harnesses** so Anthropic and Gemini quotas stay healthy without sacrificing quality.

These rules are non-negotiable on every run:
- **Unconditionally forbidden:** Never use `gpt-*-astra` or `claude-fable-*` for any subagent.
- **Avoid / ignore:**
  - **Ignore `cursor/grok-4.7`:** It is less intelligent and more expensive than `cursor/grok-4.6`. Use `grok-4.6` instead.
  - **Avoid non-Neon Gemini models** (e.g., `gemini-4-carbon`) so Gemini quota is preserved strictly for `gemini-4-neon`.
- **High-tier models require explicit Launch Card opt-in:** Never dispatch `claude-opus-*`, `gpt-*-sol`, or `antigravity/gemini-4-neon` (very small usage limit) unless the user explicitly approves the High-Spend profile or names that model on the Launch Card / in chat.
- **Antigravity Claude overflow only:** `antigravity/claude-sonnet-5-5` and `antigravity/claude-opus-5-5` have a very small usage limit—treat them strictly as last-resort overflow when `claudeAgent` is out of quota, never as defaults.
- **Cursor fast mode:** Always set `options: { fastMode: false }` on Cursor (`providerInstanceId: "cursor"`) dispatches to avoid double-billing.
- **Live discovery first:** Always call `orchestrator_capabilities` once before proposing a roster. Optionally run `harness-usage` (if installed) to balance load toward harnesses with more headroom.
- **Optional installed model guide:** If the session's skill list includes a coding model-guide skill that covers a live provider, read its coding guidance while drafting the roster, using only the material it designates for coding work. It is advisory: it never changes these hard rules, an approved or user-named model, role eligibility, or the live IDs and options. If none is installed, continue without it.
- **OpenCode options:** On `providerInstanceId: "opencode"` the only option is `variant`. Its allowed values differ per model (some models have none), so copy a value from live discovery and do not assume `medium` or `max` exists. Never send `effort`, `ultracode`, `reasoningEffort`, `serviceTier`, `thought_level`, or `fastMode`. Use `orchestrator_capabilities` `search` for models the short list omits. The model restrictions above apply no matter which provider hosts the model.
- **No silent swaps:** If an approved model or provider is unavailable at dispatch time, report it and pause/escalate—never silently switch providers.

## 2. Harness Tier Ladder

| Harness (`providerInstanceId`) | Low Tier | Mid Tier | High Tier (Opt-In / Planning) | Quota & Usage Notes |
| --- | --- | --- | --- | --- |
| **Codex** (`codex`) | `gpt-6-luna` | `gpt-6.1-terra` | `gpt-6.2-sol` | Very close to same-tier Anthropic models. Actively use `gpt-6-luna` for simple AND normal-level tasks and `gpt-6.1-terra` for mid-tier SE, backend/general builds, integration, and reviews. |
| **Anthropic** (`claudeAgent`) | `claude-haiku-5-5` | `claude-sonnet-5-5` | `claude-opus-5-5` | Go-to for **UI design/implementation** and **very high-importance coding**. Pair with Codex/Cursor elsewhere to conserve Anthropic headroom. |
| **Cursor** (`cursor`, `fastMode: false`) | `composer-2.5` | `grok-4.6` | *(none)* | Great low/mid diversity & overflow pool. **Ignore `grok-4.7`** (worse and pricier than `grok-4.6`). |
| **Antigravity** (`antigravity`) | *(avoid)* | *(avoid)* | `gemini-4-neon` (`thought_level: "high"`) | **Highest-intelligence model overall**, but **very small usage limit**. Reserve for High-Spend opt-in SE or planning; avoid other Gemini models. Antigravity Claude (`sonnet-5-5`/`opus-5-5`) is tiny-quota emergency overflow only. |
| **OpenCode** (`opencode`) | `opencode-go/deepseek-v4.1-flash` (`variant: "t3:default"`) | `opencode-go/kimi-k3.1-pro` (`variant: "high"`) | *(none designated)* | Extra low/mid diversity pool that spares the other harnesses' quotas. DeepSeek routes can require a non-default hosting region in OpenCode privacy settings; report a region rejection as a provider failure. |

## 3. Specialization & Diversity Preferences

- **UI design / UI implementation & very high-importance coding:** Prefer **Anthropic** (`claudeAgent/claude-sonnet-5-5` for cohesive UI/complex logic; `claudeAgent/claude-haiku-5-5` for well-scoped UI tweaks/styles).
- **Normal-level coding, backend, tests, CLI, plumbing:** Actively route to **Codex** (`codex/gpt-6-luna` for simple & normal tasks; `codex/gpt-6.1-terra` for complex logic/mid-tier SE), **Cursor** (`cursor/composer-2.5` low, `cursor/grok-4.6` mid with `fastMode: false`), and **OpenCode** (`opencode-go/deepseek-v4.1-flash` low, `opencode-go/kimi-k3.1-pro` mid).
- **Review independence (fresh agent required; different provider preferred):** The hard requirement is a **fresh reviewer agent that did not write the code**. Prefer a *different* provider/model family than the builder/SE when quota allows (e.g., `codex/gpt-6.1-terra` reviewing `claudeAgent/claude-sonnet-5-5`, or `claudeAgent/claude-sonnet-5-5` / `cursor/grok-4.6` / `opencode/opencode-go/kimi-k3.1-pro` reviewing `codex/gpt-6.1-terra`). When AI usage is limited, using a fresh reviewer from the same provider or model family is normal and expected—never treat cross-provider review as a hard rule.

## 4. Two Cost Profiles (Launch Card Options)

| Role | Cost-Efficient Profile *(Default — Low + Mid only, zero High-tier)* | High-Spend / Thorough Profile *(Opt-In — Mid overall + optional High-tier SE)* |
| --- | --- | --- |
| **Senior Engineer** (`solo-se`, `lead-builder`, or `full-team`) | **Mid-tier:** `codex/gpt-6.1-terra` (general/backend) or `claudeAgent/claude-sonnet-5-5` (UI-heavy / high-importance) — or `cursor/grok-4.6` (`fastMode: false`) / `opencode/opencode-go/kimi-k3.1-pro` (`variant: "high"`) when Codex/Anthropic headroom is tight | **High-tier (explicit opt-in):** `antigravity/gemini-4-neon` (reserve tight quota), `claudeAgent/claude-opus-5-5`, or `codex/gpt-6.2-sol` — or keep Mid-tier SE with all-Mid workers |
| **Explorer** (read-only scouts) | `codex/gpt-6-luna` (`reasoningEffort: "low"`), `cursor/composer-2.5` (`fastMode: false`), or `opencode/opencode-go/deepseek-v4.1-flash` (`variant: "t3:default"`) | `codex/gpt-6-luna` or `cursor/composer-2.5` (`fastMode: false`) |
| **Builder — UI / Design / High-Importance** | `claudeAgent/claude-haiku-5-5` (well-scoped) or `claudeAgent/claude-sonnet-5-5` (complex UI/state) | `claudeAgent/claude-sonnet-5-5` |
| **Builder — General / Backend / Tests / `lead-builder` Serial Slices** | `codex/gpt-6-luna` (`reasoningEffort: "medium"`, simple & normal tasks) or `codex/gpt-6.1-terra` (complex); OpenCode equivalents `opencode/opencode-go/deepseek-v4.1-flash` (1–2 task serial slices & cleanup sweeps) or `opencode/opencode-go/kimi-k3.1-pro` (complex) | `codex/gpt-6.1-terra` (`reasoningEffort: "medium"`) |
| **Builder — Boilerplate / Overflow** | `cursor/composer-2.5` (`fastMode: false`) or `opencode/opencode-go/deepseek-v4.1-flash` | `cursor/grok-4.6` (`fastMode: false`) |
| **Wave Integrator** (`full-team` multi-builder waves only) | `codex/gpt-6.1-terra` (`reasoningEffort: "medium"`), `codex/gpt-6-luna`, or `opencode/opencode-go/kimi-k3.1-pro` | `codex/gpt-6.1-terra` (`reasoningEffort: "medium"`) |
| **Wave Reviewer** (fresh per wave/pass, read-only) | Mid-tier (different provider preferred when quota allows; same provider OK when tight): `codex/gpt-6.1-terra` (`reasoningEffort: "medium"`), `cursor/grok-4.6` (`fastMode: false`), `claudeAgent/claude-sonnet-5-5`, or `opencode/opencode-go/kimi-k3.1-pro` (`variant: "high"`) | Mid-tier (different provider preferred when quota allows; same provider OK when tight): `codex/gpt-6.1-terra` (`reasoningEffort: "high"`) or `claudeAgent/claude-sonnet-5-5` |
| **Verifier (L0–L2)** | `codex/gpt-6-luna` or `claudeAgent/claude-haiku-5-5` for L1 CLI / simple single-page L2; prefer Mid-tier (`claudeAgent/claude-sonnet-5-5` or `codex/gpt-6.1-terra`) for multi-state L2 browser + sidecar flows. `opencode/opencode-go/deepseek-v4.1-flash` is fine for L1 CLI; keep L2 browser checks on Anthropic or Codex until OpenCode browser tooling has been observed | `codex/gpt-6.1-terra` or `claudeAgent/claude-sonnet-5-5` |
| **Verifier (L3 native desktop)** | **Codex only** (`codex/gpt-6.1-terra` + separate JIT user approval) | **Codex only** (`codex/gpt-6.1-terra` + separate JIT user approval) |
| **Wave Observer** (async post-`reset-wave`, read-only) | Low-tier: `codex/gpt-6-luna` (`reasoningEffort: "low"`), `opencode/opencode-go/deepseek-v4.1-flash` (`variant: "t3:default"`), or `cursor/composer-2.5` (`fastMode: false`) | Low-tier: `codex/gpt-6-luna` (`reasoningEffort: "low"`) or `opencode/opencode-go/deepseek-v4.1-flash` |
| **Retro Synthesizer** (post-`complete-run`, PO-owned, read-only) | Mid-tier: `codex/gpt-6.1-terra` (`reasoningEffort: "medium"`), `claudeAgent/claude-sonnet-5-5`, `cursor/grok-4.6` (`fastMode: false`), or `opencode/opencode-go/kimi-k3.1-pro` (`variant: "high"`) | High-tier (explicit Launch Card opt-in): `claudeAgent/claude-opus-5-5`, `codex/gpt-6.2-sol`, or `antigravity/gemini-4-neon` (reserve tight quota) |

## 5. Verified Live T3 Harness Capability Matrix (Phase 0 Spike)

Verified live against T3 Code local stdio MCP registration (`t3_mcp_server_update`), nested `delegate_task(..., isolation: "worktree")`, and `t3_thread_send` (`queue` and `steer`). The `opencode` row comes from a narrower 2026-12-08 probe (note 4):

| Harness (`providerInstanceId`) | Local stdio MCP (`t3-team-board`) | MCP Tool Discovery Mode | Nested `delegate_task` + `worktree` | `t3_thread_send` (`queue` / `steer`) | Role Eligibility |
| --- | --- | --- | --- | --- | --- |
| `antigravity` | **Verified PASS** | Direct eager tool calls | **Verified PASS** (nested child worktree commit + completion wakeup) | **Verified PASS** (`steer` delivered mid-turn) | High-Spend opt-in SE (`gemini-4-neon`, tiny quota) |
| `claudeAgent` | **Verified PASS** | Direct eager tool calls | **Verified PASS** (worktree commit + wakeup) | **Verified PASS** (`steer` mid-turn + `queue` new turn) | UI/high-importance SE & Builders, Reviewers, L0–L2 Verifiers |
| `codex` | **Verified PASS** | **Deferred / Code Mode:** locate `team_*` via `tool_search` or `node_repl` (`t3-team-board`) | Supported (`canRunChildTask: true`) | Supported | General/backend SE & Builders, Integrators, Reviewers, L0–L3 Verifiers |
| `cursor` | **Verified PASS** | Direct eager tool calls | Supported (`canRunChildTask: true`) | Supported | Low/Mid Builders (`composer-2.5`/`grok-4.6`), overflow SE/Reviewers (always `fastMode: false`) |
| `opencode` | **Verified PASS (shared)** (real-run `team_roster`, `team_update_member`, `team_record_decision`, `team_backlog` mutations) | **Dynamic MCP namespace search** (`t3-code-*`, `t3u-*-t3-team-board`) | **Shared nested PASS** (same provider); `worktree` **Untested** | **Untested** | Low/Mid team roles are user-approved without a per-dispatch compatibility test; never L3 |

### Key Verified Operational Notes
1. **Codex deferred MCP tools:** Always include the `tool_search` / Code Mode discovery hint from `references/roles.md` in Codex child briefs so Codex immediately locates `t3-team-board` tools instead of assuming they are absent.
2. **Finished child `queue` warning:** Sending `t3_thread_send(mode: "queue")` to an already-finished child spawns a fresh ordinal task (`run:...:ordinal:2`). That is why `t3-team-board` blocks `contract-update` steers whenever the sibling builder's status is no longer `working`.
3. **Project-root Git requirement:** `delegate_task(..., isolation: "worktree")` runs inside the current T3 project's root folder and requires `.git` there.
4. **OpenCode verification scope:** Verified in `isolation: "shared"` across real multi-wave runs: `opencode-go/deepseek-v4.1-flash` and `opencode-go/kimi-k3.1-pro` discovered `t3-team-board` via MCP namespace search and executed real `team_roster`, `team_update_member`, `team_record_decision`, and `team_backlog` mutations cleanly (plus a prior nested shared-isolation same-provider probe). **Still untested:** `isolation: "worktree"`, `t3_thread_send` (`queue`/`steer`), cross-provider nested delegation, and `preview_*` browser verification. Treat a failure on an untested edge like any provider failure: record it, then use the approved fallback or escalate.
