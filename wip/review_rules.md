# Review rules

For the agent that reviews a diff in place of the owner.

**The test:** read each caller from top to bottom without opening what it calls.
Each place where you must stop and think is a finding, also when the code works.

## Rules

| # | Rule | Failed the owner's review | Form that replaced it |
|---|---|---|---|
| 1 | A caller states facts. A rule about those facts stays behind the function it calls. | `fields=with_sender(fields, by)` | `sender=access.sender(by)`; the log writer decides about `van` |
| 2 | A name does not claim more than the object is. | `NewEntry`, when nothing is filed yet | `LogDraft` |
| 3 | A name is the shortest one that is clear with its package name in front, and it matches its sibling. | `zaken.EntryDraft`: an entry of what? | `zaken.LogDraft`, beside `LogEntry` |
| 4 | Known values are plain names. A dict is only for code that needs a dict, such as a template. | `values["bericht"]` | `bericht` |
| 5 | Code is flat. Return early on an error. Do not carry `error` or a `None` result through branches. | `if not error: try: if msg is not None:` | `if upload_error: return ...` |
| 6 | Values that travel together are one object. Pass the object, not its parts. | `f(folder, ref, day, velden, body, docs, by)` | `f(folder, ref, draft, by)` |
| 7 | A function is short and has one job. | `log_create`: checks, files, mails and draws the error page | `log_create` checks and files; `_refused` draws the page |
| 8 | No function inside a function. | `refused()` inside `log_create` | `_refused()` in the module |
| 9 | A default covers the normal case. Only the exception passes an extra value, and by its name. | `file_entry(folder, draft, f"log-item aangemaakt ({direction})", by)` | `file_entry(folder, draft, by)` and `act="reactie ontvangen"` |
| 10 | The name of an unsafe variant says what it leaves out. A public function has no switch that turns the audit off. | `store_entry` | `file_entry_unaudited`, inside `zaken` only |

Rule 6 and methods: make it a method when the function needs only the data of the object.
Keep it a function when a method would import a higher layer (`tools/structure.yaml`).

## Limits

The owner gave no numbers. These are proposals, so that an agent can measure.

| Measure | Limit |
|---|---|
| Lines in a function | 40; a route that handles a form may have about 50 |
| Parameters | 4; a route or a CLI verb may have one for each input field |
| Levels of `if`, `for`, `try` in a function | 2 |

```bash
FILES=$(git diff --name-only --diff-filter=d HEAD -- 'src/*.py')
uv run ruff check --select PLR0913,PLR1702 --preview \
  --config 'lint.pylint.max-args=4' \
  --config 'lint.pylint.max-nested-blocks=2' --output-format concise $FILES
uv run python - $FILES <<'PY'
import ast, sys
DEF = (ast.FunctionDef, ast.AsyncFunctionDef)
for path in sys.argv[1:]:
    for f in ast.walk(ast.parse(open(path, encoding="utf8").read())):
        if isinstance(f, DEF):
            if (n := f.end_lineno - f.lineno + 1) > 40:
                print(f"{path}:{f.lineno} {f.name}: {n} lines")
            for g in ast.walk(f):
                if g is not f and isinstance(g, DEF):
                    print(f"{path}:{g.lineno} {g.name}: inside {f.name}")
PY
```

The commands cover rules 5 to 8. Rules 1 to 4 need reading.

## Procedure

1. Review one package or one caller at a time.
2. Stage the change first: the commands skip a file that git does not know. Run them. Then read each changed caller against rules 1 to 4.
3. Fix each finding in code that the diff changed. List the others; do not fix them.
4. Keep the behaviour. A change in behaviour needs the owner.
5. After a fix, review the new form again. A fix for one rule often breaks another: the fix for rule 5 broke rules 6 and 8.
6. Run `inv ci`.
7. Hand over to the reviewer. Fix its findings and run `inv ci` again. The architect commits.

## Review agent

The agent that writes the code does not approve it. Each task gets a new reviewer (`general-purpose`).
`package-doors.md` gives the roles and the order.

- It is read-only. It does not edit, stage or commit.
- It reads this file, the goal and the rules in `package-doors.md`, `git diff --cached -M`, and each changed caller in full.
- Tell it what moved, each difference in behaviour that you know of, and what a later step rewrites.
- It checks four things: the callers against the rules; the behaviour; stale names in code, docs and comments; the export names with the package name in front.
- For the behaviour it compares audit lines, mails, warnings, order, exceptions and threads with the old code.
- It reports each finding as file and line, rule, fault and fix. It lists faults in old code separately.
- Do not edit the files while it reads them.
- Check a finding against the code before you act on it. When you reject one, give the reason in the final report.
- After a fix that changes more than a name or a comment, let it review again.

## Who decides

Accepted by the owner on 2027-01-01, for all steps of `package-doors.md`.

| The owner decides | An agent decides |
|---|---|
| What the app does: a changed scenario or assertion in a spec, or text in the manual | Names, signatures, and the form of a caller |
| Structure: a new package, a layer, an invariant | Code moves inside the approved structure |
| A conflict between two rules, or a case that no rule covers | Each finding that these rules cover |
| Push, merge and release | Edits to tests that only follow a renamed function |

- Commit each part on the branch when the review agent has no open finding and `inv ci` is green.
- Change a spec only when a function it calls gets a new name.
- A fix of a fault that `package-doors.md` names is approved. Any other change in behaviour goes to the owner.
- Give the owner one report, after the last step. Do not ask the owner to check what an agent can check.
