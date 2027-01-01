"""The flag on a zaak: from which day it needs the team.

A message that comes in sets it. Only a person clears it, with the dialog on the
zaak page. A note or a reply leaves it standing: the team decides when the work
is done, not the order of the logboek.
"""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pytest
import yaml
from conftest import LEEG, ZAAK, add_entry, post_log, token_of, write_config
from fastapi.testclient import TestClient
from test_overzicht import MARK, row_of

from odas.clock import now
from odas.config import get_config
from odas.config.config import Config
from odas.zaken import zaak

LATER = "2026-07-01"  # after every log entry in the example data


def flag_of(ref: str) -> str:
    folder = zaak.find(ref)
    assert folder is not None
    return zaak.load(folder).frontmatter.get("opvolgen", "")


def pick(client: TestClient, ref: str, datum: str) -> int:
    r = client.post(f"/zaken/{ref}/flag", data={"datum": datum}, follow_redirects=False)
    return r.status_code


def damage(ref: str) -> Path:
    """Leave the value of the layout before this one, as a late writer could."""
    folder = zaak.find(ref)
    assert folder is not None
    index = folder / "index.md"
    text = index.read_text(encoding="utf8")
    index.write_text(re.sub(r"(?m)^opvolgen:.*$", "opvolgen: ja", text), encoding="utf8")
    return folder


def test_a_flagged_zaak_is_marked_with_its_date_in_the_list(client: TestClient) -> None:
    row = row_of(client.get("/zaken").text, ZAAK)

    assert MARK in row
    assert "2026.06.24" in row


def test_a_zaak_without_the_flag_is_not_marked(client: TestClient) -> None:
    assert MARK not in row_of(client.get("/zaken").text, LEEG)


def test_a_day_ahead_is_muted_and_a_day_gone_by_is_not(client: TestClient) -> None:
    ahead = (now().date() + timedelta(days=2)).isoformat()
    pick(client, LEEG, ahead)
    page = client.get("/zaken").text

    assert "zaak-flag upcoming" in row_of(page, LEEG)
    assert "upcoming" not in row_of(page, ZAAK)


def test_the_dialog_starts_on_the_day_that_stands(client: TestClient) -> None:
    page = client.get(f"/zaken/{ZAAK}").text

    assert 'name="datum" value="2026-06-24"' in page
    assert "Vlag weghalen" in page


def test_the_dialog_of_a_zaak_without_a_flag_starts_on_the_default_day(client: TestClient) -> None:
    page = client.get(f"/zaken/{LEEG}").text
    tomorrow = (now().date() + timedelta(days=1)).isoformat()

    assert f'name="datum" value="{tomorrow}"' in page
    assert "Vlag weghalen" not in page  # there is nothing to clear


def test_a_day_that_does_not_exist_is_refused(client: TestClient) -> None:
    assert pick(client, LEEG, "2026-02-30") == 400
    assert flag_of(LEEG) == ""


def test_an_unreadable_flag_is_marked_as_passed(client: TestClient) -> None:
    """A flag the app cannot read still means: a person must look."""
    damage(ZAAK)
    row = row_of(client.get("/zaken").text, ZAAK)

    assert MARK in row and "upcoming" not in row


def test_a_message_lands_on_a_zaak_with_an_unreadable_flag(client: TestClient) -> None:
    """It leaves the flag alone: a new date would turn a red flag muted."""
    folder = damage(ZAAK)
    entry = add_entry(
        folder,
        "IN",
        "Vraag",
        "Hoe staat het?",
    )

    assert entry.is_file()
    assert flag_of(ZAAK) == "ja"


def test_a_person_repairs_an_unreadable_flag_with_the_dialog(client: TestClient) -> None:
    damage(ZAAK)

    assert pick(client, ZAAK, "2026-07-01") == 303
    assert flag_of(ZAAK) == "2026-07-01"


def test_a_period_below_zero_is_refused(tmp_path: Path) -> None:
    config = yaml.safe_load((tmp_path / ".app" / "config.yaml").read_text(encoding="utf8"))
    config["types"]["procedure"]["opvolgen"] = {"type": "flag", "days": -1}
    write_config(tmp_path, config)

    with pytest.raises(ValueError, match="days"):
        get_config()


@pytest.mark.parametrize("direction", ["LOG", "UIT"])
def test_a_note_or_a_reply_leaves_the_flag_standing(client: TestClient, direction: str) -> None:
    """An internal discussion is no sign the work is done."""
    post_log(client, f"/zaken/{ZAAK}", onderwerp="overleg", direction=direction, entry_date=LATER)

    assert flag_of(ZAAK) == "2026-06-24"


def test_a_reply_of_the_indiener_sets_the_flag(client: TestClient) -> None:
    client.post(
        f"/inzien-{token_of(LEEG)}",
        data={"naam": "Piet", "onderwerp": "Aanvulling", "bericht": "Nog een stuk."},
    )

    assert flag_of(LEEG) == (now().date() + timedelta(days=1)).isoformat()


def test_the_indiener_does_not_see_the_flag(client: TestClient) -> None:
    page = client.get(f"/inzien-{token_of(ZAAK)}").text

    assert 'name="datum"' not in page
    assert "Opvolgen" not in page


def _start(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, declared: bool) -> str:
    """Start the app on the shipped template, with or without its flag; return the log."""
    from odas.config.configload import CONFIG_TEMPLATE
    from odas.web.core.app import create_app

    config = yaml.safe_load(CONFIG_TEMPLATE.read_text(encoding="utf8"))
    if not declared:
        for fields in config["types"].values():
            fields.pop("opvolgen", None)
    write_config(tmp_path, config)
    create_app()
    return Config().log_file("app").read_text(encoding="utf8")


def test_the_log_warns_at_startup_when_no_type_declares_a_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without the declaration an IN marks nothing; the operator reads why."""
    log = _start(tmp_path, monkeypatch, declared=False)

    assert "[WARNING]" in log and "No type declares a flag field" in log


def test_the_log_stays_quiet_when_a_type_declares_a_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert "[WARNING]" not in _start(tmp_path, monkeypatch, declared=True)
