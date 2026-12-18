# Outgoing mail

Tests read: `tests/test_mail.py`, `tests/test_mail_failure.py`, `tests/test_log_reply.py`, `tests/test_autoreply.py`, `tests/test_drafts.py`, and the send section of `tests/test_log.py` (lines 444-1190).

## What the area does
- A person types a log entry and presses "Verstuur e-mail". The message goes first. Only a message the relay took is filed.
- The filed entry keeps the sent bytes as `bericht.eml` and its `message_id`. The audit gets one line `e-mail verstuurd (<direction>)`.
- From is always the data dir's `smtp.sender` address. Only the display name changes to the writer's directory name.
- Reply-To is the case address, so an answer files itself on the same case.
- The reply arrow on a mail entry opens a new-entry form, addressed and with `RE:` before the subject.
- The holiday autoreply (`.app/autoreply.md`) answers an IN mail once per sender per case per day. It rides inside the intake confirmation.
- A failed send shows the team the relay's reason. An indiener only reads a general message.
- `smtp.host` selects the transport: empty = none, a path = an `.eml` outbox, a hostname = SMTP with STARTTLS.

## Proposed scenarios

### 1. A teamlid sends a log entry, and the case keeps the message that went
- data dir: `veenwacht`
- given: the outbox transport; signed in as teamlid `test@example.com` (directory name "T test"); case `zk-48595` has no log entries
- when: POST `/zaken/zk-48595/log` with `direction=UIT`, `entry_date=2026-05-20`, `onderwerp=Uw hulpvraag`, `body=We kijken ernaar.`, `aan=b@example.org`, `action=send`
- then: HTTP 303 to `/zaken/zk-48595`
- then: one mail to `b@example.org`, From `T test <noreply@hulpvraag.veenwacht.example.nl>`, Reply-To `zk-48595@odas.veenwacht.example.nl`, Subject `Uw hulpvraag`, body has "We kijken ernaar."
- then: new folder `log/2026-05-20-A-UIT-uw-hulpvraag/` with `index.md` (`onderwerp`, `aan`, `message_id` equal to the mail's Message-ID, `van`, `aangemaakt`) and `bericht.eml` (the bytes that went)
- then: audit line `[test@example.com] e-mail verstuurd (UIT): Uw hulpvraag` (no `log-item aangemaakt` line)
- then: `index.md` of the case gets a new `gewijzigd`
- then: ignore derived extraction files beside `bericht.eml`
- covered by: `tests/test_log.py::test_sending_a_log_entry_mails_the_text_and_files_it`, `::test_the_mail_carries_the_name_of_the_person_who_writes_it`, `::test_a_sent_entry_carries_the_message_that_went`

### 2. When the relay refuses, nothing is filed and the writer reads the relay's reason
- data dir: `veenwacht`
- given: a relay that refuses every message with reason "relay.example.nl nam het bericht niet aan."; signed in as teamlid; case `zk-48595` has no log entries
- when: POST `/zaken/zk-48595/log` with `direction=UIT`, `onderwerp=Uw hulpvraag`, `body=We kijken ernaar.`, `aan=b@example.org`, `action=send`
- then: HTTP 422
- then: the page has a `mail-alert` popup with "Versturen is niet gelukt" and the relay's reason
- then: the form still holds "We kijken ernaar."
- then: no mail, no file changed, no audit line
- covered by: `tests/test_log.py::test_a_send_that_fails_writes_no_entry_and_names_the_reason`, `tests/test_mail_failure.py::test_a_log_entry_that_did_not_go_opens_a_popup_with_the_reason`

### 3. The reply arrow on a received mail opens a form addressed to its sender
- data dir: `veenwacht`
- given: signed in as teamlid; case `zk-48595` holds an IN mail From `Griffie Venlo <griffie@gemeente.example.nl>`, Cc `advocaat@example.org`, Subject `Uw bezwaarschrift`
- when: GET the `reply-link` href on `/zaken/zk-48595` (`?reply=<entry>`)
- then: HTTP 200; the `log-form` is open (not `hidden`)
- then: field `aan` holds `griffie@gemeente.example.nl`; field `cc` is `advocaat@example.org`; field `onderwerp` is `RE: Uw bezwaarschrift`; direction `UIT` is selected
- then: no mail, no file changed, no audit line
- covered by: `tests/test_log_reply.py::test_reply_opens_a_new_entry_to_the_sender_with_re_before_the_subject`

### 4. An entry saved first goes out later from the editor, as the same entry
- data dir: `veenwacht`
- given: the outbox transport; signed in as teamlid; case `zk-48595` holds one flat UIT entry saved with Opslaan (`aan=b@example.org`, `onderwerp=Uw hulpvraag`), never sent
- when: POST `/zaken/zk-48595/log/<entry>/bewerken` with the same fields and `action=send`
- then: HTTP 303 to `/zaken/zk-48595`
- then: one mail to `b@example.org`
- then: the flat `log/<entry>.md` becomes folder `log/<entry>/` with `index.md` (gains `message_id`, `gewijzigd`) and `bericht.eml`; the entry name does not change; no second entry
- then: audit line `[test@example.com] e-mail verstuurd (UIT): Uw hulpvraag` (no `log-item bewerkt` line)
- then: `index.md` of the case gets a new `gewijzigd`
- then: ignore derived extraction files beside `bericht.eml`
- covered by: `tests/test_log.py::test_an_entry_that_was_never_sent_can_go_out_from_the_editor`

### 5. An entry that already went is never sent a second time
- data dir: `veenwacht`
- given: the outbox transport; signed in as teamlid; case `zk-48595` holds a UIT entry that was sent (it has `message_id` and `bericht.eml`)
- when: POST `/zaken/zk-48595/log/<entry>/bewerken` with `action=send` (a stale page)
- then: HTTP 422; the page reads "Dit bericht is al verstuurd."
- then: no mail, no file changed, no audit line
- covered by: `tests/test_log.py::test_an_entry_is_never_sent_twice`

### 6. A data dir with no transport refuses the send and files nothing
- data dir: `vms` (declares `aan` in `fields.log`, but `smtp.host` is empty)
- given: signed in as teamlid; case `zk-21044`
- when: POST `/zaken/zk-21044/log` with `direction=UIT`, `onderwerp=Brief`, `body=Tekst.`, `aan=b@example.org`, `action=send`
- then: HTTP 422; the popup reads "Er is geen mailtransport ingesteld (smtp.host is leeg)."
- then: no mail, no file changed, no audit line
- covered by: none (only the unit `tests/test_mail.py::test_a_data_dir_with_no_transport_says_so`)

### 7. A failed intake confirmation shows the indiener a general message, never the relay's reason
- data dir: `veenwacht` (builtin form: `.app/intake.html` removed)
- given: anonymous visitor; a relay that refuses every message with reason "relay.example.nl nam het bericht niet aan."
- when: POST `/indienen` with `titel`, `omschrijving`, `contact_naam`, `contact_email=a@example.org`, `mail_toestemming=nee`
- then: HTTP 200; the `mail-alert` popup has "geen bevestiging"; the page shows the `zk-NNNNN` kenmerk
- then: the page does not hold the relay's reason, nor "U ontvangt een bevestiging"
- then: no mail; no audit line `bevestiging verstuurd naar`
- then: the IN entry body of the new case ends with "Bevestiging niet verstuurd naar a@example.org: <reason>"
- then: ignore the intake effects (new case folder, its IN entry, intake audit lines); the intake area owns them
- covered by: `tests/test_mail_failure.py::test_a_confirmation_that_did_not_go_opens_a_general_popup` (the IN-entry note is not asserted)

### 8. The autoreply answers each sender once per case per day
- data dir: `veenwacht`
- given: the outbox transport; `.app/autoreply.md` with `aan: true`, `onderwerp: Afwezig ({ref})`, text "Uw kenmerk is {ref}."; a new case `zk-X`; the clock on 2026-12-17
- when: inbound SMTP to `zk-X@odas.veenwacht.example.nl`, two different messages From `indiener@example.org`, To the case address
- then: SMTP reply `250` for both
- then: exactly one mail to `indiener@example.org`, header `Auto-Submitted: auto-replied`, Reply-To `zk-X@odas.veenwacht.example.nl`, Subject `Afwezig (zk-X)`, body has "Uw kenmerk is zk-X."
- then: one audit line `[systeem] automatisch antwoord verstuurd naar indiener@example.org`
- then: `index.md` of the case gets a new `gewijzigd`
- then: ignore the filing effects of inbound mail (two IN entries, their audit lines, `opvolgen`)
- covered by: `tests/test_autoreply.py::test_the_autoreply_goes_once_a_day_to_each_sender` (calls the function, not SMTP), `::test_an_incoming_mail_on_a_case_gets_one_autoreply_to_its_sender`

### 9. The team's own Bcc and Cc copies get no autoreply
- data dir: `veenwacht`
- given: the outbox transport; autoreply on; a new case `zk-X`
- when: inbound SMTP to `zk-X@odas.veenwacht.example.nl` From `indiener@example.org`, To `griffie@rechtbank.example.nl`, with the case address only in Bcc (once) or in Cc (once)
- then: SMTP reply `250`
- then: no mail; no audit line `automatisch antwoord verstuurd`
- then: ignore the filing effects of inbound mail (a UIT entry for Bcc, a LOG entry for Cc, their audit lines)
- covered by: `tests/test_autoreply.py::test_a_copy_the_team_sent_or_noted_gets_no_autoreply`

### 10. A password never goes to a relay that cannot encrypt
- data dir: `veenwacht`
- given: `smtp.host=relay.example.nl`, `port=587`, `user=odas@example.nl`; `.app/secrets.yaml` holds `smtp_pass`; the relay does not offer STARTTLS
- when: CLI `odas mail indiener@example.org`
- then: exit code 1; output "Not sent over relay.example.nl:587: relay.example.nl biedt geen STARTTLS, dus het wachtwoord gaat niet mee."
- then: the relay saw only connect (timeout 10) and EHLO: no login, no message
- then: no file changed
- covered by: `tests/test_mail.py::test_a_password_is_never_sent_to_a_relay_that_did_not_prove_its_name` (calls the function, not the CLI)

## Untested or contradictory
- The relay's reason reaches the indiener after all — the intake writes it into the IN entry body, and the token page shows IN entries; the tests only check the confirmation response — `src/odas/routes_intake.py:141`, `src/odas/zaak_view.py:36`
- A partly refused send files nothing, but the accepted recipients got the mail — a second press mails them again; no test covers the HTTP outcome — `src/odas/mail_transport.py:79`, `src/odas/log_handlers.py:151`
- A grantee (not in the team) may send mail under the organisation's From — untested; `test_a_grantee_works_through_the_log` only saves a LOG note — `src/odas/log_handlers.py:121`
- A failed autoreply leaves only a warning in the mail log — no audit line, so the team never sees it; untested — `src/odas/autoreply.py:91`
- An empty `onderwerp` makes the subject the case ref, and the filed entry takes that ref as `onderwerp` — untested — `src/odas/log_handlers.py:116`
- The docstring says the send audit line sits "beside the line the log entry writes" — the handler writes no such second line — `src/odas/mail_sent.py:41`, `src/odas/log_handlers.py:201`
- With no `smtp.user`, a relay without STARTTLS carries every team mail in the clear, not only notices — tested only as "a notice" — `src/odas/mail_transport.py:67`
- The outbox file name uses the machine clock, not `clock.now` — a frozen clock does not control it — `src/odas/mail_transport.py:47`
- `known_addresses` catches a bare `Exception` — against the project rule "catch specific exceptions" — `src/odas/log_reply.py:39`
- Drafts live only in the browser — `tests/test_drafts.py` checks markup only; no boundary effect, so no scenario
