"""The security log: who came in, who was turned away, and which mail has an unproven sender.

One line per event in `.app/logs/security.log`, apart from the app log because it
holds IP and mail addresses: personal data, so it is kept for a limited time. A token, a
cookie or a login code never goes in here, since each of them opens something.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from logging.handlers import TimedRotatingFileHandler, WatchedFileHandler
from pathlib import Path
from typing import Literal

from fastapi import Request

from odas.access import access
from odas.config import Config

NAME = "security"
RETENTION_DAYS = 90
DETAIL_MAX = 200  # an outsider chooses the path, the error and the sender, so also their length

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
    """Point the log at the data dir this app serves. For the web app, which rotates the file."""
    Config().ensure_dirs()
    # backupCount only has to be above 0: getFilesToDelete decides what goes.
    _write_to(
        _DailyFile(
            Config().log_file(NAME), when="midnight", backupCount=1, encoding="utf8", delay=True
        )
    )


def join_security_log() -> None:
    """Append to the log of the web app. For the mail listener, a process of its own.

    Two processes that both rotate one file put lines in the file of another day,
    or delete them. This one only opens the new file after the web app rotates.
    """
    Config().ensure_dirs()
    _write_to(WatchedFileHandler(Config().log_file(NAME), encoding="utf8", delay=True))


def _write_to(handler: logging.Handler) -> None:
    """Make this the only handler. `server.log_level` cannot silence it."""
    for old in list(log.handlers):  # a second app in one process must not double the lines
        old.close()
        log.removeHandler(old)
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


def record_unproven_sender(sender: str, signer: str | None, rcpt: str) -> None:
    """Write one line for a filed mail whose signature does not prove its `From`.

    No IP address: behind a container network the listener sees only the gateway.
    """
    log.info(f"unproven_sender from={sender[:DETAIL_MAX]!r} signer={signer!r} rcpt={rcpt!r}")


def read_security_log() -> str:
    """Every line that is kept, oldest first."""
    files = [*_earlier_files(), Config().log_file(NAME)]
    return "".join(p.read_text(encoding="utf8", errors="replace") for p in files if p.exists())
