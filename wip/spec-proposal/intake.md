# Public intake

Tests read: `tests/test_intake.py`, `tests/test_intake_form.py`, `tests/test_intake_guard.py`.
Also checked: `tests/test_mail_failure.py`, `tests/test_org.py` (route and auth set-up).

## What the area does
A data dir opens a public form when one type declares `public_intake: true` (veenwacht only).
Anyone may open `/` or `/indienen` and submit it without an account.
The form asks `titel`, `omschrijving` and the type's public fields. Nothing else reaches disk.
A data dir may ship its own page as `.app/intake.html`. That page posts one JSON part, `zaak`, and gets JSON back.
A valid submission creates a `zaak` with `status: nieuw`, an `IN` entry `indiening` and `opvolgen: ja`.
The indiener gets one confirmation mail with the `inzien` link. Reply-To is the case address.
Guards: a honeypot field, a minimum fill time of 3 s, file type checks, and 10 confirmations per address per 24 h.
A failed or held-back confirmation never removes the case. The `indiening` entry records why.

## Proposed scenarios

Common to all: ignore `.app/logs/` and the derived document-text cache. The relay is an outbox unless stated.

### 1. An anonymous visitor submits the form and a new case waits for the team
- data dir: `veenwacht` (built-in form: no `.app/intake.html`)
- given: the relay accepts mail
- when: an anonymous visitor posts `/indienen` with `titel` "Kapvergunning boom", `omschrijving` "Zorgen over een vergunning.", `contact_naam` "A. de Vries", `contact_email` "a@example.org", `mail_toestemming` "nee"
- then: HTTP 200. The page shows the new ref `zk-NNNNN`, `zk-NNNNN@odas.veenwacht.example.nl`, the link `/inzien-<token>` and "U ontvangt een bevestiging"
- then: new folder `zaken/zk-NNNNN-kapvergunning-boom/`
- then: its `index.md` has `soort: hulpvraag`, `status: nieuw`, `opvolgen: ja`, the four given fields, and body "Zorgen over een vergunning."
- then: its `.access-token` exists
- then: one new entry `log/<today>-a-IN-indiening.md`. Body: "Indiening via het webformulier." and "Bevestiging verstuurd naar a@example.org."
- then: `audit.log` holds 3 lines: `[indiener] zaak aangemaakt`, `[indiener]` `opvolgen` changed to `ja`, `[systeem] bevestiging verstuurd naar a@example.org`
- then: one mail to a@example.org. Subject "Bevestiging van uw hulpvraag (zk-NNNNN)". Reply-To is the case address. The body holds the `inzien` link and the case address.
- covered by: `tests/test_intake.py::test_intake_creates_a_zaak_from_the_public_form`, `::test_a_new_form_submission_waits_for_the_team`, `::test_the_confirmation_is_answerable_at_the_zaak_address`, `::test_the_confirmation_page_shows_the_zaak_address_and_the_inzien_link`

### 2. Uploaded documents arrive inside the indiening entry
- data dir: `veenwacht` (built-in form)
- given: the relay accepts mail
- when: the visitor posts the form of scenario 1 with `documenten` `besluit.pdf` (`%PDF…`) and `foto.png` (PNG bytes)
- then: HTTP 200
- then: all effects of scenario 1, except that the entry is the folder `log/<today>-a-IN-indiening/` with `index.md`, `besluit.pdf` and `foto.png`
- then: no `documenten/` folder. No extra audit line for the files.
- covered by: `tests/test_intake.py::test_intake_documents_land_as_one_log_entry`

### 3. An incomplete form creates nothing and marks each empty field
- data dir: `veenwacht` (built-in form)
- when: the visitor posts `titel` "Kap", `omschrijving` "Zorgen.", `contact_naam` "Jan Jansen", and no `contact_email` or `mail_toestemming`
- then: HTTP 422. "Dit veld is verplicht." shows at `contact_email` and `mail_toestemming`
- then: the form keeps "Jan Jansen" and "Zorgen."
- then: no file changes in the data dir. No mail.
- covered by: `tests/test_intake.py::test_the_intake_form_names_each_field_a_person_left_empty`, `::test_the_intake_form_keeps_what_a_person_already_typed_after_an_error`, `::test_intake_refuses_an_incomplete_form`

### 4. A bot that fills the hidden field or posts too fast creates nothing
- data dir: `veenwacht` (built-in form)
- when: the visitor posts the valid form of scenario 1 with `website` "http://spam" (variant: `bedenktijd` "0.4")
- then: HTTP 422. The page shows "Uw hulpvraag is niet verstuurd. Wacht even en probeer het opnieuw."
- then: no file changes in the data dir. No mail.
- covered by: `tests/test_intake_guard.py::test_a_bot_makes_no_zaak`

### 5. A file that is not what its name says is refused
- data dir: `veenwacht` (built-in form)
- when: the visitor posts the valid form with `documenten` `nep.pdf` holding `MZ` (variants: `virus.exe`, `brief.txt`)
- then: HTTP 422. The page names `nep.pdf` and "pdf, jpg, png of docx"
- then: no file changes in the data dir. No mail.
- covered by: `tests/test_intake_guard.py::test_a_file_that_is_not_what_its_name_says_is_refused`

### 6. The data dir's own form posts JSON, and only declared public fields reach disk
- data dir: `veenwacht` (with its `.app/intake.html`)
- given: the relay accepts mail
- when: an anonymous visitor opens `/`, then posts `/indienen` with part `zaak` = `{"titel": "Kap in het park", "body": "## Hulpvraag\n\nZorgen.", "velden": {contact_naam, contact_email, indiener_soort: "stichting", naam_organisatie: "Stichting Berk", mail_toestemming: "nee", behandelaar: "iemand"}}`
- then: `/` returns the bytes of `.app/intake.html` unchanged
- then: HTTP 200 JSON with `ref`, `adres` (case address), `inzien_url`, and `melding` ""
- then: the case effects of scenario 1, with `naam_organisatie: Stichting Berk`, `behandelaar` empty, and body "## Hulpvraag\n\nZorgen."
- then: one confirmation mail to a@example.org
- covered by: `tests/test_intake_form.py::test_a_data_dir_form_creates_a_zaak_from_its_json`, `::test_a_stranger_opens_the_form_the_data_dir_ships`, `::test_a_json_submission_answers_the_zaak_address_and_the_inzien_link`

### 7. A value the type does not know is refused
- data dir: `veenwacht` (with its `.app/intake.html`)
- when: the visitor posts the JSON of scenario 6 with `indiener_soort` "bedrijf"
- then: HTTP 422 JSON. `errors._` names "bedrijf"
- then: no file changes in the data dir. No mail.
- covered by: `tests/test_intake_form.py::test_a_json_submission_with_an_unknown_value_is_refused`

### 8. A confirmation the relay refuses keeps the case and records why
- data dir: `veenwacht` (built-in form)
- given: the relay refuses with "relay.example.nl nam het bericht niet aan."
- when: the visitor posts the valid form of scenario 1
- then: HTTP 200. The page shows the ref and "geen bevestiging". It does not show the relay's reason.
- then: the case files of scenario 1, but the `indiening` body ends "Bevestiging niet verstuurd naar a@example.org: relay.example.nl nam het bericht niet aan."
- then: `audit.log` holds 2 lines: `zaak aangemaakt` and the `opvolgen` change. No `bevestiging verstuurd` line.
- then: no mail.
- covered by: `tests/test_intake.py::test_a_confirmation_that_cannot_go_out_is_recorded_in_the_zaak`, `tests/test_mail_failure.py::test_a_confirmation_that_did_not_go_opens_a_general_popup`

### 9. One address gets at most 10 confirmations in 24 hours
- data dir: `veenwacht` (built-in form)
- given: the relay accepts mail. 10 confirmations went to a@example.org in the last 24 h.
- when: the visitor posts the valid form of scenario 1 again
- then: HTTP 200. The page shows the ref and "geen bevestiging"
- then: the case files of scenario 1, but the `indiening` body ends "Bevestiging niet verstuurd naar a@example.org: daglimiet bereikt."
- then: `audit.log` holds 2 lines, as in scenario 8. No mail.
- when (clock): 24 h pass, the visitor posts again. Then: a new case and one mail.
- covered by: `tests/test_intake_guard.py::test_one_address_gets_a_few_confirmations_a_day`, `::test_the_daily_allowance_comes_back` (unit level only), `tests/test_mail_failure.py::test_a_confirmation_held_back_by_the_day_limit_opens_the_same_popup`

### 10. A data dir without public intake has no form
- data dir: `solo` (variant: `vms`)
- when: an anonymous visitor opens `/indienen`, then `/`
- then: `/indienen` gives HTTP 404
- then: `/` redirects to `/zaken`. That asks for a login.
- then: no file changes. No mail.
- covered by: `tests/test_intake.py::test_a_data_dir_that_declares_no_public_intake_has_no_form`, `tests/test_org.py::test_a_type_declaring_public_intake_is_what_opens_the_public_form` (auth set only)

## Untested or contradictory
- No declared `intake_bevestiging` template: nothing goes out, but the page says "U ontvangt een bevestiging". No note is written. — `send_template` returns None, and `_confirm` treats None as sent — `src/odas/routes_intake.py:143-148`
- A type with no email field: the confirmation goes to `""`. All such submissions share one day counter. The note reads "Bevestiging niet verstuurd naar : …". — `email_key` returns "" and `_confirm` still runs — `src/odas/routes_intake.py:109`, `src/odas/routes_intake.py:126`
- The day limit counts an attempt before the send. A relay failure still uses up the allowance. — `may_mail` appends before `send_template` — `src/odas/intake_guard.py:68`, `src/odas/routes_intake.py:126`
- The day limit reads `time.time()`, not the app `clock`. A spec cannot move it with the clock verb. The counter is per process, so several workers multiply it. — `src/odas/intake_guard.py:62`
- Case creation has no limit. A script that omits `website` and `bedenktijd` passes the bot check. Only the mail stops. — `src/odas/intake_guard.py:40-45`
- Every intake test runs with `ODAS_TEST_MODE`. No end-to-end test opens `/indienen` with the real auth middleware on. — `src/odas/middleware.py:62-63`
- The bot check runs after all uploads are read into memory. A bot can still send 150 MB files. — `src/odas/routes_intake.py:82-88`
- The bot refusal on the JSON path (own form) has no test. — `src/odas/routes_intake.py:86-92`
