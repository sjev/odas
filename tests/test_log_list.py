"""The log as a person reads it: a card per entry, a chip per direction.

The chips count the entries of each direction and let a person hide one.
"""

from __future__ import annotations

import re

from conftest import LEEG, post_log, token_of
from fastapi.testclient import TestClient

BASE = f"/zaken/{LEEG}"


def card_types(html: str) -> list[str]:
    """The direction of each card, top to bottom."""
    return re.findall(r'<article class="log-item" data-type="([^"]*)"', html)


def chips(html: str) -> list[str]:
    """The filter chips, as a person reads them."""
    found = re.findall(r'<button type="button" class="filter-chip"[^>]*>(.*?)</button>', html, re.S)
    return [" ".join(re.sub(r"<[^>]*>", " ", chip).split()) for chip in found]


def test_the_log_shows_its_cards_newest_first_and_counts_each_direction(client: TestClient) -> None:
    post_log(client, BASE, direction="IN", entry_date="2026-09-20", onderwerp="brief")
    post_log(client, BASE, direction="LOG", entry_date="2026-09-20", onderwerp="gebeld")
    post_log(client, BASE, direction="UIT", entry_date="2026-09-21", onderwerp="antwoord")

    html = client.get(BASE).text

    assert card_types(html) == ["uit", "log", "in"]
    assert chips(html) == ["IN 1", "UIT 1", "LOG 1"]


def test_the_indiener_gets_no_chip_for_the_notes_they_never_see(client: TestClient) -> None:
    post_log(client, BASE, direction="IN", entry_date="2026-09-20", onderwerp="brief")
    post_log(client, BASE, direction="LOG", entry_date="2026-09-20", onderwerp="gebeld")

    html = client.get(f"/inzien-{token_of(LEEG)}").text

    assert chips(html) == ["IN 1", "UIT 0"]
    assert card_types(html) == ["in"]
