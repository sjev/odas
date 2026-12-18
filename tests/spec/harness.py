"""The spec harness: setup boilerplate only. Each spec reads the results itself."""

from __future__ import annotations

from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Literal

import pytest
from conftest import GRANTEE, TEAMLID, fake_users, use_example_data
from fastapi.testclient import TestClient

from odas import audit, clock, zaak
from odas.settings import SmtpSettings
from odas.zaak import Zaak

DataDir = Literal["solo", "vms", "veenwacht"]


def read_files(root: Path) -> dict[str, bytes]:
    files = {}
    for p in root.rglob("*"):
        rel = str(p.relative_to(root))
        if p.is_file() and not rel.startswith(".app/logs/"):  # the app's own log is not data
            files[rel] = p.read_bytes()
    return files


class Sandbox:
    """A private copy of an example data dir, a fake relay, and a signed-in browser."""

    def __init__(self, root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.root = root
        self.monkeypatch = monkeypatch
        self.sent: list[EmailMessage] = []  # every mail the app handed to the relay
        self._client: TestClient | None = None
        # shortcut: the snapshot is taken in datadir(); a given that writes more needs a later one
        self._given_files: dict[str, bytes] = {}
        self._given_audit: dict[str, int] = {}

    def datadir(self, name: DataDir, now: str) -> None:
        """A private copy of `tests/data/<name>`, with the org clock frozen at `now`."""
        use_example_data(name, self.root, self.monkeypatch)
        fake_users(self.monkeypatch, TEAMLID, others=(GRANTEE,))
        self.monkeypatch.setattr("odas.mail_transport._to_folder", self._to_folder)
        self.monkeypatch.setattr("odas.mail_transport._to_relay", self._to_relay)
        moment = datetime.fromisoformat(now).replace(tzinfo=clock.zone())
        self.monkeypatch.setattr("odas.clock.now", lambda: moment)
        self._given_files = read_files(self.root)
        for folder in zaak.list_folders():
            self._given_audit[zaak.load(folder).ref] = len(audit.read(folder, deleted=False))

    def _to_folder(self, host: str, msg: EmailMessage, to: list[str]) -> Path:
        self.sent.append(msg)
        return Path(host)

    def _to_relay(self, config: SmtpSettings, msg: EmailMessage) -> str:
        self.sent.append(msg)
        return ""  # the relay took it

    @property
    def client(self) -> TestClient:
        """A browser signed in as the team member `TEAMLID`."""
        if self._client is None:
            self.monkeypatch.setenv("ODAS_TEST_MODE", "1")
            from odas.app import create_app

            self._client = TestClient(create_app())
        return self._client

    def zaak(self, ref: str) -> Zaak:
        """The zaak as the app reads it now."""
        folder = zaak.find(ref)
        assert folder is not None, f"no case {ref}"
        return zaak.load(folder)

    def new_audit(self, ref: str) -> list[audit.Event]:
        """Audit lines written on the case since datadir()."""
        folder = zaak.find(ref)
        assert folder is not None, f"no case {ref}"
        return audit.read(folder, deleted=False)[self._given_audit.get(ref, 0) :]

    def changed_files(self) -> dict[str, str]:
        """Every file under the data dir that is created, changed or removed since datadir()."""
        before, after = self._given_files, read_files(self.root)
        changes = {}
        for path in sorted(before.keys() | after.keys()):
            if path not in before:
                changes[path] = "created"
            elif path not in after:
                changes[path] = "removed"
            elif before[path] != after[path]:
                changes[path] = "changed"
        return changes
