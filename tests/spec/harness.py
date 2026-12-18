"""The spec harness: a copy of a data dir, and what each request changes in it.

A spec sends its request inside `with spec.effects() as fx:`. After the block,
`fx` holds the effects as the app's own objects: mails, log entries, audit
events, field changes, and files no case effect explains. When the test ends,
each kind of effect the test never read must be empty.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Literal

import pytest
from conftest import GRANTEE, TEAMLID, fake_users, use_example_data
from fastapi.testclient import TestClient

from odas import audit, zaak
from odas.settings import SmtpSettings
from odas.zaak import LogEntry, Zaak

DataDir = Literal["solo", "vms", "veenwacht"]


@dataclass(frozen=True)
class Case:
    """One case at one moment, as the app reads it."""

    zaak: Zaak
    events: list[audit.Event]


def read_cases() -> dict[str, Case]:
    cases = {}
    for folder in zaak.list_folders():
        z = zaak.load(folder)
        cases[z.ref] = Case(z, audit.read(folder, deleted=False))
    return cases


def read_files(root: Path) -> dict[str, bytes]:
    files = {}
    for p in root.rglob("*"):
        rel = str(p.relative_to(root))
        if p.is_file() and not rel.startswith(".app/logs/"):  # the app's own log is not data
            files[rel] = p.read_bytes()
    return files


class Effects:
    """What one request changed. Reading a kind of effect marks it as checked."""

    def __init__(self) -> None:
        self._mails: list[EmailMessage] = []
        self._entries: list[tuple[str, LogEntry]] = []  # (ref, new entry)
        self._audit: list[audit.Event] = []
        self._fields: dict[tuple[str, str], tuple[str, str]] = {}  # (ref, key) -> (old, new)
        self._files: dict[str, str] = {}  # path -> created | changed | removed
        self.checked: set[str] = set()

    @property
    def mails(self) -> list[EmailMessage]:
        self.checked.add("mails")
        return self._mails

    @property
    def entries(self) -> list[tuple[str, LogEntry]]:
        self.checked.add("entries")
        return self._entries

    @property
    def audit(self) -> list[audit.Event]:
        self.checked.add("audit")
        return self._audit

    @property
    def fields(self) -> dict[tuple[str, str], tuple[str, str]]:
        self.checked.add("fields")
        return self._fields

    @property
    def files(self) -> dict[str, str]:
        self.checked.add("files")
        return self._files

    def unchecked(self) -> list[str]:
        """Effects of a kind the test never read."""
        lines = []
        if "mails" not in self.checked:
            lines += [f"mail to {m['To']}: {m['Subject']}" for m in self._mails]
        if "entries" not in self.checked:
            lines += [f"log entry on {ref}: {e.name}" for ref, e in self._entries]
        if "audit" not in self.checked:
            lines += [f"audit line on {e.ref}: [{e.by}] {e.text}" for e in self._audit]
        if "fields" not in self.checked:
            for (ref, key), (old, new) in sorted(self._fields.items()):
                lines.append(f"field {key} on {ref}: {old or '—'} → {new or '—'}")
        if "files" not in self.checked:
            lines += [f"file {kind}: {path}" for path, kind in sorted(self._files.items())]
        return lines

    def record(
        self, before: dict[str, Case], after: dict[str, Case], files: dict[str, str]
    ) -> None:
        """Turn two readings of the data dir into effects, in case terms."""
        self._files = files
        for ref, new in after.items():
            old = before.get(ref)
            if old is not None:
                self._record_case(old, new)

    def _record_case(self, old: Case, new: Case) -> None:
        ref, folder = new.zaak.ref, f"zaken/{new.zaak.id}"
        self._audit += new.events[len(old.events) :]
        self._files.pop(f"{folder}/{zaak.AUDIT_FILE}", None)

        old_values = {**old.zaak.frontmatter, "body": old.zaak.body}
        new_values = {**new.zaak.frontmatter, "body": new.zaak.body}
        if len(new.events) > len(old.events):
            old_values.pop("gewijzigd", None)  # every audit line stamps the case
            new_values.pop("gewijzigd", None)
        for key in old_values.keys() | new_values.keys():
            if old_values.get(key, "") != new_values.get(key, ""):  # a missing key is empty
                self._fields[(ref, key)] = (old_values.get(key, ""), new_values.get(key, ""))
        self._files.pop(f"{folder}/index.md", None)

        old_names = {e.name for e in old.zaak.log_entries}
        for entry in new.zaak.log_entries:
            if entry.name not in old_names:
                self._entries.append((ref, entry))
                # An entry is one effect: its text, its files, and the text extracted from them.
                for path in list(self._files):
                    if path.startswith(
                        (f"{folder}/log/{entry.name}.", f"{folder}/log/{entry.name}/")
                    ):
                        del self._files[path]


def file_changes(before: dict[str, bytes], after: dict[str, bytes]) -> dict[str, str]:
    changes = {}
    for path in after.keys() - before.keys():
        changes[path] = "created"
    for path in before.keys() - after.keys():
        changes[path] = "removed"
    for path in before.keys() & after.keys():
        if before[path] != after[path]:
            changes[path] = "changed"
    return changes


class Spec:
    """One data dir, a fake relay that takes every mail, and the effects of each request."""

    def __init__(self, root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.root = root
        self.monkeypatch = monkeypatch
        self.relay: list[EmailMessage] = []
        self.seen: list[Effects] = []
        self._client: TestClient | None = None

    def datadir(self, name: DataDir, now: str | None = None) -> None:
        """A private copy of `tests/data/<name>`. `now` freezes the org clock: "2026-05-20 10:00"."""
        use_example_data(name, self.root, self.monkeypatch)
        fake_users(self.monkeypatch, TEAMLID, others=(GRANTEE,))
        self.monkeypatch.setattr("odas.mail_transport._to_folder", self._to_folder)
        self.monkeypatch.setattr("odas.mail_transport._to_relay", self._to_relay)
        if now is not None:
            from odas import clock

            moment = datetime.fromisoformat(now).replace(tzinfo=clock.zone())
            self.monkeypatch.setattr("odas.clock.now", lambda: moment)

    def _to_folder(self, host: str, msg: EmailMessage, to: list[str]) -> Path:
        self.relay.append(msg)
        return Path(host)

    def _to_relay(self, config: SmtpSettings, msg: EmailMessage) -> str:
        self.relay.append(msg)
        return ""  # the relay took it

    @property
    def client(self) -> TestClient:
        """A browser signed in as the team member `TEAMLID`."""
        if self._client is None:
            self.monkeypatch.setenv("ODAS_TEST_MODE", "1")
            from odas.app import create_app

            self._client = TestClient(create_app())
        return self._client

    @contextmanager
    def effects(self) -> Iterator[Effects]:
        fx = Effects()
        self.seen.append(fx)
        cases, files = read_cases(), read_files(self.root)
        self.relay.clear()
        yield fx
        fx.record(cases, read_cases(), file_changes(files, read_files(self.root)))
        fx._mails = list(self.relay)
