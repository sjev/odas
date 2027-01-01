"""The server: where it is, and the `ssh` and `rsync` calls that reach it."""

from __future__ import annotations

import subprocess
from pathlib import Path
from shlex import quote

import yaml
from pydantic import BaseModel, ConfigDict, Field

from odas.config import Config

REMOTE = ".app/remote.yaml"
# --ignore-times: rsync skips a file of equal size and date, also when its content differs.
# --protect-args: an old rsync lets the remote shell split a path at a space.
RSYNC = ("rsync", "-aO", "--ignore-times", "--protect-args", "--from0", "--files-from=-")


class SyncError(Exception):
    """A fault that stops the sync. Its text is the message for the user."""


class Remote(BaseModel):
    """`.app/remote.yaml`, or the address that the user typed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # A host that starts with `-` is an option of ssh; one with a `/` is a local path for rsync.
    host: str = Field(pattern=r"^[\w.@][\w.@-]*$")
    dir: str = Field(pattern=r"^/")
    restart: str = ""

    @property
    def address(self) -> str:
        return f"{self.host}:{self.dir}"

    def ssh(self, command: str, stdin: bytes = b"") -> bytes:
        """Run a shell command in the data dir of the server."""
        return run(["ssh", self.host, f"cd {quote(self.dir)} && {command}"], stdin=stdin)

    def receive(self, paths: list[str], into: Path, backup_dir: str = "") -> None:
        """Copy exactly these files from the server. A `backup_dir` keeps what they replace."""
        if paths:
            backup = ("--backup", f"--backup-dir={backup_dir}") if backup_dir else ()
            run([*RSYNC, *backup, f"{self.address}/", "./"], cwd=into, stdin=_file_list(paths))

    def send(self, paths: list[str], root: Path, backup_dir: str) -> None:
        """Copy exactly these files to the server. It keeps what they replace in `backup_dir`."""
        if paths:
            backup = ("--backup", f"--backup-dir={backup_dir}")
            run([*RSYNC, *backup, "./", f"{self.address}/"], cwd=root, stdin=_file_list(paths))


def _file_list(paths: list[str]) -> bytes:
    """The `./` keeps rsync from reading a name that starts with `#` as a comment."""
    return b"".join(b"./" + path.encode("utf8", "surrogateescape") + b"\0" for path in paths)


def run(command: list[str], cwd: Path | None = None, stdin: bytes = b"") -> bytes:
    """Run a program and return what it prints. Each fault becomes one SyncError."""
    try:
        done = subprocess.run(command, cwd=cwd, input=stdin, capture_output=True, check=False)
    except OSError as e:
        raise SyncError(f"Cannot run {command[0]}. {e.filename}: {e.strerror}") from e
    if done.returncode:
        reason = done.stderr.decode("utf8", "replace").strip() or "no message"
        raise SyncError(f"{command[0]} failed (exit code {done.returncode}): {reason}")
    return done.stdout


def find_remote(address: str = "") -> Remote:
    """The server in `.app/remote.yaml`. The first time, the one at `HOST:DIR`."""
    path = Config().root / REMOTE
    if not address:
        return _declared(path)
    host, _, folder = address.partition(":")
    typed = _remote({"host": host, "dir": folder}, f"{address} is not HOST:DIR")
    if path.is_file() and (declared := _declared(path)).address != typed.address:
        raise SyncError(
            f"{path} names {declared.address}, not {typed.address}.\n"
            "Run `odas data pull` without an address, or use an empty folder."
        )
    return typed


def _declared(path: Path) -> Remote:
    if not path.is_file():
        raise SyncError(f"{path} does not exist. The first time, run: odas data pull HOST:DIR")
    try:
        declared = yaml.safe_load(path.read_text(encoding="utf8"))
    except (ValueError, yaml.YAMLError) as e:
        raise SyncError(f"{path} does not load: {e}") from e
    return _remote(declared, f"{path} is not correct")


def _remote(declared: object, fault: str) -> Remote:
    try:
        remote = Remote.model_validate(declared)
    except ValueError as e:
        raise SyncError(f"{fault}: {e}") from e
    return remote.model_copy(update={"dir": remote.dir.rstrip("/") or "/"})
