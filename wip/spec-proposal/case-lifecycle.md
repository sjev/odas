# Case lifecycle

Tests read: `tests/test_zaak_edit.py`, `tests/test_dossier.py`, `tests/test_access.py` (create, grantee, dossier grant), `tests/test_log.py` (prullenbak, audit), `tests/test_admin.py` (audit page), `tests/test_intake.py` (team create), `tests/test_data_model.py` (retype, audit format)

## What the area does
A team member creates a case from a title and a `soort`. The app mints a ref, a folder, `index.md`, `audit.log` and a token file.
The edit form writes only the fields the role may edit. The raw editor replaces the whole `index.md` and may change `soort`, never `id`.
A dossier is a case with `soort: dossier` and a `zaken` field. Only the picker on the dossier page writes `zaken`.
A grantee (named in `toegang`) may edit and delete that case, but may not create one.
Delete moves the whole folder to `prullenbak/` beside `zaken/`. Nothing is unlinked.
Restore has no route or command. A person moves the folder back on disk.
Each change appends one line to the case's `audit.log` and sets `gewijzigd` in `index.md`. The `/admin` page joins all trails, the `prullenbak` too.

## Proposed scenarios

### 1. A team member creates a case from a title alone
- data dir: `veenwacht`
- given: a team member is signed in
- when: they POST `/zaken` with `titel=Ontgronding bij de Maas` and no `soort`
- then: HTTP 303 to `/zaken/<new ref>`, where the ref matches `zk-\d{5}`
- then: new file `zaken/<ref>-ontgronding-bij-de-maas/index.md` with `soort: hulpvraag`, `status: nieuw`, `titel`, `aangemaakt`, `gewijzigd`
- then: new file `zaken/<ref>-.../.access-token` (non-empty)
- then: new file `zaken/<ref>-.../audit.log` with one line `[test@example.com] zaak aangemaakt`
- then: no mail sent
- covered by: `tests/test_intake.py::test_the_team_creates_a_zaak_from_a_titel_alone`, `tests/test_dossier.py::test_a_dossier_is_created_through_the_same_form_and_store`

### 2. A grantee may not create a case
- data dir: `veenwacht`
- given: the grantee `f.wielinga@example.org` is signed in, not in the team
- when: they POST `/zaken` with `titel=Nieuwe zaak`
- then: HTTP 403
- then: no file changed, no mail sent
- covered by: `tests/test_access.py::test_a_grantee_cannot_create_a_zaak`

### 3. A form save changes only the fields the role may edit
- data dir: `veenwacht`
- given: case `zk-48595` has an undeclared key `oud_kenmerk: AB-12`
- when: a team member saves the edit form as the browser sends it, with `locatie=Tegelen` and tampered `soort=dossier`, `aangemaakt=1999-01-01T00:00:00`
- then: HTTP 303 to `/zaken/zk-48595`
- then: `index.md` has `locatie: Tegelen` and a new `gewijzigd`; `soort`, `id`, `aangemaakt`, `oud_kenmerk` are unchanged
- then: `audit.log` gains one line `[test@example.com] index bewerkt (Locatie: — → Tegelen)`
- then: no mail sent
- covered by: `tests/test_zaak_edit.py::test_the_form_cannot_touch_a_field_it_may_not_edit`, `::test_a_key_the_schema_does_not_declare_survives_a_form_save`

### 4. A value outside a field's options is refused and nothing is written
- data dir: `veenwacht`
- given: case `zk-48595` with `status: nieuw`
- when: a team member saves the edit form with `status=verzonnen`
- then: HTTP 422, page text contains "ongeldige waarde"
- then: no file changed (`index.md` and `audit.log` byte-equal), no mail sent
- covered by: `tests/test_zaak_edit.py::test_an_invalid_value_is_refused_with_a_422`

### 5. Linking a case to a dossier writes only the dossier
- data dir: `veenwacht`
- given: a team member created dossier `ds-<n>` with an empty `zaken`
- when: they POST `/zaken/ds-<n>/relatie/zaken` with `ref=zk-00001 · Mestverwerking Grubbenvorst · In behandeling`, `actie=toevoegen`
- then: HTTP 303 to `/zaken/ds-<n>`
- then: the dossier `index.md` has `zaken: zk-00001` and a new `gewijzigd`
- then: the dossier `audit.log` gains one line `[test@example.com] Zaken gewijzigd: — → zk-00001`
- then: `zaken/zk-00001-.../` is unchanged (no file touched)
- covered by: `tests/test_dossier.py::test_linking_a_zaak_writes_only_the_dossier`, `::test_a_dossier_adds_a_zaak_from_its_own_page`

### 6. A grantee cannot put a case they may not open into a dossier
- data dir: `veenwacht`
- given: the `dossier` type declares `toegang`, and `ds-4886` grants `f.wielinga@example.org`
- when: the grantee POSTs `/zaken/ds-4886/relatie/zaken` with `ref=zk-48595`
- then: HTTP 422, page text contains "Onbekende zaak: zk-48595." (the same words as a ref that does not exist)
- then: no file changed, no mail sent
- covered by: `tests/test_access.py::test_a_grantee_cannot_add_a_zaak_they_may_not_open_to_a_dossier`, `::test_the_raw_editor_cannot_add_a_zaak_the_grantee_may_not_open`

### 7. Deleting a case moves the whole folder to the prullenbak
- data dir: `veenwacht`
- given: case `zk-00001` has log entries with attachments and one entry already in its own `prullenbak/`
- when: a team member POSTs `/zaken/zk-00001/verwijderen`
- then: HTTP 303 to `/zaken`
- then: folder `zaken/zk-00001-mestverwerking-grubbenvorst/` is gone
- then: folder `prullenbak/zk-00001-mestverwerking-grubbenvorst/` holds the same `index.md` (new `gewijzigd`), `log/`, inner `prullenbak/` and `.access-token`
- then: its `audit.log` gains one line `[test@example.com] zaak verwijderd: Mestverwerking Grubbenvorst`
- then: GET `/zaken/zk-00001` answers 404; `/admin` shows the line with the ref as plain text, not a link
- then: no mail sent
- covered by: `tests/test_zaak_edit.py::test_a_deleted_zaak_is_readable_whole_in_the_prullenbak`, `::test_the_delete_is_recorded_inside_the_deleted_folder`, `::test_a_deleted_zaak_carries_its_own_prullenbak_along`, `tests/test_admin.py::test_a_deleted_zaak_audit_ref_is_not_a_link`

### 8. A grantee may delete the case that names them, and no other
- data dir: `veenwacht`
- given: the grantee `f.wielinga@example.org` is named in `toegang` of `zk-00001`, not of the ungranted case
- when: the grantee POSTs `/zaken/<ungranted ref>/verwijderen`, then `/zaken/zk-00001/verwijderen`
- then: the first answers 404 and changes no file
- then: the second answers 303; folder moves to `prullenbak/zk-00001-mestverwerking-grubbenvorst/`
- then: its `audit.log` gains one line `[f.wielinga@example.org] zaak verwijderd: Mestverwerking Grubbenvorst`
- covered by: `tests/test_access.py::test_a_grantee_deletes_the_zaak_that_names_them_and_no_other`

### 9. A dossier shows a deleted member as an error row
- data dir: `veenwacht`
- given: dossier `ds-<n>` lists `zk-00001`, and a team member deleted `zk-00001`
- when: a team member GETs `/zaken/ds-<n>`
- then: HTTP 200, page text contains `zk-00001` and "Onbekende zaak."
- then: the dossier `index.md` still has `zaken: zk-00001`; no file changed
- covered by: `tests/test_dossier.py::test_a_member_that_no_longer_exists_renders_as_an_error_row` (uses a made-up ref, not a delete)

### 10. A case moved back from the prullenbak by hand is a case again
- data dir: `veenwacht`
- given: a team member deleted `zk-48595`, then a person moved its folder from `prullenbak/` back to `zaken/` on disk
- when: a team member GETs `/zaken` and `/zaken/zk-48595`; the indiener GETs `/inzien-<old token>`
- then: the list holds `zk-48595`; both pages answer 200
- then: `audit.log` ends with the `zaak verwijderd` line; the app writes no restore line
- then: no file changed, no mail sent
- covered by: none

## Untested or contradictory
- A form POST that omits a field clears it. This includes the body and `toegang`. `tests/test_access.py::test_a_grantee_may_edit_a_zaak_that_names_them` posts only `status`, so the grantee removes their own grant. The test does not check it. — `src/odas/edit_handlers.py:92`, `:100-101`
- A new ref is checked against `zaken/` only. A ref in `prullenbak/` can be minted again. A hand restore then gives two folders one ref. A dossier ref to the deleted case would open the new, unrelated case. — `src/odas/naming.py:45`, `src/odas/folder_store.py:31`
- An empty `titel` or unknown `soort` on `POST /zaken` redirects to `/zaken` with no message. The person does not learn why. — `src/odas/routes_zaak.py:95-96`
- The `toegang` value always comes from the form, also when the data dir sets `editable: []` on it. The allowlist above it does not apply. — `src/odas/edit_handlers.py:99-100`
- Delete writes the audit line before the move. If the move fails, the trail says "verwijderd" and the case stays. — `src/odas/routes_zaak.py:135-136`
- Each form save writes "index bewerkt" and sets `gewijzigd`, also with no change. The "last changed" sort then counts a no-op save. — `src/odas/index_write.py:227-228`
- A dossier can list itself as a member. `add` has no self check, and no test covers it. — `src/odas/fields/zaken.py:27`
- Restore has no route, CLI verb or audit line. The trail of a restored case ends with "zaak verwijderd". — `src/odas/trash.py:6`
