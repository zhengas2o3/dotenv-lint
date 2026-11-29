"""Core logic for dotenv-lint: parse and lint ``.env`` files.

Rules (errors unless noted):
- ``no-equals``: a non-comment, non-empty line without ``=``
- ``invalid-key``: key is not ``[A-Za-z_][A-Za-z0-9_]*``
- ``unbalanced-quote``: value starts with a quote but never closes it
- ``duplicate-key``: the same key appears more than once
- ``empty-value`` (warning): a key with an empty value
- ``unquoted-spaces`` (warning): an unquoted value containing whitespace
- ``missing-key`` / ``extra-key``: compared against a template file

Pure Python standard library.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

__all__ = [
    "Entry",
    "Issue",
    "parse_env",
    "lint_env",
    "compare_keys",
]

_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass
class Entry:
    """One ``KEY=VALUE`` assignment from a ``.env`` file."""

    key: str
    value: str
    raw: str
    line: int
    quoted: str | None  # None, "single" or "double"


@dataclass
class Issue:
    """One problem found while parsing or linting."""

    code: str
    message: str
    line: int
    severity: str = "error"  # "error" or "warning"


def parse_env(text):
    """Parse ``.env`` text.

    Returns ``(entries, issues)``. Lines starting with ``#`` and blank
    lines are ignored; a leading ``export `` is stripped. Inline comments
    (`` # ...``) are removed from unquoted values only.
    """
    entries = []
    issues = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        if "=" not in line:
            issues.append(
                Issue(
                    "no-equals",
                    f"Line {lineno} has no '=': {raw.strip()!r}",
                    lineno,
                )
            )
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if not _KEY_RE.match(key):
            issues.append(
                Issue(
                    "invalid-key",
                    f"Invalid key {key!r} at line {lineno}",
                    lineno,
                )
            )
            continue
        quoted = None
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            quoted = "double" if value[0] == '"' else "single"
            value = value[1:-1]
        elif value.startswith(('"', "'")):
            issues.append(
                Issue(
                    "unbalanced-quote",
                    f"Unbalanced quote in value of {key!r} at line {lineno}",
                    lineno,
                )
            )
        if quoted is None:
            if " #" in value:
                value = value.split(" #", 1)[0].rstrip()
            if " " in value or "\t" in value:
                issues.append(
                    Issue(
                        "unquoted-spaces",
                        f"Value of {key!r} contains unquoted whitespace "
                        f"at line {lineno}",
                        lineno,
                        "warning",
                    )
                )
        entries.append(Entry(key=key, value=value, raw=raw, line=lineno, quoted=quoted))
    return entries, issues


def lint_env(entries, parse_issues=None, template=None):
    """Lint parsed entries; return a list of :class:`Issue`.

    *template* is an optional list of entries (e.g. from a
    ``.env.example`` file) to check required/extra keys against.
    """
    issues = list(parse_issues or [])
    seen = {}
    for entry in entries:
        if entry.key in seen:
            issues.append(
                Issue(
                    "duplicate-key",
                    f"Duplicate key {entry.key!r} (first at line {seen[entry.key]})",
                    entry.line,
                )
            )
        else:
            seen[entry.key] = entry.line
        if entry.value == "":
            issues.append(
                Issue(
                    "empty-value",
                    f"Key {entry.key!r} has an empty value",
                    entry.line,
                    "warning",
                )
            )
    if template is not None:
        env_keys = {entry.key for entry in entries}
        template_keys = {entry.key for entry in template}
        for key in sorted(template_keys - env_keys):
            issues.append(
                Issue(
                    "missing-key",
                    f"Key {key!r} is in the template but missing here",
                    0,
                )
            )
        for key in sorted(env_keys - template_keys):
            issues.append(
                Issue(
                    "extra-key",
                    f"Key {key!r} is not in the template",
                    0,
                )
            )
    return issues


def compare_keys(template_entries, env_entries):
    """Compare key sets; return ``{"missing": [...], "extra": [...]}``."""
    template_keys = {entry.key for entry in template_entries}
    env_keys = {entry.key for entry in env_entries}
    return {
        "missing": sorted(template_keys - env_keys),
        "extra": sorted(env_keys - template_keys),
    }
