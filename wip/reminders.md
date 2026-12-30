# Reminders

## Goal
The person who must act on a case gets a daily mail until they act. The behaviour is in `FLOWS.md`, flow 15.

## Hand-over (2026-12-30)

**State:** no app code and no specs are written. Branch `feat/reminders`.

**Owner decisions**
- Reminders only. The access model does not change.
- `opvolgen` and `status` are independent. A passed flag on an `afgerond` case counts.
- A passed flag repeats in every daily mail until someone clears or moves it. A new `IN` shows once.
- All mails have one layout. A `behandelaar` gets own cases, a coordinator all cases.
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

**Cron:** the jobs on the server are in the `stek` repo, `bootstrap/bootstrap.py`.

**Before launch:** clear old flags. Each passed flag starts a daily mail on day one.

**Later, not in this change:** a `behandelaar` outside the team who gets access through that field.
Names are not kept unique in pocket-id, so access needs an address, not a name.
