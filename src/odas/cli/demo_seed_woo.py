"""The Woo-verzoek: the demo's one case with an attachment and a summary."""

from __future__ import annotations

from datetime import date, timedelta

from odas.cli.demo_seed_cases import set_body
from odas.cli.demo_seed_pdf import BESLUIT, SAMENVATTING


def woo_verzoek(today: date, termijn_days: int) -> str:
    """The Woo-verzoek: a partial disclosure, one attachment, its own summary."""
    from odas import zaken
    from odas.config import Config

    woo = zaken.create_minimal("Woo-verzoek verkeersbesluit Molenstraat", "procedure")
    folder = Config().zaken_dir / f"{woo.ref}-woo-verzoek-verkeersbesluit-molenstraat"
    zaken.update_fields(
        folder,
        {
            "status": "in_behandeling",
            "fase": "verzoek",
            "wederpartij": "Gemeente Middelvoort",
            "locatie": "52.0891,5.1101",
            "termijn_datum": (today + timedelta(days=termijn_days)).isoformat(),
            "termijn_soort": "bezwaar",
        },
        by="demo",
    )
    zaken.file_entry(
        folder,
        zaken.LogDraft(
            direction="UIT",
            day=(today - timedelta(days=95)).isoformat(),
            fields={"onderwerp": "Woo-verzoek ingediend", "aan": "info@middelvoort.example.nl"},
            body="Verzoek om alle stukken achter het verkeersbesluit Molenstraat: het\n"
            "verkeerskundig onderzoek, de interne advisering en de correspondentie\n"
            "met de provincie.\n",
        ),
        by="demo",
    )
    zaken.file_entry(
        folder,
        zaken.LogDraft(
            direction="IN",
            day=(today - timedelta(days=88)).isoformat(),
            fields={"onderwerp": "Ontvangstbevestiging"},
            body="De gemeente bevestigt de ontvangst en verdaagt de beslistermijn met\nvier weken.\n",
        ),
        by="demo",
    )
    entry = zaken.file_entry(
        folder,
        zaken.LogDraft(
            direction="IN",
            day=(today - timedelta(days=41)).isoformat(),
            fields={"onderwerp": "Besluit gedeeltelijke openbaarmaking"},
            body="Het college wijst het verzoek gedeeltelijk toe. De interne notitie\n"
            "blijft geheim op grond van artikel 5.2 Woo.\n",
            files=[("besluit-woo-0143.pdf", BESLUIT)],
        ),
        by="demo",
    )
    # Written through the app's own summary writer, so the hash beside the file
    # is the one the page checks before it shows the text.
    pdf = entry / "besluit-woo-0143.pdf"
    zaken.write_summary(pdf, zaken.digest(pdf), SAMENVATTING, by="demo")
    set_body(
        folder,
        """## Samenvatting

De gemeente Middelvoort nam een verkeersbesluit voor de Molenstraat zonder het
onderliggende onderzoek te publiceren. Met een Woo-verzoek zijn de stukken
opgevraagd.

**Stand van zaken**: het college heeft het verzoek gedeeltelijk toegewezen. Het
verkeerskundig onderzoek is verstrekt. De interne notitie van 3 april is
geweigerd op grond van artikel 5.2 lid 1 Woo.

**Actie demo**: bezwaar opstellen tegen de weigering. Het college motiveert niet
waarom een geanonimiseerde versie niet kan.
""",
    )
    zaken.file_entry(
        folder,
        zaken.LogDraft(
            direction="LOG",
            day=(today - timedelta(days=38)).isoformat(),
            fields={"onderwerp": "Weigering onvoldoende gemotiveerd"},
            body="Het college motiveert niet waarom een geanonimiseerde versie van de\n"
            "notitie niet kan. Dat is de kern van het bezwaar.\n",
        ),
        by="demo",
    )
    return woo.ref
