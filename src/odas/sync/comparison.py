"""Compare the local data dir with the server. It changes neither of them."""

from __future__ import annotations

import shlex
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from odas.config import Config
from odas.sync import files, trails
from odas.sync.changes import Change, local_changes
from odas.sync.files import Hashes
from odas.sync.remote import REMOTE, Remote, SyncError


@dataclass(frozen=True)
class Comparison:
    """Both sides at one moment, and the local changes that follow from them."""

    root: Path
    remote: Remote
    base: Hashes
    here: Hashes
    server: Hashes
    changes: list[Change]

    @property
    def changes_config(self) -> bool:
        return any(change.path == files.CONFIG for change in self.changes)


def compare(remote: Remote) -> Comparison:
    """Hash all files on both sides and find the local changes."""
    root = Config().root
    _check_folder(root)
    # Without remote.yaml the base can belong to another server. Each file that differs is
    # then a local change, so a wrong address replaces nothing without --force.
    base = files.read_base(root) if (root / REMOTE).is_file() else {}
    with ThreadPoolExecutor() as pool:
        local = pool.submit(files.hash_local, root)
        server = _hash_server(remote)
        here = local.result()
    changes = local_changes(base, here, server)
    changed_trails = {c.path: trails.read(root / c.path) for c in changes if files.is_trail(c.path)}
    unsent = trails.unsent(remote, changed_trails, server)
    return Comparison(
        root=root,
        remote=remote,
        base=base,
        here=here,
        server=server,
        changes=[c for c in changes if c.path in unsent or not files.is_trail(c.path)],
    )


def _check_folder(root: Path) -> None:
    """ODAS_DATA_DIR defaults to the current dir, and a forced pull empties that dir."""
    if root.is_dir() and any(root.iterdir()) and not (root / ".app").is_dir():
        raise SyncError(f"{root.absolute()} is not empty, and it is not a data dir.")


def _hash_server(remote: Remote) -> Hashes:
    """The files of the server. A wrong address stops here: it must never empty the local dir."""
    hashes = files.parse_hashes(remote.ssh(shlex.join(files.HASH_FILES)), remote.address)
    for path in (files.CONFIG, REMOTE):
        if path not in hashes:
            raise SyncError(f"{remote.address} has no {path}, so it is not a data dir to sync.")
    return hashes
