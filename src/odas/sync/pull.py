"""Pull: make the local data dir equal to the server. Old versions go to the trash."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import yaml

from odas import clock
from odas.sync import files
from odas.sync.comparison import Comparison

TRASH = ".sync/trash"
KEEP = timedelta(days=30)
STAMP = "%Y-%m-%dT%H%M%S"  # a folder name that sorts by time


@dataclass(frozen=True)
class Pulled:
    received: int
    removed: int


def new_trash() -> str:
    """The folder for what one pull removes or replaces. It does not exist yet."""
    return f"{TRASH}/{_now().strftime(STAMP)}"


def pull(sides: Comparison, trash: str) -> Pulled:
    """Copy the server to this side. `trash` keeps each file that leaves or changes."""
    root, here, server = sides.root, sides.here, sides.server
    unsent = {change.path for change in sides.changes}
    removed = {path for path in here if path not in server} - unsent
    for path in unsent | removed:
        _move(root, path, trash)
        _remove_empty_folders(root, (root / path).parent)
    received = [path for path, digest in server.items() if here.get(path) != digest]
    sides.remote.receive(received, root, trash)
    # The hashes of the comparison, not of the disk now: an edit during the pull must stay a change.
    files.write_base(root, server)
    _empty_old_trash(root)
    return Pulled(len(received), len(removed))


def _now() -> datetime:
    """The clock of the org reads the config. A forced pull must also repair a broken config."""
    try:
        return clock.now()
    except (ValueError, TypeError, OSError, yaml.YAMLError):
        return datetime.now()


def _move(root: Path, path: str, trash: str) -> None:
    if not (root / path).is_file():
        return  # it went away after the comparison
    target = root / trash / path
    target.parent.mkdir(parents=True, exist_ok=True)
    (root / path).replace(target)


def _remove_empty_folders(root: Path, folder: Path) -> None:
    """An empty case folder is a fault for `odas check`."""
    while folder != root and folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
        folder = folder.parent


def _empty_old_trash(root: Path) -> None:
    oldest = (_now() - KEEP).strftime(STAMP)
    for folder in (root / TRASH).glob("*"):
        if folder.name < oldest:
            shutil.rmtree(folder)
