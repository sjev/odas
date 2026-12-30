# Reminders

## Goal
The person who must act on a case gets a daily mail until they act. The behaviour is in `FLOWS.md`, flow 15.

## Plan (approved 2026-12-30)

### Approach
1. **Start:** a new verb `odas digest`. Host cron runs it in the container. It exits with 1 when a mail or the directory fails.
2. **Dry run:** `odas digest --dry-run` prints each mail and its recipients. It sends and records nothing.
3. **Links:** the host comes from `oidc.redirect_uri`. No new setting. Empty: refuse to run.
4. **New `IN`:** each `IN` entry on disk that `.app/logs/digest.log` does not name for that kind of mail. `sync.sh` skips `logs/`, so an old laptop copy cannot overwrite it.
5. **People:** the `behandelaar` name becomes a handle, and `mention.resolve` finds it in the team. Coordinators use the same function.
6. **Admin page:** one text field with the `@` list, saved to `.app/digest.md`. A handle that no longer resolves shows a warning there.
7. **Text:** plain text, fixed in the code, in Dutch. No template in `config.yaml`.

### Structure
```
src/odas/
  mail/digest.py              collects the items per recipient, writes the text, sends (new)
  mail/digest_log.py          reads and appends .app/logs/digest.log (new)
  mail/coordinators.py        reads, checks and saves .app/digest.md (new)
  cli/cli_digest.py           the verb `digest` (new)
  cli/cli.py                  registers the verb
  config/config.py            Config.coordinators_file
  web/team/routes_admin.py    saves the coordinators; serves the team list for `@`
  templates/admin.html        the "Herinneringen" block
  builtin/handleiding.md      what the mail holds and how to stop it
```

- `DigestLine(ref: str, titel: str, behandelaar: str, link: str)`
- `PassedFlag(DigestLine)` adds `days: int | None`; `NewMessage(DigestLine)` adds `entry: str, van: str, datum: str, is_new_case: bool`
- `Digest(kind: Literal["behandelaar", "coordinator"], to: list[str], passed: list[PassedFlag], new: list[NewMessage])`
- `collect(people: list[User]) -> list[Digest]`; `send_all(digests: list[Digest]) -> list[str]` returns the addresses that failed
- `POST /admin/herinneringen`, `GET /admin/teamleden`

Specs, in `tests/spec/test_digest.py`:
- A `behandelaar` gets own cases only: passed flags with the days, then new `IN`.
- A coordinator gets all cases, also one without a `behandelaar` and a new case.
- A passed flag comes back the next day; a new `IN` does not. A cleared flag stops the mail.
- A second run on one day sends nothing. After a failed mail it sends only that one.
- The first run mails no existing `IN`.
- The Admin page refuses an unknown name and a person outside the team.

### Out of scope
The access model, upcoming dates, HTML mail, an on/off switch per person, the cron job in `stek`.

### Risks
- A run on a laptop copy with mail credentials mails real people. Use `--dry-run` there.

## Hand-over (2026-12-30)

**State:** no app code and no specs are written. Branch `feat/reminders`, not pushed. No open questions.
**Next:** write `tests/spec/test_digest.py` from the list above, then implement to green.

**Owner decisions**
- Reminders only. The access model does not change.
- `opvolgen` and `status` are independent. A passed flag on an `afgerond` case counts.
- A passed flag repeats in every daily mail until someone clears or moves it. A new `IN` shows once.
- All mails have one layout. A `behandelaar` gets own cases, a coordinator all cases.
- "New ones" for a coordinator means new cases. The `indiening` entry shows them; there is no third section.
- Coordinators also get their mail daily while a passed flag exists.
- A coordinator must be in the team. The Admin page picks coordinators with the mention mechanism.
- The `behandelaar` is found by full name with the check of mentions: one match, or no mail. No migration.

**Found in the code**

| Where | Fact |
|---|---|
| `src/odas/zaken/zaak.py:141` | `Zaak.behandelaar` finds the field by type. The value is the full name. |
| `src/odas/web/zaken/zaak_view.py:49` | The picker holds only the team. |
| `src/odas/mail/mention.py` | `handles_in`, `resolve` and `refusal` fit the coordinator list. |
| `src/odas/mail/autoreply.py` | The pattern for a setting that the Admin page writes to `.app/`. |
| `src/odas/zaken/audit.py`, `write` | Each audit line stamps `gewijzigd`. This is why the digest has its own log. |
| `src/odas/zaken/log_write.py` | `aangemaakt` of a mail entry is the time of the message, not of filing. Do not use it to find a new `IN`. |
| `src/odas/web/log/log_mention.py`, `tell` | Links come from the request. A cron job has none. |
| `src/odas/web/log/log_mention.py`, `people_list` | The JSON that `initMention(textarea, url)` in `static/mention.js` reads. The Admin list needs the same keys. |
| `src/odas/zaken/zaak_create.py:69` | The public form writes the `indiening` entry. The slug in its name is the only mark of a new case. |
| `src/odas/zaken/zaak.py`, `list_all` | An unreadable case comes back with `error` set and no log. Skip it with a warning. |
| `src/odas/zaken/log_write.py:201` | A new direction renames an entry. A `LOG` changed to `IN` so counts as new. |
| `src/odas/zaken/__init__.py` | It exports a function `digest` (a file hash). Do not confuse the names. |
| `src/odas/cli/cli.py`, `mailin` | The pattern for a verb: `setup_logging("mail")`, then `config.ensure()`. |
| `src/odas/cli/cli_config.py:137` | An empty `smtp.host` sends nothing and raises nothing. The verb must check it, or it records mail that never went. |

**Found in the tests**

| Where | Fact |
|---|---|
| `tests/spec/harness.py`, `read_files` | `changed_files()` skips `.app/logs/`. Assert `digest.log` separately. |
| `tests/spec/harness.py`, `datadir` | It freezes the clock once. A next-day spec must move it with the same two `setattr` lines. |
| `tests/data/veenwacht` | The dir to use. Four cases have a passed flag. Only `zk-93810` has a `behandelaar`: Marieke de Ruiter, `afgerond`. |
| `tests/conftest.py`, `set_load_users` | Gives the directory real names. The default `fake_users` has no Marieke. |

**Done when:** `inv ci` is green, `inv surface` is run, and `handleiding.md` describes the mail.
Two texts there change: "Formulier en inzienlink" (ODAS sends no notice) and "Admin".
Remove "(planned)" and "Not built" from `FLOWS.md`: the actor table, flow 8 and flow 15.
The owner asks for each commit.

**Cron:** the jobs on the server are in the `stek` repo, `bootstrap/bootstrap.py`.

**Before launch:** clear old flags. Each passed flag starts a daily mail on day one.

**Later, not in this change:** a `behandelaar` outside the team who gets access through that field.
Names are not kept unique in pocket-id, so access needs an address, not a name.
