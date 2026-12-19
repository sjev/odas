# Task: split src/odas into layer packages

Status (2026-12-19): steps 0 and 1 are done. The structure moved to YAML and was rethought.
Waiting for the PO to accept [`tools/structure.yaml`](../tools/structure.yaml).

## Why

`src/odas` was a flat package of 104 modules with 368 public names. The PO cannot
keep an overview. The fix is a boundary: packages whose `__init__` is the public API.

## Principles

- **One source of truth.** [`tools/structure.yaml`](../tools/structure.yaml) holds the
  packages, the layer order and one job per module. The checker, the mover, the arch test
  and the generated docs read it. Nothing else repeats it.
- **Decisions are executable.** `tests/arch/test_layers.py` fails on a new violation.
- **Decide first, then move.** Try an option with `uv run python -m tools.check_layers <yaml>`.
- **The PO owns the structure.** Change `tools/structure.yaml` or `tests/arch/` only with PO approval.

## Decisions

| Date | Decision |
|---|---|
| 2026-12-19 | `wetten` is its own package. |
| 2026-12-19 | Auth is not in the store: `access` holds the session, OIDC, middleware, access rule and read scope. |
| 2026-12-19 | The structure is a YAML tree. Every module has one job. |
| proposed | `identity` (`users`, `pocketid`) sits below `store`: the store stamps the author's name. |
| proposed | `mailin` (inbound, its own process) splits from `mail` (outbound). |
| proposed | View code leaves `store`, `mail` and `access` for `web`: `zaak_text`, `zaak_columns`, `log_reply`, the case list. |
| proposed | `schema` (frontmatter) moves from `config` to `store`; `progress` moves from `ai` to `cli`. |

## Steps

1. Done: dry run, `tools/check_layers.py`.
2. Done: pilot `ai`, `tools/move.py`, `tests/arch/test_layers.py`.
3. Splits. One commit each, `inv ci` green. The checker lists them as planned modules:
   `cli_config`, `cli_wetten`, `forms`, `overview`, `oidc`, `search`, `zaak_check`, `wetten_fetch`.
   `RAW_NAME` moves from `mailin_store` to `log_write`.
4. Moves, bottom up, one commit each: `config`, `identity`, `store`, `access`, `ai`, `wetten`,
   `mail`, `mailin`, `web`, `cli`. Fix a clashing export name at the export.
5. Docs: `tools/surface.py` lists package exports, routes and CLI verbs, and renders the
   structure tree. `ARCHITECTURE.md` links to it.

Later, in a separate plan: redesign the store API to fewer than 30 names.

## Out of scope

Behaviour changes. URLs, CLI verbs and the disk layout stay identical.

## Rules for tests

- Patch a name on the object the code reads it from.
- The arch test's `KNOWN` list only shrinks. Each entry names the split that removes it.

## Done when

- `inv ci` passes. The checker reports no violations and no planned modules.
- `docs/surface.md` lists only package exports, routes, CLI verbs and the structure.
- `ARCHITECTURE.md` stays under 100 lines and does not repeat the structure.
