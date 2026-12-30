# Reminders

## Goal
Each case has one person who must act now, and that person gets a daily mail until they act.

The behaviour is in `FLOWS.md`: flow 3a (hand over a case) and flow 15 (daily digest). This file does not repeat it.

## Hand-over (2026-12-30)

**State:** no app code is written. Branch `feat/reminders`.

| File | State |
|---|---|
| `FLOWS.md`, `CLAUDE.md` (invariant 6, `behandelaar` term) | Committed. They describe planned behaviour. |
| `tests/spec/test_access.py`, `docs/spec.md` | Changed in the working tree, not committed. Do not discard them. |

Five new access specs. Four fail because the app lacks the behaviour. The one for a bare name passes and guards the current rule.
The full test suite did not run after these changes.

**Order:** build flow 3a first. The digest needs the address that it stores.

**Owner decisions**
- `opvolgen` and `status` are independent. A passed flag on an `afgerond` case counts.
- Anyone with an account can be `behandelaar`. That gives access to that case, also outside the team.
- A coordinator must be in the team. The Admin page picks coordinators with the mention mechanism.
- A passed flag repeats in every daily mail until someone clears or moves it.
- All mails have one layout: passed flags with the days passed, then new `IN`. Only the set of cases differs.

**Proposed, not approved.** Get an answer before you build flow 3a.
1. The field stores `Name <address>`, and only the address gives access. A name is not unique, and a person may be able to change it.
2. No migration. An older bare name stays valid and opens nothing.
3. A handover ends the access of the previous `behandelaar`, unless `toegang` or the team gives it. They land on the case list.
4. The `indiener` sees the name, never the address.
5. The rule belongs to the field type `user`, so it also covers a field such as `eigenaar`. No spec covers this yet.

**Assumed, not confirmed**
- "New ones" for a coordinator means new cases. The `indiening` entry of the public form shows them. A case made by hand shows only after its first `IN` or passed flag.
- The coordinators get their mail daily too, by the same rule as the `behandelaar`.

**Found in the code**

| Where | Fact |
|---|---|
| `src/odas/access/access.py:42` | `may_access` is the one access rule. It reads only the team and `toegang`. |
| `src/odas/web/zaken/zaak_view.py:49` | The picker holds only the team. |
| `src/odas/templates/fields/user.html` | An option is the bare name. With a new value format, an older name must stay selected, or a save clears it. |
| `src/odas/zaken/zaak.py:141` | `Zaak.behandelaar` finds the field by type. It returns the raw value. |
| `src/odas/web/zaken/edit_handlers.py:83` and `:108` | A save always goes to the case. After a handover that page can be a 404. |
| `src/odas/web/log/log_mention.py:34` and `:70` | The mention list takes `toegang` only. A `behandelaar` outside the team is not in it. |
| `src/odas/mail/mention.py` | `handles_in`, `resolve` and `refusal` fit the coordinator list. |
| `src/odas/mail/autoreply.py` | The pattern for a setting that the Admin page writes to `.app/`. |
| `src/odas/zaken/audit.py`, `write` | Each audit line stamps `gewijzigd`. This is why the digest has its own log. |
| `src/odas/zaken/log_write.py` | `aangemaakt` of a mail entry is the time of the message, not of filing. Do not use it to find a new `IN`. |
| `src/odas/web/log/log_mention.py`, `tell` | Links come from the request. A cron job has none, and the config has no public address. The digest plan must solve this. |

**Cron:** the jobs on the server are in the `stek` repo, `bootstrap/bootstrap.py`. Choose the days there, for example Monday to Friday.

**Before launch:** clear old flags. Each passed flag starts a daily mail on day one.

**Still to do**
1. Get answers on the proposals above.
2. Build flow 3a to green. Update `handleiding.md` ("Toegang en behandelaar") in the same diff.
3. Write a plan and specs for the digest. The owner approves both.
4. Build the digest. Update `handleiding.md` (the text that says ODAS sends no notice) and run `inv surface`.
5. Remove "(planned)" from `FLOWS.md` for each part that is built.
