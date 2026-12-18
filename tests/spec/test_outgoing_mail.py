"""Outgoing mail: what leaves ODAS for the relay, and what the case keeps of it."""

from __future__ import annotations

from spec.harness import Spec

CASE = "zk-48595"  # veenwacht: an empty case, never worked on


def test_a_sent_log_entry_goes_out_and_the_case_keeps_it(spec: Spec) -> None:
    spec.datadir("veenwacht", now="2026-05-20 10:00")

    with spec.effects() as fx:
        r = spec.client.post(
            f"/zaken/{CASE}/log",
            data={
                "direction": "UIT",
                "entry_date": "2026-05-20",
                "onderwerp": "Uw hulpvraag",
                "body": "We kijken ernaar.",
                "aan": "b@example.org",
                "action": "send",
            },
            follow_redirects=False,
        )

    assert r.status_code == 303
    [mail] = fx.mails
    assert mail["To"] == "b@example.org"
    assert mail["Subject"] == "Uw hulpvraag"
    assert mail["Reply-To"] == f"{CASE}@odas.veenwacht.example.nl"
    assert "We kijken ernaar." in mail.get_content()
    [(ref, entry)] = fx.entries
    assert (ref, entry.name) == (CASE, "2026-05-20-A-UIT-uw-hulpvraag")
    assert entry.frontmatter["aan"] == "b@example.org"
    assert entry.attachments == [f"log/{entry.name}/bericht.eml"]
    [event] = fx.audit
    assert (event.ref, event.by, event.text) == (
        CASE,
        "test@example.com",
        "e-mail verstuurd (UIT): Uw hulpvraag",
    )
