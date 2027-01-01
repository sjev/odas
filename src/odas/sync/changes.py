"""The local changes: the files that differ here from the last sync and from the server."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath

from odas.sync.files import Hashes, case_of, is_pull_only, is_trail


@dataclass(frozen=True)
class Change:
    """A local file that the server does not have in this version."""

    path: str
    is_new: bool
    clashes: bool  # a push would undo a change of the server, or cannot place the file


def local_changes(base: Hashes, here: Hashes, server: Hashes) -> list[Change]:
    """A file that is deleted here is not a change: the next pull brings it back."""
    folders = {folder for path in server for folder in _folders_of(path)}
    return [
        Change(
            path=path,
            is_new=path not in base and path not in server,
            clashes=_clashes(path, base, server) or _is_blocked(path, server, folders),
        )
        for path in sorted(here)
        if here[path] not in (base.get(path), server.get(path)) and not is_pull_only(path)
    ]


def _folders_of(path: str) -> list[str]:
    return [str(folder) for folder in PurePosixPath(path).parents]


def _is_blocked(path: str, server: Hashes, folders: set[str]) -> bool:
    """A name is a file on one side and a folder on the other."""
    return path in folders or any(folder in server for folder in _folders_of(path))


def _clashes(path: str, base: Hashes, server: Hashes) -> bool:
    if _case_left(path, base, server):
        return True
    # A push adds lines to a trail and keeps those of the server, so a trail never clashes.
    return not is_trail(path) and server.get(path) != base.get(path)


def _case_left(path: str, base: Hashes, server: Hashes) -> bool:
    """The server deleted or renamed the case. A push would bring back a part of it."""
    index = f"{case_of(path)}/index.md"
    return index in base and index not in server
