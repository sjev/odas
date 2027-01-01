"""The audit trails: find the lines that only this side has, and add them on the server."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from shlex import quote
from tempfile import TemporaryDirectory

from odas.sync.files import Hashes
from odas.sync.remote import Remote


def unsent_lines(here: bytes, server: bytes) -> bytes:
    """The lines of `here` that `server` lacks, in order. A line can occur more than once."""
    known = Counter(server.split(b"\n"))
    unsent = []
    for line in here.split(b"\n"):
        if known[line]:
            known[line] -= 1
        elif line:
            unsent.append(line + b"\n")
    if unsent and server and not server.endswith(b"\n"):
        unsent.insert(0, b"\n")
    return b"".join(unsent)


def unsent(remote: Remote, here: dict[str, bytes], server: Hashes) -> dict[str, bytes]:
    """The unsent lines of these trails, by path. A trail without them is left out."""
    with TemporaryDirectory() as folder:
        copies = Path(folder)
        remote.receive([path for path in here if path in server], copies)
        found = {path: unsent_lines(text, read(copies / path)) for path, text in here.items()}
    return {path: lines for path, lines in found.items() if lines}


def read(path: Path) -> bytes:
    """The content of a trail. A case without one has no lines."""
    return path.read_bytes() if path.is_file() else b""


def append(remote: Remote, lines: dict[str, bytes]) -> None:
    """Add the lines to the trails on the server."""
    for path, text in lines.items():
        remote.ssh(f"cat >> {quote(f'./{path}')}", stdin=text)
