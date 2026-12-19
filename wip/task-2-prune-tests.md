# Task 2: delete the tests the specs make redundant

**Goal:** less test code, with the same safety. Today there are 13,600 lines of tests and 11,500 lines of app code.

**Depends on:** task 1, chapter by chapter. Prune a chapter only after its spec file is merged.

**Why:** a test that repeats a spec breaks in a refactor and protects nothing the spec does not already protect.
Every such test is weight the owner cannot judge.

## Steps

1. Before the first deletion, record a baseline: `uv run pytest --cov=odas --cov-report=term -q`.
2. For each chapter in `tests/spec/`, find the tests in `tests/*.py` that drive the same route or writer down the same happy path. Delete them.
3. Run the coverage command again. Line coverage must not drop. If it drops, restore the test that held the lost lines,
   or move its unique assertion into a smaller test.
4. Run `inv ci`. Commit one chapter at a time: `test: prune <chapter> tests covered by specs`.

## Keep

- Parsing: frontmatter, mail, forwarded letters, the search grammar, law XML.
- Security: access refusals, tokens, the intake guard, the OIDC checks.
- Every migration step.
- Error paths and edge cases that no spec reaches.
- Samenvatten met AI: no spec covers it, because it calls an outside model. Keep its fake-based tests.
- `tests/arch/` and `tests/spec/`: never touch them.

## Gate

None. These tests are not the owner's. Report the lines deleted, and the coverage before and after, per chapter.

## Done

Every chapter is pruned, coverage has not dropped, and `inv ci` is green.
