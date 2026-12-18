# Access

Tests read: `tests/test_access.py`, `tests/test_inzien.py`, `tests/test_admin.py`, `tests/test_api.py`, `tests/conftest.py` (fixtures), `tests/test_demo.py` (two tests only)

## What the area does

| Person | How ODAS knows them | What they may do |
|---|---|---|
| Team member | Session cookie, plus a pocket-id account in the team group | Read and edit every case. Start a case. Open `/admin`. |
| Grantee | Session cookie, plus a pocket-id account whose email is in the case's `toegang` field | Read and edit that one case, including deleting it. No read-only tier. |
| Indiener | `/inzien-{token}`, no account | Read the public subset of one case. Reply. Edit the fields marked `editable: [public]`. |
| Anonymous | Nothing | A served path redirects to `/login`. An unserved path answers 404. |

ODAS reads the access rule from disk and from pocket-id on each request. The cookie holds only the email.
A case the viewer may not open answers 404, the same as a missing case.
The dev JSON API (`/api/`) answers 403 outside `ODAS_TEST_MODE`.

## Proposed scenarios

### 1. A grantee opens only the case whose `toegang` names them
- data dir: `veenwacht`
- given: `f.wielinga@example.org` is signed in, has an account, is not in the team group; `zk-00001` has `toegang: f.wielinga@example.org`; `zk-93810` does not
- when: the grantee GETs `/zaken/zk-00001`, then `/zaken/zk-93810`, then `/zaken/zk-00000` (no such case)
- then: 200 with the title "Mestverwerking Grubbenvorst"
- then: 404 for `zk-93810`
- then: 404 for `zk-00000` (same answer as the ungranted case)
- then: no files change, no mail, no audit lines
- covered by: `tests/test_access.py::test_grantee_route_permissions`, `::test_the_index_shows_a_grantee_only_their_own_zaken`

### 2. A grantee edits the granted case and the audit names their email
- data dir: `veenwacht`
- given: as scenario 1; the clock reads 2026-06-01
- when: the grantee POSTs the full edit form of `zk-00001` with `status: afgerond` and every other value unchanged (including the `toegang` checkbox)
- then: 303 to `/zaken/zk-00001`
- then: `zk-00001/index.md` has `status: afgerond`; no other field changes (stamp `gewijzigd` ignored)
- then: one audit line on `zk-00001` by `f.wielinga@example.org`, naming the status change
- then: no mail
- covered by: `tests/test_access.py::test_a_grantee_may_edit_a_zaak_that_names_them` (posts one field only, see suspect 1)

### 3. A person outside the team cannot start a case
- data dir: `veenwacht`
- given: as scenario 1
- when: the grantee POSTs `/zaken` with `titel: Nieuwe zaak`
- then: 403 with "Alleen teamleden hebben toegang."
- then: no new folder under `zaken/`, no audit lines, no mail
- covered by: `tests/test_access.py::test_a_grantee_cannot_create_a_zaak`

### 4. Leaving the team group closes ungranted cases on the next request
- data dir: `veenwacht`
- given: `tess@example.org` holds a valid session cookie, made while she was in the team group; pocket-id now lists her without the team group; no case grants her
- when: she GETs `/zaken/zk-93810`
- then: 404
- then: no files change, no mail
- covered by: `tests/test_access.py::test_leaving_the_team_group_takes_effect_on_the_very_next_request`, `::test_revoking_the_grant_takes_effect_on_the_next_request`, `::test_a_grant_ends_when_the_account_leaves_the_directory`

### 5. An unreachable directory refuses a signed-in person with 503
- data dir: `veenwacht`
- given: `tess@example.org` holds a valid session cookie; pocket-id does not answer
- when: she GETs `/zaken`
- then: 503 with "niet bereikbaar"
- then: no files change, no mail
- covered by: `tests/test_access.py::test_an_unreachable_directory_answers_503_rather_than_an_empty_desk`

### 6. An anonymous visitor is sent to the login, and cannot probe for cases
- data dir: `veenwacht`
- given: no cookie; outside test mode
- when: the visitor GETs `/zaken/zk-00000` (no such case), then `/favicon.ico` (no route)
- then: 302 to `/login?next=/zaken/zk-00000` (the same answer as for an existing case)
- then: 404 for `/favicon.ico`, without a `location` header
- then: no files change
- covered by: `tests/test_access.py::test_an_unknown_zaak_still_asks_for_a_login`, `::test_a_path_the_app_does_not_serve_is_a_404_not_a_login`, `::test_no_session_redirects_to_login`

### 7. An indiener sees only the public subset, even while the directory is down
- data dir: `veenwacht`
- given: no cookie; pocket-id does not answer; `zk-00001` has an internal LOG entry "Geheime notitie."
- when: the indiener GETs `/inzien-{token of zk-00001}`
- then: 200 with "Grubbenvorst" and a reply form
- then: the page lacks "Geheime notitie", "zaak aangemaakt" (audit), `f.wielinga@example.org` (`toegang`), and any `/team` link
- then: GET `/inzien-onbekend` answers 404
- then: no files change
- covered by: `tests/test_access.py::test_the_token_page_is_a_public_subset`, `::test_a_token_link_still_opens_while_the_directory_is_down`, `::test_an_unknown_token_is_a_404`

### 8. An indiener's reply becomes an IN entry, attributed to the name they typed
- data dir: `veenwacht`
- given: no cookie; the clock reads 2026-06-01; `zk-48595` has no log entries and `opvolgen` empty
- when: the indiener POSTs `/inzien-{token of zk-48595}` with `naam: Piet Puk`, `onderwerp: Mijn reactie`, `bericht: Aanvulling.`
- then: 303 to `/inzien-{token}?sent=1#success-banner`
- then: new file `zk-48595/log/2026-06-01-a-IN-mijn-reactie.md` with `onderwerp: Mijn reactie` and body "Aanvulling."
- then: `zk-48595/index.md` has `opvolgen: ja`
- then: audit line by `Piet Puk`: `Opvolgen gewijzigd: — → ja`
- then: audit line by `Piet Puk`: `reactie ontvangen: Mijn reactie`
- then: no mail
- covered by: `tests/test_inzien.py::test_a_reply_becomes_an_in_entry_on_the_zaak`, `::test_a_reply_is_attributed_in_the_audit`, `::test_an_incomplete_reply_is_refused_and_writes_nothing`

### 9. An indiener edit writes only the fields the config lends them
- data dir: `veenwacht`
- given: no cookie; `zk-00001` has `status: in_behandeling`, `behandelaar: T. Team`
- when: the indiener POSTs `/inzien-{token of zk-00001}/bewerken` with every public-editable field (`locatie: Arcen`, others unchanged), plus `status: afgerond` and `behandelaar: Hacker`
- then: 303 to `/inzien-{token}`
- then: `zk-00001/index.md` has `locatie: Arcen`; `status` and `behandelaar` keep their values
- then: one audit line by `indiener`: `index bewerkt (Locatie: … → Arcen)`
- then: no mail
- covered by: `tests/test_access.py::test_a_public_but_team_only_field_is_shown_and_not_editable`, `::test_the_public_form_ignores_fields_it_does_not_offer`

### 10. The admin page is closed to anyone outside the team
- data dir: `veenwacht`
- given: as scenario 1 (grantee signed in)
- when: the grantee GETs `/admin`, then POSTs `/admin/backup`
- then: 403 for both
- then: no backup zip, no files change, no mail
- covered by: `tests/test_admin.py::test_the_page_is_closed_to_someone_outside_the_team`, `::test_a_grantee_may_not_read_the_audit_log`

## Untested or contradictory

- A partial form post blanks every field it omits, `toegang` included. The grantee edit test posts only `status`, so the grantee removes their own grant and the body. The test checks only `status`. — Scenario 2 with its `changed_files()` assert would fail on the current test input. — `src/odas/edit_handlers.py:91-100`, `tests/test_access.py:497`
- The indiener edit has the same shape: an omitted public-editable field is written as `""`. The test posts only `locatie` and `status`, so `fase` and `termijn_*` are silently cleared. — `src/odas/routes_inzien.py:106`, `tests/test_access.py:625`
- The reply's audit actor is the typed `naam`, not verified. A `naam` with `@` also fills `van` with that team member's directory name. An indiener can write audit lines and a log sender as a colleague. — `src/odas/routes_inzien.py:56,66`, `src/odas/log_write.py:30-40`
- `require_team` reuses `create_refusal`, which holds the demo ceiling. In a full demo, `/team` and both summary routes answer 403 "Deze demonstratie zit vol". — `src/odas/web_helpers.py:21-24`, `src/odas/access.py:73-85`
- A token of a trashed case stops working, because the folder leaves `zaken/`. No test states this. — `src/odas/folder_store.py:54-60`
- The dev API writes to any case with no access check (`by="api"`). Only `ODAS_TEST_MODE` guards it, and `/api/` is in the public prefixes. — `src/odas/routes_api.py:20-23`, `src/odas/middleware.py:37`
