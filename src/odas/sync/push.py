"""Push: check the local changes and send them. It never deletes a file on the server."""

from __future__ import annotations

import getpass
import hashlib
import os
import socket
from datetime import datetime
from pathlib import Path

import yaml

from odas import clock, zaken
from odas.config import get_config
from odas.sync import files, trails
from odas.sync.comparison import Comparison, compare
from odas.sync.pull import STAMP
from odas.sync.remote import REMOTE, SyncError

RUN_AGAIN = "Nothing is sent. Run `odas data push` again."


def check(sides: Comparison) -> None:
    """Stop a push that would damage the server."""
    _check_clashes(sides)
    _check_layout(sides)
    if sides.changes_config:
        _check_config(sides)


def _check_clashes(sides: Comparison) -> None:
    clashes = [repr(change.path) for change in sides.changes if change.clashes]
    if clashes:
        raise SyncError(
            "These files clash. The server changed the file or its case, or the name is a file on "
            "one side and a folder on the other:\n  "
            + "\n  ".join(clashes)
            + "\nRun `odas data pull --force`. It keeps your files in .sync/trash/."
        )


def _check_layout(sides: Comparison) -> None:
    if sides.here.get(files.CONFIG) == sides.server[files.CONFIG]:
        return
    path = sides.root / files.CONFIG
    here = _layout(path.read_bytes() if path.is_file() else b"", "here")
    server = _layout(sides.remote.ssh(f"cat {files.CONFIG}"), "on the server")
    if here != server:
        raise SyncError(f"The data dir has layout {here} here and {server} on the server.")


def _layout(config: bytes, where: str) -> object:
    try:
        loaded = yaml.safe_load(config)
    except (ValueError, yaml.YAMLError) as e:
        raise SyncError(f"{files.CONFIG} {where} does not load: {e}") from e
    return loaded.get("version") if isinstance(loaded, dict) else None


def _check_config(sides: Comparison) -> None:
    """The server reads the new config at its restart, so a fault there stops the app."""
    if not sides.remote.restart:
        raise SyncError(f"{REMOTE} has no `restart:`, so the app cannot load a new config.")
    get_config.cache_clear()
    try:
        get_config()
    except (ValueError, TypeError, yaml.YAMLError) as e:
        raise SyncError(f"{files.CONFIG} does not load: {e}") from e
    problems = [f"\n  {problem.path}: {problem.message}" for problem in zaken.check_all()]
    if problems:
        raise SyncError(f"These cases do not fit {files.CONFIG}:{''.join(problems)}")


def compare_again(shown: Comparison) -> Comparison:
    """Compare after the user said yes. Only the changes that the user saw may go."""
    again = compare(shown.remote)
    try:
        check(again)
    except SyncError as e:
        raise SyncError(f"{e}\n{RUN_AGAIN}") from e
    if again.changes != shown.changes:
        raise SyncError(f"The local changes are not the same as in the list above.\n{RUN_AGAIN}")
    return again


def push(sides: Comparison) -> None:
    """Send the local changes. Call `check` first."""
    root, remote, now = sides.root, sides.remote, clock.now()
    changed = [change.path for change in sides.changes]
    sent = [path for path in changed if not files.is_trail(path)]
    here = {path: trails.read(root / path) for path in changed if files.is_trail(path)}
    here |= _write_audit_lines(root, sent, now)
    remote.send(sent, root, f".backups/{now.strftime(STAMP)}")
    trails.append(remote, trails.unsent(remote, here, sides.server))
    _write_base(sides, sent, here)
    if sides.changes_config:
        _restart(sides)


def _write_audit_lines(root: Path, sent: list[str], now: datetime) -> dict[str, bytes]:
    """One line in each case, with the files that changed. Returns the trails with that line."""
    by = f"{getpass.getuser()}@{socket.gethostname()}"
    names: dict[str, list[str]] = {}
    for path in sent:
        if case := files.case_of(path):
            names.setdefault(case, []).append(_readable(path.removeprefix(f"{case}/")))
    written = {}
    for case, changed in names.items():
        trail = f"{case}/{zaken.AUDIT_FILE}"
        before = trails.read(root / trail)
        # `gewijzigd:` stays as it is: it would change index.md, which is then not the file to send.
        text = f"buiten de app gewijzigd: {', '.join(changed)}"
        line = zaken.add_audit_line_unstamped(root / case, text, by, now)
        written[trail] = before + line.encode("utf8")
    return written


def _write_base(sides: Comparison, sent: list[str], here: dict[str, bytes]) -> None:
    """The hashes of what was compared, not of the disk now: an edit during the push must
    stay a change."""
    equal = {path for path, digest in sides.here.items() if sides.server.get(path) == digest}
    compared = {path: sides.here[path] for path in equal.union(sent)}
    added = {path: hashlib.sha256(text).hexdigest() for path, text in here.items()}
    files.write_base(sides.root, {**sides.base, **compared, **added})


def _readable(name: str) -> str:
    """A name on disk can hold bytes that are not UTF-8; a trail cannot."""
    return os.fsencode(name).decode("utf8", "replace")


def _restart(sides: Comparison) -> None:
    try:
        sides.remote.ssh(sides.remote.restart)
    except SyncError as e:
        raise SyncError(
            f"The files are sent, but the app did not restart. {e}\n"
            f"Run this command on {sides.remote.host}, in {sides.remote.dir}:\n"
            f"  {sides.remote.restart}"
        ) from e
