"""The log as a person reads it: a card per entry, a heading per day, a chip per direction.

The cards show only the time; the day stands once above them. The chips count the
entries of each direction and let a person hide one.
"""

from __future__ import annotations

import re

from conftest import LEEG, post_log, token_of
from fastapi.testclient import TestClient

from odas.log_days import day_label

BASE = f"/zaken/{LEEG}"


def days(html: str) -> list[str]:
    """The day headings, top to bottom."""
    return re.findall(r'<h3 class="log-day">([^<]*)</h3>', html)


def card_types(html: str) -> list[str]:
    """The direction of each card, top to bottom."""
    return re.findall(r'<article class="log-item" data-type="([^"]*)"', html)


def chips(html: str) -> list[str]:
    """The filter chips, as a person reads them."""
    found = re.findall(r'<button type="button" class="log-chip"[^>]*>(.*?)</button>', html, re.S)
    return [" ".join(re.sub(r"<[^>]*>", " ", chip).split()) for chip in found]


def test_the_log_groups_its_cards_by_day_and_counts_each_direction(client: TestClient) -> None:
    post_log(client, BASE, direction="IN", entry_date="2026-09-20", onderwerp="brief")
    post_log(client, BASE, direction="LOG", entry_date="2026-09-20", onderwerp="gebeld")
    post_log(client, BASE, direction="UIT", entry_date="2026-09-21", onderwerp="antwoord")

    html = client.get(BASE).text

    assert days(html) == ["ma 21 sep 2026", "zo 20 sep 2026"]
    assert card_types(html) == ["uit", "log", "in"]
    assert chips(html) == ["IN 1", "UIT 1", "LOG 1"]


def test_the_indiener_gets_no_chip_for_the_notes_they_never_see(client: TestClient) -> None:
    post_log(client, BASE, direction="IN", entry_date="2026-09-20", onderwerp="brief")
    post_log(client, BASE, direction="LOG", entry_date="2026-09-20", onderwerp="gebeld")

    html = client.get(f"/inzien-{token_of(LEEG)}").text

    assert chips(html) == ["IN 1", "UIT 0"]
    assert card_types(html) == ["in"]


def test_a_day_that_is_no_date_keeps_its_text() -> None:
    assert day_label("2026-02-30") == "2026-02-30"
