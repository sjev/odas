#!/usr/bin/env python3
"""Find package exports that no other package calls.

`tests/arch/test_exports.py` holds the decision; this module only checks it.
"""

from __future__ import annotations

import ast
from pathlib import Path

from tools.import_graph import SRC, TOP, scan_imports
from tools.layers import Structure, package_of
from tools.signatures import exported_names


def outside_callers(structure: Structure, src: Path = SRC) -> dict[str, set[str]]:
    """Package -> the names other packages read from `odas.<package>`."""
    used: dict[str, set[str]] = {}
    for imp in scan_imports(src):
        target = package_of(imp.imported, structure)
        if target is None or imp.imported != f"{TOP}.{target}":
            continue
        if package_of(imp.importer, structure) == target:
            continue
        used.setdefault(target, set()).update(imp.names)
    return used


def unused_exports(structure: Structure, src: Path = SRC) -> list[str]:
    used = outside_callers(structure, src)
    unused = []
    for package in structure.about:
        init = src / TOP / package / "__init__.py"
        for name in exported_names(ast.parse(init.read_text(encoding="utf8"))):
            if name not in used.get(package, set()):
                unused.append(f"{TOP}.{package}.{name}")
    return unused
