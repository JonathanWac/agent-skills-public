---
name: port-registry
description: Use when assigning, checking, registering, or troubleshooting localhost ports for local dev servers, frontend/backend app pairs, desktop services, or temporary UI mockups to prevent port collisions on this machine.
---

# Port Registry

Keep a machine-local registry of localhost TCP ports so coding agents, custom apps, and desktop tools do not collide on default ports (`3000`, `5173`, `8000`, `8080`).

All state lives in a **machine-local JSON file outside git** (never inside this skill or a project repository):
- **Windows:** `%LOCALAPPDATA%\port-registry\registry.json`
- **macOS:** `~/Library/Application Support/port-registry/registry.json`
- **Linux:** `${XDG_DATA_HOME:-~/.local/share}/port-registry/registry.json`
- **Override:** `PORT_REGISTRY_PATH` env var or `--registry <path>`

Run the stdlib Python CLI from this skill's directory (`<skill-dir>`):

```bash
python <skill-dir>/scripts/port_registry.py <command> [options]
```

## Entry Kinds & Default Ranges

| Kind | Purpose | Default Range | Lifecycle |
| :--- | :--- | :--- | :--- |
| `project` | Persistent ports for custom apps (`myapp`, `myapp.frontend`, `myapp.backend`) | `project`: `3100–3999`<br>`backend`: `8100–8999` *(for `backend`/`api`/`server`/`db`/`worker` roles)* | Persistent; `audit` flags deleted `project_path`s |
| `external` | Fixed-port desktop apps or local services (e.g., databases, local AI servers, tools) | Any explicit `--port` | Persistent; allowed to be already listening when registered |
| `temp` | Ephemeral UI mockups, scratch servers, one-off test runs | `temp`: `41000–41999` *(safely below OS `49152+` ephemeral/Hyper-V ranges)* | Auto-reaped on expiry (default `--ttl 24h`) or when `--pid` exits |

Before allocating any port, the CLI probes live OS sockets (`127.0.0.1`, `0.0.0.0`, `::1`, `::`) so it automatically skips ports occupied by unregistered apps or OS-excluded ranges.

## Core Workflows

### 1. Allocate Port(s) for a New or Existing Project
`alloc` is **idempotent** for named entries: re-running it for an already-registered project returns its existing port(s).

```bash
# Single service
python <skill-dir>/scripts/port_registry.py alloc myapp --path /path/to/repo --notes "Web app" --json

# Frontend + backend pair in one atomic call
python <skill-dir>/scripts/port_registry.py alloc myapp --roles frontend,backend --path /path/to/repo --json

# Specific free port
python <skill-dir>/scripts/port_registry.py alloc myapp.api --port 8120 --path /path/to/repo
```

After allocating project ports, write them into the project's config (`.env`, launch script, dev server config) so future runs reuse the same ports without guessing.

### 2. Lease a Temporary Port (UI Mockups / Prototypes)

```bash
# Unnamed throwaway lease (auto-named temp-<port>, default 24h TTL)
python <skill-dir>/scripts/port_registry.py alloc --temp --ttl 4h --notes "Landing page mockup" --json

# Named temp lease tied to a PID (auto-reaps when PID exits or TTL expires)
python <skill-dir>/scripts/port_registry.py alloc pricing-mockup --temp --ttl 2h --pid 12345 --port-only
```

### 3. Register a Desktop App or Already-Running Service
Use `register` (not `alloc`) for apps with fixed ports or services that are already listening:

```bash
python <skill-dir>/scripts/port_registry.py register ollama --port 11434 --kind external --notes "Local LLM API"
python <skill-dir>/scripts/port_registry.py register postgres --port 5432 --kind external --notes "Local PostgreSQL"
```

Use `--replace` to move an existing name to a new port or overwrite a stale port holder.

### 4. Inspect, Scan, and Troubleshoot Conflicts

```bash
# List registered ports with live OS listener status
python <skill-dir>/scripts/port_registry.py list --live

# Check whether a specific port or name is registered / listening
python <skill-dir>/scripts/port_registry.py check 8188
python <skill-dir>/scripts/port_registry.py check myapp.backend --json

# Discover active TCP listeners on this machine not yet in the registry
python <skill-dir>/scripts/port_registry.py scan --unregistered-only
```

### 5. Clean Up & Maintain

```bash
# Inspect expired temp leases, deleted project paths, and unregistered listeners
python <skill-dir>/scripts/port_registry.py audit

# Prune expired/dead temp leases (add --prune-missing-paths to drop deleted projects too)
python <skill-dir>/scripts/port_registry.py audit --prune

# Release one entry or all dotted roles of a project (myapp + myapp.*)
python <skill-dir>/scripts/port_registry.py release myapp --prefix

# View or customize port ranges
python <skill-dir>/scripts/port_registry.py config show
python <skill-dir>/scripts/port_registry.py config set-range temp 42000-42999
```

## Guardrails

| Mistake | Instead |
| :--- | :--- |
| Editing `SKILL.md` or committing `registry.json` to record ports | Keep state in the machine-local registry file managed by `port_registry.py`. |
| Hardcoding `3000`, `5173`, `8000`, or `8080` for a new app or mockup | Call `alloc` (or `alloc --temp`) first and wire the returned port into the app. |
| Killing an unknown process on `EADDRINUSE` | Run `check <port>` first; allocate a different free port unless the user asked to restart that service. |
| Using `alloc --port <N>` for an already-running desktop app | Use `register <name> --port <N> --kind external` so active listeners are recorded rather than rejected. |
