# Backlog

Most important first. `B<n>` is the number of a failing spec.

## Must

A case breaks, holds false data, or opens to the wrong person. The user cannot prevent it.

- **A received mail is refused when the organisation requires a log field of its own.** The mail cannot fill that field.
  The sender gets an error, and the case shows nothing.
  Cause: `file_message` in `src/odas/mail/mailin_store.py` calls `zaken.file_entry`. Use `file_entry_unchecked`, as a public reaction does.
- **The audit trail can name a colleague for the act of a visitor.** A visitor types the address of a colleague as the name of a reaction.
  Cause: `reply_submit` in `src/odas/web/public/routes_inzien.py` passes the typed name as `by`. Mark a name from outside in the trail.
- **The container output holds every `/inzien-` token.** Whoever reads `docker logs` can open those cases.
  Cause: `uvicorn.run` in `src/odas/web/core/server.py:23`. Its request log is on by default and prints the full path. Mask the token.

## Should

The app gives a wrong or missing result in normal use, but the case stays correct or the user can see the fault.

- **A mention mail blocks the server while it leaves.** A slow mail relay then stops each page for everyone.
  Cause: `log_create` and `log_edit_submit` in `src/odas/web/log/routes_log.py` call `notices.send_mentions` on the event loop. Use `run_in_threadpool`.
- **No warning shows when a mention mail fails** for a person without a name in pocket-id.
  Cause: `send_mentions` in `src/odas/notices/mention.py` returns an empty name. Return the address.
- **The entry editor loses the typed direction when it refuses a save.** It shows the direction on disk again.
  Cause: `refused` in `src/odas/web/log/log_edit.py` does not copy the typed direction.
- **A restored draft of a `UIT` entry hides Aan and Cc.** Select `LOG` and then `UIT` to show them.
  Cause: `attach` in `src/odas/static/drafts.js` fires only `input`. The fields in `src/odas/static/log_form.js` wait for `change`.
  Found in the code, not yet reproduced in a browser. Do not fire `change` on the form: it adds the closing line again.
- **B2: the days left to a deadline count from the machine date,** not the org clock.
  Spec: `tests/spec/test_case_page.py`. Cause: `date.today()` in `src/odas/fields/termijn.py:33`.
  The same call fills the default log date in `src/odas/web/zaken/zaak_view.py:158` and `src/odas/web/log/routes_log.py:40`.
- **B3: a reply keeps the line that names the quoted sender** when that name follows `schreef`.
  Dutch Gmail writes `Op vr 31 jul 2026 om 10:00 schreef Naam <adres>:`.
  Spec: `tests/spec/test_inbound_mail.py`. Cause: `ATTRIBUTION` in `src/odas/mail/quotes.py:21`.
- **A deadline takes text that is not a date,** such as `morgen`. No page then counts down to it.
  Cause: `TermijnField.check` in `src/odas/fields/termijn.py` refuses only a `JJJJ-MM-DD` day that does not exist.
- **The daily digest repeats each passed follow-up flag every day.** Clear the old flags.
- **The web or the mail container can serve an old config until a restart,** when both start together on an old data dir.
  Cause: `ensure` in `src/odas/migrations/dataversion.py` keeps the cached config when the other container did the migration.
  Fix: call `get_config.cache_clear()` on each path of `ensure` that serves the data dir.

## Could

Rare, small, or a later wish.

- **The Testmail form cannot send without a mail template.** The spec waits for approval by the owner:
  "A team member can always send a test mail from the Admin page when a mail server is set; without a template, ODAS sends a short fixed test text."
  Cause: `send_testmail` in `src/odas/web/team/routes_admin.py` needs a template. `odas mail` already has a fixed text.
- **A page address with a character outside latin-1 gives a 500 at the login:** `/login?next=/zaken/€`.
  Cause: `start_login` in `src/odas/access/login.py` puts the address in a cookie without percent-encoding.
  Near it, `src/odas/access/middleware.py:123` puts the path in `?next=` unencoded. An `&` then cuts the address.
- **The login accepts an ID token that is past its end time.** The risk is small: the token comes straight from pocket-id.
  Cause: `verify_id_token` in `src/odas/access/oidc.py` checks the issuer and the audience, not `exp`.
- **`zaken.write_index` leaves no audit line, and its name does not say so.** Only the demo data uses it outside `zaken`.
  Cause: `src/odas/cli/demo_seed_cases.py:21`. Fix: let the demo use an audited writer, and take the name out of the exports.
- **A `behandelaar` outside the team gets access through that field.** This needs an address: names in pocket-id are not unique.
- **A hand edit of `index.md` and a new mail in the same case stop a push.** Each app write sets `gewijzigd:` in that file.
  Cause: `local_changes` in `src/odas/sync/changes.py` compares whole files. Merge that one field only if this occurs often.
- **An app write in the seconds between the check and the transfer of a push is replaced.** `.backups/` on the server keeps it.
  Cause: `push` in `src/odas/sync/push.py` sends with `rsync`, without a lock.
- **`odas data status` can show a change that nobody made,** when the server writes a file during a pull and again later.
  Nothing is lost; `pull --force` solves it. Cause: `pull` in `src/odas/sync/pull.py` stores the hash from before the transfer.
