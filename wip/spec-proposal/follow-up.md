# Follow-up: the `opvolgen` flag, deadlines and the clock

Tests read: `tests/test_opvolgen.py`, `tests/test_overzicht.py`, `tests/test_overzicht_kolommen.py`

## What the area does
A type that declares a `flag` field (`opvolgen: {type: flag}`) marks a case that waits for the team.
Every incoming (`IN`) message sets `opvolgen: ja`: a typed `IN` entry, an SMTP mail, an indiener reply, an intake.
A note (`LOG`) or an outgoing entry (`UIT`) never clears it. Only a person clears it, with the tick box on the case page.
Each real change writes `index.md` (the flag and `gewijzigd`) and one audit line. A no-op writes nothing.
The overview draws the flag in a fixed "Opvolgen" column. A click on its header puts the waiting cases on top.
A `termijn` field writes `termijn_datum` and `termijn_soort`. The overview cell shows the date and the days left.
A past deadline shows muted, without a count. A sort on `termijn` lists upcoming first, then past, then none.
No reminder mails exist (deferred).

## Proposed scenarios

### 1. An incoming entry that a teamlid types sets `opvolgen`
- data dir: `veenwacht`
- given: `zk-48595` has no `opvolgen`
- when: a teamlid posts a log entry to `/zaken/zk-48595/log` with `direction=IN`, `onderwerp=rappel`
- then: HTTP 303 to `/zaken/zk-48595`
- then: file added `zaken/zk-48595-*/log/<date>-a-IN-rappel.md`
- then: `zaken/zk-48595-*/index.md` has `opvolgen: ja` and a new `gewijzigd`
- then: audit line `Opvolgen gewijzigd: — → ja`
- then: audit line `log-item aangemaakt (IN): rappel`
- then: the `/zaken` row of `zk-48595` shows the Opvolgen mark
- covered by: `tests/test_opvolgen.py::test_a_message_that_comes_in_sets_the_flag_again`

### 2. A mail that arrives over SMTP sets `opvolgen`
- data dir: `veenwacht`
- given: `zk-48595` has no `opvolgen`; no `.app/autoreply.md`
- when: SMTP delivers a message from an outside sender to `zk-48595@odas.veenwacht.example.nl`
- then: SMTP reply `250 2.0.0 Vastgelegd op zk-48595`
- then: a new `log/<date>-a-IN-<slug>` entry (ignore its inner files)
- then: `index.md` has `opvolgen: ja` and a new `gewijzigd`
- then: audit line `Opvolgen gewijzigd: — → ja`
- then: audit line `e-mail vastgelegd (IN): <onderwerp>`
- then: no mail sent to the relay
- covered by: none

### 3. An indiener reply on the token page sets `opvolgen`
- data dir: `veenwacht`
- given: `zk-48595` has no `opvolgen`
- when: an indiener with the token of `zk-48595` posts `naam=Piet`, `onderwerp=Aanvulling`, `bericht=…` to `/inzien-{token}`
- then: HTTP 303 to `/inzien-{token}?sent=1#success-banner`
- then: file added `log/<date>-a-IN-aanvulling.md`
- then: `index.md` has `opvolgen: ja` and a new `gewijzigd`
- then: audit line `Opvolgen gewijzigd: — → ja`
- then: audit line `reactie ontvangen: Aanvulling`
- then: the `/inzien-{token}` page has no flag box and no text "Opvolgen"
- covered by: `tests/test_opvolgen.py::test_a_reply_of_the_indiener_sets_the_flag`, `::test_the_indiener_does_not_see_the_flag`

### 4. A note or an outgoing entry leaves `opvolgen` standing
- data dir: `veenwacht`
- given: `zk-00001` has `opvolgen: ja`
- when: a teamlid posts a log entry with `direction=LOG` (and again with `UIT`, not sent), `onderwerp=overleg`
- then: HTTP 303 to `/zaken/zk-00001`
- then: file added `log/<date>-?-LOG-overleg.md`
- then: `index.md` keeps `opvolgen: ja`; only `gewijzigd` changes
- then: audit line `log-item aangemaakt (LOG): overleg`
- then: no audit line about Opvolgen; no mail sent
- covered by: `tests/test_opvolgen.py::test_a_note_or_a_reply_leaves_the_flag_standing`

### 5. Unticking the box clears `opvolgen`
- data dir: `veenwacht`
- given: `zk-00001` has `opvolgen: ja`
- when: a teamlid posts to `/zaken/zk-00001/flag` with no `flag` value
- then: HTTP 303 to `/zaken/zk-00001`
- then: `index.md` has an empty `opvolgen` and a new `gewijzigd`
- then: audit line `Opvolgen gewijzigd: ja → —`
- then: the `/zaken` row of `zk-00001` has no Opvolgen mark; the case page shows the box unticked
- covered by: `tests/test_opvolgen.py::test_unticking_the_box_clears_the_flag`, `::test_the_change_of_the_flag_is_in_the_audit`

### 6. Ticking a box that is already ticked changes nothing
- data dir: `veenwacht`
- given: `zk-00001` has `opvolgen: ja`
- when: a teamlid posts `flag=ja` to `/zaken/zk-00001/flag`
- then: HTTP 303 to `/zaken/zk-00001`
- then: no file changes (`gewijzigd` stays); no audit line
- covered by: none

### 7. A person without access to the case cannot touch the flag
- data dir: `veenwacht`
- given: grantee `f.wielinga@example.org` is in the `toegang` of `zk-00001` only
- when: the grantee posts `flag=ja` to `/zaken/zk-48595/flag`
- then: HTTP 404
- then: no file changes; no audit line
- covered by: none

### 8. The Opvolgen header puts the waiting cases on top, a second click puts them last
- data dir: `veenwacht`
- given: `zk-00001` has `opvolgen: ja`; `zk-48595` has none
- when: a teamlid opens `/zaken?sort=flag`, then `/zaken?sort=-flag`
- then: first page: every marked row stands above every unmarked row
- then: second page: every marked row stands below every unmarked row
- then: no file changes
- covered by: `tests/test_overzicht_kolommen.py::test_a_click_on_the_opvolgen_header_puts_the_waiting_zaken_on_top`, `::test_a_second_click_on_the_opvolgen_header_puts_them_last`

### 9. The termijn cell counts days on the clock of the org
- data dir: `solo`
- given: `org.timezone` is `Europe/Amsterdam`; `zk-50915` has `termijn_datum: 2026-09-11`; `zk-48426` has `2026-08-28`
- given: the clock reads 2026-09-11 00:30 Europe/Amsterdam (2026-09-10 22:30 UTC)
- when: a teamlid opens `/zaken`
- then: the `zk-50915` row shows `2026.09.11 · vandaag`
- then: the `zk-48426` row shows `2026.08.28` muted, with no day count
- then: the `zk-67870` row (no `termijn_datum`) shows `—`
- then: no file changes
- covered by: none (today fails: the count reads the server date, see finding 1)

### 10. A sort on termijn lists upcoming deadlines first, then past ones, then none
- data dir: `solo`
- given: the clock reads 2026-09-01 12:00 Europe/Amsterdam; deadlines as in scenario 9
- when: a teamlid opens `/zaken?sort=termijn`
- then: rows in order `zk-50915` (10 days ahead), `zk-48426` (4 days past), `zk-67870` (none)
- then: the `zk-50915` row shows `2026.09.11 · 10 dagen`
- then: no file changes
- covered by: none

## Untested or contradictory
- The days left and the `termijn` sort read `date.today()`, the server's zone, not `clock.now()`. A server in UTC shows "1 dag" where the org reads "vandaag". — breaks the `org.timezone` rule in `clock.py`; no test sets the clock — `src/odas/fields/termijn.py:30`
- Other reads of the server clock instead of `odas.clock.now`:
  - default date of the log form on the case page — `src/odas/zaak_view.py:154`
  - default date of the log form after a 422 — `src/odas/log_handlers.py:196`
  - `odas log` CLI default date — `src/odas/cli_log.py:40`
  - demo deadlines — `src/odas/cli_demo.py:56`, `src/odas/demo_seed.py:30`
  - `extracted_at` / `geschreven` stamps, UTC but outside the clock seam — `src/odas/index.py:26`
  - backup file name in server-local time — `src/odas/backup.py:62`
  - outbox file name — `src/odas/mail_transport.py:47`
  - migration backup folder name and fallback stamps — `src/odas/migrations/__init__.py:72`, `src/odas/migrations/migrate_text_to_zaak.py:93`, `src/odas/migrations/migrate_summaries_to_zaak.py:87`
  - (Acceptable: epoch or UTC for token age and DKIM — `src/odas/auth.py:66,85,99,114`, `src/odas/mailin_server.py:43`, `src/odas/intake_guard.py:62`, `src/odas/wetten.py:227`.)
- The overview puts `termijn_soort` only in a `title` attribute, so it is a hover fact. — contradicts "Nothing on this page is behind a hover" (`tests/test_overzicht.py` docstring); the test checks only `zaak-tip` — `src/odas/templates/fields/termijn.html:21`, `:23`
- `TermijnField.cell` returns `due · kind`, but the template macro `cell` always wins, so this code never runs. — dead code — `src/odas/fields/termijn.py:48`
- A grantee may tick or untick `opvolgen` on a case they hold. The route checks only `may_access`. — maybe intended, but untested and undocumented — `src/odas/routes_zaak_edit.py:34`
- A tick on a soort without a flag field (veenwacht `dossier`) returns 303 and writes nothing, silently. — untested — `src/odas/index_write.py:62`
- An SMTP `IN` sets the flag, but no mailin test checks it. A duplicate message (already filed) leaves the flag alone. — untested — `src/odas/mailin_store.py:173`, `src/odas/log_write.py:91`
- A back-dated `IN` entry (older than the newest `UIT`) still sets the flag. — the rule "whatever came before it" has no test — `src/odas/log_write.py:91`
- Past deadlines sort oldest first inside their group. No doc or test says which way. — unspecified — `src/odas/fields/termijn.py:34`
