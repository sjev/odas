# Package doors

## Goal
The owner can read any caller without opening the package it calls, as with `http.get(url)`.

## Rules
1. A package has one job, and its name says which.
2. A package exports only what high-level use needs. `package.name(...)`, read aloud, says what happens.
3. An effect that must always happen sits behind the door. A caller never has to remember it.
4. A name does not hide a failure, or an effect outside the case: a mail that leaves is called `send`.

Copy the form of `backup`, `textfile`, `ai`, `wetten` and `zaken.file_entry`.

## Hand-over (2027-01-01)

Steps 1 to 5 are committed on the branch `refactor/package-doors`. They are not pushed or merged.
`inv ci` is green: 1047 passed, 2 xfailed (B2, B3).

**Next: the owner answers the final report.** Do not start the split of `config` before that.
[review_rules.md](review_rules.md) gives the conditions: a separate review agent, who decides what, and when to commit.

A question for the owner does not stop the work. Keep the present behaviour, note the question for the final report, and continue.
Stop only after 3 failed attempts at the same problem, or when every next step needs the owner.

## Steps

1. **Done.** `zaken.file_entry` is the one door for a new log entry.
2. **Done.** `backup`, `notices` and `textfile` are packages.
3. **Done.** `zaken` is finished. One commit for each part:
   1. **Done.** Delete writes its own audit line: `zaken.trash_zaak`, `zaken.trash_entry`.
   2. **Done.** Fixed: an edit checks its fields before the mail leaves.
   3. **Done.** Change writes its own audit line: `zaken.change_entry`. The edit has the form of `log_create`.
   4. **Done.** `log_send.py` holds the send, `log_edit.py` the entry editor.
   5. **Done.** `zaken.write` is now `zaken.add_audit_line`, for events that change no entry.
4. **Done.** `access` is closed. `tests/test_login.py` covers the callback. Login is two calls: `access.start_login` and `access.finish_login`.
5. **Proposal written, below.** The owner decides on the split of `config`.

Each step is done when its callers pass the review rules, `inv ci` is green, and this file is up to date.

## Proposal: divide `config`

| Package | Job | Exports | Layer |
|---|---|---|---|
| `fields` | The kinds of field a case can have. | 15 | beside `textfile` |
| `config` | What the organisation declares, and where things are on disk. | 27 | above `fields` |
| `clock` | The time of the organisation: `clock.now()`, `clock.local()`, `clock.stamp()`. | 3 | above `config` |
| `migrations` | Bring an old data dir to the present layout. | 4 | above `config` |

Today `config` has 49 exports. Two knots to undo first: `startup_banner` in `config/logging.py` reads `DATA_VERSION`,
and `dataversion.py` uses `configload.resolve`, which is not an export.

## Facts
- Never drop a key a person typed. `zaken.declared` is only for a writer that fills in fixed keys.

## Working rules
- A fix of a fault is its own commit, with a test that fails on the old code.
- One package or part per commit. A spec keeps its scenarios and assertions.
- `tests/arch/` enforces the layers and fails on an export without an outside caller. Do not add to `KNOWN`.
- Report the exports per package before and after. Now: `zaken` 57, `config` 49, `access` 23, `mail` 18, `notices` 11, `wetten` 9, `ai` 5, `backup` 5, `textfile` 5, `web` 1. The count is a signal; the review is the test.
- Do not hide many options behind one function to lower the count.
- Put a fault in old code in `backlog.md`, with its cause. Do not fix it here.

**Out of scope:** a split of `web`, new features, the disk layout, B2, B3 and the other faults in the backlog.

## Final report
After step 5, give the owner one report:
- the packages and the export counts;
- each difference in behaviour, and each fault that is new in the backlog;
- the open questions, each with a recommendation. Include the split of `config`, and whether the review rules must move to `CLAUDE.md`.

Keep this file and `review_rules.md` until the owner answers. Then delete both.
