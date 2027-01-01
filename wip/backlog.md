# Backlog

- **Serious:** a subject with `---` can make a case unreadable. `RE: deel 1 --- deel 2` gives a 500 on the case page.
  Without a colon, as in `deel 1 --- deel 2`, the subject is cut and the fields below it land in the text.
  The entry then has no lock, so the same mail can go out twice. A received mail can cause this too:
  the entry is on disk, but it has no audit line, and the next mail to that case probably fails. Cause: `parse` in `src/odas/textfile/textfile.py` splits on `---` anywhere, not on a line of its own.
- **Security:** a login link can lead to another site. `/login?next=////evil.example.org` opens that site after a real login.
  Cause: `_own_page` in `src/odas/access/login.py` accepts a path that starts with `//`. Refuse it, and add the case to
  `test_a_login_never_leads_to_another_site`. Also, `/login?next=//[` gives a 500: `urlsplit` raises there.
- B2: the days left to a deadline count from the machine date, not the org clock.
  Spec: `tests/spec/test_case_page.py`. Cause: `date.today()` in `src/odas/config/fields/termijn.py:30`.
  The same call fills the default log date in `src/odas/web/zaken/zaak_view.py:158` and `src/odas/web/log/routes_log.py:40`.
- B3: a reply keeps the line that names the quoted sender when that name follows `schreef`.
  Dutch Gmail writes `Op vr 31 jul 2026 om 10:00 schreef Naam <adres>:`.
  Spec: `tests/spec/test_inbound_mail.py`. Cause: `ATTRIBUTION` in `src/odas/mail/quotes.py:21`.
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
