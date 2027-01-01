# Package doors

## Goal
The owner can read any caller without opening the package it calls, as with `http.get(url)`.

## Rules
1. A package has one job, and its name says which.
2. A package exports only what high-level use needs. `package.name(...)`, read aloud, says what happens.
3. An effect that must always happen sits behind the door. A caller never has to remember it.
4. A name does not hide a failure, or an effect outside the case: a mail that leaves is called `send`.

Copy the form of `backup`, `textfile`, `ai`, `zaken.file_entry`, `zaken.change_entry` and `access.start_login`.

## Hand-over (2027-01-01)

The five steps of the first plan are committed on the branch `refactor/package-doors`. They are not pushed or merged.
`inv ci` is green: 1047 passed, 2 xfailed (B2, B3).

The owner read the report and answered its six questions on 2027-01-01. The steps below are those answers.
**Start at step 1. Do all steps without the owner.** [review_rules.md](review_rules.md) gives the conditions:
a separate review agent, who decides what, and when to commit. The behaviour that a step names is approved.

A new question does not stop the work. Keep the present behaviour, note the question for the final report, and continue.
Stop only after 3 failed attempts at the same problem, or when every next step needs the owner.

## Steps

One commit for each step, and for each package in step 6. A fix comes with a test that fails on the old code.

1. **Fix: a login never leads to another site.** `_own_page` in `src/odas/access/login.py` accepts `////evil.example.org`.
   - Refuse a path that starts with `//`. Give the case list for an address that `urlsplit` cannot read, such as `//[`.
   - Add both to `test_a_login_never_leads_to_another_site` in `tests/test_login.py`.
2. **Fix: a subject with `---` does not break a case.** `parse` in `src/odas/textfile/textfile.py` splits on `---` anywhere.
   - The block ends at the first line that is only `---`. The files already on disk then read correctly; they need no migration.
   - `wetten_read.py:134` has the same split. Check if it has the same fault. Do not change the migrations.
   - Test `RE: deel 1 --- deel 2` and `deel 1 --- deel 2` as a typed entry, as an edit with a send, and as a received mail.
     Expect: the case page opens, the subject is whole, the audit line is there, and a second send is refused.
   - `test_the_editor_refuses_a_bad_field_before_the_mail_leaves` uses such a subject as a bad value. It becomes a good one:
     find another value that the file cannot hold, or drop that case.
3. **A note about the intake confirmation leaves an audit line.** `_note` in `src/odas/web/public/routes_intake.py` leaves none
   when the mail did not leave.
   - Replace `zaken.append_line_unaudited` with an audited `zaken.append_line`. It also replaces the separate
     `zaken.add_audit_line` for a mail that left, so each outcome gives one line.
   - Keep the line for a mail that left: `tests/spec/test_intake.py` asserts it. Add a spec for a mail that did not leave.
   - It sets no `gewijzigd` on the entry: that stamp says a person changed the words.
4. **An entry address that ends in `.md` works**, for the edit form, a save, a send and a delete.
   - Pass the `LogEntry`, not its name: `zaken.trash_entry(folder, entry, by)` and `LogChange(entry=...)`.
     Each then needs one lookup. `_kept_files` in `log_send.py` needs none.
5. **The audit line of `clean-log` names the subject**, not the entry. `change_entry` then takes `act`, as `file_entry` does,
   in place of `audit_line`. Update `mail.file_sent_edit`, `cli_clean.py` and the clean-log test in `tests/test_cli.py`.
6. **Divide `config`.** The owner approved this structure; change `tools/structure.yaml` with it.

   | Package | Job | Exports | Layer |
   |---|---|---|---|
   | `fields` | The kinds of field a case can have. | 15 | beside `textfile` |
   | `config` | What the organisation declares, and where things are on disk. | 27 | above `fields` |
   | `clock` | The time of the organisation: `clock.now()`, `clock.local()`, `clock.stamp()`. | 3 | above `config` |
   | `migrations` | Bring an old data dir to the present layout: `DATA_VERSION`, `ensure`, `read_version`, `run`. | 4 | above `config` |

   - `startup_banner` in `config/logging.py` reads `DATA_VERSION`, which moves up. Use `get_config().version`,
     if each caller runs after `ensure`.
   - `dataversion.py` uses `configload.resolve`, which is not an export. It needs a door with a clear name.
   - `tests/spec/harness.py` freezes the clock at two paths, `odas.config.clock.now` and `odas.config.now`. Both move.
   - `scripts/README.md` names the folder of the migrations.
7. **Put the review rules in `CLAUDE.md`, minimal version.** Only the ten rules, one short line each, without the history column.
   Leave out the limits, the procedure and the review agent.
8. **Finish.** Delete this file and `review_rules.md`. Give the final report. Push, merge and release are for the owner.

Each step is done when its callers pass the review rules, `inv ci` is green, its backlog entry is gone, and this file is up to date.

## Working rules
- One package or part per commit. A spec keeps its scenarios and assertions, except where a step names a change.
- `tests/arch/` enforces the layers and fails on an export without an outside caller. Do not add to `KNOWN`.
- Exports now: `zaken` 57, `config` 49, `access` 23, `mail` 18, `notices` 11, `wetten` 9, `ai` 5, `backup` 5, `textfile` 5, `web` 1.
  The count is a signal; the review is the test. Do not hide many options behind one function to lower it.
- Never drop a key a person typed. `zaken.declared` is only for a writer that fills in fixed keys.
- Put a new fault in old code in `backlog.md`, with its cause. Do not fix it here.
- To test a part alone, or a test on the old code, use `git worktree` outside the repo. A `git stash` left conflict markers in a commit.

**Out of scope:** a split of `web`, new features, the disk layout, B2, B3 and the other faults in the backlog.

## Final report
- the packages and the export counts, before and after;
- each difference in behaviour, and each fault that is new in the backlog;
- the open questions, each with a recommendation.
