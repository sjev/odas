"""A server for the sync specs: a data dir on this machine, behind a fake `ssh`.

`rsync` and the shell commands are real. Only the network is replaced.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
from conftest import EXAMPLE_DATA

from spec.harness import FileChange, compare, read_files

# Drops the options and the host name, then runs the command here.
FAKE_SSH = """\
#!/bin/bash
while [[ "$1" == -* ]]; do
    case "$1" in -l|-o|-p|-i) shift ;; esac
    shift
done
shift
exec bash -c "$*"
"""


class Server:
    """The data dir that leads, and the app that runs on it."""

    def __init__(self, root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.data = root / "data"
        self.address = f"server:{self.data}"
        self._restarts = root / "restarts"
        self._given: dict[str, bytes] = {}
        ssh = root / "bin" / "ssh"
        ssh.parent.mkdir()
        ssh.write_text(FAKE_SSH, encoding="utf8")
        ssh.chmod(0o755)
        monkeypatch.setenv("PATH", f"{ssh.parent}{os.pathsep}{os.environ['PATH']}")

    def datadir(self, name: str) -> None:
        """A copy of `tests/data/<name>`, with its own secrets and its `remote.yaml`."""
        shutil.copytree(EXAMPLE_DATA / name, self.data)
        self.write(".app/secrets.yaml", "smtp_pass: geheim\n")
        self.write(
            ".app/remote.yaml",
            f"host: server\ndir: {self.data}\nrestart: echo restarted >> {self._restarts}\n",
        )
        self.snapshot()

    def write(self, path: str, text: str) -> None:
        (self.data / path).write_text(text, encoding="utf8")

    def append(self, path: str, text: str) -> None:
        with (self.data / path).open("a", encoding="utf8") as f:
            f.write(text)

    def snapshot(self) -> None:
        """Count changes from here."""
        self._given = read_files(self.data)

    def changed_files(self) -> dict[str, FileChange]:
        return compare(self._given, read_files(self.data))

    def appended(self, path: str) -> str:
        """The text that `path` gained at its end since the snapshot."""
        before, after = self._given[path], (self.data / path).read_bytes()
        assert after.startswith(before), f"{path} was rewritten, not appended to"
        return after[len(before) :].decode("utf8")

    @property
    def restarts(self) -> int:
        """How many times the app was restarted."""
        if not self._restarts.is_file():
            return 0
        return len(self._restarts.read_text(encoding="utf8").splitlines())
