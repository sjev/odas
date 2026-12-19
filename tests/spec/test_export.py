"""Export a case: the whole folder as a zip, or the case as one text for an AI tool."""

from __future__ import annotations

import io
import zipfile

from spec.harness import Sandbox

REF = "zk-00001"
FOLDER = "zk-00001-mestverwerking-grubbenvorst"


def test_download_returns_a_zip_with_every_file_of_the_case(sandbox: Sandbox) -> None:
    # given: a case with log entries and PDFs
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    on_disk = {
        str(p.relative_to(sandbox.root / "zaken"))
        for p in (sandbox.root / "zaken" / FOLDER).rglob("*")
        if p.is_file()
    }

    # when: a team member presses Download zaak
    r = sandbox.client.get(f"/zaken/{REF}/export.zip")

    # then: the zip holds every file of the case, except the indiener's token
    assert r.status_code == 200
    assert r.headers["content-disposition"] == f'attachment; filename="{FOLDER}.zip"'
    names = set(zipfile.ZipFile(io.BytesIO(r.content)).namelist())
    assert names == on_disk - {f"{FOLDER}/.access-token"}
    assert f"{FOLDER}/log/2026-02-10-A-IN-hulpvraag/ecologisch-onderzoek.pdf" in names
    assert sandbox.changed_files() == {}


def test_the_case_as_text_holds_fields_summary_entries_file_names_and_a_legend(
    sandbox: Sandbox,
) -> None:
    # given: a case with a summary, log entries and PDFs
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")
    zaak = sandbox.zaak(REF)

    # when: a team member asks for Zaak als tekst
    r = sandbox.client.get(f"/zaken/{REF}/export.md")

    # then: one text, headed by a key to IN, UIT and LOG, holds every part of the case
    assert r.status_code == 200
    text = r.text
    assert text.startswith(f"# Zaak {REF}: Mestverwerking Grubbenvorst\n")
    assert "IN = ontvangen door" in text
    assert "UIT = verstuurd door" in text
    assert "LOG = interne notitie van" in text
    assert "## 1. Gegevens" in text
    assert zaak.frontmatter["contact_naam"] in text
    assert "## 2. Samenvatting" in text
    assert zaak.body.strip().splitlines()[-1] in text  # prose; a heading in it moves one level down
    assert f"## 3. Logboek ({len(zaak.log_entries)} items)" in text
    for entry in zaak.log_entries:
        assert entry.frontmatter["onderwerp"] in text
    assert "Bijlage: ecologisch-onderzoek.pdf" in text
    assert sandbox.changed_files() == {}
