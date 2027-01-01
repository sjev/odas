# Backlog

- **Serious:** some subjects make a case unreadable: a control character, `=`, `<<`, or a date that does not exist, as in `2026-02-30`.
  The case page then gives a 500. A received mail can bring such a subject: `Subject: =?utf-8?q?a=07b?=`. The entry is then on disk
  without an audit line, and the next mail to that case fails too.
  Cause: `_needs_quote` in `src/odas/zaken/schema.py` does not quote such a value. `2026-02-30` raises `ValueError`, not `YAMLError`.
  Quotes alone are not enough: `ensure_ascii=False` leaves `\x7f` and `\x85` raw.
- A typed value changes when YAML reads it as another type: `no` becomes `False`, `1.10` becomes `1.1`, `010` becomes `8`, `null` becomes empty.
  Cause: `_needs_quote` in `src/odas/zaken/schema.py` does not quote these words. `_dump_field` never quotes an item of a `multi` field.
- B2: the days left to a deadline count from the machine date, not the org clock.
  Spec: `tests/spec/test_case_page.py`. Cause: `date.today()` in `src/odas/config/fields/termijn.py:30`.
  The same call fills the default log date in `src/odas/web/zaken/zaak_view.py:158` and `src/odas/web/log/routes_log.py:40`.
- B3: a reply keeps the line that names the quoted sender when that name follows `schreef`.
  Dutch Gmail writes `Op vr 31 jul 2026 om 10:00 schreef Naam <adres>:`.
  Spec: `tests/spec/test_inbound_mail.py`. Cause: `ATTRIBUTION` in `src/odas/mail/quotes.py:21`.
- A page address with a character outside latin-1 gives a 500 at the login: `/login?next=/zaken/€`.
  Cause: `start_login` in `src/odas/access/login.py` puts the address in a cookie without percent-encoding.
  Near it, `src/odas/access/middleware.py:123` puts the path in `?next=` unencoded. An `&` then cuts the address.
- The login accepts an ID token that is past its end time. The risk is small: the token comes straight from pocket-id.
  Cause: `verify_id_token` in `src/odas/access/oidc.py` checks the issuer and the audience, not `exp`.
- The container output holds every `/inzien-` token. uvicorn's request log is on by default and prints the full path.
  Cause: `uvicorn.run` in `src/odas/web/core/server.py:23`. Whoever reads `docker logs` can open those cases. Mask the token.
- A visitor can type the address of a colleague as the name of a reaction. The audit line then names that colleague as the actor.
  Cause: `reply_submit` in `src/odas/web/public/routes_inzien.py` passes the typed name as `by`. Mark a name from outside in the trail.
- A mention mail blocks the server while it leaves. A slow mail relay then stops each page for everyone.
  Cause: `log_create` and `log_edit_submit` in `src/odas/web/log/routes_log.py` call `notices.send_mentions` on the event loop. Use `run_in_threadpool`.
- No warning shows when a mention mail fails for a person without a name in pocket-id.
  Cause: `send_mentions` in `src/odas/notices/mention.py` returns an empty name. Return the address.
- An entry address that ends in `.md` fails. The delete gives a 500. The edit form and a save give a 404.
  A send from such an address mails first and then gives a 404, so the mail is not in the log.
  Cause: `find_entry` in `src/odas/zaken/zaak.py` removes the suffix; `entry_path` in `src/odas/zaken/log_write.py` does not.
  Fix: pass the `LogEntry` to the writers, or answer 404 everywhere. The app itself makes no such address.
- The note that an intake confirmation did not leave changes the indiening without an audit line (invariant 5).
  Cause: `_note` in `src/odas/web/public/routes_intake.py` calls `zaken.append_line_unaudited`.
  Fix: an audited `zaken.append_line`, which can also replace the separate line for a confirmation that left.
- The entry editor loses a typed direction when it refuses a save. It shows the direction on disk again.
  Cause: `page_context` in `src/odas/web/log/log_edit.py`.
- `zaken.write_index` leaves no audit line, and its name does not say so. Only the demo data uses it outside `zaken`.
  Cause: `src/odas/cli/demo_seed_cases.py:21`. Fix: let the demo use an audited writer, and take the name out of the exports.
- Daily digest: clear the old follow-up flags. Each passed flag repeats in the mail every day.
- Later: a `behandelaar` outside the team gets access through that field. This needs an address: names in pocket-id are not unique.
