"""A text file with frontmatter: `key: value` lines between `---`, then the body.

This module knows no schema. A file whose fields are declared is written from
`odas.zaken.schema.dump`.
"""

from __future__ import annotations

import os
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml


def _coerce(value: Any) -> str:
    """Frontmatter values are always strings; normalize what yaml gives back."""
    if value is None:
        return ""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, list):
        return ", ".join(_coerce(v) for v in value)
    return str(value)


def parse(text: str) -> tuple[dict[str, str], str]:
    """Split a text into (frontmatter, body). Raises yaml.YAMLError on bad frontmatter."""
    if not text.startswith("---"):
        return {}, text.strip()
    parts = text.split("---", 2)
    if len(parts) != 3:
        raise yaml.YAMLError("Frontmatter-blok is niet afgesloten met ---.")
    # The C parser: a page reads every case from disk, and the Python one is many times slower.
    loaded = yaml.load(parts[1], Loader=yaml.CSafeLoader) or {}
    if not isinstance(loaded, dict):
        raise yaml.YAMLError("Frontmatter moet een lijst 'sleutel: waarde' regels zijn.")
    return {str(k): _coerce(v) for k, v in loaded.items()}, parts[2].strip()


def parse_or_raw(raw: str) -> tuple[dict[str, str], str, bool]:
    """Parse raw text; on bad frontmatter fall back to (empty fm, raw as body, True)."""
    try:
        fm, body = parse(raw)
        return fm, body, False
    except Exception:
        return {}, raw, True


def read(path: Path) -> tuple[dict[str, str], str]:
    """The (frontmatter, body) of a file. Raises yaml.YAMLError on bad frontmatter."""
    return parse(path.read_text(encoding="utf8"))


def write(path: Path, values: dict[str, Any], body: str) -> None:
    """Write frontmatter + body for a file that owns no schema: a law, a cache file."""
    dumped = yaml.safe_dump(values, sort_keys=False, allow_unicode=True)
    write_text(path, f"---\n{dumped}---\n\n{body.strip()}\n")


def write_text(path: Path, text: str) -> None:
    """Write via a sibling .tmp + os.replace, so a reader never sees a half file."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf8")
    os.replace(tmp, path)
