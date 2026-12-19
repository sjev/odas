# Task: split src/odas into layer packages

Status (2026-12-19, end of session): steps 1–3 are done. Step 4 has moved `config`,
`zaken`, `access` and `wetten`. **The `mail` move is in the working tree, not committed.**
Next: finish `mail` (see "Resume here"), then move `web` and `cli`, then step 5.
Branch: `package-layers`. Every commit on it passes `inv ci`.

## Why

`src/odas` was a flat package of 104 modules with 368 public names. The PO cannot
keep an overview. The fix is a boundary: packages whose `__init__` is the public API.

## Principles

- **The PO owns two levels.** `tools/structure.yaml` holds the layer order, one job per
  package and the parts of `web`. The checker, the mover, the arch test and the docs read it.
- **A module states its own job** in the first line of its docstring. Nobody approves modules.
- **Placement is tooling.** [`tools/placement.yaml`](../tools/placement.yaml) says where each
  flat module goes. Delete it after the last move: then the folder is the place.
- **Decisions are executable.** `tests/arch/test_layers.py` fails on a new violation.
- **Decide first, then move.** Try an option with `uv run python -m tools.check_layers <yaml>`.
- **The PO owns the structure.** Change `tools/structure.yaml` or `tests/arch/` only with
  PO approval. Removing a fixed entry from `KNOWN` needs no approval.
- **Ask the PO only about structure.** Decide tooling, names and commits yourself.

## Decisions (PO, 2026-12-19)

| Decision | Why |
|---|---|
| The map has two levels: packages, and parts only inside `web`. | One head must hold it. |
| `wetten` is its own package. | It is a separate feature with 9 names. |
| `access` holds the session, OIDC, middleware, users, access rule and read scope. | Auth is not the store. |
| `log_write` takes the author's display name from its caller. | Then `zaken` needs no users. |
| `mail` holds inbound and outbound mail. `cli` starts the listener. | Two processes need two entry points, not two packages. |
| The store package is `zaken`. | A name on disk stays Dutch, like `wetten`. |
| Page code lives in `web`: `zaak_text`, `zaak_columns`, `log_reply`, the case list. | Only pages use it. |
| `schema` is in `zaken`; `progress` is in `cli`. | No config module uses `schema`. |
| No import rule between the parts of `web`. | The parts help to find code; they are no boundary. |

## Steps

1. Done: dry run. `tools/check_layers.py` prints violations, planned modules, cross-package names.
2. Done: pilot `ai` with `tools/move.py`; `tests/arch/test_layers.py`.
3. Done: **splits**, flat, before any move. One commit each. Keep names; move code only.

   | New module | Takes from | What moves |
   |---|---|---|
   | `oidc` | `auth` | discovery, JWKS, PKCE, auth URL, code exchange, ID token check, `is_team_member` |
   | `zaak_check` | `zaak` | `ZaakProblem`, `check_all`, `_check_text`. `fmt_date` goes to `templating`. |
   | `search` | `zaak_query` | `terms` |
   | `overview` | `zaak_query` | everything except `visible` |
   | `forms` | `templating`, `web_helpers` | `log_form_fields`, `log_mail_fields`, `form_sections`, `log_values`, `read_uploads` |
   | `cli_config` | `cli` | `init`, `upgrade`, `config show`, `config check`, `mail test` |
   | `cli_wetten` | `cli` | the `wetten` verbs. `check` goes to `cli_zaak`. |
   | `wetten_fetch` | `wetten` | `fetch`, the XML helpers, `Article`, `Law` |

   Also: `log_write` takes the author's display name, and its callers pass it;
   `write_text_atomic` moves from `naming` to `folder_store`. Then the checker shows
   0 violations: empty `KNOWN`.
   CLI verbs must stay identical: `odas config show` still works.
4. **Moves**, bottom up, one commit each. Done: `config`, `zaken`, `access`, `wetten`.
   Open: `config`, `zaken`, `access`, `wetten`, `mail`,
   `web`, `cli`. Run `uv run python -m tools.move <package>`. It writes one `__init__` per
   part of `web`, with the part's job. Then delete `tools/placement.yaml`.
5. **Docs.** `tools/surface.py` lists package exports, routes and CLI verbs. It renders the
   structure, and the module tree with each docstring's first line. `ARCHITECTURE.md` links
   to it; update its Shape diagram.

Later, in a separate plan: redesign the store API to fewer than 30 names.

## Out of scope

Behaviour changes. URLs, CLI verbs and the disk layout stay identical.

## Resume here

1. The tree holds the `mail` move, `inv surface` and the test fixes below. The test
   files that failed after the move now pass; the full `inv ci` run was cut off.
   Run `inv ci`, check its exit status, fix, then commit:
   "refactor: move mail into its own package, inbound included".
2. Before that, `git grep -nE 'odas[./](mail|mailin|autoreply|quotes|htmltext)'` on
   non-Python files (not `docs/surface.md`, not `wip/`).
3. Move `web` (it uses the parts in `tools/placement.yaml`), then `cli`. Then delete
   `tools/placement.yaml` and check that `tools/layers.py` still works without it.
4. Step 5, then update this status.

## Lessons from the moves so far

- **Prepare before a move, one commit:** rename export clashes; make imports absolute
  (ruff now bans relative ones); rename a local that equals the package name
  (`config`, `zaken`). The mover warns about such locals: each warning needs a look.
- **The mover rewrites `X.name` to `<pkg>.name`.** Where a local has the package name,
  that silently breaks: `appsecrets.require` became `config.require` on an `SmtpSettings`.
- **A name with two readers needs two patches.** Code inside the package reads the module
  global; other packages read it off the package. `conftest.set_load_users` and
  `conftest.set_mail_send` patch both. Expect the same in `web` (for example
  `templating`) and `cli`.
- **Patch paths and logger names** in tests follow the module: `"odas.mail.send_template"`,
  `logging.getLogger("odas.mail.mailin")`. `odas.upload_log` will become
  `odas.web.core.upload_log`.
- **Bundled files** resolve from `odas.PACKAGE_DIR`, so moved modules still find
  `templates/`, `static/` and `builtin/`.
- **Exports are wide.** `odas.config` exports `run`, `ai`, `server`; `odas.mail` exports
  `run`. Fine for now; the API redesign (below) narrows them.

## Handover notes

- **Commands:** `uv run python -m tools.check_layers` (report), `uv run python -m tools.move <pkg>`,
  `inv surface` after any public change (`tests/test_surface.py` fails otherwise), `inv ci`.
- **The mover** needs a clean tree. Undo a run with `git reset --hard`. It prints warnings
  for a bare module use or a local name equal to the package name: fix those by hand.
  Expect this for `config`, which is often a local variable.
- **A trial move of `web` passed the import rewrite.** The cycle that broke it is gone.
- **Export clashes stop the mover** before it changes anything. Rename at the source
  first, one commit. Fixed so far: `find_backup`, `CONFIG_TEMPLATE`, `SECRETS_TEMPLATE`.
- **Other packages read names off the package** (`ai.start`). Tests and `scripts/` may import
  `odas.<pkg>.<module>`. Patch a name on the object the code reads it from.
- **Paths outside imports:** the mover rewrites the `pyproject.toml` entry point and strings
  such as `"odas.app:app"`. After each move, run `git grep -n 'odas\.'` on non-Python files
  (`Dockerfile`, `deploy/`, `*.sh`). Logger names follow module paths.
- **Tool tests use made-up module names**, so the mover never rewrites them. Keep it so.
- **Check the exit status of `inv ci` before you commit.** A `grep` in a pipe hid one failure.

## Done when

- `inv ci` passes. The checker reports no violations and no planned modules.
- `docs/surface.md` lists only package exports, routes, CLI verbs and the structure.
- `ARCHITECTURE.md` stays under 100 lines and does not repeat the structure.
