# Task 3: shrink the package exports

**Goal:** a package exports only what another package calls. Today `zaken` exports 63 names and `config` exports 57.

**Depends on:** tasks 1 and 2. The specs are the safety net: if they stay green, no owner decision broke.

**Why:** the exports in `docs/surface.md` are the system a person must hold in one head. Each name they do not need adds load.

## Steps

1. For each name in `__all__` of `zaken`, `config`, `access` and `mail`, find its callers outside the package.
2. **No caller outside the package:** take it out of `__all__`. A test that imports it uses the public path instead, or it goes.
3. **The same name exported twice:** keep one source. For example, `Field` and `log_fields` are exported by both `zaken` and `config`.
4. **Several names that do one job for their callers:** merge them only if the merged signature reads in one pass. Otherwise leave them.
5. After each package: run `inv surface` and `inv ci`. Commit `refactor: <package> exports only what others call`.
   The `surface.md` diff in the commit is the owner's review.

## Rules

- Never edit `tests/spec/`. A spec that fails means the refactor broke behaviour. Undo it.
- `tools/structure.yaml` and `tests/arch/` change only with owner approval.
  If a name belongs in another package, propose the move. Do not make it.
- Do not add a layer, a facade or a re-export module to make the count smaller.

## Finish (owner gate)

Propose one arch test: "every export has a caller outside its package". Write it as a docstring in the shape of `tests/arch/test_layers.py`.
Show it to the owner. Add it only on approval.

## Done

Every export in `zaken`, `config`, `access` and `mail` has an outside caller. `inv ci` is green.
