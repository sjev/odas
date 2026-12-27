"""How long `security.log` keeps an address."""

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
