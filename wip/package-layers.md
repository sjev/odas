# Task: split src/odas into layer packages

Status (2026-12-19): steps 1 and 2 are done. The PO accepted
[`tools/structure.yaml`](../tools/structure.yaml). Next: step 3, the splits.
Branch: `package-layers`. Every commit on it passes `inv ci`.

## Why

`src/odas` was a flat package of 104 modules with 368 public names. The PO cannot
keep an overview. The fix is a boundary: packages whose `__init__` is the public API.

## Principles

- **One source of truth.** `tools/structure.yaml` holds the packages, the layer order and
  one job per module. The checker, the mover, the arch test and the docs read it.
- **Decisions are executable.** `tests/arch/test_layers.py` fails on a new violation.
- **Decide first, then move.** Try an option with `uv run python -m tools.check_layers <yaml>`.
- **The PO owns the structure.** Change `tools/structure.yaml` or `tests/arch/` only with
  PO approval. Removing a fixed entry from `KNOWN` needs no approval.
- **Ask the PO only about structure.** Decide tooling, names and commits yourself.

## Decisions (PO, 2026-12-19)

| Decision | Why |
|---|---|
| `wetten` is its own package. | It is a separate feature with 9 names. |
| `access` holds the session, OIDC, middleware, access rule and read scope. | Auth is not store. |
| `identity` (`users`, `pocketid`) sits below `store`. | The store stamps the author's name. |
| `mailin` (inbound, own process) splits from `mail` (outbound). | Two processes, two jobs. |
| Page code lives in `web`: `zaak_text`, `zaak_columns`, `log_reply`, the case list. | Only pages use it. |
| `schema` is in `store`; `progress` is in `cli`. | No config module uses `schema`. |
| The structure is a YAML tree. Every module has one job. | The PO reads it as the map. |

## Steps

1. Done: dry run. `tools/check_layers.py` prints violations, planned modules, cross-package names.
2. Done: pilot `ai` with `tools/move.py`; `tests/arch/test_layers.py`.
3. **Splits**, flat, before any move. One commit each. Keep names; move code only.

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

   Also: `RAW_NAME` moves from `mailin_store` to `log_write`; `write_text_atomic` moves
   from `naming` to `folder_store`. Then the checker shows 0 violations: empty `KNOWN`.
   CLI verbs must stay identical: `odas config show` still works.
4. **Moves**, bottom up, one commit each: `config`, `identity`, `store`, `access`, `wetten`,
   `mail`, `mailin`, `web`, `cli`. Run `uv run python -m tools.move <package>`.
5. **Docs.** `tools/surface.py` lists package exports, routes and CLI verbs, and renders the
   structure tree with each job. `ARCHITECTURE.md` links to it; update its Shape diagram.

Later, in a separate plan: redesign the store API to fewer than 30 names.

## Out of scope

Behaviour changes. URLs, CLI verbs and the disk layout stay identical.

## Handover notes

- **Commands:** `uv run python -m tools.check_layers` (report), `uv run python -m tools.move <pkg>`,
  `inv surface` after any public change (`tests/test_surface.py` fails otherwise), `inv ci`.
- **The mover** needs a clean tree. Undo a run with `git reset --hard`. It prints warnings
  for a bare module use or a local name equal to the package name: fix those by hand.
  Expect this for `config`, which is often a local variable.
- **Export clashes stop the mover.** Known: `find` (`backup`, `zaak`), `TEMPLATE` (`appsecrets`,
  `configload`), `Field` (`appconfig`, `fields`). Rename at the source first, one commit.
  `fields.X` and `fields.flag.X` are the same object: import from `fields` before moving `config`.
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
