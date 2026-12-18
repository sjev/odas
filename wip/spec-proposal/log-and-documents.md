# Log entries and documents

Tests read: `tests/test_log.py` (writing, editing, showing, serving, long names), `tests/test_log_times.py`, `tests/test_log_markdown.py`, `tests/test_log_list.py`, `tests/test_upload_log.py`, `tests/test_documents.py`, plus `tests/test_access.py::test_a_grantee_works_through_the_log` and `tests/test_opvolgen.py` (the flag that an IN entry sets).

## What the area does
A log entry is one thing that happened on a case: a note, a letter in, a letter out.
Its name holds the date, an order letter, the direction (`IN`, `UIT`, `LOG`) and a slug of `onderwerp`.
An entry without files is one file `log/<name>.md`. An entry with files is a folder `log/<name>/` with `index.md`.
The frontmatter holds `van` (the writer), `aangemaakt`, and `gewijzigd` after a person edits it.
Each write adds an audit line and stamps `gewijzigd` on the case. An `IN` entry sets `opvolgen`.
A PDF gets its text beside it as `<file>.tekst.md` when it is filed. That text is disposable.
A team member may ask a model for a summary. It lands beside the file as `<file>.samenvatting.md`.
Files that a browser could run are served as downloads in a sandbox.

## Proposed scenarios

Ignore in every scenario: application log lines on stdout (`Upload: ...`, `Log entry added ...`) and the in-memory summary job state. Neither is a boundary effect.
`<now>` is the frozen clock as a UTC stamp. Case folders: `zk-48595` = `zaken/zk-48595-woo-schutterij`, `zk-00001` = `zaken/zk-00001-mestverwerking-grubbenvorst`.

### 1. A team member writes a note and it is filed under a name made of date, letter, direction and onderwerp
- data dir: `veenwacht`
- given: teamlid `test@example.com` (display name "T test"); case `zk-48595` has no log yet.
- when: POST `/zaken/zk-48595/log` with `direction=LOG`, `entry_date=2026-05-20`, `onderwerp=telefoon`, `body=Gebeld over de termijn.`, no files.
- then: HTTP 303 to `/zaken/zk-48595`.
- then: file created `zk-48595/log/2026-05-20-A-LOG-telefoon.md`: `onderwerp: telefoon`, `van: T test <test@example.com>`, `aangemaakt: <now>`, body `Gebeld over de termijn.`, no `datum` key.
- then: `zk-48595/index.md` changed: `gewijzigd: <now>`.
- then: audit line in `zk-48595/audit.log`: `[test@example.com] log-item aangemaakt (LOG): telefoon`.
- then: no mail sent.
- covered by: `tests/test_log.py::test_creating_an_entry_writes_a_named_file`, `::test_writing_an_entry_stamps_the_zaak_as_changed`, `::test_a_typed_log_entry_names_the_person_who_typed_it`, `::test_the_picker_date_drives_the_name_not_today` (the audit line on create is not asserted)

### 2. A letter that comes in with a PDF becomes a folder, carries its text beside it, and sets opvolgen
- data dir: `veenwacht`
- given: teamlid; case `zk-48595` without `opvolgen`; a PDF with a text layer (the bytes of `zk-00001/.../ecologisch-onderzoek.pdf`).
- when: POST `/zaken/zk-48595/log` with `direction=IN`, `entry_date=2026-05-20`, `onderwerp=Nieuw stuk`, file `a.pdf`.
- then: HTTP 303 to `/zaken/zk-48595`.
- then: folder created `zk-48595/log/2026-05-20-A-IN-nieuw-stuk/` with `index.md` (`onderwerp`, `van`, `aangemaakt`).
- then: file created `.../a.pdf`, byte-equal to the upload.
- then: file created `.../a.pdf.tekst.md`: frontmatter names the content hash; text starts with `## p1` and holds "Ecologisch onderzoek".
- then: `zk-48595/index.md` changed: `opvolgen: ja`, `gewijzigd: <now>`.
- then: audit line: `[test@example.com] <label of opvolgen> gewijzigd: — → ja`.
- then: audit line: `[test@example.com] log-item aangemaakt (IN): Nieuw stuk`.
- covered by: `tests/test_documents.py::test_a_filed_pdf_is_extracted_without_any_command_being_run`, `::test_the_extracted_text_keeps_the_page_boundary`, `tests/test_opvolgen.py::test_a_message_that_comes_in_sets_the_flag_again`

### 3. An entry with a bad date is refused and nothing is written
- data dir: `veenwacht`
- given: teamlid; case `zk-48595` has no log.
- when: POST `/zaken/zk-48595/log` with `direction=LOG`, `entry_date=03-01-2025`, `body=x`.
- then: HTTP 422; the case page shows "Ongeldige datum: 03-01-2025. Gebruik JJJJ-MM-DD." and the typed body.
- then: no file changed in the data dir; no audit line.
- covered by: `tests/test_log.py::test_a_bad_entry_is_refused_and_writes_nothing` (also the `direction=ZIJWAARTS` case)

### 4. A scan without a text layer is filed and its row says it cannot be read
- data dir: `veenwacht`
- given: teamlid; case `zk-48595`; a one-page blank PDF.
- when: POST `/zaken/zk-48595/log` with `direction=LOG`, `entry_date=2026-05-20`, `onderwerp=Scan`, file `scan.pdf`.
- when: GET `/zaken/zk-48595`.
- then: HTTP 303, then 200.
- then: folder created `zk-48595/log/2026-05-20-A-LOG-scan/` with `index.md`, `scan.pdf`, and `scan.pdf.tekst.md` (the hash, no text).
- then: `zk-48595/index.md` changed: `gewijzigd: <now>`.
- then: audit line: `[test@example.com] log-item aangemaakt (LOG): Scan`.
- then: page shows "scan.pdf" and "geen tekstlaag".
- covered by: `tests/test_documents.py::test_a_document_without_a_text_layer_is_filed_and_its_row_warns` (uses `IN`)

### 5. Editing an entry keeps its name, but a new direction renames it
- data dir: `veenwacht`
- given: teamlid; on `zk-48595` an entry `2026-05-20-A-LOG-brief` (`onderwerp: brief`, body `Verzonden.`, file `brief.txt`).
- when: POST `/zaken/zk-48595/log/2026-05-20-A-LOG-brief/bewerken` with `body=Verzonden.`, `onderwerp=brief`, `direction=UIT`.
- then: HTTP 303 to `/zaken/zk-48595`.
- then: folder moved `log/2026-05-20-A-LOG-brief/` to `log/2026-05-20-A-UIT-brief/`; `brief.txt` moves with it.
- then: `.../index.md` changed: `gewijzigd: <now>`; `aangemaakt` unchanged.
- then: `zk-48595/index.md` changed: `gewijzigd: <now>`.
- then: audit line: `[test@example.com] log-item bewerkt (UIT): brief`.
- then: the case page shows a "bewerkt" marker on the entry.
- covered by: `tests/test_log.py::test_the_direction_of_an_entry_can_change_after_the_fact`, `::test_editing_an_entry_keeps_its_name`, `tests/test_log_times.py::test_an_entry_a_person_changed_says_so_and_when`

### 6. A first attachment turns a one-file entry into a folder with the same name
- data dir: `veenwacht`
- given: teamlid; on `zk-48595` a flat entry `log/2026-05-20-A-LOG-notitie.md` (`onderwerp: notitie`, body `Notitie.`).
- when: POST `/zaken/zk-48595/log/2026-05-20-A-LOG-notitie/bewerken` with `body=Notitie.`, `onderwerp=notitie`, file `bijlage.txt`.
- then: HTTP 303 to `/zaken/zk-48595`.
- then: file removed `log/2026-05-20-A-LOG-notitie.md`.
- then: file created `log/2026-05-20-A-LOG-notitie/index.md` (same text, plus `gewijzigd: <now>`).
- then: file created `log/2026-05-20-A-LOG-notitie/bijlage.txt` (no `.tekst.md`: not a PDF).
- then: `zk-48595/index.md` changed: `gewijzigd: <now>`.
- then: audit line: `[test@example.com] log-item bewerkt (LOG): notitie`.
- covered by: `tests/test_log.py::test_a_flat_entry_becomes_a_folder_on_its_first_attachment`

### 7. An attached web page downloads in a sandbox and a path outside the entry is a 404
- data dir: `veenwacht`
- given: teamlid; on `zk-48595` an entry `2026-05-20-A-IN-reactie` with file `pagina.html` = `<script>fetch('/zaken')</script>`.
- when: GET `/zaken/zk-48595/log/2026-05-20-A-IN-reactie/bijlage/pagina.html`.
- then: HTTP 200; body byte-equal to the file.
- then: header `Content-Disposition` starts with `attachment`; `Content-Security-Policy: sandbox`; `X-Content-Type-Options: nosniff`.
- when: GET `/zaken/zk-48595/log/2026-05-20-A-IN-reactie/bijlage/..%2F..%2Findex.md`.
- then: HTTP 404.
- then: no file changed; no audit line.
- covered by: `tests/test_log.py::test_an_attached_web_page_downloads_and_never_runs_on_the_site`, `::test_an_attachment_request_that_resolves_to_nothing_is_a_404` (a PDF is served `inline`: `::test_an_attachment_is_served_inline`)

### 8. A grantee writes in the log of the case that names them, and nowhere else
- data dir: `veenwacht`
- given: signed in as grantee `f.wielinga@example.org` (in the `toegang` of `zk-00001` only).
- when: POST `/zaken/zk-00001/log` with `direction=LOG`, `entry_date=2026-06-01`, `onderwerp=notitie`, `body=Mijn opmerking.`.
- then: HTTP 303 to `/zaken/zk-00001`.
- then: file created `zk-00001/log/2026-06-01-A-LOG-notitie.md` with `van` naming `f.wielinga@example.org`.
- then: `zk-00001/index.md` changed: `gewijzigd: <now>`.
- then: audit line: `[f.wielinga@example.org] log-item aangemaakt (LOG): notitie`.
- when: the same POST on `/zaken/zk-48595/log`.
- then: HTTP 404; no file changed; no audit line.
- covered by: `tests/test_access.py::test_a_grantee_works_through_the_log` (the 404 on the log route: none)

### 9. A team member asks for a summary, and it lies beside the document with an audit line
- data dir: `veenwacht`, plus an `ai:` section with a fake model that answers "Onderzoek naar vleermuizen."
- given: teamlid; the text of every document of `zk-00001` is extracted (`odas index sync zk-00001`).
- when: POST `/zaken/zk-00001/log/2026-02-10-A-IN-hulpvraag/bijlage/ecologisch-onderzoek.pdf/samenvatting`; wait until no row says "bezig".
- then: HTTP 303 to `/zaken/zk-00001`.
- then: the model got one call; its prompt wraps the text in `BEGIN DOCUMENT` / `END DOCUMENT` and holds the `ai.prompt` of the config.
- then: file created `zk-00001/log/2026-02-10-A-IN-hulpvraag/ecologisch-onderzoek.pdf.samenvatting.md`: frontmatter `document`, `hash`, `geschreven`; body "Onderzoek naar vleermuizen.".
- then: `zk-00001/index.md` changed: `gewijzigd: <now>`.
- then: audit line: `[test@example.com] samenvatting toegevoegd: ecologisch-onderzoek.pdf`.
- then: the case page shows the summary and no summary button for that file.
- covered by: `tests/test_documents.py::test_a_jurist_asks_for_a_summary_and_the_page_reads_it_back`, `::test_a_summary_the_app_made_sits_beside_the_document`, `::test_asking_for_a_summary_writes_an_audit_line_naming_who_asked`, `::test_the_text_of_a_document_reaches_the_model_as_quoted_material`, `::test_a_document_that_already_has_a_summary_offers_no_button`

### 10. A model that fails leaves no summary, and the row gives a reason without the secret
- data dir: `veenwacht`, plus an `ai:` section with a fake model that raises "401 api key sk-geheim is invalid".
- given: teamlid; the text of every document of `zk-00001` is extracted.
- when: POST the summary address of `ecologisch-onderzoek.pdf` (as in 9); wait; GET `/zaken/zk-00001`.
- then: HTTP 303, then 200.
- then: no file changed; no audit line.
- then: page shows "Het model antwoordde niet" and the summary button again; page does not contain "sk-geheim".
- covered by: `tests/test_documents.py::test_a_model_that_fails_leaves_no_summary_and_the_row_says_why`

## Untested or contradictory
- Removing an attachment leaves its `.tekst.md` and `.samenvatting.md` on disk — grep over `zaken/` still finds the words of a removed file; the page hides it, the folder does not — `src/odas/log_write.py:214`
- An edit that changes the direction to `IN` does not set `opvolgen`; a new `IN` entry does — maybe intended (a correction is no new message), but undecided — `src/odas/log_write.py:185` vs `:146`
- An edit POST blanks every declared log key the form does not send (`onderwerp`, `markdown`, `aan`) — `test_editing_an_entry_keeps_its_name` posts only `body`, so it blanks `onderwerp` unnoticed — `src/odas/web_helpers.py:68`
- A grantee may write, edit and delete log entries, but gets 403 on the summary button — fits "money is the team's", but no test pins it, and `access.may_access` says read and write are one permission — `src/odas/routes_summary.py:36`
- The upload limit (150 files, 150 MB each) has no test, and each file is read into memory before the size check — `src/odas/web_helpers.py:78`
- The create audit line (`log-item aangemaakt`) is written on every create but asserted by no log test — `src/odas/log_handlers.py:202`
