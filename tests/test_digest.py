"""The daily digest: the edges its specs do not reach."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from conftest import set_load_users, use_example_data, write_config
from typer.testing import CliRunner

from odas.access import User
from odas.cli.cli import app
from odas.config import Config
from odas.notices import (
    DigestSettings,
    collect_digests,
    load_digest_settings,
    save_digest_settings,
)

MARIEKE = User("Marieke", "de Ruiter", "marieke@example.org", is_team=True)
NAMESAKE = User("Marieke", "de Ruiter", "marieke2@example.org", is_team=True)
UMA = User("Uma", "Thurman", "uma@example.org", is_team=True)


@pytest.fixture
def data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    use_example_data("veenwacht", tmp_path, monkeypatch)
    set_load_users(monkeypatch, lambda: [MARIEKE])
    Config().ensure_dirs()
    return tmp_path


def _empty(root: Path, section: str, key: str) -> None:
    config = yaml.safe_load((root / ".app/config.yaml").read_text(encoding="utf8"))
    config[section][key] = ""
    write_config(root, config)


def test_an_unreadable_follow_up_date_counts_as_passed_and_comes_first(data: Path) -> None:
    Config().digest_file.write_text("@Marieke.de.Ruiter\n", encoding="utf8")
    index = next(Config().zaken_dir.glob("zk-00001-*")) / "index.md"  # no writer accepts this value
    text = index.read_text(encoding="utf8")
    index.write_text(text.replace("opvolgen: 2026-06-24", "opvolgen: binnenkort"), encoding="utf8")

    [digest] = collect_digests([MARIEKE])

    first = digest.cases[0]
    assert (first.ref, first.age) == ("zk-00001", "datum onleesbaar")


def test_a_name_shared_by_two_team_members_gets_no_mail_and_the_coordinator_sees_why(
    data: Path,
) -> None:
    Config().digest_file.write_text("@Uma.Thurman\n", encoding="utf8")

    [digest] = collect_digests([MARIEKE, NAMESAKE, UMA])

    assert digest.to == UMA.email
    assert "Marieke de Ruiter (naam dubbel in team)" in [c.behandelaar for c in digest.cases]


def test_without_a_mail_transport_the_run_fails(data: Path) -> None:
    save_digest_settings(DigestSettings(behandelaars=True, coordinators=""))
    _empty(data, "smtp", "host")

    result = CliRunner().invoke(app, ["digest"])

    assert result.exit_code == 1
    assert MARIEKE.email in result.output


def test_without_a_site_address_the_run_refuses(data: Path) -> None:
    _empty(data, "oidc", "redirect_uri")

    result = CliRunner().invoke(app, ["digest", "--dry-run"])

    assert result.exit_code == 1
    assert "redirect_uri" in result.output


def test_a_file_with_only_names_mails_no_behandelaar_and_a_broken_file_mails_nobody(
    data: Path,
) -> None:
    Config().digest_file.write_text("@Uma.Thurman\n", encoding="utf8")
    assert load_digest_settings() == DigestSettings(behandelaars=False, coordinators="@Uma.Thurman")

    Config().digest_file.write_text("---\nbehandelaars: true\n@Uma.Thurman\n", encoding="utf8")
    assert load_digest_settings() == DigestSettings(behandelaars=False, coordinators="")
