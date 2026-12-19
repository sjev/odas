# Task 1: a spec file per chapter of the manual

**Goal:** `tests/spec/` states what ODAS does, chapter by chapter, as the manual describes it.

**Why:** the suite has one scenario. Agents wrote the other 942 tests, and they pin down the code, not the owner's decisions.
Tasks 2 and 3 delete and refactor safely only once the specs hold the behaviour.

## Read first

- `CLAUDE.md`, section Specs: the rules every scenario follows.
- `tests/spec/test_outgoing_mail.py`: the model scenario. Copy its shape.
- `src/odas/builtin/handleiding.md`: the source of each scenario.

## Steps

1. **Titles (owner gate).** Fill in `## Scenarios` below: one line per scenario, grouped by chapter.
   At most 3 per chapter, happy paths only, about 30 in total. Stop and show the list to the owner.
2. **One chapter at a time.** Write `tests/spec/test_<chapter>.py` with English file names, such as `test_intake.py`.
   Open each file with a one-line docstring on the chapter. Show its diff to the owner before you start the next one.
3. **Regenerate.** Run `inv surface` and `inv ci` after each chapter. `docs/spec.md` grows by one section.

## Rules

- The manual is the target. If the app does something different, the spec still says what the manual says.
  Mark the spec `xfail(strict=True, reason="B<n>")`, add `B<n>` to `wip/backlog.md` and tell the owner. Never change the app.
- Plain pytest `assert`s on the app's own objects. Do not build a DSL or a given/when/then helper.
- `tests/spec/harness.py` may grow when a chapter needs it, for example to deliver inbound mail or to act as a non-team viewer.
  Keep each helper small. Show it in the diff of the first spec that uses it.
- Use the data dir that declares the capability: `veenwacht` for intake, `vms` for laws, `solo` for one person.

## Done

Every chapter has a file, or a line under `## Scenarios` that says why it has none. `inv ci` is green.

**Out of scope:** edge cases and error paths. These stay in `tests/` and task 2 handles them.

## Scenarios

To be filled in by step 1.
