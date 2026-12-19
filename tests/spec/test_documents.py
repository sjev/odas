"""Documents: every file of a case, listed with its entry, its pages and whether ODAS can read it."""

from __future__ import annotations

import io

from pypdf import PdfWriter

from spec.harness import Sandbox, documents, page

EXAMPLE_PDF = "zaken/zk-00001-mestverwerking-grubbenvorst/log/2026-02-10-A-IN-hulpvraag/ecologisch-onderzoek.pdf"


def blank_pdf() -> bytes:
    """One empty page: a scan without a text layer."""
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_a_file_shows_under_its_entry_and_under_documents_with_its_page_count(
    sandbox: Sandbox,
) -> None:
    # given: a case without documents, and a one-page PDF with text
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")
    ref = "zk-48595"
    folder = "zaken/zk-48595-woo-schutterij"
    pdf = (sandbox.root / EXAMPLE_PDF).read_bytes()

    # when: a team member files the PDF with a received item, then opens the case
    sandbox.client.post(
        f"/zaken/{ref}/log",
        data={"direction": "IN", "entry_date": "2026-08-01", "onderwerp": "Onderzoek", "body": "-"},
        files={"documenten": ("onderzoek.pdf", pdf)},
    )
    r = sandbox.client.get(f"/zaken/{ref}")

    # then: Documenten and the entry show the same one document, with one page
    name = "2026-08-01-A-IN-onderzoek"
    [doc] = documents(r)
    assert (doc.name, doc.entry, doc.pages, doc.warn) == ("onderzoek.pdf", name, 1, False)
    assert page(r)["log_documenten"] == {name: [doc]}

    assert sandbox.changed_files() == {
        f"{folder}/index.md": "changed",
        f"{folder}/audit.log": "changed",
        f"{folder}/log/{name}/index.md": "created",
        f"{folder}/log/{name}/onderzoek.pdf": "created",
        f"{folder}/log/{name}/onderzoek.pdf.tekst.md": "created",  # the text ODAS read
    }


def test_a_pdf_without_a_text_layer_is_marked(sandbox: Sandbox) -> None:
    # given: a case without documents
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")
    ref = "zk-48595"

    # when: a team member files a scan, then opens the case
    sandbox.client.post(
        f"/zaken/{ref}/log",
        data={"direction": "IN", "entry_date": "2026-08-01", "onderwerp": "Scan", "body": "-"},
        files={"documenten": ("scan.pdf", blank_pdf())},
    )
    r = sandbox.client.get(f"/zaken/{ref}")

    # then: the document is listed with the warning "geen tekstlaag"
    [doc] = documents(r)
    assert (doc.name, doc.warn) == ("scan.pdf", True)

    folder = "zaken/zk-48595-woo-schutterij/log/2026-08-01-A-IN-scan"
    assert sandbox.changed_files() == {
        "zaken/zk-48595-woo-schutterij/index.md": "changed",
        "zaken/zk-48595-woo-schutterij/audit.log": "changed",
        f"{folder}/index.md": "created",
        f"{folder}/scan.pdf": "created",
        f"{folder}/scan.pdf.tekst.md": "created",  # empty: the proof it was read
    }
