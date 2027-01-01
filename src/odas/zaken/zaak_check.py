"""Validate every case on disk: its index.md, the names and frontmatter of its log entries."""

from __future__ import annotations

from dataclasses import dataclass

import yaml

from odas import textfile
from odas.config import default_type_name, log_fields, type_fields
from odas.fields import Field
from odas.zaken import schema
from odas.zaken.zaak import ENTRY_GRAMMAR, list_folders, parse_entry_name


@dataclass
class ZaakProblem:
    ref: str  # folder name
    path: str  # file relative to zaken/, e.g. zk-123-x/index.md
    message: str  # Dutch error


def _check_text(text: str, fields: dict[str, Field] | None = None) -> str | None:
    """Parse + validate frontmatter; return a Dutch error message, or None if valid.

    `fields=None` resolves them from the record's own `soort:` -- what an index.md
    is validated against depends on its type. Only then is a key the soort does not
    declare reported: a soort change keeps the key, but drops what it means.
    """
    try:
        fm, _ = textfile.parse(text)
    except yaml.YAMLError as e:
        return f"Ongeldige frontmatter: {e}"
    soort = fm.get("soort") or default_type_name() if fields is None else ""
    checked = type_fields(soort) if fields is None else fields
    try:
        schema.validate(fm, checked)
    except ValueError as e:
        return str(e)
    if soort and (extra := schema.undeclared(fm, checked)):
        return f"Soort {soort} kent het veld {', '.join(extra)} niet."
    return None


def check_all() -> list[ZaakProblem]:
    """Scan every zaak folder for parse/schema problems in index.md and log entries."""
    problems: list[ZaakProblem] = []
    for folder in list_folders():
        zid = folder.name
        index = folder / "index.md"
        if not index.is_file():
            problems.append(ZaakProblem(zid, f"{zid}/index.md", "index.md ontbreekt."))
        elif msg := _check_text(index.read_text(encoding="utf8", errors="replace")):
            problems.append(ZaakProblem(zid, f"{zid}/index.md", msg))

        log_dir = folder / "log"
        if not log_dir.is_dir():
            continue
        for p in sorted(log_dir.iterdir()):
            stem = p.name[:-3] if p.is_file() and p.suffix == ".md" else p.name
            parsed = parse_entry_name(stem)
            if parsed is None:
                problems.append(
                    ZaakProblem(
                        zid, f"{zid}/log/{p.name}", f"Naam volgt niet het patroon {ENTRY_GRAMMAR}."
                    )
                )
                continue
            if not parsed[1]:
                problems.append(
                    ZaakProblem(
                        zid,
                        f"{zid}/log/{p.name}",
                        f"Naam mist een volgletter; hernoem naar {ENTRY_GRAMMAR}.",
                    )
                )
            entry = p if p.is_file() else p / "index.md"
            if entry.is_file() and (
                msg := _check_text(entry.read_text(encoding="utf8", errors="replace"), log_fields())
            ):
                problems.append(ZaakProblem(zid, f"{zid}/log/{p.name}", msg))
    return problems
