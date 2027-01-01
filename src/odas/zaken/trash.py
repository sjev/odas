"""The prullenbak: where a deleted thing goes.

Delete is a move, never an unlink. A deleted zaak goes to `prullenbak/` beside
`zaken/`; a deleted log entry goes to a `prullenbak/` inside its own zaak, so it
travels with the case if the case goes too. Nothing here removes bytes, and
nothing brings a thing back: a restore is a move on the disk, by a person.
Each delete leaves its audit line in the case.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from odas.config import Config
from odas.zaken import audit, log_write, zaak

log = logging.getLogger(__name__)

TRASH = "prullenbak"


def _free_name(trash_dir: Path, name: str) -> Path:
    """A path in `trash_dir` nothing occupies. The stem gains -2, -3 on collision.

    A deleted entry frees its ordering letter, so the next entry can mint the very
    name that just left. The number keeps both.
    """
    suffix = ".md" if name.endswith(".md") else ""
    stem = name[: -len(suffix)] if suffix else name
    target = trash_dir / name
    i = 2
    while target.exists():
        target = trash_dir / f"{stem}-{i}{suffix}"
        i += 1
    return target


def move(source: Path, trash_dir: Path) -> None:
    """Move one file or folder into `trash_dir`, keeping its name."""
    trash_dir.mkdir(parents=True, exist_ok=True)
    os.replace(source, _free_name(trash_dir, source.name))


def trash_entry(folder: Path, name: str, by: str) -> None:
    """Move one log entry into its own zaak's prullenbak. Raises FileNotFoundError."""
    path = log_write.entry_path(folder, name)
    entry = zaak.find_entry(folder, name)
    if path is None or entry is None:
        raise FileNotFoundError(name)
    move(path, folder / TRASH)
    log.info(f"Log entry deleted: ref={folder.name!r} entry={name!r}")
    subject = entry.frontmatter.get("onderwerp") or entry.name
    audit.add_audit_line(folder, f"log-item verwijderd ({entry.direction}): {subject}", by)


def trash_zaak(folder: Path, by: str) -> None:
    """Move a whole zaak folder, audit trail and all, into the data dir's prullenbak."""
    # The line goes in before the move: what happened travels with the thing it
    # happened to, so the prullenbak holds case files and not loose folders.
    audit.add_audit_line(folder, f"zaak verwijderd: {zaak.load(folder).titel}", by)
    move(folder, Config().prullenbak_dir)
    log.info(f"Zaak deleted: ref={folder.name!r}")
