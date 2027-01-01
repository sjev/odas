"""Sync with the server: the server leads, a pull copies it, and a push sends local changes."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from odas.cli.cli import app
from odas.migrations import DATA_VERSION
from spec.harness import Sandbox, read_files
from spec.server import Server

CASE = "zaken/zk-73390-handhaving-schuur-vorstweg"
OTHER_CASE = "zaken/zk-58212-bestemmingsplan-kloosterstraat"
INDEX = f"{CASE}/index.md"
TRAIL = f"{CASE}/audit.log"
RULING = f"{CASE}/log/2026-01-20-A-IN-uitspraak-rechtbank/uitspraak-rechtbank.pdf"
NEW_PDF = f"{CASE}/brief.pdf"
CONFIG = ".app/config.yaml"
NOW = "2026-08-10 10:00"
STAMP = "2026-08-10T100000"  # NOW, as a folder name
OWN_TO_EACH_SIDE = (".app/secrets.yaml", ".app/.secret_key")


def _data(*args: str, answer: str = "") -> Result:
    """`odas data ...`, typed in the local data dir."""
    return CliRunner().invoke(app, ["data", *args], input=answer)


def _start(sandbox: Sandbox, server: Server) -> None:
    """A laptop of the association that has just pulled from its server."""
    sandbox.datadir("vms", now=NOW)
    server.datadir("vms")
    sandbox.monkeypatch.setenv("LOGNAME", "jev")
    sandbox.monkeypatch.setattr("socket.gethostname", lambda: "laptop")
    first = _data("pull", server.address)
    assert first.exit_code == 0, first.output
    sandbox.snapshot()


def _add_line(sandbox: Sandbox, path: str, text: str = "Aangepast op de laptop.") -> None:
    """Edit a local file by hand, outside the app."""
    with (sandbox.root / path).open("a", encoding="utf8") as f:
        f.write(f"{text}\n")


def _save_old_pdf(sandbox: Sandbox) -> None:
    """Save an attachment that keeps the date of its mail, long before the last pull."""
    pdf = sandbox.root / NEW_PDF
    pdf.write_bytes(b"%PDF-1.4 brief")
    os.utime(pdf, (1_700_000_000, 1_700_000_000))


def _shared(root: Path) -> dict[str, bytes]:
    """The files that must be equal on both sides after a pull."""
    return {
        path: content
        for path, content in read_files(root).items()
        if path not in OWN_TO_EACH_SIDE and not path.startswith((".sync/", ".backups/"))
    }


def test_a_pull_makes_the_local_dir_equal_to_the_server_and_leaves_the_server_unchanged(
    sandbox: Sandbox, server: Server
) -> None:
    # given: on the server a case changed, a letter came in and a document went away
    _start(sandbox, server)
    server.append(INDEX, "Aangepast in de app.\n")
    server.write(NEW_PDF, "%PDF-1.4 brief")
    (server.data / RULING).unlink()
    server.snapshot()

    # when
    result = _data("pull")

    # then
    assert result.exit_code == 0, result.output
    assert sandbox.changed_files() == {
        INDEX: "changed",
        NEW_PDF: "created",
        RULING: "removed",
        f".sync/trash/{STAMP}/{INDEX}": "created",
        f".sync/trash/{STAMP}/{RULING}": "created",
    }
    assert _shared(sandbox.root) == _shared(server.data)
    assert server.changed_files() == {}


def test_a_pull_keeps_each_file_that_it_removes_or_replaces_in_the_trash(
    sandbox: Sandbox, server: Server
) -> None:
    # given
    _start(sandbox, server)
    before = read_files(sandbox.root)
    server.append(INDEX, "Aangepast in de app.\n")
    (server.data / RULING).unlink()

    # when
    result = _data("pull")

    # then
    assert result.exit_code == 0, result.output
    assert f".sync/trash/{STAMP}/" in result.output
    trash = read_files(sandbox.root / ".sync/trash" / STAMP)
    assert trash == {INDEX: before[INDEX], RULING: before[RULING]}


def test_the_first_pull_on_a_machine_needs_only_the_address_and_leaves_the_secrets_behind(
    sandbox: Sandbox, server: Server, tmp_path_factory: pytest.TempPathFactory
) -> None:
    # given: a new machine with an empty folder
    server.datadir("vms")
    empty = tmp_path_factory.mktemp("new-machine")
    sandbox.monkeypatch.setenv("ODAS_DATA_DIR", str(empty))

    # when
    result = _data("pull", server.address)

    # then
    assert result.exit_code == 0, result.output
    assert _shared(empty) == _shared(server.data)
    assert not (empty / ".app/secrets.yaml").exists()
    assert server.changed_files() == {}


def test_a_pull_stops_and_lists_the_local_changes_that_are_not_yet_sent(
    sandbox: Sandbox, server: Server
) -> None:
    # given: an edit and an old attachment on the laptop, and a change on the server
    _start(sandbox, server)
    _add_line(sandbox, INDEX)
    _save_old_pdf(sandbox)
    sandbox.snapshot()
    server.append(f"{OTHER_CASE}/index.md", "Aangepast in de app.\n")
    server.snapshot()

    # when
    result = _data("pull")

    # then: both sides stay as they are
    assert result.exit_code == 1
    assert f"changed  {INDEX}" in result.output
    assert f"new      {NEW_PDF}" in result.output
    assert sandbox.changed_files() == {}
    assert server.changed_files() == {}


def test_a_forced_pull_takes_the_server_copy_and_keeps_the_unsent_files_in_the_trash(
    sandbox: Sandbox, server: Server
) -> None:
    # given
    _start(sandbox, server)
    _add_line(sandbox, INDEX)
    _save_old_pdf(sandbox)
    edited = (sandbox.root / INDEX).read_bytes()

    # when
    result = _data("pull", "--force")

    # then
    assert result.exit_code == 0, result.output
    assert sandbox.changed_files() == {
        f".sync/trash/{STAMP}/{INDEX}": "created",
        f".sync/trash/{STAMP}/{NEW_PDF}": "created",
    }
    assert (sandbox.root / f".sync/trash/{STAMP}/{INDEX}").read_bytes() == edited
    assert server.changed_files() == {}


def test_a_file_deleted_only_on_the_laptop_comes_back_with_the_next_pull(
    sandbox: Sandbox, server: Server
) -> None:
    # given
    _start(sandbox, server)
    (sandbox.root / RULING).unlink()

    # when
    result = _data("pull")

    # then
    assert result.exit_code == 0, result.output
    assert sandbox.changed_files() == {}
    assert server.changed_files() == {}


def test_status_lists_the_unsent_changes_and_changes_nothing(
    sandbox: Sandbox, server: Server
) -> None:
    # given
    _start(sandbox, server)
    _add_line(sandbox, INDEX)
    _save_old_pdf(sandbox)
    sandbox.snapshot()

    # when
    result = _data("status")

    # then
    assert result.exit_code == 0, result.output
    assert f"changed  {INDEX}" in result.output
    assert f"new      {NEW_PDF}" in result.output
    assert OTHER_CASE not in result.output
    assert sandbox.changed_files() == {}
    assert server.changed_files() == {}


def test_a_push_sends_only_the_local_changes_and_names_them_in_the_audit_trail(
    sandbox: Sandbox, server: Server
) -> None:
    # given: two local changes in one case, and a newer version of another case on the server
    _start(sandbox, server)
    _add_line(sandbox, INDEX)
    _save_old_pdf(sandbox)
    replaced = (server.data / INDEX).read_bytes()
    server.append(f"{OTHER_CASE}/index.md", "Aangepast in de app.\n")
    server.snapshot()

    # when
    result = _data("push", "--yes")

    # then: the server keeps its own newer case, and a copy of the file that was replaced
    assert result.exit_code == 0, result.output
    assert server.changed_files() == {
        INDEX: "changed",
        NEW_PDF: "created",
        TRAIL: "changed",
        f".backups/{STAMP}/{INDEX}": "created",
    }
    assert (server.data / INDEX).read_bytes() == (sandbox.root / INDEX).read_bytes()
    assert (server.data / f".backups/{STAMP}/{INDEX}").read_bytes() == replaced
    assert server.appended(TRAIL) == (
        "2026-08-10 10:00 [jev@laptop] buiten de app gewijzigd: brief.pdf, index.md\n"
    )
    assert server.restarts == 0


def test_a_push_shows_the_files_and_sends_nothing_without_a_yes(
    sandbox: Sandbox, server: Server
) -> None:
    # given
    _start(sandbox, server)
    _save_old_pdf(sandbox)
    sandbox.snapshot()

    # when
    result = _data("push", answer="n\n")

    # then
    assert server.address in result.output
    assert f"new      {NEW_PDF}" in result.output
    assert sandbox.changed_files() == {}
    assert server.changed_files() == {}


def test_a_push_sends_nothing_when_the_server_also_changed_one_of_the_files(
    sandbox: Sandbox, server: Server
) -> None:
    # given: the same PDF has a new version on both sides, and the laptop has one more change
    _start(sandbox, server)
    (sandbox.root / RULING).write_bytes(b"%PDF-1.4 laptop")
    _add_line(sandbox, f"{OTHER_CASE}/index.md")
    sandbox.snapshot()
    server.write(RULING, "%PDF-1.4 a newer one from the server")
    server.snapshot()

    # when
    result = _data("push", "--yes")

    # then
    assert result.exit_code == 1
    assert RULING in result.output
    assert sandbox.changed_files() == {}
    assert server.changed_files() == {}


def test_a_push_never_deletes_a_file_on_the_server(sandbox: Sandbox, server: Server) -> None:
    # given: a file is deleted on the laptop, and another one is new
    _start(sandbox, server)
    (sandbox.root / RULING).unlink()
    _save_old_pdf(sandbox)

    # when
    result = _data("push", "--yes")

    # then
    assert result.exit_code == 0, result.output
    assert server.changed_files() == {NEW_PDF: "created", TRAIL: "changed"}


def test_a_push_adds_the_local_audit_lines_to_the_trail_of_the_server(
    sandbox: Sandbox, server: Server
) -> None:
    # given: each side wrote a line in the same trail since the last pull
    _start(sandbox, server)
    local = "2026-08-10 09:00 [claude] bericht verstuurd\n"
    _add_line(sandbox, TRAIL, local.strip())
    server.append(TRAIL, "2026-08-10 09:30 [wim] samenvatting toegevoegd: brief.pdf\n")
    server.snapshot()

    # when
    result = _data("push", "--yes")

    # then: the line of the server is still there, and a pull brings it to the laptop
    assert result.exit_code == 0, result.output
    assert server.changed_files() == {TRAIL: "changed"}
    assert server.appended(TRAIL) == local
    assert _data("pull").exit_code == 0
    assert _shared(sandbox.root) == _shared(server.data)


def test_a_push_never_sends_secrets_tokens_or_local_tool_settings(
    sandbox: Sandbox, server: Server
) -> None:
    # given
    _start(sandbox, server)
    (sandbox.root / ".app/secrets.yaml").write_text("smtp_pass: lokaal\n", encoding="utf8")
    (sandbox.root / CASE / ".access-token").write_text("lokaal\n", encoding="utf8")
    (sandbox.root / ".claude").mkdir()
    (sandbox.root / ".claude/settings.local.json").write_text("{}", encoding="utf8")

    # when
    result = _data("push", "--yes")

    # then
    assert result.exit_code == 0, result.output
    assert server.changed_files() == {}


def test_a_push_stops_when_the_server_has_another_layout(sandbox: Sandbox, server: Server) -> None:
    # given: the laptop runs a newer app, and its data dir is already migrated
    _start(sandbox, server)
    _add_line(sandbox, INDEX)
    config = (server.data / CONFIG).read_text(encoding="utf8")
    older = config.replace(f"version: {DATA_VERSION}", f"version: {DATA_VERSION - 1}")
    assert older != config
    server.write(CONFIG, older)
    server.snapshot()

    # when
    result = _data("push", "--yes")

    # then
    assert result.exit_code == 1
    assert f"{DATA_VERSION - 1}" in result.output
    assert server.changed_files() == {}


def test_a_push_of_a_config_restarts_the_app(sandbox: Sandbox, server: Server) -> None:
    # given
    _start(sandbox, server)
    _add_line(sandbox, CONFIG, "# een opmerking")

    # when
    result = _data("push", "--yes")

    # then
    assert result.exit_code == 0, result.output
    assert server.changed_files() == {
        CONFIG: "changed",
        f".backups/{STAMP}/{CONFIG}": "created",
    }
    assert server.restarts == 1


def test_a_push_of_a_config_that_does_not_load_sends_nothing(
    sandbox: Sandbox, server: Server
) -> None:
    # given
    _start(sandbox, server)
    _add_line(sandbox, CONFIG, "onbekende_sleutel: ja")

    # when
    result = _data("push", "--yes")

    # then
    assert result.exit_code == 1
    assert "onbekende_sleutel" in result.output
    assert server.changed_files() == {}
    assert server.restarts == 0
