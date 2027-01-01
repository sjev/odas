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

Steps 1 to 6 are done and committed on the branch `refactor/package-doors`. Nothing is pushed or merged.
**Start at step 7. Do all steps without the owner.** [review_rules.md](review_rules.md) says who decides what.
A new question does not stop the work. Keep the present behaviour, note the question for the final report, and continue.
Stop only after 3 failed attempts at the same problem, or when every next step needs the owner.

## Way of working

The owner asked for this on 2027-01-01, because one thread for all steps made the context too large.

| Role | Does | Does not |
|---|---|---|
| Architect | Divides a step into tasks, starts the agents, commits, keeps this file up to date. | Write code, read full diffs, or review. |
| Implementer | Does one task, runs `inv ci`, stages the result. | Commit, or start a next task. |
| Reviewer | Checks the staged diff of one task. Read-only. | Edit, stage or commit. |

1. The architect gives the implementer one task: the goal, the files, what must not change, and the test.
2. The implementer answers in at most 200 words: what changed, each difference in behaviour, new faults in old code.
3. A reviewer gets the task and that answer. It answers in at most 200 words: "no open findings", or each finding with file, line and fix.
4. The implementer of the task fixes the findings. The reviewer of the task checks the fix.
5. The architect commits, and starts the next task with a new implementer and a new reviewer.

One task runs at a time: all agents share the working tree.

## Steps

One commit for each step, and for each package in step 6. A fix comes with a test that fails on the old code.

1. Done: a login never leads to another site.
2. Done: a subject with `---` does not break a case.
3. Done: a note about the intake confirmation leaves an audit line.
4. Done: an entry address that ends in `.md` works.
5. Done: the audit line of `clean-log` names the subject.
6. Done: `config` is divided into `fields`, `config`, `clock` and `migrations`.
7. **Put the review rules in `CLAUDE.md`, minimal version.** Only the ten rules, one short line each, without the history column.
   Leave out the limits, the procedure and the review agent.
8. **Finish.** Delete this file and `review_rules.md`. Give the final report. Push, merge and release are for the owner.

Each step is done when its callers pass the review rules, `inv ci` is green, its backlog entry is gone, and this file is up to date.

## Working rules
- One package or part per commit. A spec keeps its scenarios and assertions, except where a step names a change.
- `tests/arch/` enforces the layers and fails on an export without an outside caller. Do not add to `KNOWN`.
- Exports now: `zaken` 56, `config` 28, `fields` 16, `migrations` 4, `clock` 3, `access` 23, `mail` 18, `notices` 11, `wetten` 9, `ai` 5, `backup` 5, `textfile` 6, `web` 1.
  The count is a signal; the review is the test. Do not hide many options behind one function to lower it.
- Never drop a key a person typed. `zaken.declared` is only for a writer that fills in fixed keys.
- Put a new fault in old code in `backlog.md`, with its cause. Do not fix it here.
- To test a part alone, or a test on the old code, use `git worktree` outside the repo. A `git stash` left conflict markers in a commit.

**Out of scope:** a split of `web`, new features, the disk layout, B2, B3 and the other faults in the backlog.

## Final report
- the packages and the export counts, before and after;
- each difference in behaviour, and each fault that is new in the backlog;
- the open questions, each with a recommendation.

### Collected from steps 1 to 6

Exports before: `zaken` 57, `config` 49, `textfile` 5. The other packages did not change. After: see the working rules.
`config` has 28 exports, not 27: `read_config_file` is the door that `migrations` needs. `fields` has 16, not 15: `config` needs `FIELD_TYPES`.
`SoortField` stays in `config`, because it asks which types the data dir declares.

Differences in behaviour that no step names:
- Frontmatter must end with a line that is only `---`. A hand-made file that ends it with `----` or `--- text` is now unreadable. The app writes no such line.
- An intake with a required log field gives 200 in place of 500, with the note and the audit line. `append_line` does not check the fields.
- The reason why a confirmation did not leave is now in the audit log of the case too. The manual says so.
- An entry folder without `index.md` can be edited and deleted. It gave 404 and 500.
- When a file and a folder have the same entry name, the editor and the writers use the folder.
- `clean-log` reads an entry without frontmatter. It stopped with an error.
- The start banner shows the layout of the config in use, not the layout that the app needs. They differ only with the backlog fault about two containers.
- The error for an unknown field type lists `soort` last.

New in the backlog: subjects that break a case (control characters, `=`, `<<`, `2026-02-30`), values that YAML changes (`no`, `1.10`),
a login address outside latin-1, raw text in the editor after a refused save, an old config with two containers.

Open question: the subjects that break a case are serious, and a stranger can send one by mail.
Recommendation: fix this first after the merge.
