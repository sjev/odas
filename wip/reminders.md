# Reminders

## Goal
The person who must act on a case gets a daily mail until they act. The behaviour is in `FLOWS.md`, flow 15.

## State (2026-12-30)

Released in v3.67.0. No cron job starts it yet.
**Next:** the owner adds the cron job in `stek`, and clears old flags.

**Owner decisions**
- Each person gets one mail a day. A `behandelaar` gets own cases, a coordinator all cases.
- `digest.behandelaars` in the config turns the mail to each `behandelaar` on. It is off by default, for a trial with only a coordinator.
- Only passed follow-up dates are in the mail. A list of new `IN` entries may become a separate function.
- No record of sent digests. A second run mails everyone again.
- The mail holds an HTML table, and plain text with the same rows.
- `opvolgen` and `status` are independent. A passed flag on an `afgerond` case counts.
- A case repeats in every daily mail until someone clears or moves its flag.
- A coordinator must be in the team. The Admin page picks coordinators with the mention mechanism.
- The `behandelaar` is found by full name: one match, or no mail. The mail shows the reason. No migration.
- Reminders only. The access model does not change.

**Structure**

| File | Job |
|---|---|
| `mail/digest.py`, `mail/digest.html` | collects the cases per person, writes and sends the mail |
| `mail/coordinators.py` | reads, checks and saves `.app/digest.md` |
| `cli/cli_digest.py` | the verb `odas digest`, with `--dry-run` |
| `scripts/show_mail.py` | opens an `.eml` in the browser, to inspect a mail |

**Risk:** a run on a laptop copy with mail credentials mails real people. Use `--dry-run` there.

**Found in the code**

| Where | Fact |
|---|---|
| `src/odas/zaken/zaak.py:141` | `Zaak.behandelaar` finds the field by type. The value is the full name. |
| `src/odas/web/zaken/zaak_view.py:49` | The picker holds only the team. |
| `src/odas/mail/mention.py` | `handles_in`, `resolve` and `refusal` fit the coordinator list. |
| `src/odas/mail/autoreply.py` | The pattern for a setting that the Admin page writes to `.app/`. |
| `src/odas/zaken/audit.py`, `write` | Each audit line stamps `gewijzigd`. This is why the digest writes nothing on the case. |
| `src/odas/web/log/log_mention.py`, `tell` | Links come from the request. A cron job has none. |
| `src/odas/web/log/log_mention.py`, `people_list` | The JSON that `initMention(textarea, url)` in `static/mention.js` reads. The Admin list needs the same keys. |
| `src/odas/zaken/zaak.py`, `list_all` | An unreadable case comes back with `error` set and no log. Skip it with a warning. |
| `src/odas/zaken/__init__.py` | It exports a function `digest` (a file hash). Do not confuse the names. |
| `src/odas/cli/cli.py`, `mailin` | The pattern for a verb: `setup_logging("mail")`, then `config.ensure()`. |

**Found in the tests**

| Where | Fact |
|---|---|
| `tests/spec/harness.py`, `datadir` | It freezes the clock once. A next-day spec must move it with the same two `setattr` lines. |
| `tests/data/veenwacht` | The dir to use. Four cases have a passed flag. Only `zk-93810` has a `behandelaar`: Marieke de Ruiter, `afgerond`. |
| `tests/conftest.py`, `set_load_users` | Gives the directory real names. The default `fake_users` has no Marieke. |

**Cron:** the jobs on the server are in the `stek` repo, `bootstrap/bootstrap.py`. Start it in the morning.

**Before launch:** clear old flags. Each passed flag starts a daily mail on day one.

**Later, not in this change:** a `behandelaar` outside the team who gets access through that field.
Names are not kept unique in pocket-id, so access needs an address, not a name.
