"""Tests for the stdlib-only verify-app skill validator (check-verify-app.py)."""
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "check-verify-app.py"
SKILL_DIR = SCRIPT.parents[1]
spec = importlib.util.spec_from_file_location("check_verify_app", SCRIPT)
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)
check_verify_app = mod.check_verify_app
parse_semver = mod.parse_semver

RESULT_KEYS = {
    "status", "exitCode", "path", "foundVersion", "currentVersion",
    "breaking", "patchBehind", "upgradeHint", "errors",
}

VALID_SKILL = """\
---
name: verify-app
description: Use when verifying code changes, writing verification plans, or running L0-L3 checks against Demo App
metadata:
  schema_version: "1.1.1"
  generator: "verify-app-setup"
---

# Verify Demo App

Demo App is a CLI plus a web frontend. L0, L1 and L2 apply.

## Verification Levels

| Level | Status | Primary entrypoint |
| --- | --- | --- |
| L0 (Unit) | Required | pytest |
| L1 (CLI) | Applicable | demo CLI |
| L2 (Browser) | Applicable | localhost:3000 |
| L3 (Desktop Computer Use) | Not Applicable | web only |

## Launch, Reuse & Readiness

Reuse a healthy server on port 3000. Env var names: `DATABASE_URL`.

## Level Procedures

### Level 0: Unit & Deterministic Gate (Always Required)

```bash
pytest -q
```

Pass when exit code is 0.

### Level 1: CLI Verification

Run `demo --help` and expect usage text.

Use when: a change affects CLI output.

### Level 2: Browser Verification

Open http://localhost:3000 and close the tab afterwards.

Use when: a change is visible in the UI.

### Level 3: Native Desktop UI (Computer Use)

Not Applicable - web only, no native shell.

## Fixtures, Test Identity & Data Boundaries

Test profile `demo-tester`. Never touch user data.

## Observation & Cleanup

Logs in `logs/`. Leave reused servers running.

## Last Confirmed

- L0: 2026-01-15, main, confirmed - `pytest -q`
- L1: 2026-01-15, main, unconfirmed - `demo --help`
- L2: 2026-01-15, main, unconfirmed - localhost:3000
- L3: 2026-01-15, main, not applicable - web only
"""

L0_ROW = "| L0 (Unit) | Required | pytest |"
L0_BODY = "```bash\npytest -q\n```\n\nPass when exit code is 0."
L3_ROW = "| L3 (Desktop Computer Use) | Not Applicable | web only |"
L3_APPLICABLE_ROW = "| L3 (Desktop Computer Use) | Applicable | tray menu |"
L3_BODY = "Not Applicable - web only, no native shell."
LAUNCH_LINE = "Reuse a healthy server on port 3000."


def edit(old: str, new: str, text: str = VALID_SKILL) -> str:
    assert text.count(old) == 1, f"fixture anchor not unique: {old!r}"
    return text.replace(old, new)


def add_prose(extra: str) -> str:
    return edit(LAUNCH_LINE, f"{LAUNCH_LINE}\n\n{extra}\n")


def write_skill(root: Path, text: str = VALID_SKILL, *, encoding="utf-8", newline="\n") -> Path:
    path = root / ".agents" / "skills" / "verify-app" / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\n", newline).encode(encoding))
    return path


def check(tmp_path: Path, text: str, **kwargs) -> dict:
    return check_verify_app(write_skill(tmp_path, text), **kwargs)


def assert_current(result: dict) -> None:
    assert result["errors"] == []
    assert result["status"] == "CURRENT"
    assert result["exitCode"] == 0


def assert_invalid(result: dict, needle: str) -> None:
    assert result["status"] == "INVALID", result
    assert result["exitCode"] == 1
    assert any(needle.lower() in e.lower() for e in result["errors"]), result["errors"]


def test_public_constants():
    assert mod.CURRENT_SCHEMA_VERSION == "1.1.1"
    assert mod.VALID_DESKTOP_REASON_CATEGORIES == (
        "no-localhost-renderer", "os-level-ui", "native-shell-only", "external-auth-or-hardware",
    )
    assert mod.REQUIRED_H2_HEADINGS == (
        "Verification Levels", "Launch, Reuse & Readiness", "Level Procedures",
        "Fixtures, Test Identity & Data Boundaries", "Observation & Cleanup", "Last Confirmed",
    )
    assert mod.REQUIRED_H3_HEADINGS == (
        "Level 0: Unit & Deterministic Gate (Always Required)", "Level 1: CLI Verification",
        "Level 2: Browser Verification", "Level 3: Native Desktop UI (Computer Use)",
    )


def test_valid_current_skill_passes_from_file_and_repo_root(tmp_path):
    path = write_skill(tmp_path)
    for target in (path, tmp_path, str(tmp_path)):
        result = check_verify_app(target)
        assert_current(result)
        assert set(result) == RESULT_KEYS
        assert Path(result["path"]) == path
        assert result["foundVersion"] == result["currentVersion"] == "1.1.1"
        assert result["breaking"] is False
        assert result["patchBehind"] is False
        assert result["upgradeHint"] is None


def test_missing_file_returns_missing_exit_1(tmp_path):
    for target in (tmp_path / "nope", tmp_path, tmp_path / "SKILL.md"):
        result = check_verify_app(target)
        assert result["status"] == "MISSING"
        assert result["exitCode"] == 1
        assert result["foundVersion"] is None
        assert set(result) == RESULT_KEYS
        assert result["errors"]


def test_undecodable_file_is_invalid(tmp_path):
    path = write_skill(tmp_path)
    path.write_bytes(b"\xff\xfe\x00broken")
    assert_invalid(check_verify_app(path), "read")


def test_handles_utf8_bom_and_crlf_line_endings(tmp_path):
    for newline in ("\r\n", "\r"):
        write_skill(tmp_path, encoding="utf-8-sig", newline=newline)
        assert_current(check_verify_app(tmp_path))


@pytest.mark.parametrize(
    "text, needle",
    [
        (VALID_SKILL.split("---\n", 2)[2], "frontmatter"),
        (edit("---\n\n# Verify", "\n# Verify"), "frontmatter"),
        (edit("name: verify-app", "name: verify-thing"), "name"),
        (edit("description: Use when verifying", "description: Verifies by verifying"), "description"),
        (edit("description: Use when verifying", "summary: Use when verifying"), "description"),
        (edit("against Demo App", "against Demo App " + "x" * 1000), "1024"),
        (edit('  schema_version: "1.1.1"\n', ""), "schema_version"),
        (edit('  generator: "verify-app-setup"\n', ""), "generator"),
        (edit('generator: "verify-app-setup"', 'generator: "someone-else"'), "generator"),
        (edit("name: verify-app\n", "name: verify-app\nthis is not yaml\n"), "frontmatter"),
        (edit('schema_version: "1.1.1"', 'schema_version: "1.1.1'), "quote"),
        (edit("description: Use when verifying", "description: Use when: verifying"), "frontmatter"),
        (edit("name: verify-app\n", "name: verify-app\nname: verify-app\n"), "duplicate"),
    ],
)
def test_frontmatter_validation_rules(tmp_path, text, needle):
    assert_invalid(check(tmp_path, text), needle)


def test_frontmatter_accepts_quoted_values_and_extra_keys(tmp_path):
    text = edit("name: verify-app", "name: 'verify-app'\nallowed-tools:\n  - Bash")
    text = edit('schema_version: "1.1.1"', "schema_version: 1.1.1", text)
    assert_current(check(tmp_path, text))


def swap(first: str, second: str) -> str:
    """Exchange two heading lines in the valid fixture."""
    text = edit(f"{first}\n", "@@SWAP@@\n")
    text = edit(f"{second}\n", f"{first}\n", text)
    return edit("@@SWAP@@\n", f"{second}\n", text)


@pytest.mark.parametrize(
    "text, needle",
    [
        (edit("# Verify Demo App\n", "# Demo App\n"), "# Verify"),
        (edit("## Observation & Cleanup\n", ""), "Observation & Cleanup"),
        (edit("## Observation & Cleanup", "## Observation and Cleanup"), "Observation & Cleanup"),
        (swap("## Fixtures, Test Identity & Data Boundaries", "## Observation & Cleanup"), "order"),
        (edit("### Level 2: Browser Verification\n", ""), "Level 2: Browser Verification"),
        (swap("### Level 1: CLI Verification", "### Level 2: Browser Verification"), "order"),
        (
            edit("### Level 2: Browser Verification", "## Extra\n\n### Level 2: Browser Verification"),
            "Level 2: Browser Verification",
        ),
        (edit("Run `demo --help` and expect usage text.\n\nUse when: a change affects CLI output.\n", ""), "empty"),
        (VALID_SKILL + "\n## Last Confirmed\n", "duplicate"),
    ],
)
def test_required_h2_and_h3_headings_and_order(tmp_path, text, needle):
    assert_invalid(check(tmp_path, text), needle)


def test_extra_project_sections_are_allowed(tmp_path):
    assert_current(check(tmp_path, VALID_SKILL + "\n## Custom Recipes\n\nSeed with `demo seed`.\n"))


@pytest.mark.parametrize("fence", ["```", "~~~", "````"])
def test_ignores_headings_and_angle_brackets_inside_code_fences(tmp_path, fence):
    block = (
        f"{fence}bash\n## fake heading\n## Last Confirmed\n# TBD\n"
        "curl http://localhost:3000/<id> <exact command>\n"
        f"{fence}"
    )
    assert_current(check(tmp_path, add_prose(block)))


@pytest.mark.parametrize(
    "token",
    ["TBD", "TODO", "<exact command>", "<project>", "<YYYY-MM-DD>", "`<Project Name>`",
     "<commit SHA or branch>", "<command>"],
)
def test_unfilled_placeholders_outside_code_fences_fail(tmp_path, token):
    assert_invalid(check(tmp_path, add_prose(f"Run {token} here.")), "placeholder")


def test_unfilled_placeholder_in_frontmatter_fails(tmp_path):
    text = edit("against Demo App", "against <Project Name>")
    assert_invalid(check(tmp_path, text), "placeholder")


def test_route_parameters_and_html_are_not_placeholders(tmp_path):
    text = add_prose("GET `/api/items/<id>` returns 200.<br/> Latency < 5 s and > 0 s. See <https://example.com>.")
    assert_current(check(tmp_path, text))


def test_unclosed_code_fence_is_invalid(tmp_path):
    assert_invalid(check(tmp_path, VALID_SKILL + "\n```bash\nTBD\n"), "unclosed")


def baseline_missing(gap: str) -> str:
    text = edit(L0_ROW, "| L0 (Unit) | Required — Baseline Missing | none yet |")
    return edit(L0_BODY, f"No deterministic check exists yet.\n\n{gap}", text)


@pytest.mark.parametrize(
    "text, needle",
    [
        (edit(L0_ROW, "| L0 (Unit) | Not Applicable | none |"), "L0"),
        (edit(L0_ROW, "| L0 (Unit) |  | pytest |"), "L0"),
        (edit(L0_ROW + "\n", ""), "L0"),
        (edit(L0_BODY, ""), "empty"),
        (edit(L0_BODY, "```bash\n```"), "empty"),
        (edit(L0_BODY, "**Not Applicable** - docs only."), "L0"),
        (edit("main, confirmed - `pytest -q`", "main, not applicable"), "L0"),
        (baseline_missing(""), "Gap:"),
        (baseline_missing("Gap:"), "Gap:"),
        (edit("| L1 (CLI) | Applicable |", "| L1 (CLI) | Required — Baseline Missing |"), "L1"),
        (edit("| L2 (Browser) | Applicable |", "| L2 (Browser) | Maybe |"), "L2"),
    ],
)
def test_l0_rules_required_and_honest_baseline_missing(tmp_path, text, needle):
    assert_invalid(check(tmp_path, text), needle)


@pytest.mark.parametrize(
    "gap", ["Gap: add a markdown lint step first.", "- **Gap:** add a smoke test."]
)
def test_l0_baseline_missing_with_gap_is_accepted(tmp_path, gap):
    assert_current(check(tmp_path, baseline_missing(gap)))


L3_AUTHORIZED = "computerUseAuthorized: 2026-01-15 - user asked for computer use during verify-app-setup"


def l3_applicable(body: str, authorized: bool = True) -> str:
    extra = f"\n\n{L3_AUTHORIZED}" if authorized else ""
    return edit(L3_BODY, body + extra, edit(L3_ROW, L3_APPLICABLE_ROW))


@pytest.mark.parametrize("category", mod.VALID_DESKTOP_REASON_CATEGORIES)
def test_l3_desktop_accepts_each_valid_reason_category(tmp_path, category):
    body = (
        f"- reasonCategory: `{category}`\n"
        "- browserNotViableReason: The tray menu is drawn by the OS.\n"
    )
    assert_current(check(tmp_path, l3_applicable(body)))


GOOD_L3 = "reasonCategory: os-level-ui\nbrowserNotViableReason: Tray menu is OS drawn."


@pytest.mark.parametrize(
    "text, needle",
    [
        (l3_applicable("Click the tray icon."), "reasonCategory"),
        (l3_applicable("reasonCategory: tool-discovery\nbrowserNotViableReason: x y z"), "reasonCategory"),
        (l3_applicable("reasonCategory: os-level-ui"), "browserNotViableReason"),
        (l3_applicable("reasonCategory: os-level-ui\nbrowserNotViableReason:"), "browserNotViableReason"),
        (l3_applicable("browserNotViableReason: Tray menu."), "reasonCategory"),
        (l3_applicable(GOOD_L3 + "\n\nSecond surface:\nreasonCategory: os-level-ui"), "browserNotViableReason"),
        (l3_applicable(GOOD_L3 + "\n\nreasonCategory: convenience\nbrowserNotViableReason: easier"), "reasonCategory"),
        (edit(L3_ROW, L3_APPLICABLE_ROW), "reasonCategory"),
        (edit(L3_BODY, "Click the tray icon."), "reasonCategory"),
    ],
)
def test_l3_desktop_requires_valid_reason_category_and_reason(tmp_path, text, needle):
    assert_invalid(check(tmp_path, text), needle)


def test_l3_not_applicable_needs_no_reason_category(tmp_path):
    assert_current(check(tmp_path, VALID_SKILL))


@pytest.mark.parametrize("level", ["L0", "L1", "L2", "L3"])
def test_last_confirmed_requires_all_four_levels(tmp_path, level):
    head, tail = VALID_SKILL.split("## Last Confirmed")
    kept = "\n".join(l for l in tail.split("\n") if not l.startswith(f"- {level}:"))
    assert_invalid(check(tmp_path, head + "## Last Confirmed" + kept), f"Last Confirmed: missing {level}")


@pytest.mark.parametrize("state", ["confirmed", "unconfirmed", "not applicable", "FAILING baseline"])
def test_last_confirmed_accepts_known_states(tmp_path, state):
    text = edit("main, unconfirmed - `demo --help`", f"main, {state} - `demo --help`")
    assert_current(check(tmp_path, text))


def test_last_confirmed_rejects_unknown_state(tmp_path):
    text = edit("main, unconfirmed - `demo --help`", "main, looks fine - `demo --help`")
    assert_invalid(check(tmp_path, text), "L1")


@pytest.mark.parametrize(
    "safe",
    [
        "Requires `OPENAI_API_KEY`.",
        "DATABASE_URL (set in .env)",
        "API_KEY=<your-key>",
        "API_KEY=$OPENAI_API_KEY",
        "export API_KEY=\"${API_KEY}\"",
        "$env:API_KEY=$env:OPENAI_API_KEY",
        "password: <redacted>",
        "password: \"********\"",
        "Send an `Authorization: Bearer $TOKEN` header; Bearer authentication is required.",
        "`API_KEY`: required, set in .env",
        "token: required",
        "max_tokens=4096",
        "Run the task-runner-for-integration-suite2 script.",
    ],
)
def test_secret_detection_allows_env_var_names(tmp_path, safe):
    assert_current(check(tmp_path, add_prose(safe)))


# Fake literals are assembled at runtime so repository secret scanners stay quiet.
SECRETS = [
    "Bearer " + "eyJhbGciOiJIUzI1NiJ9.payload.sig",
    "sk-" + "1234567890abcdefghijklmnop",
    "ghp_" + "1234567890abcdefghijklmnop1234567890",
    "API_KEY=" + "supersecretvalue123",
    "API_KEY=" + "sk-live-1234567890abcdef",
    'password: "' + 'hunter2"',
    "password: " + "hunter2",
    '"client_secret": "' + 'abc123def456"',
    "STRIPE_KEY=" + "'live_value_123'",
]


@pytest.mark.parametrize("secret", SECRETS)
@pytest.mark.parametrize("fenced", [False, True])
def test_secret_detection_blocks_literals(tmp_path, secret, fenced):
    block = f"```bash\n{secret}\n```" if fenced else secret
    result = check(tmp_path, add_prose(block))
    assert_invalid(result, "secret")
    leaked = secret.split()[-1].split("=")[-1].strip("\"'")
    assert leaked not in json.dumps(result), "validator output must not echo the secret"


# --- Review regressions: Last Confirmed grammar -----------------------------

L1_LINE = "- L1: 2026-01-15, main, unconfirmed - `demo --help`"


@pytest.mark.parametrize(
    "line",
    [
        "- L1: never confirmed",
        "- L1: confirmed",
        "- L1: 2026-01-15, main, never confirmed - `demo --help`",
        "- L1: 2026-01-15, main, not confirmed - `demo --help`",
        "- L1: 2026-01-15, main, not yet confirmed - `demo --help`",
        "- L1: 2026-01-15, main, confirmed? - `demo --help`",
        "- L1: 2026-01-15, main, confirmed or unconfirmed - `demo --help`",
        "- L1: 2026-01-15, main - `demo --help` was confirmed",
        "- L1: main, confirmed - `demo --help`",
        "- L1: 2026-13-45, main, confirmed - `demo --help`",
        "- L1: 2026-01-15, confirmed - `demo --help`",
        "- L1: 2026-01-15, not, confirmed - `demo --help`",
        "- L1: 2026-01-15, main, confirmed",
        "- L1: 2026-01-15, main, confirmed - ",
        "- L1: 2026-01-15, main, FAILING baseline",
        "| L1 | 2026-01-15 | main | confirmed |  |",
    ],
)
def test_last_confirmed_requires_explicit_state_and_provenance(tmp_path, line):
    assert_invalid(check(tmp_path, edit(L1_LINE, line)), "Last Confirmed: L1")


@pytest.mark.parametrize(
    "line",
    [
        "- L1: 2026-01-15, main, unconfirmed",
        "- L1: 2026-01-15, main, not applicable",
        "- L1: 2026-01-15, feature/cli-2, FAILING baseline: 2 of 9 tests fail in `pytest -q`",
        "- **L1 (CLI):** 2026-01-15, `a1b2c3d`, **confirmed** — `demo --help`",
        "- Level 1 — 2026-01-15; a1b2c3d; confirmed; `demo --help`",
        "| L1 | 2026-01-15 | main | confirmed | `demo --help` |",
    ],
)
def test_last_confirmed_accepts_complete_or_honest_lines(tmp_path, line):
    assert_current(check(tmp_path, edit(L1_LINE, line)))


def test_last_confirmed_rejects_duplicate_level_lines(tmp_path):
    text = edit(L1_LINE, f"{L1_LINE}\n- L1: 2026-01-15, main, confirmed - `demo --help`")
    assert_invalid(check(tmp_path, text), "Last Confirmed: duplicate L1")


# --- Review regressions: duplicate Verification Levels rows ------------------

L1_ROW = "| L1 (CLI) | Applicable | demo CLI |"


@pytest.mark.parametrize(
    "row, replacement, level",
    [
        (L0_ROW, "| L0 (Unit) | Not Applicable | none |\n" + L0_ROW, "L0"),
        (L0_ROW, L0_ROW + "\n" + L0_ROW, "L0"),
        (L1_ROW, L1_ROW + "\n| Level 1 | Not Applicable | none |", "L1"),
        (L3_ROW, L3_APPLICABLE_ROW + "\n" + L3_ROW, "L3"),
    ],
)
def test_duplicate_verification_level_rows_are_rejected(tmp_path, row, replacement, level):
    result = check(tmp_path, edit(row, replacement))
    assert_invalid(result, f"Verification Levels: duplicate {level} row")


def test_every_duplicate_row_status_is_validated(tmp_path):
    text = edit(L0_ROW, "| L0 (Unit) | Not Applicable | none |\n" + L0_ROW)
    assert_invalid(check(tmp_path, text), "L0 status must be")


# --- Review regressions: unquoted alphabetic secrets ------------------------

@pytest.mark.parametrize(
    "line",
    [
        "password: alphabeticsecret",
        "- password: alphabeticsecret.",
        "client_secret: alphabeticsecret  # local only",
        "{password: alphabeticsecret}",
        "password: alphabeticsecret, user: demo",
        "api_key: alphabeticsecret",
    ],
)
@pytest.mark.parametrize("fenced", [False, True])
def test_unquoted_alphabetic_secret_is_blocked_without_echo(tmp_path, line, fenced):
    block = f"```yaml\n{line}\n```" if fenced else line
    result = check(tmp_path, add_prose(block))
    assert_invalid(result, "secret")
    assert "alphabeticsecret" not in json.dumps(result)


@pytest.mark.parametrize(
    "safe",
    [
        "password: $DB_PASSWORD",
        "password: ${DB_PASSWORD}",
        "password: %DB_PASSWORD%",
        "password: DB_PASSWORD",
        "password: env:DB_PASSWORD",
        "password: $env:DB_PASSWORD",
        "password: process.env.DB_PASSWORD",
        "password: os.environ['DB_PASSWORD']",
        "password: <redacted>",
        "password: [REDACTED]",
        "password: REDACTED.",
        "password: ********",
        "token: required.",
        "Password: n/a",
        "Secret: never commit it.",
        "Token: stored in the team vault",
    ],
)
def test_env_references_redactions_and_prose_stay_allowed(tmp_path, safe):
    assert_current(check(tmp_path, add_prose(safe)))


# --- Review regressions: Markdown-formatted secrets -------------------------

@pytest.mark.parametrize(
    "line, literal",
    [
        # backtick-quoted values and keys
        ("password: `hunter2`", "hunter2"),
        ("- Password: ``hunter2``.", "hunter2"),
        ("`password`: hunter2", "hunter2"),
        ("`API_KEY`: `supersecret123`", "supersecret123"),
        ("API_KEY=`supersecret123`", "supersecret123"),
        ("`API_KEY`=`supersecret123` for staging", "supersecret123"),
        # bold or italic keys, punctuation inside or outside the formatting
        ("**Password:** hunter2", "hunter2"),
        ("**password**: hunter2", "hunter2"),
        ("- __Password:__ hunter2", "hunter2"),
        ("__password__: hunter2", "hunter2"),
        ("*API_KEY:* supersecret123", "supersecret123"),
        ("_API_KEY_: supersecret123", "supersecret123"),
        ("***API_KEY:*** `supersecret123`", "supersecret123"),
        ("**Admin password:** hunter2", "hunter2"),
        ("**`API_KEY`**: supersecret123", "supersecret123"),
        ("**API_KEY**=supersecret123", "supersecret123"),
        ("**password: hunter2**", "hunter2"),
        # key: value inside one table cell
        ("| password: hunter2 | note |", "hunter2"),
        ("| Login | password: hunter2 | staging only |", "hunter2"),
        ("| **Password:** hunter2 | note |", "hunter2"),
        ("| password: `hunter2` | note |", "hunter2"),
        ("> | password: hunter2 | note |", "hunter2"),
    ],
)
@pytest.mark.parametrize("fenced", [False, True])
def test_markdown_formatted_secrets_are_blocked_without_echo(tmp_path, line, literal, fenced):
    block = f"```text\n{line}\n```" if fenced else line
    result = check(tmp_path, add_prose(block))
    assert_invalid(result, "secret")
    assert literal not in json.dumps(result)


@pytest.mark.parametrize(
    "safe",
    [
        # safe equivalents of the formats above
        "password: `TEST_PASSWORD`",
        "password: `$OPENAI_API_KEY`",
        "password: `<redacted>`",
        "password: `env:DB_PASSWORD`",
        "password: `********`",
        "`API_KEY`: `OPENAI_API_KEY`",
        "API_KEY=`$OPENAI_API_KEY`",
        "API_KEY=`<redacted>`",
        "API_KEY=env:DB_PASSWORD",
        "**Password:** $TEST_PASSWORD",
        "**Password:** `TEST_PASSWORD`",
        "**password**: <redacted>",
        "__Password:__ env:DB_PASSWORD",
        "*API_KEY:* ********",
        "**password: <redacted>**",
        "**token: required**",
        "| password: $TEST_PASSWORD | note |",
        "| password: `TEST_PASSWORD` | note |",
        "| **Password:** ******** | note |",
        "| password: <redacted> | note |",
        # ordinary prose, labels, and table prose
        "Password: stored in the team vault",
        "**Password:** stored in the team vault",
        "Token: `session` cookie is set",
        "**Token:** `session` cookie is set",
        "Password: `gh auth token`",
        "**Password:**",
        "__Password:__",
        "`password`:",
        "Fill the `password:` field, then submit.",
        "Set `API_KEY=` in the env file.",
        "Leave `API_KEY=`/`TOKEN=` empty.",
        "| Password: | Token: |",
        "| password: stored in the team vault | note |",
        "| Token: `session` cookie is set | note |",
        "| password | stored in the team vault |",
        # explicitly accepted risk: not detected by design
        "| password | hunter2 |",
        "password: hunter2 for staging",
    ],
)
def test_safe_markdown_references_prose_and_accepted_risk_pass(tmp_path, safe):
    assert_current(check(tmp_path, add_prose(safe)))


# --- Review regressions: table rows without a leading pipe ------------------

@pytest.mark.parametrize(
    "line",
    [
        "password: hunter2 | note",
        "Login | password: hunter2 | staging only",
        "password: hunter2| note",
        "Login | password: `hunter2` | staging only",
        "**Password:** hunter2 | note",
        "> Login | password: hunter2 | staging only",
    ],
)
@pytest.mark.parametrize("fenced", [False, True])
def test_secret_in_row_without_leading_pipe_is_blocked_without_echo(tmp_path, line, fenced):
    block = f"```text\n{line}\n```" if fenced else line
    result = check(tmp_path, add_prose(block))
    assert_invalid(result, "secret")
    assert "hunter2" not in json.dumps(result)


@pytest.mark.parametrize(
    "safe",
    [
        "password: stored in the team vault | note",
        "Login | password: stored in the team vault | staging only",
        "Login | Token: `session` cookie is set | note",
        "password: $TEST_PASSWORD | note",
        "Login | password: `TEST_PASSWORD` | staging only",
        "password: <redacted> | note",
        "Login | **Password:** ******** | staging only",
        "password: env:DB_PASSWORD | note",
        "password: required | note",
        "Password: | note",
        # code that uses pipes is not a table row
        "token: str | None = None",
        "token: Token | undefined;",
        'const auth = { password: input || "" };',
        # explicitly accepted risk: not detected by design
        "Login | password | hunter2",
        "password: hunter2 for staging | note",
    ],
)
def test_rows_without_leading_pipe_keep_safe_forms(tmp_path, safe):
    assert_current(check(tmp_path, add_prose(safe)))


# --- Review regressions: metadata values must be YAML strings ---------------

def with_metadata(raw: str) -> str:
    return edit('  generator: "verify-app-setup"\n',
                f'  generator: "verify-app-setup"\n  extra: {raw}\n')


@pytest.mark.parametrize(
    "raw",
    ["true", "False", "TRUE", "yes", "no", "on", "off", "null", "Null", "~", "", "# comment",
     "1", "-3", "+4", "1_000", "0x1F", "0o17", "0b10", "1.0", ".5", "1e3", "-.inf", ".NaN",
     "1:30", "2026-01-15", "2026-01-15T10:00:00Z", "[a, b]", "[]", "{}", "*alias",
     "&anchor value", "!!int 3", "@reserved", "`reserved", "%reserved"],
)
def test_metadata_rejects_non_string_yaml_values(tmp_path, raw):
    assert_invalid(check(tmp_path, with_metadata(raw)), "metadata value 'extra' must be a string")


@pytest.mark.parametrize(
    "raw",
    ['"true"', "'1'", '"null"', '""', '"[a]"', "1.0.0", "1.0.0 # comment", "setup",
     "true-ish", "v1", "Demo App", "2026-01-15-rc", "yesterday"],
)
def test_metadata_accepts_string_yaml_values(tmp_path, raw):
    assert_current(check(tmp_path, with_metadata(raw)))


def test_metadata_unquoted_numeric_schema_version_is_not_a_string(tmp_path):
    text = edit('schema_version: "1.1.1"', "schema_version: 1.0")
    assert_invalid(check(tmp_path, text), "metadata value 'schema_version' must be a string")


def test_parse_semver():
    assert parse_semver("1.10.2") == (1, 10, 2)
    for bad in ("v1.0", "v1.0.0", "1.0", "1", "1.0.0-rc1", "01.0.0", "", "1.0.0\n"):
        assert parse_semver(bad) is None, bad


@pytest.mark.parametrize(
    "found, current, status, code, breaking, patch_behind",
    [
        ("1.0.0", "1.0.0", "CURRENT", 0, False, False),
        ("1.0.0", "1.0.2", "CURRENT", 0, False, True),
        ("1.2.0", "1.10.0", "OUTDATED", 2, False, False),
        ("1.9.0", "2.0.0", "OUTDATED", 2, True, False),
        ("1.2.0", "1.1.0", "CURRENT", 0, False, False),
        ("2.0.0", "1.4.0", "CURRENT", 0, False, False),
        ("v1.0", "1.0.0", "INVALID", 1, False, False),
        ("1.0", "1.0.0", "INVALID", 1, False, False),
    ],
)
def test_semver_comparison_matrix(tmp_path, found, current, status, code, breaking, patch_behind):
    text = edit('schema_version: "1.1.1"', f'schema_version: "{found}"')
    result = check(tmp_path, text, current_version=current)
    assert (result["status"], result["exitCode"]) == (status, code), result
    assert result["breaking"] is breaking
    assert result["patchBehind"] is patch_behind
    assert result["foundVersion"] == found
    assert result["currentVersion"] == current
    if status == "OUTDATED":
        assert result["upgradeHint"]
        assert result["errors"] == []
    else:
        assert result["upgradeHint"] is None


def test_structural_errors_take_precedence_over_outdated(tmp_path):
    result = check(tmp_path, add_prose("TBD"), current_version="2.0.0")
    assert (result["status"], result["exitCode"]) == ("INVALID", 1)


def run_cli(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        capture_output=True, text=True, encoding="utf-8",
    )


def test_cli_json_and_exit_codes(tmp_path):
    valid, invalid = tmp_path / "valid", tmp_path / "invalid"
    write_skill(valid)
    write_skill(invalid, add_prose("TBD"))
    cases = [
        ([valid], 0, "CURRENT"),
        ([valid, "--current-version", "1.2.0"], 2, "OUTDATED"),
        ([invalid], 1, "INVALID"),
        ([tmp_path / "missing"], 1, "MISSING"),
    ]
    for args, code, status in cases:
        proc = run_cli(*args, "--json")
        assert proc.returncode == code, proc.stdout + proc.stderr
        payload = json.loads(proc.stdout)
        assert set(payload) == RESULT_KEYS
        assert (payload["status"], payload["exitCode"]) == (status, code)


def test_cli_human_summary_and_usage_errors_never_exit_2(tmp_path):
    write_skill(tmp_path)
    proc = run_cli(tmp_path)
    assert proc.returncode == 0
    assert "CURRENT" in proc.stdout
    outdated = run_cli(tmp_path, "--current-version", "2.0.0")
    assert outdated.returncode == 2
    assert "OUTDATED" in outdated.stdout and "breaking" in outdated.stdout.lower()
    # Exit 2 means OUTDATED, so usage errors must not collide with it.
    for args in ([], [tmp_path, "--bogus"], [tmp_path, "--current-version", "v2"]):
        proc = run_cli(*args)
        assert proc.returncode == 1, (args, proc.returncode, proc.stderr)


# --- Skill documents stay consistent with the validator ----------------------

def read_skill_doc(relative: str) -> str:
    return (SKILL_DIR / relative).read_text(encoding="utf-8")


def first_match(pattern: str, text: str, where: str) -> str:
    match = re.search(pattern, text, re.MULTILINE)
    assert match, f"{where}: nothing matches {pattern!r}"
    return match.group(1)


def test_version_constants_stay_in_sync():
    frontmatter = first_match(r"\A---\n([\s\S]*?)\n---$", read_skill_doc("SKILL.md"), "SKILL.md")
    versions = {
        "SKILL.md": first_match(
            r'^metadata:\n(?:  .*\n)*?  schema_version: "([^"]+)"$', frontmatter, "SKILL.md"),
        "verify-app-schema.md": first_match(
            r"^Schema Version: `([^`]+)`$", read_skill_doc("references/verify-app-schema.md"),
            "verify-app-schema.md"),
        "changelog.md": first_match(
            r"^## (\d+\.\d+\.\d+)", read_skill_doc("references/changelog.md"), "changelog.md"),
    }
    assert versions == dict.fromkeys(versions, mod.CURRENT_SCHEMA_VERSION)


def test_schema_reference_example_passes_validator(tmp_path):
    block = first_match(
        r"^<!-- verify-app-example:start -->\n([\s\S]*?)\n<!-- verify-app-example:end -->$",
        read_skill_doc("references/verify-app-schema.md"), "verify-app-schema.md")
    # The example holds ``` blocks of its own, so its outer fence is longer.
    example = first_match(r"\A\s*````markdown\n([\s\S]*?\n)````\s*\Z", block, "example fence")
    write_skill(tmp_path, example)
    assert_current(check_verify_app(tmp_path))


# --- Review regressions: newer schema versions are never edited -------------

def skill_step(number: int) -> str:
    return first_match(rf"^## {number}\. .*\n([\s\S]*?)(?=^## )", read_skill_doc("SKILL.md"), "SKILL.md")


@pytest.mark.parametrize("extra, status", [("", "CURRENT"), ("TBD", "INVALID")])
def test_json_reports_newer_found_version_for_comparison(tmp_path, extra, status):
    text = edit('schema_version: "1.1.1"', 'schema_version: "2.0.0"', add_prose(extra))
    write_skill(tmp_path, text)
    payload = json.loads(run_cli(tmp_path, "--json").stdout)
    assert payload["status"] == status
    assert (payload["foundVersion"], payload["currentVersion"]) == ("2.0.0", "1.1.1")


def test_skill_detect_mode_compares_versions_and_stops_on_newer():
    detect = skill_step(1)
    for needle in ("--json", "foundVersion", "currentVersion", "newer", "INVALID",
                   "edit nothing", "update `verify-app-setup`"):
        assert needle in detect, needle


# --- Review regressions: core sections need substance -----------------------

CORE_SECTIONS = {
    "Launch, Reuse & Readiness": f"{LAUNCH_LINE} Env var names: `DATABASE_URL`.",
    "Fixtures, Test Identity & Data Boundaries": "Test profile `demo-tester`. Never touch user data.",
    "Observation & Cleanup": "Logs in `logs/`. Leave reused servers running.",
}


@pytest.mark.parametrize("title", CORE_SECTIONS)
@pytest.mark.parametrize(
    "body",
    ["", "<!-- fill in later -->", "```bash\n```", "### Notes", "---", "Not Applicable",
     "**Not Applicable** -", "_Status: Not Applicable_.", "N/A.", "- None"],
)
def test_core_sections_reject_empty_or_unexplained_content(tmp_path, title, body):
    assert_invalid(check(tmp_path, edit(CORE_SECTIONS[title], body)), f"'## {title}'")


@pytest.mark.parametrize("title", CORE_SECTIONS)
@pytest.mark.parametrize(
    "body",
    ["Not Applicable - pure library; nothing to launch, seed, or clean up.",
     "Not Applicable\n\nStateless one-shot CLI.", "No persistent server required.",
     "```bash\nnpm start\n```", "### Notes\n\nNone needed because the tool keeps no state."],
)
def test_core_sections_accept_content_or_explained_not_applicable(tmp_path, title, body):
    assert_current(check(tmp_path, edit(CORE_SECTIONS[title], body)))


# --- Review regressions: L1/L2 table and subsection agree -------------------

LIVE_LEVELS = {
    1: (L1_ROW, "| L1 (CLI) | Not Applicable | none |", "Run `demo --help` and expect usage text."),
    2: ("| L2 (Browser) | Applicable | localhost:3000 |", "| L2 (Browser) | Not Applicable | none |",
        "Open http://localhost:3000 and close the tab afterwards."),
}
NOT_APPLICABLE_BODY = "Not Applicable - this project has no such surface."


@pytest.mark.parametrize("body", ["N/A", "None", "Not Applicable"])
def test_level_procedures_require_substantive_content(tmp_path, body):
    assert_invalid(check(tmp_path, edit(L0_BODY, body)), "L0" if body == "Not Applicable" else "content")


def test_l3_table_and_procedure_must_agree(tmp_path):
    applicable = "reasonCategory: os-level-ui\nbrowserNotViableReason: Native menu."
    assert_invalid(check(tmp_path, edit(L3_BODY, applicable)), "disagree")
    mismatch = edit(L3_ROW, "| L3 (Desktop Computer Use) | Applicable | native |").replace(L3_BODY, "Not Applicable - no desktop.\n" + applicable)
    assert_invalid(check(tmp_path, mismatch), "disagree")


@pytest.mark.parametrize("level", LIVE_LEVELS)
def test_not_applicable_table_row_rejects_applicable_procedure(tmp_path, level):
    row, na_row, _ = LIVE_LEVELS[level]
    assert_invalid(check(tmp_path, edit(row, na_row)), f"L{level}: table status")


@pytest.mark.parametrize("level", LIVE_LEVELS)
@pytest.mark.parametrize("status", ["Applicable", "Required", "Restricted"])
def test_not_applicable_procedure_rejects_applicable_table_row(tmp_path, level, status):
    row, _, body = LIVE_LEVELS[level]
    text = edit(row, row.replace("| Applicable |", f"| {status} |"))
    assert_invalid(check(tmp_path, edit(body, NOT_APPLICABLE_BODY, text)), f"L{level}: table status")


@pytest.mark.parametrize("level", LIVE_LEVELS)
def test_matching_not_applicable_level_is_accepted(tmp_path, level):
    row, na_row, body = LIVE_LEVELS[level]
    assert_current(check(tmp_path, edit(body, NOT_APPLICABLE_BODY, edit(row, na_row))))


# --- Review regressions: comments before a Not Applicable marker ------------

COMMENTED_NA = {
    "single-line": "<!-- reviewed -->\n" + NOT_APPLICABLE_BODY,
    "multiline": "<!--\nreviewed\n-->\n" + NOT_APPLICABLE_BODY,
    "inline": "<!-- reviewed --> " + NOT_APPLICABLE_BODY,
    "closes-inline": "<!-- reviewed\nlast audit --> " + NOT_APPLICABLE_BODY,
    "several": "<!-- a --> <!-- b -->\n\n<!-- c -->\n" + NOT_APPLICABLE_BODY,
    "styled": "- <!-- reviewed --> **Status:** " + NOT_APPLICABLE_BODY,
    "commented-fence": "<!--\n```bash\nold --help\n```\n-->\n" + NOT_APPLICABLE_BODY,
}


@pytest.mark.parametrize("body", COMMENTED_NA.values(), ids=COMMENTED_NA)
@pytest.mark.parametrize("level", LIVE_LEVELS)
def test_commented_not_applicable_matches_table_row(tmp_path, level, body):
    row, na_row, procedure = LIVE_LEVELS[level]
    assert_current(check(tmp_path, edit(procedure, body, edit(row, na_row))))


@pytest.mark.parametrize("body", COMMENTED_NA.values(), ids=COMMENTED_NA)
@pytest.mark.parametrize("level", LIVE_LEVELS)
def test_commented_not_applicable_contradicts_applicable_row(tmp_path, level, body):
    _, _, procedure = LIVE_LEVELS[level]
    assert_invalid(check(tmp_path, edit(procedure, body)), f"L{level}: table status")


@pytest.mark.parametrize("body", COMMENTED_NA.values(), ids=COMMENTED_NA)
def test_commented_not_applicable_l3_needs_no_reason_category(tmp_path, body):
    assert_current(check(tmp_path, edit(L3_BODY, body)))


@pytest.mark.parametrize("body", COMMENTED_NA.values(), ids=COMMENTED_NA)
def test_commented_not_applicable_l0_is_rejected(tmp_path, body):
    assert_invalid(check(tmp_path, edit(L0_BODY, body)), "L0 cannot be marked Not Applicable")


# None of these opens with the marker as prose: it is commented out, or code comes first.
HIDDEN_NA = {
    "single-line": "<!-- Not Applicable -->\n",
    "multiline": "<!--\nNot Applicable - old note\n-->\n",
    "inline": "<!-- Not Applicable --> ",
    "backtick-fence": "```\nNot Applicable\n```\n\n",
    "tilde-fence": "~~~text\nNot Applicable\n~~~\n\n",
    "comment-then-fence": "<!-- note -->\n```\nNot Applicable\n```\n\n",
    "comment-in-fence": "```\n<!-- code, not a comment -->\n```\n\nNot Applicable\n\n",
}


@pytest.mark.parametrize("prefix", HIDDEN_NA.values(), ids=HIDDEN_NA)
@pytest.mark.parametrize("level", LIVE_LEVELS)
def test_hidden_not_applicable_leaves_level_applicable(tmp_path, level, prefix):
    row, na_row, procedure = LIVE_LEVELS[level]
    text = edit(procedure, prefix + "Run the smoke flow.")
    assert_current(check(tmp_path, text))
    assert_invalid(check(tmp_path, edit(row, na_row, text)), f"L{level}: table status")


@pytest.mark.parametrize("prefix", HIDDEN_NA.values(), ids=HIDDEN_NA)
def test_hidden_not_applicable_l3_still_needs_reason_category(tmp_path, prefix):
    assert_invalid(check(tmp_path, edit(L3_BODY, prefix + "Click the tray icon.")), "reasonCategory")


@pytest.mark.parametrize("prefix", HIDDEN_NA.values(), ids=HIDDEN_NA)
def test_hidden_not_applicable_l0_stays_required(tmp_path, prefix):
    assert_current(check(tmp_path, edit(L0_BODY, f"{prefix}Run the unit suite.\n\n{L0_BODY}")))


# --- Review regressions: comments never supply structure or evidence --------

def hidden(text: str) -> str:
    return f"<!--\n{text}\n-->"


# The first fence marker is commented out, so it must not pair with the later one.
@pytest.mark.parametrize(
    "tail", ["```", "<!--\n```\n-->"], ids=["real-fence-after", "commented-fence-after"])
def test_commented_fence_cannot_turn_the_l0_marker_into_code(tmp_path, tail):
    body = f"<!--\n```\n-->\nNot Applicable - skipped\n{tail}"
    assert_invalid(check(tmp_path, edit(L0_BODY, body)), "L0 cannot be marked Not Applicable")


@pytest.mark.parametrize(
    "block",
    [
        "<!--\n```\n-->",
        "<!--\n~~~\nold command\n-->",
        "Note <!--\n```bash\n--> done.",
        "<!--\n````\n```\n-->\n\n```bash\n## fake heading\n```",
        "```html\n<!--\n```",
        "```text\n-->\n<!--\n```",
        "```bash <!-- not a comment\necho ok\n```",
    ],
)
def test_only_real_fences_change_fence_state(tmp_path, block):
    assert_current(check(tmp_path, add_prose(block)))


REQUIRED_HEADING_LINES = (
    ["# Verify Demo App"]
    + [f"## {title}" for title in mod.REQUIRED_H2_HEADINGS]
    + [f"### {title}" for title in mod.REQUIRED_H3_HEADINGS]
)


@pytest.mark.parametrize("wrapper", ["<!-- {} -->", "<!--\n{}\n-->", "Old: <!--\n{}\n-->"])
@pytest.mark.parametrize("heading", REQUIRED_HEADING_LINES)
def test_commented_heading_does_not_count(tmp_path, wrapper, heading):
    assert_invalid(check(tmp_path, edit(f"{heading}\n", wrapper.format(heading) + "\n")), "missing")


def test_commented_headings_do_not_split_or_duplicate_sections(tmp_path):
    old = "## Last Confirmed\n## Level Procedures\n### Level 1: CLI Verification\n# Old"
    assert_current(check(tmp_path, add_prose(hidden(old))))


@pytest.mark.parametrize("heading", REQUIRED_HEADING_LINES)
def test_heading_with_trailing_comment_still_counts(tmp_path, heading):
    assert_current(check(tmp_path, edit(f"{heading}\n", f"{heading} <!-- reviewed -->\n")))


@pytest.mark.parametrize("level, row", [(0, L0_ROW), (1, L1_ROW), (3, L3_ROW)])
def test_commented_table_row_does_not_count(tmp_path, level, row):
    assert_invalid(check(tmp_path, edit(row, hidden(row))), f"missing L{level} table row")


@pytest.mark.parametrize(
    "row",
    [
        L1_ROW + "\n" + hidden("| L1 (CLI) | Not Applicable | old |"),
        "| L1 (CLI) | <!-- Not Applicable --> Applicable | demo CLI |",
        L1_ROW + " <!-- reviewed -->",
    ],
)
def test_comments_around_real_table_rows_are_ignored(tmp_path, row):
    assert_current(check(tmp_path, edit(L1_ROW, row)))


@pytest.mark.parametrize(
    "gap",
    [hidden("Gap: add a smoke test."), "Gap: <!-- say what to add -->",
     "Soon. <!--\nGap: add a smoke test.\n-->"],
)
def test_commented_gap_does_not_count(tmp_path, gap):
    assert_invalid(check(tmp_path, baseline_missing(gap)), "Gap:")


def test_commented_baseline_missing_mention_demands_no_gap(tmp_path):
    body = f"{L0_BODY}\n\n{hidden('Was Baseline Missing last year.')}"
    assert_current(check(tmp_path, edit(L0_BODY, body)))


@pytest.mark.parametrize(
    "body, needle",
    [
        ("Click it.\n\n" + hidden(GOOD_L3), "reasonCategory"),
        ("Click it. <!--\n" + GOOD_L3 + "\n-->", "reasonCategory"),
        ("reasonCategory: os-level-ui\n" + hidden("browserNotViableReason: Tray."), "browserNotViableReason"),
        (hidden("reasonCategory: os-level-ui") + "\nbrowserNotViableReason: Tray.", "reasonCategory"),
        ("reasonCategory: os-level-ui\nbrowserNotViableReason: <!-- why -->", "browserNotViableReason"),
        ("reasonCategory: <!-- os-level-ui -->\nbrowserNotViableReason: Tray.", "reasonCategory"),
    ],
)
def test_commented_l3_evidence_does_not_count(tmp_path, body, needle):
    assert_invalid(check(tmp_path, l3_applicable(body)), needle)


@pytest.mark.parametrize(
    "body",
    [
        GOOD_L3 + "\n\n" + hidden("reasonCategory: convenience\nbrowserNotViableReason:"),
        "reasonCategory: os-level-ui <!-- tray -->\nbrowserNotViableReason: <!-- a --> Tray is OS drawn.",
    ],
)
def test_comments_around_real_l3_evidence_are_ignored(tmp_path, body):
    assert_current(check(tmp_path, l3_applicable(body)))


CONFIRMATION_LINES = {
    int(line[3]): line for line in VALID_SKILL.split("\n") if re.match(r"- L[0-3]:", line)
}


@pytest.mark.parametrize("wrapper", ["<!-- {} -->", "<!--\n{}\n-->", "Old: <!--\n{}\n-->"])
@pytest.mark.parametrize("level", range(4))
def test_commented_confirmation_record_does_not_count(tmp_path, wrapper, level):
    line = CONFIRMATION_LINES[level]
    text = edit(line, wrapper.format(line))
    assert_invalid(check(tmp_path, text), f"Last Confirmed: missing L{level}")


def test_commented_confirmation_table_row_does_not_count(tmp_path):
    row = hidden("| L1 | 2026-01-15 | main | confirmed | demo --help |")
    assert_invalid(check(tmp_path, edit(L1_LINE, row)), "Last Confirmed: missing L1")


@pytest.mark.parametrize(
    "line",
    [
        "- L1: <!-- 2026-01-15, main, confirmed - demo -->",
        "- L1: 2026-01-15, main, <!-- confirmed --> - demo",
        "- L1: 2026-01-15, main, confirmed - <!-- demo --help -->",
        "- L1: 2026-01-15, main, confirmed - <!--\ndemo --help\n-->",
    ],
)
def test_commented_confirmation_fields_do_not_count(tmp_path, line):
    assert_invalid(check(tmp_path, edit(L1_LINE, line)), "Last Confirmed: L1")


@pytest.mark.parametrize(
    "line",
    [
        L1_LINE + "\n" + hidden("- L1: 2025-01-01, old, confirmed - demo"),
        L1_LINE + " <!-- not driven yet -->",
        "<!-- audit --> " + L1_LINE,
    ],
)
def test_comments_around_real_confirmations_are_ignored(tmp_path, line):
    assert_current(check(tmp_path, edit(L1_LINE, line)))


# A literal "<!--" must not swallow the sections up to a later arrow.
@pytest.mark.parametrize(
    "prose",
    [
        "Search for `<!--` markers.",
        "Search for ``a ` <!-- b`` markers.",
        "Type \\<!-- to start one.",
        "An empty <!--> comment.",
    ],
)
def test_literal_comment_openers_do_not_hide_the_document(tmp_path, prose):
    text = add_prose(prose)
    assert_current(check(tmp_path, edit("Never touch user data.", "Never touch user data. A --> B.", text)))


def test_mid_line_opener_without_closer_is_literal_text(tmp_path):
    assert_current(check(tmp_path, add_prose("The tag <!-- is never closed here.")))


@pytest.mark.parametrize("opener", ["<!--", "  <!-- todo", "<!-- a --> <!-- b"])
def test_unclosed_comment_block_is_invalid(tmp_path, opener):
    assert_invalid(check(tmp_path, f"{VALID_SKILL}\n{opener}\nTrailing notes.\n"), "unclosed HTML comment")


@pytest.mark.parametrize(
    "block", [hidden(SECRETS[1]), hidden(f"```bash\n{SECRETS[3]}\n```"), f"<!-- {SECRETS[5]} -->"],
    ids=["multiline", "commented-fence", "inline"],
)
def test_secrets_inside_comments_are_still_blocked(tmp_path, block):
    assert_invalid(check(tmp_path, add_prose(block)), "secret")


def test_placeholders_inside_comments_are_still_reported(tmp_path):
    assert_invalid(check(tmp_path, add_prose(hidden("TODO"))), "placeholder")


# --- Review regressions: retained versus new confirmations ------------------

def test_skill_distinguishes_retained_from_new_confirmations():
    record = skill_step(5)
    assert "Only what you ran now is `confirmed`" not in record
    for needle in ("Newly mark `confirmed`", "Keep an earlier", "original date and revision",
                   "legacy map", "`unconfirmed`"):
        assert needle in record, needle


# --- Review regressions: recorded revisions describe what was observed ------

@pytest.mark.parametrize("revision", ["3f9c2ab", "3f9c2ab-dirty", "unknown", "no-git"])
@pytest.mark.parametrize("state", ["confirmed", "FAILING baseline"])
@pytest.mark.parametrize(
    "template",
    ["- L1: 2026-01-15, {}, {} - `demo --help`", "| L1 | 2026-01-15 | {} | {} | `demo --help` |"],
    ids=["line", "table-row"],
)
def test_last_confirmed_accepts_observation_revision_tokens(tmp_path, revision, state, template):
    assert_current(check(tmp_path, edit(L1_LINE, template.format(revision, state))))


def revision_provenance() -> str:
    return first_match(
        r"^### Revision Provenance\n([\s\S]*?)(?=^##)",
        read_skill_doc("references/verify-app-schema.md"), "verify-app-schema.md")


def test_skill_gates_bare_sha_on_clean_observation():
    record = skill_step(5)
    for needle in ("bare short SHA only if", "relevant plumbing", "`<sha>-dirty`", "`unknown`",
                   "`no-git`", "Never backfill", "verify-app-schema.md#revision-provenance"):
        assert needle in record, needle


def test_schema_provenance_checks_tracked_and_untracked_changes_at_observation():
    guidance = revision_provenance()
    for needle in ("at observation", "git rev-parse --short HEAD",
                   "git diff --name-status --no-renames HEAD --",
                   "git ls-files --others --exclude-standard"):
        assert needle in guidance, needle


def test_schema_provenance_tokens_for_clean_dirty_and_non_git():
    guidance = revision_provenance()
    rows = dict(re.findall(r"^\| `([^`]+)` \| (.+) \|$", guidance, re.MULTILINE))
    assert set(rows) == {"<sha>", "<sha>-dirty", "unknown", "no-git"}, rows
    assert "HEAD resolves" in rows["<sha>"] and "no relevant plumbing differs" in rows["<sha>"]
    assert "differs" in rows["<sha>-dirty"]
    assert "cannot be established" in rows["unknown"]
    assert "not a git" in rows["no-git"]
    assert "Never backfill" in guidance


def test_schema_provenance_relevance_covers_verify_app_edits():
    guidance = revision_provenance()
    relevant = first_match(r"^- \*\*Relevant:\*\* (.+)$", guidance, "relevant")
    ignored = first_match(r"^- \*\*Not relevant:\*\* (.+)$", guidance, "not relevant")
    for needle in ("launch section or level procedure", "HEAD contains `verify-app`"):
        assert needle in relevant, needle
    for needle in ("solely to `## Last Confirmed`", "unrelated", "HEAD does not contain"):
        assert needle in ignored, needle
    assert "cannot rule out counts as relevant" in guidance


# --- 1.1.0: L3 restricted by default, L1/L2 as a reference with "Use when:" --

L3_RESTRICTED_ROW = "| L3 (Desktop Computer Use) | Restricted | tray menu |"
L3_RESTRICTED_BODY = "Restricted - computer use is not authorized for this project."
L3_LINE = "- L3: 2026-01-15, main, not applicable - web only"
L3_RESTRICTED_LINE = "- L3: 2026-01-15, main, restricted - computer use not authorized"


def l3_restricted(body: str = L3_RESTRICTED_BODY, line: str = L3_RESTRICTED_LINE) -> str:
    return edit(L3_LINE, line, edit(L3_BODY, body, edit(L3_ROW, L3_RESTRICTED_ROW)))


def as_version(text: str, version: str) -> str:
    return edit('schema_version: "1.1.1"', f'schema_version: "{version}"', text)


@pytest.mark.parametrize(
    "body",
    [L3_RESTRICTED_BODY,
     L3_RESTRICTED_BODY + "\n\nUnverifiable surfaces:\n\n" + GOOD_L3,
     "**Restricted** - no computer use; report tray changes as unverified."],
)
def test_l3_restricted_is_accepted_with_or_without_surfaces(tmp_path, body):
    assert_current(check(tmp_path, l3_restricted(body)))


@pytest.mark.parametrize(
    "text, needle",
    [
        (edit(L3_ROW, L3_RESTRICTED_ROW, edit(L3_LINE, L3_RESTRICTED_LINE)), "disagree"),
        (edit(L3_BODY, L3_RESTRICTED_BODY, edit(L3_LINE, L3_RESTRICTED_LINE)), "disagree"),
        (l3_restricted(line="- L3: 2026-01-15, main, unconfirmed - not run"), "must be 'restricted'"),
        (l3_restricted(L3_RESTRICTED_BODY + "\n\n" + L3_AUTHORIZED), "computerUseAuthorized"),
        (l3_restricted(L3_RESTRICTED_BODY + "\n\nreasonCategory: convenience\nbrowserNotViableReason: easier"),
         "reasonCategory"),
        (l3_restricted(L3_RESTRICTED_BODY + "\n\nreasonCategory: os-level-ui"), "browserNotViableReason"),
        (edit(L3_LINE, L3_RESTRICTED_LINE), "only for L3 while its status is Restricted"),
        (edit("main, unconfirmed - `demo --help`", "main, restricted - `demo --help`"), "only L3"),
    ],
)
def test_l3_restricted_rules(tmp_path, text, needle):
    assert_invalid(check(tmp_path, text), needle)


@pytest.mark.parametrize(
    "authorization",
    ["", "computerUseAuthorized:", "computerUseAuthorized: yes", "computerUseAuthorized: 2026-13-40 user",
     hidden(L3_AUTHORIZED)],
)
def test_l3_applicable_requires_explicit_user_authorization(tmp_path, authorization):
    text = l3_applicable(GOOD_L3 + "\n\n" + authorization, authorized=False)
    assert_invalid(check(tmp_path, text), "computerUseAuthorized")


def test_l3_applicable_with_authorization_is_accepted(tmp_path):
    assert_current(check(tmp_path, l3_applicable(GOOD_L3)))


@pytest.mark.parametrize("level", [1, 2])
def test_l1_l2_required_status_is_retired(tmp_path, level):
    row = LIVE_LEVELS[level][0]
    text = edit(row, row.replace("| Applicable |", "| Required |"))
    assert_invalid(check(tmp_path, text), f"L{level} status must be 'Applicable' or 'Not Applicable'")


@pytest.mark.parametrize(
    "level, line",
    [(1, "Use when: a change affects CLI output."), (2, "Use when: a change is visible in the UI.")],
)
def test_applicable_l1_l2_need_use_when_line(tmp_path, level, line):
    assert_invalid(check(tmp_path, edit(line + "\n", "")), f"L{level} is applicable: add a 'Use when:'")
    assert_invalid(check(tmp_path, edit(line, hidden(line))), "Use when")


@pytest.mark.parametrize("level", LIVE_LEVELS)
def test_not_applicable_l1_l2_need_no_use_when_line(tmp_path, level):
    row, na_row, body = LIVE_LEVELS[level]
    use_when = {1: "Use when: a change affects CLI output.", 2: "Use when: a change is visible in the UI."}[level]
    text = edit(body, NOT_APPLICABLE_BODY, edit(row, na_row, edit(use_when + "\n", "")))
    assert_current(check(tmp_path, text))


def legacy_1_0_0() -> str:
    """A valid 1.0.0 file: L2 Required, L3 Applicable without authorization, no Use when."""
    text = as_version(VALID_SKILL, "1.0.0")
    text = edit("\nUse when: a change affects CLI output.\n", "", text)
    text = edit("\nUse when: a change is visible in the UI.\n", "", text)
    text = edit("| L2 (Browser) | Applicable |", "| L2 (Browser) | Required |", text)
    return edit(L3_BODY, GOOD_L3, edit(L3_ROW, L3_APPLICABLE_ROW, text))


def test_1_0_0_file_keeps_old_rules_and_reports_outdated_not_breaking(tmp_path):
    result = check(tmp_path, legacy_1_0_0())
    assert (result["status"], result["exitCode"]) == ("OUTDATED", 2), result
    assert result["breaking"] is False and result["errors"] == []


def test_1_0_0_file_cannot_use_restricted(tmp_path):
    assert_invalid(check(tmp_path, as_version(l3_restricted(), "1.0.0")), "L3 status must be")


def test_same_legacy_content_declared_1_1_0_is_invalid(tmp_path):
    result = check(tmp_path, edit('schema_version: "1.0.0"', 'schema_version: "1.1.0"', legacy_1_0_0()))
    assert result["status"] == "INVALID"
    joined = "\n".join(result["errors"])
    for needle in ("Use when", "L2 status must be", "computerUseAuthorized"):
        assert needle in joined, needle


def test_skill_defaults_l3_to_restricted_and_frames_playbook_as_reference():
    skill = read_skill_doc("SKILL.md")
    for needle in ("`Restricted`", "explicitly", "computerUseAuthorized", "Use when:",
                   "lowest level", "not a checklist"):
        assert needle in skill, needle
    schema = read_skill_doc("references/verify-app-schema.md")
    for needle in ("`Restricted`", "computerUseAuthorized", "Use when:", "restricted"):
        assert needle in schema, needle


# --- 1.1.1: anti-hollow verification, tiered boundaries, L2/L3 clarity ------

def test_1_1_0_file_stays_current_with_patch_behind_on_1_1_1(tmp_path):
    result = check(tmp_path, as_version(VALID_SKILL, "1.1.0"))
    assert_current(result)
    assert result["foundVersion"] == "1.1.0"
    assert result["currentVersion"] == "1.1.1"
    assert result["breaking"] is False
    assert result["patchBehind"] is True
    assert result["upgradeHint"] is None


def test_skill_and_schema_guard_against_hollow_verification_and_l2_misrouting():
    skill = read_skill_doc("SKILL.md")
    for needle in ("local sidecar", "Host/External", "Project-local Operator",
                   "Project-local Verify Sandbox", "missing-runtime fallback",
                   "L2 fixture gap"):
        assert needle in skill, needle
    schema = read_skill_doc("references/verify-app-schema.md")
    for needle in ("excluded or unprovisioned local sidecar", "missing verify fixture",
                   "Host/External", "Project-local Operator", "Project-local Verify Sandbox",
                   "missing-runtime fallback"):
        assert needle in schema, needle
