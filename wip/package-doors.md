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
2. **Next. Move misfits:** the back-up, the notices to colleagues and the text-file helpers each get a package.
3. **Finish `zaken`:** change and delete write their own audit line. `zaken.write` gets a name that says "audit".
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

Step 1 is committed on the branch `refactor/package-doors`. It is not pushed or merged. `inv ci` is green: 1022 passed, 2 xfailed (B2, B3).

**Start here:** step 2. The owner approved the three packages `notices`, `backup` and `textfile`, and their lines in `tools/structure.yaml`. Make one commit per package.

**How the owner wants to work**
- An agent reviews first, by `review_rules.md`, and fixes what the rules cover.
- The owner then gets one item at a time: a link, the code before and after, and a recommendation. The answer is "ok" or "not ok".
- The owner approves a commit. A fix of a fault is its own commit, with a test that fails on the old code.

**Facts for step 2**
- `zaken.run`, `start`, `delete`, `find_backup`, `list_backups` and `RUNNING` are the back-up. `backup.py` imports only `config`; only `routes_admin.py` calls it.
- `mention.py`, `digest.py`, `digest_settings.py` and `digest.html` become `notices`. They import `mail`; no other module in `mail` imports them, so there is no cycle.
- `parse`, `parse_or_raw`, `frontmatter` and `write_text_atomic` need no `config`. `dump`, `validate`, `declared` and `undeclared` use `Field`, so they stay in `zaken`.

**Facts for step 3**
- `handle_log_edit` in `web/log/log_handlers.py` breaks the review rules: 11 parameters, 88 lines, three levels deep. Give it the form of `log_create` in `routes_log.py`.
- It can still mail an entry before it checks a required field. Call the check before the send, as `send_and_file` does.
- Then divide `log_handlers.py` by job: `log_send.py` for the send, `log_edit.py` for the edit. The review proposed this. The owner accepted the proposals in general, so show the result.
- `zaak_delete` writes its audit line before the move, so the line travels with the folder. `log_delete` writes it after. Keep both orders.
- `audit.write` also stamps `gewijzigd` in `index.md`. Its new name or docstring must say so.
- Never drop a key a person typed. `zaken.declared` is only for a writer that fills in fixed keys.

**Working rules**
- `tests/arch/` enforces the layers and fails on an export without an outside caller. Do not add to `KNOWN`.
- Report the exports per package before and after. Now: `zaken` 64, `config` 49, `mail` 34, `access` 34, `web` 1. The count is a signal; the owner's reading is the test.
- Do not hide many options behind one function to lower the count.
- Delete this file and `review_rules.md` in the commit that ships the last step. Ask the owner first if the review rules must move to `CLAUDE.md`.
