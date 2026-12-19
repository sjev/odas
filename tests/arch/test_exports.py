"""Decision: every package export has a caller outside its package.

Context: the exports in docs/surface.md are the system the PO must hold in one
head. A name that no other package calls adds load and hides the package's job.

Decision: each name in a package's `__all__` is used by a module of another
package under src/odas. A name is used when it is imported from
`odas.<package>`, or read as an attribute of the imported package.
Tests, tools and scripts do not count as callers.

Consequences: when the last outside caller of a name goes, the name leaves
`__all__` in the same diff. Code inside a package imports such a name from its
module. Change this file only with PO approval.
"""

from __future__ import annotations

from tools.exports import unused_exports
from tools.layers import load_structure


def test_every_export_has_a_caller_outside_its_package() -> None:
    unused = unused_exports(load_structure())
    assert not unused, "No outside caller; read tests/arch/test_exports.py:\n" + "\n".join(unused)
