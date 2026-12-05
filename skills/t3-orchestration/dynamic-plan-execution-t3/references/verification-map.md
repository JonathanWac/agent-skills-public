# Verification Map

A verification map records confirmed facts about how to launch (or reuse), reach, and observe a project for behavioral verification so later runs do not rediscover them or stall on unnecessary preflight.

It is the **fallback** store, for repositories without `.agents/skills/verify-app/SKILL.md` or whose `verify-app` is `INVALID`. Otherwise `verify-app` is the source and this map is neither created nor updated; see [source priority](review-and-verification.md#per-project-verification-source-priority--validation-behavior).

## Location

- Project: `docs/agent/verification-map.md`
- Projectless workspace: `work/verification-map.md`

## Rules

- **Writer:** orchestrator only, from confirmed preflight or verifier evidence. Builders, reviewers, and verifiers never edit the map.
- **Authorization:** approving a verification proposal covers creating or updating the named map path; skipping verification authorizes no write.
- **When read & preflight interaction:** read whenever building a verification proposal in fallback. A fresh, confirmed map with unchanged launch plumbing allows skipping pre-build preflight (`SKIPPED_MAP_FRESH`) unless native desktop computer use, external auth, or brittle third-party services apply.
- **Reuse healthy running servers:** always check the readiness signal/port before launching a new dev server so already-running instances are reused instead of failing with `EADDRINUSE`.
- **When updated:** after preflight returns `READY` or a verifier run confirms changed launch/observation facts. Update `Last confirmed` each time. Record `NOT_READY` blockers in run evidence, never as confirmed facts.
- **No secrets:** never store passwords, tokens, cookies, API keys, or personal data—name only the dedicated test identity and where an authorized human obtains credentials.
- `Simple` runs do not read or write the map.
- **Surface labels:** older maps label the two `Surface viability` lines with the former numbers 1 and 2. Read them as Level 2 (Browser) and Level 3 (Desktop), and relabel on the next authorized update.

## Template

```markdown
# Verification map: <project>

## Launch & Reuse
- Already-running check: <health URL, port probe, or command to reuse an active server>
- Cold launch command: <exact command(s), working directory, required env var names (no values), ports>

## Readiness signal
<log line, URL, health endpoint, or exit status proving the app is ready; typical wait>

## Base Surfaces (Plumbing Reachability)
- Home / health route: <route or CLI smoke command>

## Feature Surfaces
- UI routes: <route, what it shows>
- CLI commands: <command, expected output shape>

## Fixtures and test identity
<dedicated test account/profile name, seed/fixture commands, data boundaries; no credentials>

## Surface viability
- Browser-reachable, Level 2 (Browser): <URLs/routes confirmed working in the T3 browser>
- Desktop only, Level 3 (Desktop): <surface — reasonCategory, browserNotViableReason>

## Observation methods
<browser/desktop tool, screenshot locations, log paths, DB read-only queries>

## Cleanup
<reset/teardown commands and expected end state; leave reused user server running if reused>

## Last confirmed
<YYYY-MM-DD>, revision <commit SHA or plan slug/run id>
```
