"""The location on the map: a dossier shows where its cases are."""

from __future__ import annotations

from spec.harness import Sandbox, page


def test_a_dossier_shows_the_locations_of_its_cases_together(sandbox: Sandbox) -> None:
    # given: a dossier of three cases; two have a lat,lon, one only a place name
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")

    # when: a team member opens the dossier
    r = sandbox.client.get("/zaken/ds-4886")

    # then: the page holds the two points, for one map link
    assert page(r)["relation_locaties"] == "51.162741,6.126829; 52.029395,5.959808"
    assert sandbox.changed_files() == {}
