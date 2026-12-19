"""The spec harness: setup boilerplate only. Each spec reads the results itself."""

from __future__ import annotations

from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Literal

import pytest
from conftest import GRANTEE, TEAMLID, fake_users, use_example_data
from fastapi.testclient import TestClient

from odas import zaken
from odas.config import SmtpSettings
from odas.config.clock import zone
from odas.zaken import Zaak

DataDir = Literal["solo", "vms", "veenwacht"]
FileChange = Literal["created", "changed", "removed"]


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
        # shortcut: one snapshot, taken in datadir(); a given that writes more needs a later one
        self._given: dict[str, bytes] = {}

    def datadir(self, name: DataDir, now: str) -> None:
        """A private copy of `tests/data/<name>`, with the org clock frozen at `now`."""
        use_example_data(name, self.root, self.monkeypatch)
        fake_users(self.monkeypatch, TEAMLID, others=(GRANTEE,))
        self.monkeypatch.setattr("odas.mail.mail_transport._to_folder", self._to_folder)
        self.monkeypatch.setattr("odas.mail.mail_transport._to_relay", self._to_relay)
        moment = datetime.fromisoformat(now).replace(tzinfo=zone())
        # The package re-exports `now`, so the clock module and the package both hold it.
        self.monkeypatch.setattr("odas.config.clock.now", lambda: moment)
        self.monkeypatch.setattr("odas.config.now", lambda: moment)
        self._given = read_files(self.root)

    def _to_folder(self, host: str, msg: EmailMessage, to: list[str]) -> Path:
        self.sent.append(msg)
        return Path(host)

    def _to_relay(self, settings: SmtpSettings, msg: EmailMessage) -> str:
        self.sent.append(msg)
        return ""  # the relay took it

    @property
    def client(self) -> TestClient:
        """A browser signed in as the team member `TEAMLID`."""
        if self._client is None:
            self.monkeypatch.setenv("ODAS_TEST_MODE", "1")
            from odas.web.core.app import create_app

            self._client = TestClient(create_app())
        return self._client

    def zaak(self, ref: str) -> Zaak:
        """The case as the app reads it now."""
        folder = zaken.find(ref)
        assert folder is not None, f"no case {ref}"
        return zaken.load(folder)

    def new_audit(self, ref: str) -> list[tuple[str, str]]:
        """(by, text) of each audit line written on the case since datadir()."""
        folder = zaken.find(ref)
        assert folder is not None, f"no case {ref}"
        path = str((folder / zaken.AUDIT_FILE).relative_to(self.root))
        before = self._given.get(path, b"").decode("utf8")
        after = (self.root / path).read_text(encoding="utf8")
        assert after.startswith(before), f"{path} was rewritten, not appended to"
        lines = []
        for line in after[len(before) :].splitlines():
            found = zaken.LINE.match(line)
            assert found, f"not an audit line: {line!r}"
            lines.append((found.group(2), found.group(3)))
        return lines

    def changed_files(self) -> dict[str, FileChange]:
        """Every file under the data dir that is created, changed or removed since datadir()."""
        before, after = self._given, read_files(self.root)
        changes: dict[str, FileChange] = {}
        for path in sorted(before.keys() | after.keys()):
            if path not in before:
                changes[path] = "created"
            elif path not in after:
                changes[path] = "removed"
            elif before[path] != after[path]:
                changes[path] = "changed"
        return changes
