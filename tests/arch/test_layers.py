"""Decision: src/odas is split into layer packages.

Context: the PO must keep the whole system in one head. The flat package made
every module name public: 368 names in docs/surface.md.

Decision: the packages and their order live in tools/layers.toml. A package
imports only lower layers, never a sibling in its own layer, and only through
`odas.<package>`, never `odas.<package>.<module>`.

Consequences: a package's `__init__` exports are its public API. A new module
needs a glob in tools/layers.toml. Patch a name on the object the code reads it
from. Change this file or tools/layers.toml only with PO approval.
"""

from __future__ import annotations

from tools.layers import check, load_layers

# Violations waiting for a decision or a fix. Only remove entries, never add.
KNOWN = {
    # The store stamps the author's name from the user directory. Open in
    # wip/package-layers.md: users and pocketid below the store, or callers pass the name.
    "upward: odas.log_write (store) -> odas.users (access)",
}


def test_every_import_follows_the_layer_order() -> None:
    found = {f"{v.kind}: {v.message}": v for v in check(load_layers())}
    new = [f"{key} at {v.file}:{v.line}" for key, v in found.items() if key not in KNOWN]
    assert not new, "Layer rule broken; read tests/arch/test_layers.py:\n" + "\n".join(new)
    fixed = sorted(KNOWN - set(found))
    assert not fixed, "Fixed: remove from KNOWN in tests/arch/test_layers.py:\n" + "\n".join(fixed)
