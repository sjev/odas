# Spec tier: handover

**Goal:** about 40 readable pytest specs in `tests/spec/` that tell the owner what ODAS does when.
The owner reads the specs themselves. Plain pytest with plain `assert` is the agreed form.

## State

| Done | Where |
|---|---|
| Harness (`Sandbox`): data dir copy, frozen clock, fake relay, signed-in browser, read helpers | `tests/spec/harness.py`, fixture in `tests/spec/conftest.py` |
| One approved example | `tests/spec/test_outgoing_mail.py` |
| `audit._read` made public as `audit.read`, so specs get `audit.Event` objects | `src/odas/audit.py` |
| Proposed scenarios and suspected bugs (below) | this file, details per area in the other `.md` files |

`inv test` passes: 935 tests.

## Decisions (owner approved)

1. A spec is a plain pytest test in three commented sections: `# given`, `# action`, `# validation`.
2. The harness only removes setup boilerplate. It has no given/when/then verbs and no effect objects. Each spec reads its results itself.
3. The request is the real boundary: `sandbox.client.post(...)`. Never call `log_write` or other app functions as the action. The behavior lives in the route handlers.
4. Results are the app's own objects: `sandbox.sent` (`EmailMessage`), `sandbox.zaak(ref)` (`Zaak`, via `zaak.load`), `sandbox.new_audit(ref)` (`audit.Event`). The reader has its own tests outside the spec.
5. "Nothing else changed" is explicit: each spec asserts the full dict of `sandbox.changed_files()`. A scenario that says "ignore X" still lists the files of X, and skips only the asserts on their content.
6. Reminders are deferred. No spec for them.
7. A failing spec is a suspected bug. Do not change the app or the spec to make it pass. List it for the owner.

## How to continue

1. Port the ✓ scenarios in section 1, one test file per area: `tests/spec/test_<area>.py`.
2. Read the area `.md` file for the exact texts, data and expected effects. Its given/when/then is content, not an API.
3. Extend the harness only when a scenario needs it. Expected needs:
   - signing in as `grantee`, `outsider` or `anonymous` (real auth, not `ODAS_TEST_MODE`)
   - an inbound mail without a socket (`mailin_server.Handler`, see `tests/test_mailin.py:717`) and a fake DKIM result
   - a relay that refuses (`_to_relay` returns a reason)
   - a read of a case in the `prullenbak`
   - a second snapshot, for a spec that writes more data after `datadir()` (see the `# shortcut:` in the harness)
4. Decision tables (⊞): use `pytest.mark.parametrize`.
5. Keep each test to one screen. Name it as a sentence.

## Working with the owner

- The owner reviews code, not prose. Show one test, not a document.
- Keep replies short. No long reports, no option surveys.
- Ask before you add a harness feature that changes how a spec reads.

## Open for the owner

1. B1: is "an omitted form field is cleared" intended? The specs post the full form, as a browser does.
2. Failing specs: mark them `@pytest.mark.xfail(strict=True, reason="B<n>")` so CI stays green, or let them fail?
3. Phase 4 (generated docs in `docs/behavior/`): still wanted now that the specs are plain pytest?
4. Phase 5: add the spec rules to `CLAUDE.md` (spec changes need owner approval; a behavior change starts with a spec change).

Legend: ✓ = port this · ○ = optional · ⚠ = fails today or touches a suspected bug · ⊞ = decision table.

## 1. Proposed scenarios

### Intake

| | Scenario | Dir | Given → When → Then | Covered by (`tests/…`) |
|---|---|---|---|---|
| I1 ✓ | An anonymous visitor submits the form, and a new case waits for the team | veenwacht | → anonymous submits the built-in form → 200; new `zaak` (`status: nieuw`, `opvolgen: ja`); `IN` entry `indiening`; 3 audit lines; 1 confirmation mail with the `inzien` link, Reply-To the case address | `test_intake.py::test_intake_creates_a_zaak_from_the_public_form` +3 |
| I2 ⊞✓ | A refused submission creates nothing | veenwacht | rows: a required field is empty · the honeypot is filled · posted in < 3 s · `nep.pdf` holds `MZ` · an unknown `indiener_soort` → 422 + message per row; nothing changes | `test_intake.py::test_intake_refuses_an_incomplete_form`, `test_intake_guard.py::test_a_bot_makes_no_zaak`, `::test_a_file_that_is_not_what_its_name_says_is_refused`, `test_intake_form.py::test_a_json_submission_with_an_unknown_value_is_refused` |
| I3 ✓ | The data dir's own form posts JSON, and only declared public fields reach disk | veenwacht | `.app/intake.html` → JSON with an extra `behandelaar` → 200 JSON (`ref`, `adres`, `inzien_url`); `behandelaar` stays empty; 1 mail | `test_intake_form.py::test_a_data_dir_form_creates_a_zaak_from_its_json` +2 |
| I4 ⚠✓ | A confirmation that the relay refuses keeps the case and records why | veenwacht | relay refuses → submit → 200 "geen bevestiging"; page hides the reason; case is created; the `indiening` body holds the reason; no mail | `test_intake.py::test_a_confirmation_that_cannot_go_out_is_recorded_in_the_zaak`, `test_mail_failure.py::test_a_confirmation_that_did_not_go_opens_a_general_popup` |
| I5 ⚠✓ | One address gets at most 10 confirmations in 24 hours | veenwacht | 10 sent to `a@` → submit → case created, no mail, note "daglimiet bereikt" → 24 h pass → submit → 1 mail | `test_intake_guard.py::test_one_address_gets_a_few_confirmations_a_day` (unit level) |
| I6 ✓ | A data dir without public intake has no form | solo | → anonymous GETs `/indienen` → 404; `/` redirects to `/zaken` | `test_intake.py::test_a_data_dir_that_declares_no_public_intake_has_no_form` |
| I7 ○ | Uploaded documents arrive inside the `indiening` entry | veenwacht | → submit with `besluit.pdf`, `foto.png` → entry is a folder that holds both files | `test_intake.py::test_intake_documents_land_as_one_log_entry` |

### Outgoing mail

| | Scenario | Dir | Given → When → Then | Covered by |
|---|---|---|---|---|
| O1 ✓ | A team member sends a log entry, and the case keeps the message that went | veenwacht | → teamlid writes `UIT` with `aan`, action send → 303; 1 mail, From `T test <noreply@…>`, Reply-To the case address; entry folder with `bericht.eml` + `message_id`; audit `e-mail verstuurd (UIT)` | `test_log.py::test_sending_a_log_entry_mails_the_text_and_files_it` +2 |
| O2 ✓ | When the relay refuses, nothing is filed and the writer reads the reason | veenwacht | relay refuses → send → 422; popup holds the reason; the form keeps the text; nothing changes | `test_log.py::test_a_send_that_fails_writes_no_entry_and_names_the_reason` |
| O3 ✓ | An entry saved first goes out later from the editor, as the same entry | veenwacht | flat `UIT` entry saved, never sent → edit with action send → 1 mail; the entry becomes a folder with `bericht.eml`, and its name stays | `test_log.py::test_an_entry_that_was_never_sent_can_go_out_from_the_editor` |
| O4 ✓ | An entry that already went is never sent a second time | veenwacht | sent entry → edit with action send → 422 "Dit bericht is al verstuurd."; nothing changes | `test_log.py::test_an_entry_is_never_sent_twice` |
| O5 ✓ | A data dir with no transport refuses the send and files nothing | vms | `smtp.host` empty → send → 422 "geen mailtransport"; nothing changes | none (unit only) |
| O6 ⊞✓ | The autoreply answers a sender once per case per day, and never the team's own copies | veenwacht | `.app/autoreply.md` on; rows: To, 1st today → 1 mail + audit · To, 2nd today → none · case in Cc → none · case in Bcc → none | `test_autoreply.py::test_the_autoreply_goes_once_a_day_to_each_sender`, `::test_a_copy_the_team_sent_or_noted_gets_no_autoreply` |
| O7 ○ | A password never goes to a relay that cannot encrypt | veenwacht | relay without STARTTLS, `smtp_pass` set → `odas mail x@` → exit 1; the relay saw no login | `test_mail.py::test_a_password_is_never_sent_to_a_relay_that_did_not_prove_its_name` (unit) |
| O8 ○ | The reply arrow opens a form addressed to the sender | veenwacht | `IN` mail entry → GET `?reply=` → `aan`, `cc`, `RE:` subject filled in | `test_log_reply.py::test_reply_opens_a_new_entry_to_the_sender_with_re_before_the_subject` |

### Mail capture

| | Scenario | Dir | Given → When → Then | Covered by |
|---|---|---|---|---|
| M1 ✓ | A Bcc copy of a sent message is filed as an outgoing entry, byte for byte | veenwacht | → mail with the case only in the envelope → 250; `UIT` entry with `van/aan/cc/message_id`; `bericht.eml` and the attachment equal the received bytes; 1 audit line | `test_mailin.py::test_a_bcc_copy_is_filed_as_the_message_that_was_sent` |
| M2 ⊞✓ | The place of the case address decides the direction | veenwacht | rows: in To → `IN`, `opvolgen: ja` · in Cc → `LOG` · Bcc only → `UIT` · answer to a `LOG` entry → `LOG` | `test_mailin.py::test_an_unsigned_letter_from_a_stranger_is_filed`, `::test_the_zaak_address_in_the_cc_files_a_note`, `::test_an_answer_to_a_note_is_a_note` |
| M3 ⊞✓ | Mail to an address the daemon does not serve is refused | veenwacht | rows: unknown ref · `info@` · foreign domain · over `max_bytes` → `550`/`552`; nothing changes; WARNING only for a ref-like address and for size | `test_mailin.py::test_an_address_we_do_not_serve_is_refused` +3 |
| M4 ✓ | The same message arriving twice is filed once, and the trail says it came again | veenwacht | M1 filed → same bytes again → 250; no new entry; audit `e-mail al eerder ontvangen` | `test_mailin.py::test_the_same_message_arriving_twice_is_filed_once` +1 |
| M5 ⊞✓ | A forwarded letter is the letter when the team forwards it, and stays the forwarder's otherwise | veenwacht | rows: team member forwards → entry dated, sent and titled as the inner letter · outsider forwards → entry is theirs, with the letter quoted | `test_mailin_forward.py::test_a_forward_from_us_is_filed_as_the_letter_it_carries`, `::test_an_indiener_who_forwards_a_letter_stays_the_sender` |
| M6 ✓ | One message to several cases is filed on each case that exists | veenwacht | → RCPT `zk-48595`, `ds-4886`, `zk-99999` → 250, 250, 550; entry + audit on both existing cases | none |
| M7 ○ | A reply drops its quote of a message the case holds | veenwacht | → reply quoting a held message → body ends `*[eerder bericht weggelaten]*`; `.eml` whole | `test_mailin.py::test_a_reply_does_not_repeat_the_message_it_quotes` +2 |

### Access

| | Scenario | Dir | Given → When → Then | Covered by |
|---|---|---|---|---|
| A1 ⊞✓ | Who may open what | veenwacht | rows (person × request → status): grantee GET granted case → 200 · ungranted case → 404 · missing case → 404 · POST `/zaken` → 403 · `/admin` → 403 · deletes ungranted → 404 · deletes granted → 303 · anonymous GET a case → 302 login · anonymous GET unknown path → 404 | `test_access.py::test_grantee_route_permissions` +6, `test_admin.py::test_the_page_is_closed_to_someone_outside_the_team` |
| A2 ✓ | A grantee edits the granted case, and the audit names their email | veenwacht | → grantee saves the full edit form with `status: afgerond` → 303; only `status` changes; audit by `f.wielinga@…` | `test_access.py::test_a_grantee_may_edit_a_zaak_that_names_them` (posts one field: see bug B1) |
| A3 ✓ | Leaving the team group closes ungranted cases on the next request | veenwacht | session made while in the team; the directory now says not in the team → GET → 404 | `test_access.py::test_leaving_the_team_group_takes_effect_on_the_very_next_request` +2 |
| A4 ✓ | An unreachable directory refuses a signed-in person with 503 | veenwacht | directory down → teamlid GETs `/zaken` → 503 | `test_access.py::test_an_unreachable_directory_answers_503_rather_than_an_empty_desk` |
| A5 ✓ | An indiener sees only the public subset, even while the directory is down | veenwacht | directory down; internal `LOG` note → GET `/inzien-{token}` → 200; no `LOG` note, audit or `toegang`; unknown token → 404 | `test_access.py::test_the_token_page_is_a_public_subset` +2 |
| A6 ⚠✓ | An indiener's reply becomes an `IN` entry, attributed to the name they typed | veenwacht | → indiener posts `naam`, `onderwerp`, `bericht` → 303; `IN` entry; `opvolgen: ja`; 2 audit lines by that name | `test_inzien.py::test_a_reply_becomes_an_in_entry_on_the_zaak` +1 |
| A7 ✓ | An indiener edit writes only the fields the config lends them | veenwacht | → indiener posts the public fields plus `status`, `behandelaar` → only `locatie` changes; audit by `indiener` | `test_access.py::test_the_public_form_ignores_fields_it_does_not_offer` +1 |

### Case lifecycle

| | Scenario | Dir | Given → When → Then | Covered by |
|---|---|---|---|---|
| C1 ✓ | A team member creates a case from a title alone | veenwacht | → POST `/zaken` `titel` → 303; new folder with `index.md` (`soort: hulpvraag`, `status: nieuw`), `.access-token`, audit `zaak aangemaakt` | `test_intake.py::test_the_team_creates_a_zaak_from_a_titel_alone` |
| C2 ✓ | A form save changes only the fields the role may edit | veenwacht | undeclared key `oud_kenmerk` → full form with `locatie` + tampered `soort`, `aangemaakt` → only `locatie` changes; `oud_kenmerk` survives; 1 audit line | `test_zaak_edit.py::test_the_form_cannot_touch_a_field_it_may_not_edit` +1 |
| C3 ✓ | A value outside a field's options is refused, and nothing is written | veenwacht | → `status=verzonnen` → 422 "ongeldige waarde"; nothing changes | `test_zaak_edit.py::test_an_invalid_value_is_refused_with_a_422` |
| C4 ✓ | Linking a case to a dossier writes only the dossier | veenwacht | new dossier → link `zk-00001` → only the dossier `index.md` + audit change | `test_dossier.py::test_linking_a_zaak_writes_only_the_dossier` |
| C5 ✓ | A grantee cannot put a case they may not open into a dossier | veenwacht | dossier grants the grantee → link `zk-48595` → 422 "Onbekende zaak"; nothing changes | `test_access.py::test_a_grantee_cannot_add_a_zaak_they_may_not_open_to_a_dossier` |
| C6 ✓ | Deleting a case moves the whole folder to the `prullenbak` | veenwacht | → delete `zk-00001` → 303; folder moved whole to `prullenbak/`; audit `zaak verwijderd` inside it; GET → 404 | `test_zaak_edit.py::test_a_deleted_zaak_is_readable_whole_in_the_prullenbak` +3 |
| C7 ○ | A dossier shows a deleted member as an error row | veenwacht | member deleted → GET dossier → "Onbekende zaak."; nothing changes | `test_dossier.py::test_a_member_that_no_longer_exists_renders_as_an_error_row` (made-up ref) |
| C8 ○ | A case moved back from the `prullenbak` by hand is a case again | veenwacht | delete, then move back on disk → list, page and token page work; no restore audit line | none |

### Log and documents

| | Scenario | Dir | Given → When → Then | Covered by |
|---|---|---|---|---|
| L1 ✓ | A note is filed under a name made of date, letter, direction and subject | veenwacht | → teamlid writes `LOG` `telefoon`, date 2026-05-20 → `log/2026-05-20-A-LOG-telefoon.md` with `van`, `aangemaakt`; audit `log-item aangemaakt (LOG)` | `test_log.py::test_creating_an_entry_writes_a_named_file` +3 |
| L2 ✓ | A letter that comes in with a PDF becomes a folder, carries its text, and sets `opvolgen` | veenwacht | → `IN` with `a.pdf` → folder with `a.pdf`, `a.pdf.tekst.md`; `opvolgen: ja`; 2 audit lines | `test_documents.py::test_a_filed_pdf_is_extracted_without_any_command_being_run` +2 |
| L3 ✓ | An entry with a bad date is refused, and nothing is written | veenwacht | → `entry_date=03-01-2025` → 422 "Ongeldige datum"; the form keeps the text; nothing changes | `test_log.py::test_a_bad_entry_is_refused_and_writes_nothing` |
| L4 ✓ | Editing an entry keeps its name, but a new direction renames it | veenwacht | entry `…-LOG-brief/` → full edit form with `direction=UIT` → folder moves to `…-UIT-brief/`; audit `log-item bewerkt (UIT)` | `test_log.py::test_the_direction_of_an_entry_can_change_after_the_fact` +2 |
| L5 ✓ | A team member asks for a summary, and it lies beside the document | veenwacht + `ai` | fake model → ask for a summary → `<file>.samenvatting.md`; audit `samenvatting toegevoegd`; 1 model call | `test_documents.py::test_a_jurist_asks_for_a_summary_and_the_page_reads_it_back` +4 |
| L6 ✓ | A model that fails leaves no summary, and the page never shows the key | veenwacht + `ai` | model raises with `sk-geheim` → ask → nothing changes; page "Het model antwoordde niet", without `sk-geheim` | `test_documents.py::test_a_model_that_fails_leaves_no_summary_and_the_row_says_why` |
| L7 ○ | An attached web page downloads in a sandbox; a path outside the entry is 404 | veenwacht | `pagina.html` with a script → GET → `attachment`, `CSP: sandbox`; `..%2F` → 404 | `test_log.py::test_an_attached_web_page_downloads_and_never_runs_on_the_site` +1 |
| L8 ○ | A scan without a text layer is filed, and its row says so | veenwacht | → blank PDF → `scan.pdf.tekst.md` without text; page "geen tekstlaag" | `test_documents.py::test_a_document_without_a_text_layer_is_filed_and_its_row_warns` |
| L9 ○ | A first attachment turns a one-file entry into a folder | veenwacht | flat entry → edit with a file → `.md` becomes `<name>/index.md` + file | `test_log.py::test_a_flat_entry_becomes_a_folder_on_its_first_attachment` |

### Follow-up and deadlines

| | Scenario | Dir | Given → When → Then | Covered by |
|---|---|---|---|---|
| F1 ⊞✓ | What sets `opvolgen`, and what leaves it alone | veenwacht | rows: typed `IN` → `ja` + audit · mail `IN` over SMTP → `ja` · indiener reply → `ja` · intake → `ja` · `LOG` note → unchanged · `UIT` entry → unchanged | `test_opvolgen.py::test_a_message_that_comes_in_sets_the_flag_again` +2 (SMTP row: none) |
| F2 ✓ | Unticking the box clears `opvolgen` | veenwacht | `opvolgen: ja` → teamlid posts the empty box → empty; audit `ja → —` | `test_opvolgen.py::test_unticking_the_box_clears_the_flag` +1 |
| F3 ✓ | Ticking a box that is already ticked changes nothing | veenwacht | `opvolgen: ja` → post `flag=ja` → 303; nothing changes | none |
| F4 ⊞⚠✓ | The deadline cell counts days on the clock of the org | solo | clock 2026-09-11 00:30 Amsterdam; rows: due today → `vandaag` · +10 → `10 dagen` · past → date muted, no count · none → `—` | none (fails: B6) |
| F5 ⚠✓ | A sort on the deadline lists upcoming first, then past, then none | solo | clock 2026-09-01 → `/zaken?sort=termijn` → `zk-50915`, `zk-48426`, `zk-67870` | none |
| F6 ○ | The Opvolgen header puts the waiting cases on top | veenwacht | → `?sort=flag`, then `?sort=-flag` → flagged rows first, then last | `test_overzicht_kolommen.py::test_a_click_on_the_opvolgen_header_puts_the_waiting_zaken_on_top` +1 |

## 2. Suspected bugs and contradictions

✔ = I read the code and confirmed it. The others come from one agent's reading.

| | Finding | Where | Spec |
|---|---|---|---|
| B1 ✔ | **A form post clears every field it omits.** This covers the case edit (body and `toegang` too), the indiener edit, and the log entry edit. The browser forms post every field, so people do not hit it today. Several tests post one field and wipe the others without noticing. | `edit_handlers.py:91-101`, `routes_inzien.py:106`, `web_helpers.py:68`, `tests/test_access.py:497` | A2, A7, L4 |
| B2 ✔ | **An indiener can write as a colleague.** The typed `naam` becomes the audit actor without a check. A `naam` with `@` also fills `van` with that team member's directory name. | `routes_inzien.py:56-66`, `log_write.py:30-40` | A6 |
| B3 ✔ | **The relay's reason reaches the indiener.** A failed confirmation writes the reason into the `IN` entry. The token page shows `IN` entries. | `routes_intake.py:141`, `zaak_view.py:36` | I4 |
| B4 ✔ | **The autoreply answers an unproven sender.** A forged From gets backscatter, once a day per case. | `mailin.py:88-100` | O6 |
| B5 ✔ | **Mail and web writes race across processes.** The lock that names log entries is a thread lock. `odas mailin` and `odas serve` are two processes. | `log_write.py:16`, `:68-79` | none (regression test) |
| B6 ✔ | **Deadline days use the server date, not the org clock.** | `fields/termijn.py:30` | F4, F5 |
| B7 | More reads of the server clock: the log form default date, the outbox file name, the backup name, the extraction stamps, and the intake day limit (`time.time`, per process, and failed sends count too). | `zaak_view.py:154`, `log_handlers.py:196`, `mail_transport.py:47`, `intake_guard.py:62,68` | I5 |
| B8 | A partly refused send files nothing, but the accepted recipients got the mail. A second press mails them again. | `mail_transport.py:79`, `log_handlers.py:151` | none |
| B9 | A deleted case's ref can be issued again. The check reads `zaken/` only. A hand restore then gives one ref to two folders. | `naming.py:45`, `folder_store.py:31` | C8 |
| B10 | A removed attachment leaves its `.tekst.md` and `.samenvatting.md`. A grep still finds the text. | `log_write.py:214` | none |
| B11 | With no `intake_bevestiging` template, the page promises a confirmation that never goes out. A type with no email field "sends" to `""`. | `routes_intake.py:109,126,143-148` | none |
| B12 | **No-op saves disagree.** A no-op form save writes an audit line and bumps `gewijzigd`. A no-op tick writes nothing. A duplicate mail bumps `gewijzigd`. | `index_write.py:227`, `mailin_store.py:411` | F3, M4 |
| B13 | **Permissions disagree.** A grantee may send mail as the org, tick `opvolgen` and delete the case, but gets 403 on a summary. | `log_handlers.py:121`, `routes_zaak_edit.py:34`, `routes_summary.py:36` | A1 |
| B14 | The dev API writes to any case with no access check. Only `ODAS_TEST_MODE` guards it. | `routes_api.py:20-23`, `middleware.py:37` | none |

Smaller items are in the area files:
- a silent refusal on `POST /zaken`
- the delete audit line, written before the move
- mail to a trashed case, which bounces
- a stranger's Bcc, filed as `UIT`
- a direction edit to `IN`, which does not set `opvolgen`
- the hover-only `termijn_soort`
- dead code in `TermijnField.cell`
- two bare `except Exception` blocks
- a stale docstring in `mail_sent.py:41`
- a dossier that may list itself
