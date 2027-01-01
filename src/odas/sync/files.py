"""The files that move: which ones, the hash of each, and the hashes at the last sync."""

from __future__ import annotations

import json
import os
from pathlib import Path

from odas import zaken
from odas.sync.remote import SyncError, run

type Hashes = dict[str, str]  # path in the data dir -> sha256

CONFIG = ".app/config.yaml"
BASE = ".sync/base.json"

# Patterns of `find -path`, where a `*` also matches a `/`.
SKIPPED_FOLDERS = (
    "*/.git",
    "*/.backups",
    "*/.sync",
    "*/out",
    "*/__pycache__",
    "./.app/backups",
    "./.app/app-data",
)
SKIPPED_FILES = (
    "./.app/secrets.yaml",
    "./.app/.secret_key",
    "./.app/mail.key",
    "./.app/mail.crt",
    "*/.migrating",
    "*.aux",
)


def _any_of(patterns: tuple[str, ...]) -> list[str]:
    tests = [word for pattern in patterns for word in ("-o", "-path", pattern)]
    return ["(", *tests[1:], ")"]


# Both sides run this same test, so the two lists follow the same rules.
FIND_FILES = [
    *("find", ".", "("),
    *("-type", "d", *_any_of(SKIPPED_FOLDERS)),
    *("-o", *_any_of(SKIPPED_FILES)),
    *("-o", "-path", "./.claude/*"),
    *("!", "-path", "./.claude/skills", "!", "-path", "./.claude/skills/*"),
    *(")", "-prune", "-o", "-type", "f"),
]
# `find` starts sha256sum itself: a pipe to xargs hides a folder that find cannot read, and a
# pull then removes the files of that folder here. `-z` keeps a newline in a name as it is.
HASH_FILES = [*FIND_FILES, "-exec", "sha256sum", "-z", "{}", "+"]


def hash_local(root: Path) -> Hashes:
    """Hashed here and not by sha256sum: the one of uutils changes a name that is not UTF-8."""
    names = run([*FIND_FILES, "-print0"], cwd=root).split(b"\0")[:-1]
    paths = [os.fsdecode(name).removeprefix("./") for name in names]
    try:
        return {path: zaken.digest(root / path) for path in paths}
    except OSError as e:
        raise SyncError(f"Cannot read {e.filename}: {e.strerror}") from e


def parse_hashes(output: bytes, source: str) -> Hashes:
    """Read the output of HASH_FILES: `<sha256>  ./<path>`, with a NUL after each."""
    *lines, rest = output.split(b"\0")
    if rest:  # a pull would remove the files that are not in the list
        raise SyncError(f"The file list of {source} is not complete. It ends with {rest!r}.")
    hashes = {}
    for line in lines:
        digest, mark, path = line.partition(b"  ./")
        if not mark or len(digest) != 64:
            raise SyncError(f"The file list of {source} has a line that is not a hash: {line!r}")
        hashes[os.fsdecode(path)] = digest.decode("ascii")
    return hashes


def is_trail(path: str) -> bool:
    return Path(path).name == zaken.AUDIT_FILE


def is_pull_only(path: str) -> bool:
    """Only the server writes these files."""
    return Path(path).name == zaken.TOKEN_FILE or path.startswith(".app/logs/")


def case_of(path: str) -> str:
    """The case folder that holds this file, or "" for a file outside a case."""
    parts = path.split("/")
    in_case = len(parts) > 2 and parts[0] in ("zaken", zaken.TRASH)
    return "/".join(parts[:2]) if in_case else ""


def read_base(root: Path) -> Hashes:
    """The hashes at the last pull or push. Empty before the first one."""
    path = root / BASE
    if not path.is_file():
        return {}
    try:
        base = json.loads(path.read_text(encoding="utf8"))
        if not isinstance(base, dict) or not all(isinstance(v, str) for v in base.values()):
            raise ValueError("it is not a map of path to hash")
    except ValueError as e:
        raise SyncError(
            f"{path} does not load: {e}.\n"
            f"Delete {path} and try again. Each file that differs from the server then counts "
            "as a local change."
        ) from e
    return base


def write_base(root: Path, base: Hashes) -> None:
    path = root / BASE
    path.parent.mkdir(exist_ok=True)
    part = path.with_suffix(".part")  # an interrupted write must not leave half a base
    part.write_text(json.dumps(base, indent=0, sort_keys=True), encoding="utf8")
    part.replace(path)
