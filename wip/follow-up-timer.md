# Follow-up date

## Goal
`opvolgen` holds a due date instead of `ja`, so the team sees when a case needs action.

## Approach
1. **Storage:** the date stays in the case frontmatter: `opvolgen: 2026-08-04`. Empty means no flag. Invariants 1 and 2 rule out `.app/`.
2. **States:** derived on each render, never stored. `upcoming` is before the date. `passed` starts on the date itself. Both use the org clock (`config.now()`), which avoids B2. An unreadable value, such as a late `ja`, counts as `passed`.
3. **Default period:** `days` on the flag field in `.app/config.yaml`: `opvolgen: {type: flag, days: 3}`. Left out, it is 1: the next day. Calendar days. A change needs a restart, as for all config, and does not move existing dates.
4. **Set by hand:** a click on the flag opens a dialog with the default date filled in. The same dialog changes or clears the date.
5. **Set by an `IN`:** the earlier of the existing date and today plus `days`. The flag is `upcoming` until that date; new mail gets no extra mark.
6. **Case list:** `passed` is a red flag, `upcoming` a muted one. Both show the date. The Opvolgen header sorts the earliest date first, cases without a flag last.
7. **Migration 13 → 14:** each `opvolgen: ja` becomes the day after the flag was set. The day it was set is the last `Opvolgen gewijzigd: — → ja` line in `audit.log`, else the newest `IN`, else today. The release is a minor bump.

## Structure
```
src/odas/
  config/fields/flag.py                      a date with a default period; was a bool
  config/migrations/migrate_flag_to_date.py  layout 13 → 14 (new)
  config/dataversion.py                      DATA_VERSION = 14
  zaken/zaak.py                              reads the follow-up for the templates
  zaken/index_write.py                       writes the date and the audit line
  zaken/log_write.py                         an IN asks for the default date
  web/zaken/routes_zaak_edit.py              the flag form posts a date
  web/zaken/overview.py                      sort on date
  templates/fields/flag.html, _table.html    dialog; two styles (with style.css)
  builtin/                                   version: 14, `days: 1` in generic.yaml, handleiding.md
```

- `FlagField.days: int = 1`
- `FollowUp(due: date | None, passed: bool)`; `Zaak.follow_up -> FollowUp | None` replaces `Zaak.flagged`
- `set_flag(folder: Path, due: date | None, by: str) -> None`
- `POST /zaken/{zaak_id}/flag` takes `datum`; empty clears

Specs:
- Changed: every spec that asserts `flagged` or `— → ja` now asserts the date.
- New: a person picks a date, changes it, and clears it.
- New: a flag is upcoming the day before its date and passed on the date.
- New: an `IN` sets the date with the `days` of its case type.
- New: an `IN` moves a later date forward and leaves an earlier date alone.

## Out of scope
Mail reminders, working days, the period on the Admin page, a reason text with the flag, and the B2 fix for `termijn`.

## Risks
- A saved search for `opvolgen:ja` finds nothing after the migration.
- An org tool that reads `opvolgen: ja` breaks. No tool under `~/projects` does; the VPS is not checked.
- After the migration the old app refuses the data dir. To go back, restore `.backups/<timestamp>/` as well as the old image.

## Hand-over (2026-12-25)
**State:** implemented on `feat/follow-up-date`, not committed. The sections below describe the code before the change.

**Owner decisions**
- An `IN` sets `min(existing date, today + days)`.
- An `IN` only sets the flag. New mail gets no extra mark, so a new flag is `upcoming`.
- The default period stays in `config.yaml`. No Admin setting for now. Without `days` it is 1, the next day (2026-12-25).
- The owner did not comment on the spec list above.

**Found in the code**

| Where | Fact |
|---|---|
| `src/odas/config/fields/flag.py` | `FlagField` extends `BoolField`, whose `check` accepts only `ja` or empty. `DateField` in `basic.py` has no date check. |
| `src/odas/config/clock.py` | It imports `appconfig`, which loads the fields. Compute `passed` in `zaak.py`, not in `flag.py`, to avoid an import cycle. |
| `tests/spec/harness.py:76` | The sandbox freezes `odas.config.now`. Call `config.now()`; `date.today()` ignores the frozen clock. |
| `src/odas/zaken/index_write.py:62` | `set_flag` skips validation on purpose: a message must land on a case with a fault. Keep that, also for an unreadable date. |
| `src/odas/zaken/log_write.py:82` | `_flag` is the one place where an `IN` sets the flag. |
| `src/odas/web/zaken/overview.py:46` | The flag sort gives every case group 0. Cases without a flag need group 1 to stay last in both directions. |
| `src/odas/templates/zaak.html:78` | The case page draws the flag through `field_detail`. The dialog needs the default date from there. |
| `src/odas/config/migrations/` | A step uses the stdlib only, has a dry run, is idempotent, and covers `zaken/` and `prullenbak/`. Add it to `STEPS` under 13. |
| `index.md` on disk | The line can end in a hint comment: `opvolgen: ja    # ja: actie nodig, …`. The step must match and replace the whole line. |
| `migrate_flag_unanswered.py` | It wrote no audit line, so flags from step 12 → 13 need the newest `IN` as their source. |

**Files with `opvolgen: {type: flag}`** (the migration leaves the declaration as it is and changes only `version:`): `builtin/generic.yaml`, `builtin/demo/config.yaml` (2), and the `.app/config.yaml` of `solo`, `vms` and `veenwacht` (2).
The three test data dirs also need `version: 14` and dates in place of `opvolgen: ja` (6 cases).

**Tests that assert the old value**
- Specs: `test_cases.py`, `test_intake.py`, `test_inbound_mail.py`, `test_mentions.py`.
- Other: `tests/test_opvolgen.py`, `tests/test_intake.py:388` and `:423`, `tests/test_overzicht_kolommen.py:187`.
- The `layout12` tests in `tests/test_migrate.py` test the old step. They stay as they are.

**Done when:** specs and code are green in `inv ci`, `handleiding.md:21` and `FLOWS.md` (flows 3 and 4) describe the date, and `inv surface` is run.
