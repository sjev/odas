"""The sync at its edges: odd names, a wrong address, a broken config, and a failing ssh.

What the sync does in normal use is in `tests/spec/test_sync.py`.
"""

from __future__ import annotations

import os
import shutil
from functools import partial
from pathlib import Path

import pytest
from spec.harness import Sandbox, read_files
from spec.server import Server
from typer.testing import CliRunner, Result

from odas import clock
from odas.cli.cli import app
from odas.config import get_config

CASE = "zaken/zk-73390-handhaving-schuur-vorstweg"
INDEX = f"{CASE}/index.md"
TRAIL = f"{CASE}/audit.log"
OTHER_INDEX = "zaken/zk-58212-bestemmingsplan-kloosterstraat/index.md"
CONFIG = ".app/config.yaml"
ODD_NAMES = (
    "met spatie.txt",
    'it\'s "quoted" $HOME `id`.txt',
    "regel\neinde.txt",
    "#één\\n.txt",
)
REAL_NOW = clock.now  # the sandbox freezes the clock, and a frozen clock reads no config


@pytest.fixture
def server(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Server:
    return Server(tmp_path_factory.mktemp("server"), monkeypatch)


@pytest.fixture
def laptop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, server: Server) -> Sandbox:
    """A data dir that has just pulled from `server`."""
    sandbox = Sandbox(tmp_path, monkeypatch)
    sandbox.datadir("vms", now="2026-08-10 10:00")
    server.datadir("vms")
    first = _data("pull", server.address)
    assert first.exit_code == 0, first.output
    sandbox.snapshot()
    return sandbox


def _data(*args: str) -> Result:
    return CliRunner().invoke(app, ["data", *args])


def _append(path: Path, text: str) -> None:
    with path.open("a", encoding="utf8") as f:
        f.write(text)


def _fake_rsync(server: Server, script: str) -> None:
    rsync = server.data.parent / "bin/rsync"
    rsync.write_text(f"#!/bin/bash\n{script}\n", encoding="utf8")
    rsync.chmod(0o755)


def _edit_at_transfer(server: Server, path: Path, before: bool = False) -> None:
    """Somebody edits `path` on the laptop just after rsync copies the files, or just before."""
    edit = f'[[ "$*" == *--server* ]] || echo "tijdens de run" >> "{path}"'
    copy = f'{shutil.which("rsync")} "$@" || exit'
    _fake_rsync(server, f"{edit}\n{copy}" if before else f"{copy}\n{edit}")


def _edit_and_say_yes(path: Path, question: str) -> bool:
    """Something changes while the question of the push is on the screen."""
    _append(path, "tijdens de vraag\n")
    return True


def test_a_file_with_an_odd_name_moves_both_ways(laptop: Sandbox, server: Server) -> None:
    for name in ODD_NAMES:
        server.write(f"{CASE}/van {name}", "van de server")
        (laptop.root / CASE / f"naar {name}").write_text("van de laptop", encoding="utf8")

    pushed = _data("push", "--yes")
    pulled = _data("pull")

    assert pushed.exit_code == 0, pushed.output
    assert pulled.exit_code == 0, pulled.output
    for root in (laptop.root, server.data):
        for name in ODD_NAMES:
            assert (root / CASE / f"van {name}").read_text(encoding="utf8") == "van de server"
            assert (root / CASE / f"naar {name}").read_text(encoding="utf8") == "van de laptop"
    assert server.appended(TRAIL).count("\n") == 1  # the newline in a name forges no line


def test_a_new_case_with_an_odd_folder_name_gets_its_trail_on_the_server(
    laptop: Sandbox, server: Server
) -> None:
    case = laptop.root / "zaken/zk-1-l'été à deux"
    case.mkdir()
    (case / "index.md").write_text("---\ntitel: x\n---\n", encoding="utf8")

    result = _data("push", "--yes")

    assert result.exit_code == 0, result.output
    there = server.data / "zaken" / case.name / "audit.log"
    assert there.read_bytes() == (case / "audit.log").read_bytes()


@pytest.mark.parametrize("missing", [CONFIG, ".app/remote.yaml"])
def test_a_server_dir_that_is_not_a_data_dir_leaves_the_local_dir_intact(
    laptop: Sandbox, server: Server, missing: str
) -> None:
    (server.data / missing).unlink()

    result = _data("pull", "--force")

    assert result.exit_code == 1
    assert missing in result.output
    assert laptop.changed_files() == {}


def test_a_forced_pull_does_not_empty_a_folder_that_is_not_a_data_dir(
    laptop: Sandbox, server: Server, tmp_path_factory: pytest.TempPathFactory
) -> None:
    home = tmp_path_factory.mktemp("home")
    (home / "notes.txt").write_text("mine", encoding="utf8")
    laptop.monkeypatch.setenv("ODAS_DATA_DIR", str(home))

    result = _data("pull", server.address, "--force")

    assert result.exit_code == 1
    assert read_files(home) == {"notes.txt": b"mine"}


def test_a_folder_the_server_cannot_read_stops_the_pull(laptop: Sandbox, server: Server) -> None:
    (server.data / CASE).chmod(0)
    try:
        result = _data("pull")
    finally:
        (server.data / CASE).chmod(0o755)

    assert result.exit_code == 1
    assert laptop.changed_files() == {}


def test_a_second_push_without_a_pull_sends_no_audit_line_twice(
    laptop: Sandbox, server: Server
) -> None:
    server.append(TRAIL, "2026-08-10 09:30 [wim] van de server\n")
    server.snapshot()
    _append(laptop.root / TRAIL, "2026-08-10 09:40 [claude] eerste\n")
    assert _data("push", "--yes").exit_code == 0
    _append(laptop.root / TRAIL, "2026-08-10 09:50 [claude] tweede\n")

    result = _data("push", "--yes")

    assert result.exit_code == 0, result.output
    assert server.appended(TRAIL) == (
        "2026-08-10 09:40 [claude] eerste\n2026-08-10 09:50 [claude] tweede\n"
    )
    assert "No local changes." in _data("push", "--yes").output


def test_a_forced_pull_repairs_a_config_that_does_not_load(laptop: Sandbox, server: Server) -> None:
    (laptop.root / CONFIG).write_text("version: [", encoding="utf8")
    laptop.monkeypatch.setattr("odas.clock.now", REAL_NOW)
    get_config.cache_clear()

    result = _data("pull", "--force")

    assert result.exit_code == 0, result.output
    assert (laptop.root / CONFIG).read_bytes() == (server.data / CONFIG).read_bytes()
    assert list(laptop.changed_files().values()) == ["created"]  # the broken one, in the trash


def test_a_file_of_equal_size_and_date_with_other_content_moves(
    laptop: Sandbox, server: Server
) -> None:
    here, there = laptop.root / INDEX, server.data / INDEX
    for changed, other, verb in ((there, here, ["pull"]), (here, there, ["push", "--yes"])):
        date = other.stat().st_mtime_ns
        changed.write_bytes(changed.read_bytes().swapcase())
        os.utime(changed, ns=(date, date))
        assert changed.stat().st_size == other.stat().st_size

        result = _data(*verb)

        assert result.exit_code == 0, result.output
        assert here.read_bytes() == there.read_bytes()


def test_a_pull_removes_the_folder_of_a_case_that_left_and_old_trash(
    laptop: Sandbox, server: Server
) -> None:
    old, recent = (laptop.root / f".sync/trash/2026-{day}T100000" for day in ("07-01", "08-01"))
    old.mkdir(parents=True)
    recent.mkdir()
    (server.data / CASE).rename(server.data / "zaken/zk-73390-nieuwe-naam")

    result = _data("pull")

    assert result.exit_code == 0, result.output
    assert not (laptop.root / CASE).exists()
    assert not old.exists()
    assert recent.exists()


def test_a_failing_ssh_gives_its_reason_and_exit_code_1(laptop: Sandbox, server: Server) -> None:
    ssh = server.data.parent / "bin/ssh"
    ssh.write_text("#!/bin/bash\necho 'connect: timed out' >&2\nexit 255\n", encoding="utf8")
    _append(laptop.root / INDEX, "x\n")
    laptop.snapshot()

    for verb in (["pull", "--force"], ["status"], ["push", "--yes"]):
        result = _data(*verb)
        assert result.exit_code == 1
        assert result.output == (
            f"Server: {server.address}\nssh failed (exit code 255): connect: timed out\n"
        )
    assert laptop.changed_files() == {}


def test_a_missing_program_gives_one_message(laptop: Sandbox, tmp_path: Path) -> None:
    laptop.monkeypatch.setenv("PATH", str(tmp_path))

    result = _data("status")

    assert result.exit_code == 1
    assert "Cannot run ssh" in result.output


def test_a_restart_that_fails_says_that_the_files_are_sent(laptop: Sandbox, server: Server) -> None:
    remote = f"host: server\ndir: {server.data}\nrestart: echo no docker >&2; exit 1\n"
    server.write(".app/remote.yaml", remote)
    assert _data("pull").exit_code == 0
    _append(laptop.root / CONFIG, "# een opmerking\n")

    result = _data("push", "--yes")

    assert result.exit_code == 1
    assert "The files are sent, but the app did not restart." in result.output
    assert "echo no docker >&2; exit 1" in result.output.splitlines()[-1]


def test_an_edit_during_a_pull_is_still_a_local_change(laptop: Sandbox, server: Server) -> None:
    server.append(INDEX, "van de server\n")
    _edit_at_transfer(server, laptop.root / INDEX)

    assert _data("pull").exit_code == 0

    assert f"changed  {INDEX}" in _data("status").output


def test_an_edit_that_a_pull_replaces_is_in_the_trash(laptop: Sandbox, server: Server) -> None:
    server.append(INDEX, "van de server\n")
    _edit_at_transfer(server, laptop.root / INDEX, before=True)

    assert _data("pull").exit_code == 0

    trash = laptop.root / ".sync/trash/2026-08-10T100000" / INDEX
    assert trash.read_text(encoding="utf8").endswith("tijdens de run\n")


@pytest.mark.parametrize("edited", [INDEX, TRAIL])
def test_an_edit_during_a_push_is_still_a_local_change(
    laptop: Sandbox, server: Server, edited: str
) -> None:
    _append(laptop.root / INDEX, "van de laptop\n")
    _edit_at_transfer(server, laptop.root / edited)

    assert _data("push", "--yes").exit_code == 0

    (server.data.parent / "bin/rsync").unlink()
    assert f"changed  {edited}" in _data("status").output


def test_a_file_list_that_is_cut_off_is_refused(laptop: Sandbox, server: Server) -> None:
    cut_off = b"0" * 64 + b"  ./zaken/zk-1/ind"
    ssh = server.data.parent / "bin/ssh"
    ssh.write_text(f"#!/bin/bash\nprintf '%s' '{cut_off.decode()}'\n", encoding="utf8")

    result = _data("pull", "--force")

    assert result.exit_code == 1
    assert f"The file list of {server.address} is not complete" in result.output
    assert laptop.changed_files() == {}


@pytest.mark.parametrize("side", ["server", "laptop"])
def test_a_change_during_the_question_stops_the_push(
    laptop: Sandbox, server: Server, side: str
) -> None:
    _append(laptop.root / INDEX, "van de laptop\n")
    edited = server.data / INDEX if side == "server" else laptop.root / CONFIG
    laptop.monkeypatch.setattr("typer.confirm", partial(_edit_and_say_yes, edited))
    there = read_files(server.data)
    trail = (laptop.root / TRAIL).read_bytes()

    result = _data("push")

    assert result.exit_code == 1
    assert "Nothing is sent. Run `odas data push` again." in result.output
    edits = {INDEX: there[INDEX] + b"tijdens de vraag\n"} if side == "server" else {}
    assert read_files(server.data) == {**there, **edits}
    assert (laptop.root / TRAIL).read_bytes() == trail


# A listed config that no longer loads, and a new file that was not in the list.
@pytest.mark.parametrize("path", [CONFIG, f"{CASE}/notitie.txt"])
def test_a_local_edit_during_the_question_is_checked_again(
    laptop: Sandbox, server: Server, path: str
) -> None:
    _append(laptop.root / CONFIG, "# een opmerking\n")
    laptop.monkeypatch.setattr("typer.confirm", partial(_edit_and_say_yes, laptop.root / path))

    result = _data("push")

    assert result.exit_code == 1
    assert server.changed_files() == {}
    assert server.restarts == 0


def test_a_change_of_another_case_during_the_question_does_not_stop_the_push(
    laptop: Sandbox, server: Server
) -> None:
    _append(laptop.root / INDEX, "van de laptop\n")
    edited = server.data / OTHER_INDEX
    laptop.monkeypatch.setattr("typer.confirm", partial(_edit_and_say_yes, edited))

    result = _data("push")

    assert result.exit_code == 0, result.output
    assert (server.data / INDEX).read_bytes() == (laptop.root / INDEX).read_bytes()


def test_a_pull_from_another_address_than_the_one_in_remote_yaml_stops(
    laptop: Sandbox, server: Server
) -> None:
    other = f"other:{server.data}"

    result = _data("pull", other, "--force")

    assert result.exit_code == 1
    assert other in result.output
    assert server.address in result.output
    assert laptop.changed_files() == {}
    assert _data("pull", f"{server.address}/").exit_code == 0  # the same address


def test_an_address_typed_without_remote_yaml_replaces_nothing_without_force(
    laptop: Sandbox, server: Server
) -> None:
    (laptop.root / ".app/remote.yaml").unlink()
    laptop.snapshot()
    server.append(INDEX, "van een andere organisatie\n")

    result = _data("pull", server.address)

    assert result.exit_code == 1
    assert f"changed  {INDEX}" in result.output
    assert laptop.changed_files() == {}


@pytest.mark.parametrize("text", ["{", "[]", '{"a": 1}'])
def test_a_base_that_does_not_load_says_how_to_go_on(
    laptop: Sandbox, server: Server, text: str
) -> None:
    base = laptop.root / ".sync/base.json"
    base.write_text(text, encoding="utf8")
    _append(laptop.root / INDEX, "x\n")

    result = _data("status")

    assert result.exit_code == 1
    assert f"Delete {base}" in result.output
    base.unlink()
    assert f"changed  {INDEX}" in _data("status").output


def test_a_forced_pull_names_its_trash_also_when_the_transfer_fails(
    laptop: Sandbox, server: Server
) -> None:
    _append(laptop.root / INDEX, "x\n")
    _fake_rsync(server, "exit 12")

    result = _data("pull", "--force")

    assert result.exit_code == 1
    assert ".sync/trash/2026-08-10T100000/" in result.output
    assert (laptop.root / ".sync/trash/2026-08-10T100000" / INDEX).is_file()


def test_a_config_that_a_case_does_not_fit_is_not_sent(laptop: Sandbox, server: Server) -> None:
    config = laptop.root / CONFIG
    text = config.read_text(encoding="utf8")
    config.write_text(text.replace("\n    fase:\n", "\n    stap:\n"), encoding="utf8")

    result = _data("push", "--yes")

    assert result.exit_code == 1
    assert f"{CASE.removeprefix('zaken/')}/index.md" in result.output
    assert "fase" in result.output
    assert server.changed_files() == {}


def test_a_config_is_not_sent_without_a_restart_command(laptop: Sandbox, server: Server) -> None:
    server.write(".app/remote.yaml", f"host: server\ndir: {server.data}\n")
    server.snapshot()
    assert _data("pull").exit_code == 0
    _append(laptop.root / CONFIG, "# een opmerking\n")

    result = _data("push", "--yes")

    assert result.exit_code == 1
    assert "restart:" in result.output
    assert server.changed_files() == {}


def test_keys_and_git_never_move_and_skills_do(laptop: Sandbox, server: Server) -> None:
    for root, side in ((laptop.root, "laptop"), (server.data, "server")):
        for path in (".app/mail.key", f".git/{side}", f".claude/{side}.json"):
            (root / path).parent.mkdir(exist_ok=True)
            (root / path).write_text(side, encoding="utf8")
        skill = root / f".claude/skills/{side}/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text(side, encoding="utf8")
    laptop.snapshot()
    server.snapshot()

    assert _data("push", "--yes").exit_code == 0
    assert _data("pull").exit_code == 0

    assert server.changed_files() == {".claude/skills/laptop/SKILL.md": "created"}
    assert laptop.changed_files() == {".claude/skills/server/SKILL.md": "created"}


def test_a_name_that_is_not_utf8_moves_and_keeps_its_hash(laptop: Sandbox, server: Server) -> None:
    name = os.fsdecode(b"caf\xe9.txt")
    (laptop.root / CASE / name).write_text("x", encoding="utf8")

    result = _data("push", "--yes")

    assert result.exit_code == 0, result.output

    assert (server.data / CASE / name).read_text(encoding="utf8") == "x"
    assert "No local changes." in _data("status").output
