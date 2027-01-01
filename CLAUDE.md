# ODAS

FastAPI case management for small NGOs. A case (`zaak`) is a folder on disk.
Purpose: a legal case file stays usable after the application is gone.

## Where each fact lives

| Question | Source |
|---|---|
| What does ODAS do? | `tests/spec/`; `inv spec` lists it |
| How is the code divided? | `tools/structure.yaml`; `inv surface` prints the map |
| Why is the code like this? | A comment or docstring at that code |
| What must never change? | Invariants, below |
| What does a user see? | `src/odas/builtin/handleiding.md` (Dutch, served by the app) |
| What is broken or open? | `wip/backlog.md` |
| What is around the app? | `README.md` |

A fact lives in one place. No document repeats what code, specs or commands say.

- Write a reason only when the code looks wrong or arbitrary without it.
- Write it once, at the narrowest place it explains: comment, docstring, invariant. Delete it with its decision.
- Delete a plan in `wip/` in the commit that ships it. Move its open items to the backlog.

## Commands (Python 3.12+, `uv`)

- `./start_dev.sh` — dev server on a copy at `/tmp/odas-dev` (`rm -rf /tmp/odas-dev` re-seeds).
- `inv lint` / `inv test` / `inv ci` — ruff+mypy / pytest+`node --test` / both, plus the coverage limit.
- `uv run pytest tests/test_log.py -k name` — one test. For the full suite use `inv test`; a bare `pytest` run is too slow.
- `inv format` / `inv check` — format code / validate zaken.
- `inv surface -p mail` — print the exports of one package; `web` adds the routes, `cli` the verbs.
- `inv bump <part>` then `inv deploy` — release.

## Invariants

Owner decisions. Change one only with owner approval. When a check can enforce one,
it gets a test in `tests/arch/`, with the full reasoning in its docstring.
A decision that no longer holds is deleted; git keeps the history.

1. **The disk is the source of truth.** A case is a folder of plain files; `index.md` frontmatter is its state. Derived data is rebuildable from the folder. Each page renders from disk. Not: a database of record, or a cache as the only holder.
2. **The data dir is greppable.** `grep`, `find` and `cat` reach every fact of a case. A CLI read verb may shorten that path, never own it. Not: an MCP layer, or a file name only the app can work out.
3. **Code supplies mechanisms; the data dir chooses them.** `.app/config.yaml` defines all behaviour; nothing merges onto it. No code path checks an organisation name. Org-specific tools live outside `src/odas`, read the data dir, and never import `odas`.
4. **Everything is a zaak.** One store (`zaken/`), one URL space. `soort` names the YAML type. A dossier is `soort: dossier`.
5. **Every write leaves an audit line.** The browser, inbound mail and the CLI use the same writers. The trail is append-only. A delete moves to `prullenbak`.
6. **Access is decided from the case on each request.** pocket-id gives identity. The team sees every case; anyone else needs the case's `toegang` field. Read and write are one permission. A token link (`/inzien-{token}`) opens one case to its indiener.
7. **No workflow engine.** Fields such as status and deadline are the workflow.
8. **One env var:** `ODAS_DATA_DIR` (default: current dir), plus `ODAS_TEST_MODE` (dev auth bypass). Credentials live only in `.app/secrets.yaml`.
9. **Versioned data dir.** A layout change bumps `DATA_VERSION` and adds a migration step. Startup migrates an old data dir and refuses a newer one.

## Code style

The test: read a caller from top to bottom without opening what it calls. Each place where you must stop and think is a fault, also when the code works.

1. A caller states facts. The rule about those facts is in the function it calls.
2. A name does not claim more than the object is.
3. A name is the shortest one that is clear after its package name (`zaken.LogDraft`), and it matches its sibling (`LogEntry`).
4. Known values are plain names. Use a dict only for code that needs a dict, such as a template.
5. Code is flat. Return early on an error; do not carry `error` or a `None` result through branches.
6. Values that travel together are one object. Pass the object, not its parts.
7. A function is short and has one job.
8. Do not define a function inside a function.
9. A default covers the normal case. Only the exception passes an extra value, and passes it by name.
10. The name of an unsafe variant says what it leaves out (`file_entry_unaudited`). A public function has no switch that turns the audit off.

## Language

- A name on disk stays Dutch. Other code names are English. Text a person reads in the app is Dutch.
- Text for the team uses `je`: the app, the manual, notices to colleagues. Text for an outsider uses `u`: the public form, the `/inzien-{token}` page, mail to an `indiener`. Text that both see avoids both forms.
- CLI verbs and `.app/config.yaml` keys are English (`summarize`, `display_name`). Dutch keys appear only where an org declares frontmatter (`titel`, `soort`).
- A CLI read verb is short and top level: `odas show REF`, not `odas zaak show REF`.
- A route may be Dutch (`/bewerken`) or a common technical word (`/login`, `/flag`). Do not rename a route for its language.
- Form inputs keep their disk key (`titel`, `soort`). `/inzien-{token}` is mailed to indieners. Never change it.
- English prose says "case", "case type", "deadline". A Dutch word appears only in code font, as a literal disk name.

Disk terms (do not translate): `zaak`/`zaken`, `soort`, `dossier`, `indiener` (token access, no account), `behandelaar` (informative; access is via `toegang`), `termijn`.

## Tests

| Data dir in `tests/data/` | Use |
|---|---|
| `solo` | One person who handles procedures. |
| `vms` | A small team that tracks laws. |
| `veenwacht` | A helpdesk with public intake. |

- Test a change against the data dir that declares the capability. Fixtures: `tests/conftest.py`.
- Sentence-style names. No `unittest.mock`; use `monkeypatch` with small fakes.
- Build test data with writers (`zaak_create`, `index_write`, `log_write`), not hand-written frontmatter.
- A one-off script in `scripts/` gets no test. Run it twice on a copy; the second run must do nothing.
- A script that imports one real case lives beside that export, never in this repo.

## Specs (`tests/spec/`)

The owner's statement of what ODAS does.

- A behaviour change starts with a spec change. The owner approves every spec change.
- After approval, implement to green without stopping. Stop early only after 3 failed attempts at the same problem.
- A change a user can see also updates `handleiding.md`, in the same diff.
- One test per scenario, in three commented sections: `# given`, `# when`, `# then`.
- The action is a real request through `sandbox.client`. Results are the app's own objects.
- Assert the full `sandbox.changed_files()`, so "nothing else changed" is explicit.
- A failing spec is a suspected bug. Mark it `@pytest.mark.xfail(strict=True, reason="B<n>")` and tell the owner. Never change the app or the spec to make it pass.
