# Backlog

- B2: the days left to a deadline count from the machine date, not the org clock.
  Spec: `tests/spec/test_case_page.py`. Cause: `date.today()` in `src/odas/config/fields/termijn.py:30`.
  The same call fills the default log date in `src/odas/web/zaken/zaak_view.py:158` and `src/odas/web/log/routes_log.py:40`.
- B3: a reply keeps the line that names the quoted sender when that name follows `schreef`.
  Dutch Gmail writes `Op vr 31 jul 2026 om 10:00 schreef Naam <adres>:`.
  Spec: `tests/spec/test_inbound_mail.py`. Cause: `ATTRIBUTION` in `src/odas/mail/quotes.py:21`.
- No test covers the OIDC login callback in `src/odas/web/core/routes_auth.py`. `ODAS_TEST_MODE` skips it.
  It calls 15 `access` names, one per protocol step. Add a test with a fake pocket-id before merging them into a few calls.
- The container output holds every `/inzien-` token. uvicorn's request log is on by default and prints the full path.
  Cause: `uvicorn.run` in `src/odas/web/core/server.py:23`. Whoever reads `docker logs` can open those cases. Mask the token.
- A visitor can type the address of a colleague as the name of a reaction. The audit line then names that colleague as the actor.
  Cause: `reply_submit` in `src/odas/web/public/routes_inzien.py` passes the typed name as `by`. Mark a name from outside in the trail.
- Daily digest: clear the old follow-up flags. Each passed flag repeats in the mail every day.
- Later: a `behandelaar` outside the team gets access through that field. This needs an address: names in pocket-id are not unique.
