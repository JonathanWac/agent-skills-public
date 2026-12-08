"""Validate a project-local verify-app skill (.agents/skills/verify-app/SKILL.md).

Usage: check-verify-app.py <path-to-repo-or-SKILL.md> [--json] [--current-version X.Y.Z]

Exit codes:
  0  CURRENT   valid; schema_version is current (or only a PATCH behind)
  2  OUTDATED  valid structure, but schema_version is a MINOR or MAJOR behind
  1  INVALID or MISSING (also usage errors, so that 2 always means OUTDATED)

Line formats the validator reads (all outside code fences and HTML comments):
  Verification Levels  one table row each for L0..L3, with a "Status" column (else the second)
  Level 0 gap          "Gap: <text>" line, required with "Required - Baseline Missing"
  Level 1 and 2        table "Not Applicable" if and only if the subsection starts with it;
                       from 1.1.0 an applicable level needs a "Use when: <text>" line
  Core sections        launch, fixtures and cleanup need content; a bare "N/A" is not content
  Level 3 applicable   paired "reasonCategory: X" and "browserNotViableReason: text" lines;
                       from 1.1.0 also "computerUseAuthorized: YYYY-MM-DD ..." (user opt-in)
  Level 3 restricted   from 1.1.0: table "Restricted" if and only if the subsection starts
                       with it; reasonCategory pairs are optional but must be well formed
  Last Confirmed       one line (or table row) per level:
                         L1: YYYY-MM-DD, <sha or branch>, <state> - <command or surface>
                       state is confirmed | unconfirmed | not applicable | FAILING baseline,
                       or restricted (L3 only, exactly when L3 is Restricted);
                       the trailing detail is required for confirmed and FAILING baseline

Standard library only. Error messages never echo suspected secret values.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

CURRENT_SCHEMA_VERSION: str = "1.1.1"
# Files declaring this version or later are held to the 1.1.0 level-status rules.
RESTRICTED_L3_SINCE: tuple[int, int, int] = (1, 1, 0)
VALID_DESKTOP_REASON_CATEGORIES: tuple[str, ...] = (
    "no-localhost-renderer",
    "os-level-ui",
    "native-shell-only",
    "external-auth-or-hardware",
)
REQUIRED_H2_HEADINGS: tuple[str, ...] = (
    "Verification Levels",
    "Launch, Reuse & Readiness",
    "Level Procedures",
    "Fixtures, Test Identity & Data Boundaries",
    "Observation & Cleanup",
    "Last Confirmed",
)
REQUIRED_H3_HEADINGS: tuple[str, ...] = (
    "Level 0: Unit & Deterministic Gate (Always Required)",
    "Level 1: CLI Verification",
    "Level 2: Browser Verification",
    "Level 3: Native Desktop UI (Computer Use)",
)

_CORE_SECTIONS = tuple(REQUIRED_H2_HEADINGS[i] for i in (1, 3, 4))
# A section whose words amount to one of these says nothing about the project.
_UNEXPLAINED = frozenset({"", "not applicable", "status not applicable", "n a", "na", "none"})

SKILL_RELATIVE_PATH = Path(".agents") / "skills" / "verify-app" / "SKILL.md"
MAX_FRONTMATTER_CHARS = 1024
EXIT_CODES = {"CURRENT": 0, "OUTDATED": 2, "INVALID": 1, "MISSING": 1}

_SEMVER = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)(?:\s+#+)?\s*$")
# What can start on a prose line: an escape, a code span, or a comment.
_INLINE_TOKEN = re.compile(r"\\.|`+|<!--")
_LIST_MARKER = re.compile(r"^\s*(?:(?:[-*+>]|\d+[.)])\s+)*")
_LEVEL_PREFIX = re.compile(r"^\|?\s*(?:L|Level\s*)([0-3])\b(.*)$", re.IGNORECASE)
_TABLE_STATUS = re.compile(r"^(required - baseline missing|not applicable|required|applicable|restricted)(?!\w)")
# Last Confirmed: every field is positional, so "never confirmed" cannot read as "confirmed".
_FIELD_SEP = r"(?:\s*[,;|]\s*|\s+[-\u2013\u2014]+\s+)"
_CONFIRMATION = re.compile(
    r"(?:\s*\([^)]*\))?(?:\s*[:|]\s*|\s+[-\u2013\u2014]+\s+)"
    r"(?P<date>\d{4}-\d{2}-\d{2})" + _FIELD_SEP +
    r"(?P<revision>[^\s,;|]+)" + _FIELD_SEP +
    r"(?P<state>unconfirmed|confirmed|not applicable|failing baseline|restricted)"
    r"(?:(?:\s*[,;|:]|\s+[-\u2013\u2014]+(?=\s|$))(?P<observed>.*))?\s*",
    re.IGNORECASE,
)
_NOT_A_REVISION = frozenset({"confirmed", "unconfirmed", "not", "never", "failing"})

# Unquoted YAML scalars that a loader would not read as a string.
_YAML_NON_STRING = re.compile(
    r"(?i:true|false|yes|no|on|off|null)|~"
    r"|[-+]?(?:0x[0-9a-fA-F_]+|0o?[0-7_]+|0b[01_]+)"
    r"|[-+]?(?:\d[\d_]*(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
    r"|[-+]?\.(?i:inf|nan)"
    r"|[-+]?\d+(?::[0-5]?\d)+(?:\.\d*)?"
    r"|\d{4}-\d\d?-\d\d?(?:(?:[Tt]|\s+)\d.*)?"
)
_YAML_NON_STRING_PREFIXES = ("[", "{", "&", "*", "!", "@", "`", "%")

_PLACEHOLDER_WORD = re.compile(r"\b(?:TBD|TODO|FIXME)\b")
# "<" must not follow a word character, so generics such as Map<K, V> are ignored.
_ANGLE_TOKEN = re.compile(r"(?<!\w)<([A-Za-z][^<>]*)>")
# Single-word template slots. Route and CLI parameters such as <id> or <name> stay legal.
_PLACEHOLDER_SLOTS = frozenset({
    "project", "project-name", "project_name", "command", "exact-command", "yyyy-mm-dd",
    "date", "sha", "commit-sha", "branch", "placeholder", "tbd", "todo",
})
_HTML_TAGS = frozenset({"a", "br", "img", "details", "summary", "sub", "sup", "kbd"})

_BEARER = re.compile(r"\bBearer\s+([A-Za-z0-9._~+/=-]{12,})")
_TOKEN_PATTERNS = (
    ("API secret key", re.compile(r"(?<![A-Za-z0-9])sk-(?=[A-Za-z_-]*\d)[A-Za-z0-9_-]{16,}")),
    ("GitHub token", re.compile(r"(?<![A-Za-z0-9])(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{22,})")),
    ("AWS access key id", re.compile(r"(?<![A-Za-z0-9])AKIA[0-9A-Z]{16}(?![A-Za-z0-9])")),
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
)
# A key may be quoted, code-spanned or emphasised; emphasis may also close right after
# the operator, as in "**Password:** value".
_ASSIGNMENT = re.compile(
    r"([A-Za-z_][A-Za-z0-9_-]*)\\?[\"'`*_]{0,6}[ \t]*(=(?!=)|:(?![:=/]))(?:[*_]{1,3}(?=[ \t]))?[ \t]*"
)
_SENSITIVE_NAME = re.compile(
    r"(?i:api[_-]?key|secret[_-]?key|access[_-]?key|private[_-]?key|secret|token|password|passwd|pwd)$"
    r"|_KEY$"
)
_QUOTED_VALUE = re.compile(r"([\"'])(.*?)\1")
_BARE_VALUE = re.compile(r"[^\s\"'`,;|]+")
_CODE_VALUE = re.compile(r"(`+)([^`\s]+)\1")  # code spans with spaces are commands, not values
_CODE_PIPE = re.compile(r"\s*(?:\|\||\|\s*(?:None|null|undefined)\b)")
_HARMLESS_VALUES = frozenset({
    "redacted", "changeme", "none", "null", "true", "false", "required", "optional",
    "set", "unset", "string", "n/a", "never", "yes", "no",
})


def parse_semver(version: str) -> tuple[int, int, int] | None:
    """Return (major, minor, patch) for a strict X.Y.Z string, else None."""
    match = _SEMVER.fullmatch(version) if isinstance(version, str) else None
    return tuple(int(part) for part in match.groups()) if match else None


# --- Frontmatter -----------------------------------------------------------

def _parse_scalar(raw: str) -> tuple[str | None, str | None]:
    """Parse one YAML scalar into (value, error)."""
    if raw.startswith(('"', "'")):
        pattern = r'"((?:[^"\\]|\\.)*)"' if raw[0] == '"' else r"'((?:[^']|'')*)'"
        match = re.fullmatch(pattern + r"\s*(?:#.*)?", raw)
        if not match:
            return None, "unterminated or malformed quote"
        return match.group(1), None
    value = re.sub(r"(?:^|\s+)#.*$", "", raw).strip()
    if value.startswith(("|", ">")):
        return None, "block scalars are not supported; use a single-line value"
    if ": " in value or value.endswith(":"):
        return None, "unquoted value containing ':' is not valid YAML"
    return value, None


def _is_yaml_string(raw: str) -> bool:
    if raw.startswith(('"', "'")):
        return True
    value = re.sub(r"(?:^|\s+)#.*$", "", raw).strip()
    return not (not value or value.startswith(_YAML_NON_STRING_PREFIXES)
                or _YAML_NON_STRING.fullmatch(value))


def _parse_frontmatter(lines: list[str]) -> tuple[dict, list[str]]:
    data: dict = {}
    errors: list[str] = []
    parent: str | None = None
    child_indent: int | None = None
    for number, line in enumerate(lines, start=2):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        where = f"frontmatter line {number}"
        indent = len(line) - len(line.lstrip(" "))
        if line[indent:].startswith("\t"):
            errors.append(f"{where}: tab indentation is not valid YAML")
            continue
        if indent or stripped.startswith("- "):
            if parent is None:
                errors.append(f"{where}: unexpected indented or list line")
                continue
            if parent != "metadata":
                continue  # nested content of keys this validator does not read
            child_indent = child_indent or indent
        match = re.fullmatch(r"([A-Za-z_][\w.-]*):(?:\s+(.*))?", stripped)
        if not match or (indent and indent != child_indent):
            errors.append(f"{where}: expected 'key: value'")
            continue
        key, raw = match.group(1), (match.group(2) or "").strip()
        target = data["metadata"] if indent else data
        if key in target:
            errors.append(f"{where}: duplicate key '{key}'")
            continue
        value, problem = _parse_scalar(raw)
        if problem:
            errors.append(f"{where}: {problem}")
        if indent:
            target[key] = value
            if not _is_yaml_string(raw):
                errors.append(f"{where}: metadata value '{key}' must be a string; quote it")
        elif key == "metadata":
            if raw:
                errors.append(f"{where}: 'metadata' must be an indented key/value map")
            parent, data[key] = key, {}
        else:
            parent = None if raw else key
            data[key] = value
    return data, errors


def _split_frontmatter(lines: list[str]) -> tuple[list[str] | None, int]:
    """Return (frontmatter lines, index of the first body line)."""
    if lines and lines[0].rstrip() == "---":
        for index in range(1, len(lines)):
            if lines[index].rstrip() == "---":
                return lines[1:index], index + 1
    return None, 0


def _check_frontmatter(block: list[str] | None, errors: list[str]) -> str | None:
    """Validate frontmatter and return the declared schema_version, if any."""
    if block is None:
        errors.append("missing YAML frontmatter delimited by leading '---' lines")
        return None
    if len("\n".join(block)) > MAX_FRONTMATTER_CHARS:
        errors.append(f"frontmatter exceeds {MAX_FRONTMATTER_CHARS} characters")
    data, parse_errors = _parse_frontmatter(block)
    errors.extend(parse_errors)
    if data.get("name") != "verify-app":
        errors.append("frontmatter 'name' must be 'verify-app'")
    if not (data.get("description") or "").startswith("Use when"):
        errors.append("frontmatter 'description' must be present and start with 'Use when'")
    metadata = data.get("metadata") or {}
    if metadata.get("generator") != "verify-app-setup":
        errors.append("frontmatter 'metadata.generator' must be 'verify-app-setup'")
    version = metadata.get("schema_version")
    if not version:
        errors.append("frontmatter 'metadata.schema_version' is missing")
        return None
    if parse_semver(version) is None:
        errors.append("frontmatter 'metadata.schema_version' must be a MAJOR.MINOR.PATCH version")
    return version


# --- Markdown body ---------------------------------------------------------

def _visible_text(line: str, commented: bool, closes_later: bool) -> tuple[str, bool]:
    """Return a prose line without its HTML comments, and whether one stays open after it.

    "<!--" inside a code span or after a backslash is literal, as is one that never closes.
    """
    start = 0  # where the next visible stretch begins
    if commented:
        end = line.find("-->")
        if end < 0:
            return "", True
        start = end + 3
    visible = []
    position = start
    while token := _INLINE_TOKEN.search(line, position):
        position = token.end()
        text = token.group()
        if text.startswith("`"):
            closing = re.compile(f"(?<!`){text}(?!`)").search(line, position)
            position = closing.end() if closing else position
        elif text == "<!--":
            end = line.find("-->", token.start() + 2)  # "<!-->" is a whole comment
            if end >= 0:
                visible.append(line[start:token.start()])
                start = position = end + 3
            elif closes_later:
                visible.append(line[start:token.start()])
                return "".join(visible), True
    visible.append(line[start:])
    return "".join(visible), False


class _Document:
    """Body lines with fenced code blocks identified and HTML comments removed.

    'lines' is the file as written; 'visible' is what structure and evidence are read from.
    Code lines are the same in both.
    """

    def __init__(self, lines: list[str], start: int):
        self.lines = lines
        self.visible = list(lines)
        self.start = start
        self.unclosed_comment = False
        self.code: set[int] = set()
        self.delimiters: set[int] = set()
        self.headings: list[tuple[int, str, int]] = []  # (level, title, line index)
        fence: str | None = None
        commented = False
        last_closer = max((i for i, line in enumerate(lines) if "-->" in line), default=-1)
        for index in range(start, len(lines)):
            if fence is None:
                # A line that starts inside a comment, or with one, opens no fence or heading.
                match = None if commented else _FENCE.match(lines[index])
                if match and not (match.group(1)[0] == "`" and "`" in match.group(2)):
                    fence = match.group(1)
                    self.delimiters.add(index)
                    self.code.add(index)
                    continue
                markdown = not commented and not lines[index].lstrip().startswith("<!--")
                text, commented = _visible_text(lines[index], commented, index < last_closer)
                self.visible[index] = text
                # Only an opener that never closes survives at the start of a visible line.
                if re.match(r" {0,3}<!--", text):
                    self.unclosed_comment = True
                heading = _HEADING.match(text) if markdown else None
                if heading:
                    self.headings.append((len(heading.group(1)), heading.group(2), index))
                continue
            match = _FENCE.match(lines[index])
            self.code.add(index)
            if (match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence)
                    and not match.group(2).strip()):
                self.delimiters.add(index)
                fence = None
        self.unclosed_fence = fence is not None

    def section(self, level: int, title: str) -> range | None:
        """Line indices below the first matching heading, up to its next peer or parent."""
        for found_level, found_title, index in self.headings:
            if found_level == level and found_title == title:
                end = next((i for lv, _, i in self.headings if i > index and lv <= level), len(self.lines))
                return range(index + 1, end)
        return None

    def prose(self, span: range) -> list[str]:
        return [self.visible[i] for i in span if i not in self.code]

    def has_content(self, span: range) -> bool:
        """True if the section holds any text or code beyond comments and fence markers."""
        text = "\n".join(self.visible[i] for i in span if i not in self.delimiters)
        return bool(re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL).strip())


def _clean(line: str) -> str:
    """Strip list markers and emphasis so 'key: value' lines match however they are styled."""
    return _LIST_MARKER.sub("", line).replace("*", "").replace("`", "").strip()


def _declares(doc: _Document, span: range, marker: str) -> bool:
    """True if the first visible text is the given status marker outside code."""
    for index in span:
        text = _clean(doc.visible[index]).lstrip("_ ")
        if text:
            text = re.sub(r"^status\s*:\s*", "", text, flags=re.IGNORECASE)
            return index not in doc.code and text.lower().startswith(marker)
    return False


def _declares_not_applicable(doc: _Document, span: range) -> bool:
    return _declares(doc, span, "not applicable")


def _says_something(doc: _Document, span: range) -> bool:
    """True if a section holds content or explains why it is not applicable."""
    skipped = doc.delimiters | {index for _, _, index in doc.headings}
    text = "\n".join(doc.visible[i] for i in span if i not in skipped)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    return " ".join(re.findall(r"[^\W_]+", text.lower())) not in _UNEXPLAINED


def _check_headings(doc: _Document, level: int, required: tuple[str, ...], span: range,
                    errors: list[str]) -> None:
    marker = "#" * level
    positions = []
    for title in required:
        found = [i for lv, t, i in doc.headings if lv == level and t == title and i in span]
        if not found:
            where = " under '## Level Procedures'" if level == 3 else ""
            errors.append(f"missing required heading '{marker} {title}'{where}")
            continue
        if len(found) > 1:
            errors.append(f"duplicate heading '{marker} {title}'")
        positions.append(found[0])
    if positions != sorted(positions):
        errors.append(f"required '{marker}' headings are out of order; expected: {', '.join(required)}")


def _check_structure(doc: _Document, errors: list[str]) -> None:
    if doc.unclosed_fence:
        errors.append("unclosed code fence")
    if doc.unclosed_comment:
        errors.append("unclosed HTML comment")
    first_h1 = next((h for h in doc.headings if h[0] == 1), None)
    first_h2 = next((h for h in doc.headings if h[0] == 2), None)
    if (first_h1 is None or not re.match(r"Verify\s+\S", first_h1[1])
            or (first_h2 and first_h1[2] > first_h2[2])):
        errors.append("missing '# Verify <name>' title before the first '##' heading")
    _check_headings(doc, 2, REQUIRED_H2_HEADINGS, range(doc.start, len(doc.lines)), errors)
    for title in _CORE_SECTIONS:
        span = doc.section(2, title)
        if span is not None and not _says_something(doc, span):
            errors.append(f"'## {title}' needs project content, or 'Not Applicable' with the reason")
    procedures = doc.section(2, "Level Procedures")
    if procedures is None:
        return
    _check_headings(doc, 3, REQUIRED_H3_HEADINGS, procedures, errors)
    for title in REQUIRED_H3_HEADINGS:
        span = doc.section(3, title)
        if span is not None and not doc.has_content(span):
            errors.append(f"'### {title}' is empty")
        elif span is not None and not _says_something(doc, span):
            errors.append(f"'### {title}' needs project content, or 'Not Applicable' with the reason")


def _table_statuses(doc: _Document, span: range) -> dict[int, list[str | None]]:
    """Map level number to the status of each of its rows (None when unrecognised or blank)."""
    rows = [
        [cell.replace("*", "").replace("`", "").replace("_", "").strip()
         for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        for line in doc.prose(span) if line.strip().startswith("|")
    ]
    if not rows:
        return {}
    header = [cell.lower() for cell in rows[0]]
    column = header.index("status") if "status" in header else 1
    statuses: dict[int, list[str | None]] = {}
    for cells in rows:
        level = _LEVEL_PREFIX.match(cells[0])
        if not level:
            continue
        raw = cells[column] if column < len(cells) else ""
        normalized = " ".join(re.sub(r"\s*[-–—]+\s*", " - ", raw).split()).lower()
        match = _TABLE_STATUS.match(normalized)
        statuses.setdefault(int(level.group(1)), []).append(match.group(1) if match else None)
    return statuses


def _check_levels(doc: _Document, errors: list[str], modern: bool) -> dict[int, list[str | None]]:
    """Check level statuses and procedures; return the table statuses by level.

    'modern' applies the 1.1.0 rules: L1/L2 are Applicable or Not Applicable with a
    'Use when:' line, and L3 is Restricted unless the user explicitly authorized computer use.
    """
    levels_span = doc.section(2, "Verification Levels")
    statuses: dict[int, list[str | None]] = {}
    if levels_span is not None:
        statuses = _table_statuses(doc, levels_span)
        for level in range(4):
            if level not in statuses:
                errors.append(f"Verification Levels: missing L{level} table row")
                continue
            if len(statuses[level]) > 1:
                errors.append(f"Verification Levels: duplicate L{level} row")
            if level == 0:
                allowed = ("required", "required - baseline missing")
                expected = "'Required' or 'Required - Baseline Missing' (L0 is always required)"
            elif not modern:
                allowed = ("required", "applicable", "not applicable")
                expected = "'Applicable', 'Required', or 'Not Applicable'"
            elif level < 3:
                allowed = ("applicable", "not applicable")
                expected = ("'Applicable' or 'Not Applicable'; record a preference "
                            "in a 'Use when:' line instead of 'Required'")
            else:
                allowed = ("restricted", "applicable", "not applicable")
                expected = "'Restricted', 'Applicable', or 'Not Applicable'"
            if any(status not in allowed for status in statuses[level]):
                errors.append(f"Verification Levels: L{level} status must be {expected}")

    for level in (1, 2, 3):
        title = REQUIRED_H3_HEADINGS[level]
        span = doc.section(3, title)
        if span is None or not doc.has_content(span):
            continue  # already reported as missing or empty
        marked = _declares_not_applicable(doc, span)
        contradicting = ("required", "applicable", "restricted") if marked else ("not applicable",)
        if any(status in contradicting for status in statuses.get(level, [])):
            errors.append(f"L{level}: table status and '### {title}' disagree; "
                          "mark Not Applicable in both or neither")
        if modern and level < 3 and not marked and not any(
                re.match(r"Use when\s*:\s*\S", _clean(line)) for line in doc.prose(span)):
            errors.append(f"L{level} is applicable: add a 'Use when:' line saying which changes it suits")

    l0_span = doc.section(3, REQUIRED_H3_HEADINGS[0])
    l0_prose = doc.prose(l0_span) if l0_span is not None else []
    if l0_span is not None and _declares_not_applicable(doc, l0_span):
        errors.append("L0 cannot be marked Not Applicable; it is always required")
    baseline_missing = ("required - baseline missing" in statuses.get(0, [])
                        or "baseline missing" in "\n".join(l0_prose).lower())
    if baseline_missing:
        candidates = l0_prose + (doc.prose(levels_span) if levels_span is not None else [])
        if not any(re.match(r"Gap\s*:\s*\S", _clean(line)) for line in candidates):
            errors.append("L0 'Baseline Missing' requires a non-empty 'Gap:' line")

    l3_span = doc.section(3, REQUIRED_H3_HEADINGS[3])
    if l3_span is None:
        return statuses
    l3_statuses = statuses.get(3, [])
    # L3 counts as applicable if either the table or the subsection says so.
    if (all(status in (None, "not applicable") for status in l3_statuses)
            and _declares_not_applicable(doc, l3_span)):
        return statuses
    restricted = False
    if modern:
        marked = _declares(doc, l3_span, "restricted")
        table = "restricted" in l3_statuses
        if marked != table:
            errors.append(f"L3: table status and '### {REQUIRED_H3_HEADINGS[3]}' disagree; "
                          "mark Restricted in both or neither")
        restricted = marked or table
    categories: list[str] = []
    reasons: list[str] = []
    authorizations: list[str] = []
    for line in doc.prose(l3_span):
        match = re.match(r"(reasonCategory|browserNotViableReason|computerUseAuthorized)\s*:(.*)$",
                         _clean(line))
        if match:
            value = match.group(2).strip()
            {"reasonCategory": categories, "browserNotViableReason": reasons,
             "computerUseAuthorized": authorizations}[match.group(1)].append(value)
    choices = ", ".join(VALID_DESKTOP_REASON_CATEGORIES)
    if restricted:
        if authorizations:
            errors.append("L3 is Restricted: remove 'computerUseAuthorized:' or mark L3 Applicable")
        if not (categories or reasons):
            return statuses  # listing the unverifiable desktop surfaces is optional
    elif not categories:
        errors.append(f"L3 is applicable: requires a 'reasonCategory:' line ({choices})")
    if any(c.rstrip(".") not in VALID_DESKTOP_REASON_CATEGORIES for c in categories):
        errors.append(f"L3 has an invalid reasonCategory; use one of: {choices}")
    filled = sum(1 for reason in reasons if reason)
    if not filled or filled != len(reasons) or filled != len(categories):
        errors.append("L3: each reasonCategory needs one non-empty 'browserNotViableReason:' line")
    if modern and not restricted and not any(_valid_date_prefix(a) for a in authorizations):
        errors.append("L3 is Applicable: requires 'computerUseAuthorized: YYYY-MM-DD' recording the "
                      "user's explicit opt-in; otherwise mark L3 Restricted")
    return statuses


def _valid_date_prefix(text: str) -> bool:
    match = re.match(r"(\d{4}-\d{2}-\d{2})(?!\d)", text)
    if not match:
        return False
    try:
        datetime.date.fromisoformat(match.group(1))
    except ValueError:
        return False
    return True


def _confirmation_problem(level: int, remainder: str, l3_restricted: bool = False) -> str | None:
    """Return why the text after 'L<n>' is not a usable confirmation record, or None."""
    entry = _CONFIRMATION.fullmatch(remainder.rstrip().rstrip("|").rstrip())
    if not entry or entry["revision"].lower() in _NOT_A_REVISION:
        return ("must read 'YYYY-MM-DD, <sha or branch>, <state> - <command or surface>' with state "
                "confirmed, unconfirmed, not applicable, FAILING baseline, or restricted (L3)")
    try:
        datetime.date.fromisoformat(entry["date"])
    except ValueError:
        return "has an invalid date"
    state = entry["state"].lower()
    if state in ("confirmed", "failing baseline") and not (entry["observed"] or "").strip(" |.,;:-\u2013\u2014"):
        return "must record the command or surface observed"
    if level == 0 and state == "not applicable":
        return "cannot be 'not applicable'; L0 is always required"
    if state == "restricted" and not l3_restricted:
        return ("can be 'restricted' only for L3 while its status is Restricted"
                if level == 3 else "cannot be 'restricted'; only L3 can be restricted")
    if level == 3 and l3_restricted and state != "restricted":
        return "must be 'restricted' while L3 is Restricted"
    return None


def _check_last_confirmed(doc: _Document, errors: list[str], l3_restricted: bool = False) -> None:
    span = doc.section(2, "Last Confirmed")
    if span is None:
        return
    seen: set[int] = set()
    for line in doc.prose(span):
        match = _LEVEL_PREFIX.match(_clean(line))
        if not match:
            continue
        level = int(match.group(1))
        if level in seen:
            errors.append(f"Last Confirmed: duplicate L{level} line")
        seen.add(level)
        problem = _confirmation_problem(level, match.group(2), l3_restricted)
        if problem:
            errors.append(f"Last Confirmed: L{level} {problem}")
    errors.extend(f"Last Confirmed: missing L{level} line" for level in range(4) if level not in seen)


# --- Placeholders and secrets ----------------------------------------------

def _is_placeholder_token(inner: str) -> bool:
    if inner != inner.strip() or inner.endswith("/") or any(c in inner for c in ("://", "@", "=")):
        return False
    words = inner.split()
    if words[0].lower() in _HTML_TAGS:
        return False
    return len(words) > 1 or inner.lower() in _PLACEHOLDER_SLOTS


def _check_placeholders(lines: list[str], code: set[int], errors: list[str]) -> None:
    for index, line in enumerate(lines):
        if index in code:
            continue
        found = _PLACEHOLDER_WORD.findall(line)
        found += [f"<{inner}>" for inner in _ANGLE_TOKEN.findall(line) if _is_placeholder_token(inner)]
        errors.extend(f"line {index + 1}: unfilled placeholder '{token[:60]}'" for token in found)


def _is_harmless_value(value: str) -> bool:
    return (
        not value
        or value.startswith(("$", "<", "{", "%", "[", "(", "...", "…", "env:", "process.env", "os.environ"))
        or not value.strip("*xX.-_•")
        or value.lower() in _HARMLESS_VALUES
        or value.lower().startswith(("your-", "your_"))
        or "(" in value  # a call such as getToken()
        or re.fullmatch(r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+", value) is not None  # env var name
        or re.fullmatch(r"[A-Za-z_]+(?:\.[A-Za-z_]+)+", value) is not None  # attribute access
    )


def _assigns_literal(line: str, match: re.Match) -> bool:
    name, operator = match.group(1).strip("_"), match.group(2)  # "__password__" is "password"
    if name == "PWD" or not _SENSITIVE_NAME.search(name):
        return False
    rest = line[match.end():].lstrip("\\")
    quoted = _QUOTED_VALUE.match(rest)
    if quoted:
        return not _is_harmless_value(quoted.group(2))
    found = _CODE_VALUE.match(rest)
    # After an odd number of backticks the next one closes the key's own code span.
    if found and line[:match.end()].count("`") % 2 == 0:
        value = found.group(2)
    else:
        found = _BARE_VALUE.match(rest)
        if not found:
            return False
        value = found.group(0)
    # Drop punctuation and closing emphasis; an all-asterisk mask stays harmless.
    if _is_harmless_value(value.rstrip(".}])*_")):
        return False
    if operator == "=":
        return True
    # "name: value" is a literal when the value stands alone; trailing words make it prose.
    tail = rest[found.end():]
    # The assignment ends with its table cell. Rows need no leading pipe, so without one only
    # recognisable code ("a || b", "str | None") keeps the pipe as part of the line.
    if line.lstrip(" \t>").startswith("|") or not _CODE_PIPE.match(tail):
        tail = re.split(r"(?<!\\)\|", tail)[0]
    tail = tail.split("#")[0].strip()
    return not tail.strip("`,;|.}])*_ ") or re.match(r"[,;]\s*[\w-]+\s*[:=]", tail) is not None


def _check_secrets(lines: list[str], errors: list[str]) -> None:
    """Scan every line, code blocks included."""
    for number, line in enumerate(lines, start=1):
        kinds = [label for label, pattern in _TOKEN_PATTERNS if pattern.search(line)]
        for token in _BEARER.findall(line):
            token = token.rstrip(".")
            if "." in token or any(c.isdigit() for c in token):
                kinds.append("Bearer token")
        kinds += [f"literal assigned to {m.group(1)}" for m in _ASSIGNMENT.finditer(line)
                  if _assigns_literal(line, m)]
        if kinds:
            errors.append(f"line {number}: suspected secret ({kinds[0]}); document the env var name only")


# --- Entry points -----------------------------------------------------------

def check_verify_app(target: Path | str, current_version: str = CURRENT_SCHEMA_VERSION) -> dict:
    """Validate a verify-app skill given its SKILL.md path or the repository root."""
    current = parse_semver(current_version)
    if current is None:
        raise ValueError(f"current_version must be MAJOR.MINOR.PATCH, got {current_version!r}")
    path = Path(target)
    if path.is_dir():
        path = path / SKILL_RELATIVE_PATH

    result = {
        "status": "INVALID",
        "exitCode": EXIT_CODES["INVALID"],
        "path": str(path),
        "foundVersion": None,
        "currentVersion": current_version,
        "breaking": False,
        "patchBehind": False,
        "upgradeHint": None,
        "errors": [],
    }
    errors: list[str] = result["errors"]

    def finish(status: str) -> dict:
        result["status"], result["exitCode"] = status, EXIT_CODES[status]
        return result

    if not path.is_file():
        errors.append(f"file not found: {path}")
        return finish("MISSING")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        errors.append(f"cannot read file as UTF-8: {type(exc).__name__}")
        return finish("INVALID")

    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    frontmatter, body_start = _split_frontmatter(lines)
    result["foundVersion"] = _check_frontmatter(frontmatter, errors)
    doc = _Document(lines, body_start)
    _check_structure(doc, errors)
    declared = parse_semver(result["foundVersion"] or "")
    modern = declared is None or declared >= RESTRICTED_L3_SINCE
    statuses = _check_levels(doc, errors, modern)
    l3_span = doc.section(3, REQUIRED_H3_HEADINGS[3])
    l3_restricted = modern and ("restricted" in statuses.get(3, []) or (
        l3_span is not None and _declares(doc, l3_span, "restricted")))
    _check_last_confirmed(doc, errors, l3_restricted)
    _check_placeholders(lines, doc.code, errors)
    _check_secrets(lines, errors)
    if errors:
        return finish("INVALID")

    found = parse_semver(result["foundVersion"])
    if found[:2] < current[:2]:
        result["breaking"] = found[0] < current[0]
        impact = " (breaking schema changes)" if result["breaking"] else ""
        result["upgradeHint"] = (f"Run /verify-app-setup to upgrade verify-app from "
                                 f"{result['foundVersion']} to {current_version}{impact}.")
        return finish("OUTDATED")
    result["patchBehind"] = found[:2] == current[:2] and found[2] < current[2]
    return finish("CURRENT")


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):  # argparse defaults to 2, which means OUTDATED here
        self.print_usage(sys.stderr)
        self.exit(1, f"{self.prog}: error: {message}\n")


def main(argv: list[str] | None = None) -> int:
    parser = _Parser(description="Validate a project-local verify-app skill.")
    parser.add_argument("target", help="repository root or path to the verify-app SKILL.md")
    parser.add_argument("--json", action="store_true", help="print the full result as JSON")
    parser.add_argument("--current-version", default=CURRENT_SCHEMA_VERSION,
                        help="schema version to compare against (default: %(default)s)")
    args = parser.parse_args(argv)
    if parse_semver(args.current_version) is None:
        parser.error("--current-version must be MAJOR.MINOR.PATCH")

    result = check_verify_app(args.target, current_version=args.current_version)
    if args.json:
        print(json.dumps(result, indent=2))
        return result["exitCode"]

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    version = result["foundVersion"] or "unknown"
    print(f"{result['status']}: {result['path']} (schema {version}, current {result['currentVersion']})")
    if result["patchBehind"]:
        print("  note: patch release behind; no upgrade required")
    if result["upgradeHint"]:
        print(f"  {result['upgradeHint']}")
    for error in result["errors"]:
        print(f"  - {error}")
    return result["exitCode"]


if __name__ == "__main__":
    sys.exit(main())
