"""Admin: a test mail to check the words and the relay, and an encrypted back-up of the data."""

from __future__ import annotations

import io

import pyzipper

from spec.harness import Sandbox, page


def test_testmail_sends_a_template_with_sample_values_to_the_given_address(
    sandbox: Sandbox,
) -> None:
    # given: the help desk declares the template for the intake confirmation
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")

    # when: a team member sends it as a test mail to their own address
    r = sandbox.client.post(
        "/admin/testmail",
        data={"template": "intake_bevestiging", "to": "test@example.com"},
        follow_redirects=False,
    )

    # then: the page reports success and one mail went out, filled with sample values
    assert r.status_code == 303
    assert r.headers["location"] == "/admin?sent=ok"
    [mail] = sandbox.sent
    assert mail["To"] == "test@example.com"
    assert mail["Subject"] == "Bevestiging van uw hulpvraag (zk-00000)"
    assert "https://voorbeeld.nl/inzien-voorbeeld" in mail.get_content()
    assert sandbox.changed_files() == {}


def test_testmail_can_go_from_the_noreply_address(sandbox: Sandbox) -> None:
    # given: the help desk declares a noreply address beside its own
    sandbox.datadir("veenwacht", now="2026-08-01 10:00")

    # when: a team member picks the noreply address for the test mail
    r = sandbox.client.post(
        "/admin/testmail",
        data={"template": "intake_bevestiging", "to": "test@example.com", "via": "noreply"},
        follow_redirects=False,
    )

    # then: the mail went from the sender address, under the noreply name and Reply-To
    assert r.headers["location"] == "/admin?sent=ok"
    [mail] = sandbox.sent
    assert mail["From"] == "ODAS <noreply@hulpvraag.veenwacht.example.nl>"
    assert mail["Reply-To"] == "ODAS <systeem@hulpvraag.veenwacht.example.nl>"
    assert sandbox.changed_files() == {}


def test_a_backup_is_a_password_zip_of_the_data_without_earlier_backups(sandbox: Sandbox) -> None:
    # given: a data dir with laws, and one earlier backup
    sandbox.datadir("vms", now="2026-08-01 10:00")
    earlier = sandbox.root / ".app/backups/20260701-120000"
    earlier.parent.mkdir()
    earlier.with_suffix(".zip").write_bytes(b"an earlier backup")
    earlier.with_suffix(".txt").write_text("geheim", encoding="utf8")
    data = {
        str(p.relative_to(sandbox.root))
        for p in sandbox.root.rglob("*")
        if p.is_file()
        and not str(p.relative_to(sandbox.root)).startswith((".app/backups/", ".app/logs/"))
    }

    # when: a team member presses Maak back-up, and the admin page shows the list
    sandbox.client.post("/admin/backup")
    r = sandbox.client.get("/admin")

    # then: the new zip opens with the password beside it and holds the data, no backups
    backups = page(r)["backups"]
    assert isinstance(backups, list)
    newest, _ = backups  # newest first
    folder = sandbox.root / ".app/backups"
    assert (folder / newest.name).with_suffix(".txt").read_text(encoding="utf8") == newest.password

    with pyzipper.AESZipFile(io.BytesIO((folder / newest.name).read_bytes())) as zf:
        zf.setpassword(newest.password.encode())
        names = set(zf.namelist())
        assert zf.read(".app/config.yaml") == (sandbox.root / ".app/config.yaml").read_bytes()
    assert names == data
    assert any(n.startswith("zaken/") for n in names)
    assert any(n.startswith("wetten/") for n in names)

    stem = newest.name.removesuffix(".zip")
    assert sandbox.changed_files() == {
        ".app/backups/20260701-120000.zip": "created",  # the given
        ".app/backups/20260701-120000.txt": "created",  # the given
        f".app/backups/{stem}.zip": "created",
        f".app/backups/{stem}.txt": "created",
    }
