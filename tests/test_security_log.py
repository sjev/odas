"""How `security.log` rotates: how long it keeps an address, and how two processes share it."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest
from conftest import use_example_data

from odas.access import security_log


def test_a_new_day_deletes_files_by_age_and_not_by_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Few files does not mean recent files: a quiet site makes one now and then."""
    use_example_data("solo", tmp_path, monkeypatch)
    security_log.setup_security_log()
    logs = tmp_path / ".app/logs"
    today = date.today()
    kept = logs / f"security.log.{today - timedelta(days=security_log.RETENTION_DAYS)}"
    expired = logs / f"security.log.{today - timedelta(days=security_log.RETENTION_DAYS + 1)}"
    app_log = logs / "app.log"
    for path in (kept, expired, app_log):
        path.write_text("a line\n", encoding="utf8")

    [handler] = security_log.log.handlers
    assert isinstance(handler, security_log._DailyFile)
    handler.doRollover()

    assert kept.exists()
    assert not expired.exists()
    assert app_log.exists()


def test_the_mail_listener_follows_the_file_after_the_web_app_rotates_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The listener is a process of its own, so nobody tells it about the new file."""
    use_example_data("solo", tmp_path, monkeypatch)
    current = tmp_path / ".app/logs/security.log"
    yesterday = current.with_name("security.log.2026-07-31")
    security_log.join_security_log()

    security_log.record_unproven_sender("first@example.org", None, "zk-00001@example.nl")
    current.rename(yesterday)  # what the web app does at midnight
    security_log.record_unproven_sender("second@example.org", None, "zk-00001@example.nl")

    assert "first@example.org" in yesterday.read_text(encoding="utf8")
    assert "second@example.org" not in yesterday.read_text(encoding="utf8")
    assert "second@example.org" in current.read_text(encoding="utf8")
