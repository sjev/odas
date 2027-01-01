# Package doors

## Goal
The owner can read any caller without opening the package it calls, as with `http.get(url)`.

## Rules
1. A package has one job, and its name says which.
2. A package exports only what high-level use needs. `package.name(...)`, read aloud, says what happens.
3. An effect that must always happen sits behind the door. A caller never has to remember it.
4. A name does not hide a failure, or an effect outside the case: a mail that leaves is called `send`.

`ai` (5 exports), `wetten` (9) and `zaken.file_entry` already follow these rules. Copy them.

Review each change with [review_rules.md](review_rules.md) before the owner sees it.

## Approach
1. **Done.** `zaken.file_entry` is the one door for a new log entry.
2. **Done.** `backup`, `notices` and `textfile` are packages.
3. **Next. Finish `zaken`:** change and delete write their own audit line. `zaken.write` gets a name that says "audit".
4. **Close `access`:** login becomes two calls, start and finish. First write the callback test from `backlog.md`.
5. **`config` last:** it holds settings, field kinds, migrations and the clock. Propose a split then; do not start it.

One package per commit. Existing specs stay unchanged and green.

## Structure
```
src/odas/            layers, top down
  cli/
  web/
  notices/           NEW  Mail to colleagues: mentions and the daily digest
  mail/ wetten/ ai/       mail keeps the mail of a case, and the autoreply
  backup/            NEW  An encrypted zip of the data dir (same layer as mail)
  access/
  zaken/             A case: find, read, change, file an entry, delete
  config/
  textfile/          NEW  Read and write a text file with frontmatter
```

## Out of scope
Splitting `web`, new features, the disk layout, B2 and B3.

## Hand-over (2027-01-01)

Steps 1 and 2 are committed on the branch `refactor/package-doors`. They are not pushed or merged. `inv ci` is green: 1025 passed, 2 xfailed (B2, B3).

**Start here:** step 3.

**How the owner wants to work**
- "Who decides" in [review_rules.md](review_rules.md) says what goes to the owner. The owner accepted it for step 2. Ask before you use it for step 3.
- A fix of a fault is its own commit, with a test that fails on the old code.

**Facts for step 3**
- `handle_log_edit` in `web/log/log_handlers.py` breaks the review rules: 11 parameters, 90 lines, three levels deep. Give it the form of `log_create` in `routes_log.py`.
- It can still mail an entry before it checks a required field. Call the check before the send, as `send_and_file` does.
- Then divide `log_handlers.py` by job: `log_send.py` for the send, `log_edit.py` for the edit. The review proposed this. The owner accepted the proposals in general, so show the result.
- `zaak_delete` writes its audit line before the move, so the line travels with the folder. `log_delete` writes it after. Keep both orders.
- `audit.write` also stamps `gewijzigd` in `index.md`. Its new name or docstring must say so.
- Never drop a key a person typed. `zaken.declared` is only for a writer that fills in fixed keys.

**Working rules**
- `tests/arch/` enforces the layers and fails on an export without an outside caller. Do not add to `KNOWN`.
- Report the exports per package before and after. Now: `zaken` 54, `backup` 5, `textfile` 5, `config` 49, `mail` 20, `notices` 11, `access` 34, `web` 1. The count is a signal; the owner's reading is the test.
- Do not hide many options behind one function to lower the count.
- Delete this file and `review_rules.md` in the commit that ships the last step. Ask the owner first if the review rules must move to `CLAUDE.md`.
