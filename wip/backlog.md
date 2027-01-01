# Backlog

Most important first. `B<n>` is the number of a failing spec.

## Must

A case breaks, holds false data, or opens to the wrong person. The user cannot prevent it.

- **Some subjects make a case unreadable.** They are a control character, `=`, `<<`, or a date that does not exist, as in `2026-02-30`.
  The case page then gives a 500. A received mail can bring such a subject: `Subject: =?utf-8?q?a=07b?=`. The entry is then on disk
  without an audit line, and the next mail to that case fails too.
  Cause: `_needs_quote` in `src/odas/zaken/schema.py` does not quote such a value. `2026-02-30` raises `ValueError`, not `YAMLError`.
  Quotes alone are not enough: `ensure_ascii=False` leaves `\x7f` and `\x85` raw.
- **A typed value changes when YAML reads it as another type.** `no` becomes `False`, `1.10` becomes `1.1`, `010` becomes `8`, `null` becomes empty.
  Cause: `_needs_quote` in `src/odas/zaken/schema.py` does not quote these words. `_dump_field` never quotes an item of a `multi` field.
  Fix it together with the item above.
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
- **The entry editor loses typed values when it refuses a save.** Cause: `refused` in `src/odas/web/log/log_edit.py`.
  - For a value that the file cannot hold, it shows the raw file text in the text box. The other boxes are then empty,
    and a second save stores that raw text. It reads the typed fields back with `parse_or_raw`. Give the template the typed fields.
  - It shows the direction on disk again, because it does not copy the typed direction.
- **B2: the days left to a deadline count from the machine date,** not the org clock.
  Spec: `tests/spec/test_case_page.py`. Cause: `date.today()` in `src/odas/fields/termijn.py:30`.
  The same call fills the default log date in `src/odas/web/zaken/zaak_view.py:158` and `src/odas/web/log/routes_log.py:40`.
- **B3: a reply keeps the line that names the quoted sender** when that name follows `schreef`.
  Dutch Gmail writes `Op vr 31 jul 2026 om 10:00 schreef Naam <adres>:`.
  Spec: `tests/spec/test_inbound_mail.py`. Cause: `ATTRIBUTION` in `src/odas/mail/quotes.py:21`.
- **The daily digest repeats each passed follow-up flag every day.** Clear the old flags.
- **The web or the mail container can serve an old config until a restart,** when both start together on an old data dir.
  Cause: `ensure` in `src/odas/migrations/dataversion.py` keeps the cached config when the other container did the migration.
  Fix: call `get_config.cache_clear()` on each path of `ensure` that serves the data dir.

## Could

Rare, small, or a later wish.

- **A page address with a character outside latin-1 gives a 500 at the login:** `/login?next=/zaken/€`.
  Cause: `start_login` in `src/odas/access/login.py` puts the address in a cookie without percent-encoding.
  Near it, `src/odas/access/middleware.py:123` puts the path in `?next=` unencoded. An `&` then cuts the address.
- **The login accepts an ID token that is past its end time.** The risk is small: the token comes straight from pocket-id.
  Cause: `verify_id_token` in `src/odas/access/oidc.py` checks the issuer and the audience, not `exp`.
- **`zaken.write_index` leaves no audit line, and its name does not say so.** Only the demo data uses it outside `zaken`.
  Cause: `src/odas/cli/demo_seed_cases.py:21`. Fix: let the demo use an audited writer, and take the name out of the exports.
- **A `behandelaar` outside the team gets access through that field.** This needs an address: names in pocket-id are not unique.
