"""Write, update and list the laws a data dir tracks: one file per article.

The text comes from the government's register through `wetten_fetch`.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

from odas import schema
from odas.wetten_fetch import Law, fetch


def slug_artikel(nr: str) -> str:
    """`3.3` -> `artikel_3-3`; Awb's `1:3` -> `artikel_1-3`."""
    return "artikel_" + nr.replace(".", "-").replace(":", "-")


def write(root: Path, slug: str, law: Law) -> None:
    """Write `_wet.md` and one `artikel_*.md` per article, overwriting the law's
    subfolder. Idempotent: the same toestand in always produces the same files.
    """
    folder = root / slug
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.md"):
        old.unlink()

    fetched_at = datetime.now(UTC).replace(microsecond=0).isoformat()
    toc_lines: list[str] = []
    last_hoofdstuk: str | None = None
    last_secties: list[str] = []
    for a in law.articles:
        if a.hoofdstuk != last_hoofdstuk:
            if a.hoofdstuk:
                toc_lines.append(f"\n## Hoofdstuk {a.hoofdstuk}\n")
            last_hoofdstuk, last_secties = a.hoofdstuk, []
        for depth, sectie in enumerate(a.secties):
            if depth >= len(last_secties) or last_secties[depth] != sectie:
                toc_lines.append(f"\n### {sectie}\n")
        last_secties = a.secties
        toc_lines.append(f"- Artikel {a.nr} — {a.titel}" if a.titel else f"- Artikel {a.nr}")
    wet_fm = {
        "bwb_id": law.bwb_id,
        "title": law.title,
        "short_title": law.short_title,
        "valid_from": law.valid_from,
        "fetched_at": fetched_at,
        "source": law.source,
    }
    # A chapter whose first section follows it at once would leave two blank lines.
    toc = re.sub(r"\n{3,}", "\n\n", "\n".join(toc_lines))
    (folder / "_wet.md").write_text(schema.frontmatter(wet_fm, toc), encoding="utf8")

    for a in law.articles:
        art_fm = {
            "wet": law.title,
            "artikel": a.nr,
            **({"hoofdstuk": a.hoofdstuk} if a.hoofdstuk else {}),
            "valid_from": law.valid_from,
            "source": law.source,
        }
        path = folder / f"{slug_artikel(a.nr)}.md"
        path.write_text(schema.frontmatter(art_fm, a.text), encoding="utf8")


def add(root: Path, bwb_id: str, slug: str) -> Law:
    """Fetch a law by its BWB-ID and write it under `root/<slug>/`."""
    law = fetch(bwb_id)
    write(root, slug, law)
    return law


def update(root: Path, slug: str) -> Law:
    """Refetch a tracked law, using the `bwb_id` its own `_wet.md` already carries."""
    wet_md = root / slug / "_wet.md"
    if not wet_md.is_file():
        raise LookupError(f"Wet '{slug}' is niet gevonden in {root}.")
    from odas import schema

    fm, _ = schema.parse(wet_md.read_text(encoding="utf8"))
    return add(root, fm["bwb_id"], slug)


def tracked(root: Path) -> list[dict[str, str]]:
    """One row per tracked law: slug, plus its own `_wet.md` frontmatter."""
    from odas import schema

    if not root.is_dir():
        return []
    rows = []
    for wet_md in sorted(root.glob("*/_wet.md")):
        fm, _ = schema.parse(wet_md.read_text(encoding="utf8"))
        rows.append({"slug": wet_md.parent.name, **fm})
    return rows
