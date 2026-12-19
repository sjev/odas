#!/usr/bin/env python3
"""Map odas modules to layer packages and find imports that break the layer order.

`tools/layers.toml` holds the decision; this module only reads it. It works on
the flat package and on the moved one, so the same rules run before and after.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Literal

from tools.import_graph import ROOT, SRC, TOP, Import, module_files, scan_imports

LAYERS_TOML = ROOT / "tools" / "layers.toml"
ROOT_PACKAGE = "root"

ViolationKind = Literal["orphan", "double", "upward", "sibling", "deep"]


@dataclass(frozen=True)
class Layers:
    order: list[list[str]]  # highest layer first
    packages: dict[str, list[str]]  # package name -> module name globs
    root: list[str]  # module globs that stay in the top package


@dataclass(frozen=True)
class Violation:
    kind: ViolationKind
    message: str
    file: Path
    line: int


def load_layers(path: Path = LAYERS_TOML) -> Layers:
    data = tomllib.loads(path.read_text(encoding="utf8"))
    order = [[str(name) for name in layer] for layer in data["order"]]
    packages = {str(name): [str(g) for g in globs] for name, globs in data["packages"].items()}
    root = [str(g) for g in data.get("root", [])]
    in_order = {name for layer in order for name in layer}
    if in_order != set(packages):
        raise ValueError(f"{path}: order and [packages] name different packages")
    return Layers(order=order, packages=packages, root=root)


def packages_of(module: str, layers: Layers) -> list[str]:
    """Every package that claims the module. Exactly one is valid."""
    if module == TOP:
        return [ROOT_PACKAGE]
    first = module.split(".")[1]
    # After the move the package name is the first part: odas.store.zaak.
    if first in layers.packages:
        return [first]
    found = [
        name for name, globs in layers.packages.items() if any(fnmatchcase(first, g) for g in globs)
    ]
    if any(fnmatchcase(first, g) for g in layers.root):
        found.append(ROOT_PACKAGE)
    return found


def rank(package: str, layers: Layers) -> int:
    """Lower is higher in the stack. The root sits above every layer."""
    if package == ROOT_PACKAGE:
        return -1
    for index, layer in enumerate(layers.order):
        if package in layer:
            return index
    raise ValueError(f"package {package} is not in the layer order")


def mapping_violations(files: dict[str, Path], layers: Layers) -> list[Violation]:
    found = []
    for module, path in files.items():
        if module == TOP:
            continue
        owners = packages_of(module, layers)
        if not owners:
            found.append(Violation("orphan", f"{module} maps to no package", path, 1))
        elif len(owners) > 1:
            message = f"{module} maps to {', '.join(owners)}"
            found.append(Violation("double", message, path, 1))
    return found


def import_violation(imp: Import, layers: Layers) -> Violation | None:
    # Every module loads the top package anyway, so importing it adds no dependency.
    if imp.imported == TOP:
        return None
    source = packages_of(imp.importer, layers)
    target = packages_of(imp.imported, layers)
    if len(source) != 1 or len(target) != 1 or source == target:
        return None
    src_pkg, dst_pkg = source[0], target[0]
    arrow = f"{imp.importer} ({src_pkg}) -> {imp.imported} ({dst_pkg})"
    if not imp.runtime:
        arrow += " [late]"
    if rank(dst_pkg, layers) < rank(src_pkg, layers):
        return Violation("upward", arrow, imp.file, imp.line)
    if rank(dst_pkg, layers) == rank(src_pkg, layers):
        return Violation("sibling", arrow, imp.file, imp.line)
    parts = imp.imported.split(".")
    if len(parts) > 2 and parts[1] in layers.packages:
        return Violation("deep", f"{arrow}: import from odas.{dst_pkg}", imp.file, imp.line)
    return None


def check(layers: Layers, src: Path = SRC) -> list[Violation]:
    found = mapping_violations(module_files(src), layers)
    for imp in scan_imports(src):
        violation = import_violation(imp, layers)
        if violation:
            found.append(violation)
    return found
