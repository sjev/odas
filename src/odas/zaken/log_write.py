"""Write log/ entries: dated documents in/out or internal notes on a zaak or dossier.

The date in the name is the day it happened, not the day of entry: the log is the
legal record, so its order follows reality.
"""

from __future__ import annotations

import logging
import os
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from odas import config, textfile
from odas.config import FlagField, declared_key
from odas.zaken import audit, documents, schema, zaak
from odas.zaken.index_write import parse_raw, set_flag
from odas.zaken.naming import _parse_date, _safe_filename, next_letter, slugify
from odas.zaken.zaak import Direction, LogEntry

log = logging.getLogger(__name__)
_naming = threading.Lock()  # one process, many worker threads


@dataclass(frozen=True)
class LogDraft:
    """What an entry will hold. `file_entry` makes the entry; `LogEntry` is one read from disk."""

    direction: Direction
    day: str  # the day it happened, JJJJ-MM-DD; empty is today
    fields: dict[str, str]
    body: str
    sender: str = ""  # `Naam <adres>`; fills `van` when the fields name none
    files: list[tuple[str, bytes]] = field(default_factory=list)
    at: datetime | None = None  # a message brings its own moment; a typed entry is now

    def check(self) -> None:
        """Raise `ValueError` (Dutch) on a bad day or field."""
        schema.validate(self.fields, config.log_fields())
        _parse_date(self.day)


@dataclass(frozen=True)
class LogChange:
    """What an entry on disk will hold instead. `change_entry` writes it.

    The first file makes a folder of a flat entry; its name and so its URL stay. A new
    direction does rename it: the direction is a part of the name.
    """

    name: str  # the entry to change
    direction: Direction
    fields: dict[str, str]
    body: str
    add: list[tuple[str, bytes]] = field(default_factory=list)
    remove: list[str] = field(default_factory=list)  # names of files

    def check(self) -> None:
        """Raise `ValueError` (Dutch) on a bad field."""
        _text_of(self)


def _letters_on(log_dir: Path, name_date: str) -> set[str]:
    """Ordering letters already used on `name_date`, so the next entry gets a free one."""
    taken = set()
    for p in log_dir.iterdir():
        stem = p.name[:-3] if p.is_file() and p.suffix == ".md" else p.name
        parsed = zaak.parse_entry_name(stem)
        if parsed and parsed[0] == name_date and parsed[1]:
            taken.add(parsed[1])
    return taken


def _write_entry(folder: Path, draft: LogDraft) -> Path:
    """Write a dated log entry; flat .md without files, dir+index.md with."""
    name_date = _parse_date(draft.day)
    slug = slugify(draft.fields.get("onderwerp", "")) or "entry"
    fm = {**draft.fields, "aangemaakt": config.stamp(draft.at)}
    # A data dir that declares no `van` gets none: its own schema calls the key unknown.
    if "van" in config.log_fields() and not fm.get("van"):
        fm["van"] = draft.sender
    log_dir = folder / "log"
    log_dir.mkdir(exist_ok=True)
    text = schema.dump(fm, draft.body, config.log_fields())
    # Handlers write from worker threads: a name stays free until it is on disk,
    # so two entries made at once could take the same one.
    with _naming:
        letter = next_letter(_letters_on(log_dir, name_date))
        base = f"{name_date}-{letter}-{draft.direction}-{slug}"
        name = base
        i = 2
        while (log_dir / f"{name}.md").exists() or (log_dir / name).exists():
            name = f"{base}-{i}"
            i += 1
        if not draft.files:
            entry = log_dir / f"{name}.md"
            textfile.write_text(entry, text)
            return entry
        entry = log_dir / name
        entry.mkdir()

    textfile.write_text(entry / "index.md", text)
    taken: set[str] = {"index.md"}
    for fname, content in draft.files:
        (entry / _safe_filename(fname, taken)).write_bytes(content)
    documents.extract_dir(entry)
    return entry


def _flag(folder: Path, direction: str, by: str) -> None:
    """A message that came in needs the team. It never puts off a day that stands."""
    if direction != "IN":
        return
    z = zaak.load(folder)
    f = z.fields.get(declared_key(z.fields, FlagField))
    if not isinstance(f, FlagField):
        return
    due = f.default_due(config.now().date())
    standing = z.follow_up
    if standing and (standing.due is None or standing.due <= due):
        return
    set_flag(folder, due, by)


def file_entry_unaudited(folder: Path, draft: LogDraft, by: str) -> Path:
    """Write the entry and set the flag. No audit line of its own, no check of the fields.

    Only for a writer inside this package whose own line covers the entry.
    """
    entry = _write_entry(folder, draft)
    _flag(folder, draft.direction, by)
    log.info(f"Log entry added: ref={folder.name!r} direction={draft.direction!r} by={by!r}")
    return entry


def file_entry(folder: Path, draft: LogDraft, by: str, act: str = "") -> Path:
    """File one entry in the log of a case: the entry, the flag and the audit line.

    The line reads `<act>: <subject>`, or the entry name when there is no subject.
    Without an `act` the entry was typed: `log-item aangemaakt (<direction>)`.
    Raises `ValueError` (Dutch) on a bad day or field, before anything is written.
    """
    draft.check()
    path = file_entry_unaudited(folder, draft, by)
    subject = draft.fields.get("onderwerp") or path.name.removesuffix(".md")
    act = act or f"log-item aangemaakt ({draft.direction})"
    audit.add_audit_line(folder, f"{act}: {subject}", by)
    return path


def entry_path(folder: Path, name: str) -> Path | None:
    """Resolve an entry name to the file or folder that *is* the entry. None if unsafe.

    The name is the stem: a flat entry is the file `<stem>.md`, one with attachments
    is the folder `<stem>/`. A caller that moves an entry whole wants this; one that
    reads its text wants `_entry_index_path`.
    """
    if "/" in name or ".." in name or name.startswith("."):
        return None
    flat = folder / "log" / f"{name}.md"
    if flat.is_file():
        return flat
    entry_dir = folder / "log" / name
    return entry_dir if (entry_dir / "index.md").is_file() else None


def _entry_index_path(folder: Path, name: str) -> Path | None:
    """Resolve an entry name to the file holding its text. None if missing/unsafe.

    Which shape the entry has today is not the caller's business — that is what lets
    `change_entry` promote one into the other.
    """
    entry = entry_path(folder, name)
    if entry is None:
        return None
    return entry if entry.is_file() else entry / "index.md"


def read_log_entry_raw(folder: Path, name: str) -> str | None:
    """Raw index.md text of one log entry, for the editor. None if not found."""
    index = _entry_index_path(folder, name)
    return index.read_text(encoding="utf8") if index else None


def change_entry(folder: Path, change: LogChange, by: str, audit_line: str = "") -> None:
    """Change one entry on disk: its text, its files, its direction and the audit line.

    Without an `audit_line` a person edited it: `log-item bewerkt (<direction>): <subject>`.
    It is the whole line, unlike the `act` of `file_entry`: `clean-log` names the entry there,
    not its subject.
    Raises `FileNotFoundError`, or `ValueError` (Dutch), before anything is written.
    """
    index = _entry_index_path(folder, change.name)
    if index is None:
        raise FileNotFoundError(change.name)
    text = _text_of(change)
    if change.add:
        index = _promote(index)
    textfile.write_text(index, text)
    if index.name == "index.md":
        _change_files(index.parent, change)
    _redirect(index, change.direction)
    subject = change.fields.get("onderwerp") or change.name
    audit.add_audit_line(
        folder, audit_line or f"log-item bewerkt ({change.direction}): {subject}", by
    )


def append_line(folder: Path, entry: LogEntry, line: str, by: str) -> None:
    """Add a sentence of the app itself below the text of an entry.

    The audit line is the same sentence, without its capital and its full stop.
    It sets no `gewijzigd` on the entry: that stamp says a person changed the words.
    No check of the fields: the line must also land on an entry with a fault.
    """
    index = _entry_index_path(folder, entry.name)
    if index is None:
        raise FileNotFoundError(entry.name)
    raw = index.read_text(encoding="utf8").rstrip()
    textfile.write_text(index, f"{raw}\n\n{line}\n")
    audit.add_audit_line(folder, line[:1].lower() + line[1:].removesuffix("."), by)


def _text_of(change: LogChange) -> str:
    """The text of the changed entry. Raises `ValueError` (Dutch) on a bad field."""
    return _checked(schema.dump(change.fields, change.body, config.log_fields()))


def _checked(raw_text: str) -> str:
    """The text as it goes to disk. Raises `ValueError` (Dutch) on what the entry cannot hold.

    It is read back first: a value the file cannot hold must be refused, not stored.
    """
    fm, body = parse_raw(raw_text)
    schema.validate(fm, config.log_fields())
    return schema.dump(fm, body, config.log_fields())


def _change_files(entry_dir: Path, change: LogChange) -> None:
    """Remove and add attachments. The text of the entry is never one of them."""
    for fname in change.remove:
        target = entry_dir / Path(fname).name
        if target.name != "index.md" and target.is_file():
            target.unlink()
    if not change.add:
        return
    taken = {p.name for p in entry_dir.iterdir()}
    for fname, content in change.add:
        (entry_dir / _safe_filename(fname, taken)).write_bytes(content)
    documents.extract_dir(entry_dir)


def _redirect(index: Path, direction: Direction) -> None:
    """Rename the entry, a flat file or a folder, to carry `direction`."""
    entry = index.parent if index.name == "index.md" else index
    stem = entry.name.removesuffix(".md")
    parsed = zaak.parse_entry_name(stem)
    if parsed is None or parsed[2] == direction:
        return
    new_stem = stem.replace(f"-{parsed[2]}-", f"-{direction}-", 1)  # the date holds no letters
    entry.rename(entry.with_name(new_stem + entry.name.removeprefix(stem)))


def _promote(index: Path) -> Path:
    """Turn a flat `<stem>.md` entry into `<stem>/index.md`. No-op if already a folder."""
    if index.name == "index.md":
        return index
    entry_dir = index.with_suffix("")
    entry_dir.mkdir()
    target = entry_dir / "index.md"
    os.replace(index, target)
    return target
