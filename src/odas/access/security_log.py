"""The security log: who came in, who was turned away, and from which address.

One line per event in `.app/logs/security.log`, apart from the app log because it
holds IP addresses: personal data, so it is kept for a limited time. A token, a
cookie or a login code never goes in here, since each of them opens something.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Literal

from fastapi import Request

from odas.access import access
from odas.config import Config

NAME = "security"
RETENTION_DAYS = 90
DETAIL_MAX = 200  # a visitor chooses the path and the error, so also their length

Event = Literal[
    "login",
    "login_failed",
    "logout",
    "login_required",
    "session_refused",
    "access_refused",
    "unknown_token",
    "backup_downloaded",
    "backup_deleted",
]

log = logging.getLogger(__name__)


class _DailyFile(TimedRotatingFileHandler):
    """A file per day, deleted by age.

    The standard `backupCount` counts files. A day without events makes no file,
    so on a quiet site 90 files can reach back much longer than 90 days.
    """

    # The standard library calls this name at each rotation.
    # shortcut: runs at the first event of a new day; a site without events deletes nothing
    def getFilesToDelete(self) -> list[str]:
        oldest = (date.today() - timedelta(days=RETENTION_DAYS)).isoformat()
        return [str(p) for p in _earlier_files() if p.name.removeprefix(f"{NAME}.log.") < oldest]


def _earlier_files() -> list[Path]:
    """The files of earlier days, `security.log.2026-07-31`, oldest first."""
    return sorted(Config().log_dir.glob(f"{NAME}.log.*"))


def setup_security_log() -> None:
    """Point the log at the data dir this app serves. `server.log_level` cannot silence it."""
    Config().ensure_dirs()
    for old in list(log.handlers):  # a second app in one process must not double the lines
        old.close()
        log.removeHandler(old)
    # backupCount only has to be above 0: getFilesToDelete decides what goes.
    handler = _DailyFile(
        Config().log_file(NAME), when="midnight", backupCount=1, encoding="utf8", delay=True
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False  # the app log has no retention, so no address may reach it


def record(request: Request, event: Event, *, account: str = "", detail: str = "") -> None:
    """Write one line. `account` is for a moment when the request has no identity yet."""
    ip = request.client.host if request.client else ""
    line = f"{event} ip={ip} account={account or access.of(request).email!r}"
    if detail:
        line += f" detail={detail[:DETAIL_MAX]!r}"
    log.info(line)


def read_security_log() -> str:
    """Every line that is kept, oldest first."""
    files = [*_earlier_files(), Config().log_file(NAME)]
    return "".join(p.read_text(encoding="utf8", errors="replace") for p in files if p.exists())
