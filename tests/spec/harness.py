"""The spec harness: setup boilerplate only. Each spec reads the results itself."""

from __future__ import annotations

from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Literal

import pytest
from conftest import GRANTEE, TEAMLID, fake_users, use_example_data
from fastapi.testclient import TestClient
from httpx2 import Response

from odas import zaken
from odas.access.auth import COOKIE_NAME, create_session_token
from odas.clock.clock import zone
from odas.config import SmtpSettings
from odas.mail import mailin
from odas.zaken import Document, Zaak

DataDir = Literal["solo", "vms", "veenwacht"]
FileChange = Literal["created", "changed", "removed"]
NOT_DATA = (".app/logs/", ".sync/base.json")  # the app's own log, and the state of the last sync


def read_files(root: Path) -> dict[str, bytes]:
    files = {}
    for p in root.rglob("*"):
        rel = str(p.relative_to(root))
        if p.is_file() and not rel.startswith(NOT_DATA):
            files[rel] = p.read_bytes()
    return files


def compare(before: dict[str, bytes], after: dict[str, bytes]) -> dict[str, FileChange]:
    """Every file that is created, changed or removed between two snapshots."""
    changes: dict[str, FileChange] = {}
    for path in sorted(before.keys() | after.keys()):
        if path not in before:
            changes[path] = "created"
        elif path not in after:
            changes[path] = "removed"
        elif before[path] != after[path]:
            changes[path] = "changed"
    return changes


def page(r: Response) -> dict[str, object]:
    """What the template of a page received: the app's own objects, not its HTML."""
    assert r.status_code == 200
    context: dict[str, object] = r.context  # type: ignore[attr-defined]  # the test client adds it
    return context


def listed(r: Response) -> list[Zaak]:
    """The rows of the case list page."""
    rows = page(r)["zaken"]
    assert isinstance(rows, list)
    return rows


def documents(r: Response) -> list[Document]:
    """The Documenten list of a case page."""
    docs = page(r)["documenten"]
    assert isinstance(docs, list)
    return docs


class Sandbox:
    """A private copy of an example data dir, a fake relay, and a signed-in browser."""

    def __init__(self, root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.root = root
        self.monkeypatch = monkeypatch
        self.sent: list[EmailMessage] = []  # every mail the app handed to the relay
        self._client: TestClient | None = None
        self._given: dict[str, bytes] = {}

    def datadir(self, name: DataDir, now: str) -> None:
        """A private copy of `tests/data/<name>`, with the org clock frozen at `now`."""
        use_example_data(name, self.root, self.monkeypatch)
        fake_users(self.monkeypatch, TEAMLID, others=(GRANTEE,))
        self.monkeypatch.setattr("odas.mail.mail_transport._to_folder", self._to_folder)
        self.monkeypatch.setattr("odas.mail.mail_transport._to_relay", self._to_relay)
        moment = datetime.fromisoformat(now).replace(tzinfo=zone())
        # The package re-exports `now`, so the clock module and the package both hold it.
        self.monkeypatch.setattr("odas.clock.clock.now", lambda: moment)
        self.monkeypatch.setattr("odas.clock.now", lambda: moment)
        create_session_token(
            TEAMLID
        )  # the first session writes the signing key: setup, not a change
        self.snapshot()

    def snapshot(self) -> None:
        """Count changes from here. For a given that writes more after datadir()."""
        self._given = read_files(self.root)

    def _to_folder(self, host: str, msg: EmailMessage, to: list[str]) -> Path:
        self.sent.append(msg)
        return Path(host)

    def _to_relay(self, settings: SmtpSettings, msg: EmailMessage) -> str:
        self.sent.append(msg)
        return ""  # the relay took it

    def receive(self, msg: EmailMessage, rcpt: str) -> str:
        """Hand `msg` to the mail listener for envelope recipient `rcpt`. Returns the SMTP reply."""
        return mailin.deliver(rcpt, msg.as_bytes())

    @property
    def client(self) -> TestClient:
        """A browser signed in as the team member `TEAMLID`."""
        if self._client is None:
            self._client = self.browser(TEAMLID)
        return self._client

    def visitor(self) -> TestClient:
        """A browser without a session: the public."""
        from odas.web.core.app import create_app

        return TestClient(create_app())

    def browser(self, email: str) -> TestClient:
        """A browser with a session for `email`, through the real login check."""
        from odas.web.core.app import create_app

        browser = TestClient(create_app())
        browser.cookies.set(COOKIE_NAME, create_session_token(email))
        return browser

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
        """Every file under the data dir that is created, changed or removed since the snapshot."""
        return compare(self._given, read_files(self.root))
