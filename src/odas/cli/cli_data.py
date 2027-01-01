"""`odas data pull`, `status` and `push`: sync this data dir with its server.

The server leads. Only `push` changes it, and it asks first.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING

import typer

if TYPE_CHECKING:
    from odas.sync import Change, Comparison

app = typer.Typer(help="Sync this data dir with its server.", no_args_is_help=True)


@contextmanager
def _report_faults() -> Iterator[None]:
    """A fault of the sync is one message and exit code 1, not a stack trace."""
    from odas import sync

    try:
        yield
    except sync.SyncError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1) from e


def _compare(address: str = "") -> Comparison:
    """Name the server before the first contact with it, then compare."""
    from odas import sync

    remote = sync.find_remote(address)
    typer.echo(f"Server: {remote.address}")
    return sync.compare(remote)


def _print_changes(changes: list[Change]) -> None:
    for change in changes:
        # A name can hold a newline or a terminal code; it must not look like another line.
        name = change.path if change.path.isprintable() else repr(change.path)
        typer.echo(f"  {'new' if change.is_new else 'changed':<7}  {name}")


def _files(count: int) -> str:
    return "1 file" if count == 1 else f"{count} files"


@app.command("pull")
def pull(
    address: str = typer.Argument(
        "", metavar="[HOST:DIR]", help="The server. Needed only the first time.", show_default=False
    ),
    force: bool = typer.Option(False, "--force", help="Move unsent changes to .sync/trash/ first."),
) -> None:
    """Make this data dir equal to the server. The server does not change."""
    from odas import sync

    with _report_faults():
        sides = _compare(address)
        _print_changes(sides.changes)
        if sides.changes and not force:
            typer.echo("These local changes are not sent. Use `odas data push`, or `pull --force`.")
            raise typer.Exit(code=1)
        trash = sync.new_trash()
        # Before the pull: a transfer that fails must not hide the folder.
        if sides.here and sides.here != sides.server:
            typer.echo(f"Old versions go to {trash}/.")
        done = sync.pull(sides, trash)
    typer.echo(f"Received {_files(done.received)}, removed {_files(done.removed)}.")


@app.command("status")
def status() -> None:
    """List the local changes that are not sent. Nothing changes."""
    with _report_faults():
        sides = _compare()
    _print_changes(sides.changes)
    if not sides.changes:
        typer.echo("No local changes.")


@app.command("push")
def push(
    yes: bool = typer.Option(False, "--yes", help="Send without the question."),
) -> None:
    """Send the local changes to the server."""
    from odas import sync

    with _report_faults():
        sides = _compare()
        if not sides.changes:
            typer.echo("No local changes.")
            return
        _print_changes(sides.changes)
        sync.check(sides)
        restart = " and restart the app" if sides.changes_config else ""
        question = f"Send {_files(len(sides.changes))}{restart}?"
        if not yes:
            if not typer.confirm(question):
                typer.echo("Nothing is sent.")
                return
            sides = sync.compare_again(sides)  # the question can stay open for a long time
        sync.push(sides)
    typer.echo(f"Sent {_files(len(sides.changes))}.")
