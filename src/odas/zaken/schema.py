"""Canonical frontmatter serialization and validation.

Field declarations themselves live in `odas.config`; this module only reads them.
"""

from __future__ import annotations

import json

import yaml

from odas import textfile
from odas.fields import Field

__all__ = [
    "declared",
    "dump",
    "undeclared",
    "validate",
]

_UNKNOWN_FIELD = Field(hint="onbekend veld (niet in schema)")


def _needs_quote(value: str) -> bool:
    if value == "":
        return False
    if value != value.strip() or any(c in value for c in "#:\n"):
        return True
    return value[0] in "!&*?|>%@`\"'[]{},-" or not _reads_back(value, value)


def _reads_back(written: str, value: str) -> bool:
    """Whether YAML reads `written` as the text `value`. A bare `no` is a boolean to YAML."""
    try:
        return textfile.parse(f"---\nkey: {written}\n---\n")[0] == {"key": value}
    except (yaml.YAMLError, ValueError):  # a date that does not exist is a `ValueError`
        return False


def _dump_value(value: str) -> str:
    """The value as it stands in the file: bare when that is safe, else in quotes."""
    if not _needs_quote(value):
        return value
    quoted = json.dumps(value, ensure_ascii=False)
    if _reads_back(quoted, value):
        return quoted
    # JSON leaves a few characters raw that YAML refuses, such as `\x7f`.
    escaped: str = yaml.safe_dump(value, allow_unicode=True, default_style='"', width=float("inf"))
    return escaped.rstrip("\n")


def _dump_field(key: str, f: Field, value: str) -> list[str]:
    comment = f.comment(key)
    if f.multi and value:
        line = f"{key}:"
        if comment:
            line = f"{line.ljust(24)} # {comment}"
        items = [
            f"  - {_dump_value(item)}" for item in (s.strip() for s in value.split(",")) if item
        ]
        return [line, *items]
    line = f"{key}: {_dump_value(value)}".rstrip()
    if comment:
        line = f"{line.ljust(24)} # {comment}"
    return [line]


def dump(values: dict[str, str], body: str, fields: dict[str, Field]) -> str:
    """Serialize canonical frontmatter (all fields, in order, documented) + body.

    Keys not in `fields` are kept at the end: a schema change must never silently
    drop data that is already on disk.
    """

    def clean(key: str) -> str:
        return (values.get(key) or "").strip().replace("\n", " ")

    lines = ["---"]
    written = set()
    for key, f in fields.items():
        for k in f.disk_keys(key):
            lines += _dump_field(k, f, clean(k))
            written.add(k)
    for key in values:
        if key not in written:
            lines += _dump_field(key, _UNKNOWN_FIELD, clean(key))
    lines.append("---")
    return "\n".join(lines) + "\n\n" + body.strip() + "\n"


def declared(values: dict[str, str], fields: dict[str, Field]) -> dict[str, str]:
    """The values this schema declares, for a writer that fills in fixed keys.

    Any other key would stand on disk as an unknown field. Never pass what a person
    typed: that is kept, declared or not.
    """
    return {k: v for k, v in values.items() if k in fields}


def undeclared(fm: dict[str, str], fields: dict[str, Field]) -> dict[str, str]:
    """The on-disk keys this schema does not declare, in file order.

    A schema change leaves keys behind. They are shown and kept, never hidden and
    never dropped: the page and the file must give the same answer.
    """
    declared = {k for key, f in fields.items() for k in f.disk_keys(key)}
    return {k: v for k, v in fm.items() if k not in declared}


def validate(fm: dict[str, str], fields: dict[str, Field]) -> None:
    """Raise ValueError (Dutch) if a required field is empty or an enum value is unknown."""
    for key, f in fields.items():
        f.check(key, fm)
