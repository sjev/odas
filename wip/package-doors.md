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

Steps 1 and 2 are committed on the branch `refactor/package-doors`. They are not pushed or merged.
`inv ci` is green: 1025 passed, 2 xfailed (B2, B3).

**Start at step 3. Do steps 3, 4 and 5 without the owner.** The owner approved this on 2027-01-01.
[review_rules.md](review_rules.md) gives the conditions: a separate review agent, who decides what, and when to commit.

A question for the owner does not stop the work. Keep the present behaviour, note the question for the final report, and continue.
Stop only after 3 failed attempts at the same problem, or when every next step needs the owner.

## Steps

1. **Done.** `zaken.file_entry` is the one door for a new log entry.
2. **Done.** `backup`, `notices` and `textfile` are packages.
3. **Finish `zaken`.** One commit for each part:
   1. Delete writes its own audit line: `zaak_delete` in `web/zaken/routes_zaak.py`, `log_delete` in `web/log/routes_log.py`.
   2. Fix the fault: `handle_log_edit` can mail an entry before it checks a required field. Check before the send, as `send_and_file` does.
   3. Change writes its own audit line: `handle_log_edit` in `web/log/log_handlers.py`, and `cli_clean.py`. Give `handle_log_edit` the form of `log_create`.
   4. Divide `log_handlers.py` by job: `log_send.py` for the send, `log_edit.py` for the edit.
   5. `zaken.write` gets a name that says "audit". It stays an export for events that change no entry, such as a notice that left.
4. **Close `access`.** First write the callback test from `backlog.md`. Then login becomes two calls: start and finish.
5. **`config`: write a proposal only.** It holds settings, field kinds, migrations and the clock. Propose a split in the final report. The owner decides.

Each step is done when its callers pass the review rules, `inv ci` is green, and this file is up to date.

## Facts for step 3
- `handle_log_edit` has 11 parameters and 90 lines, and is three levels deep.
- An edit that also sends writes a different audit line: `mail.audit_sent`, not `bewerkt`. Keep both lines.
- `zaak_delete` writes its audit line before the move, so the line travels with the folder. `log_delete` writes it after. Keep both orders.
- `audit.write` also stamps `gewijzigd` in `index.md`. Its new name or docstring must say so.
- Never drop a key a person typed. `zaken.declared` is only for a writer that fills in fixed keys.

## Working rules
- A fix of a fault is its own commit, with a test that fails on the old code.
- One package or part per commit. A spec keeps its scenarios and assertions.
- `tests/arch/` enforces the layers and fails on an export without an outside caller. Do not add to `KNOWN`.
- Report the exports per package before and after. Now: `zaken` 54, `config` 49, `access` 34, `mail` 20, `notices` 11, `wetten` 9, `ai` 5, `backup` 5, `textfile` 5, `web` 1. The count is a signal; the review is the test.
- Do not hide many options behind one function to lower the count.
- Put a fault in old code in `backlog.md`, with its cause. Do not fix it here.

**Out of scope:** a split of `web`, new features, the disk layout, B2, B3 and the other faults in the backlog.

## Final report
After step 5, give the owner one report:
- the packages and the export counts;
- each difference in behaviour, and each fault that is new in the backlog;
- the open questions, each with a recommendation. Include the split of `config`, and whether the review rules must move to `CLAUDE.md`.

Keep this file and `review_rules.md` until the owner answers. Then delete both.
