#!/usr/bin/env python3
"""Map odas modules to layer packages and find imports that break the layer order.

`tools/structure.yaml` holds the decision; this module only reads it. It works on
the flat package and on the moved one, so the same rules run before and after.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml

from tools.import_graph import ROOT, SRC, TOP, Import, module_files, scan_imports

STRUCTURE_YAML = ROOT / "tools" / "structure.yaml"
ROOT_PACKAGE = "root"

ViolationKind = Literal["orphan", "misplaced", "upward", "sibling", "deep"]


@dataclass(frozen=True)
class Structure:
    order: list[list[str]]  # highest layer first
    owner: dict[str, str]  # module name inside its package, e.g. fields.base -> config
    job: dict[str, str]  # module name -> its one responsibility
    about: dict[str, str]  # package -> its responsibility


@dataclass(frozen=True)
class Violation:
    kind: ViolationKind
    message: str
    file: Path
    line: int


def module_entries(data: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Every (module name, package, job) in the yaml tree. A subpackage is a nested map."""
    entries = [(str(name), ROOT_PACKAGE, str(job)) for name, job in data["root"].items()]
    for package, spec in data["packages"].items():
        for name, value in spec["modules"].items():
            if not isinstance(value, dict):
                entries.append((str(name), str(package), str(value)))
                continue
            for sub, job in value.items():
                full = str(name) if sub == "__init__" else f"{name}.{sub}"
                entries.append((full, str(package), str(job)))
    return entries


def load_structure(path: Path = STRUCTURE_YAML) -> Structure:
    data = yaml.safe_load(path.read_text(encoding="utf8"))
    order = [[str(name) for name in layer] for layer in data["layers"]]
    about = {str(name): str(spec["about"]) for name, spec in data["packages"].items()}
    if {name for layer in order for name in layer} != set(about):
        raise ValueError(f"{path}: layers and packages name different packages")
    owner: dict[str, str] = {}
    job: dict[str, str] = {}
    for name, package, text in module_entries(data):
        if name in owner:
            raise ValueError(f"{path}: {name} is listed in {owner[name]} and {package}")
        owner[name] = package
        job[name] = text
    return Structure(order=order, owner=owner, job=job, about=about)


def place(module: str, structure: Structure) -> tuple[str | None, str]:
    """The package folder a module lives in (None while it is flat) and its name there."""
    parts = module.split(".")[1:]
    if len(parts) > 1 and parts[0] in structure.about:
        return parts[0], ".".join(parts[1:])
    return None, ".".join(parts)


def package_of(module: str, structure: Structure) -> str | None:
    """The package the structure puts a module in, or None when it is not listed."""
    if module == TOP:
        return ROOT_PACKAGE
    _, name = place(module, structure)
    if name in structure.owner:
        return structure.owner[name]
    if name in structure.about:
        return name  # the package's own __init__ after the move
    return None


def rank(package: str, structure: Structure) -> int:
    """Lower is higher in the stack. The root sits above every layer."""
    if package == ROOT_PACKAGE:
        return -1
    for index, layer in enumerate(structure.order):
        if package in layer:
            return index
    raise ValueError(f"package {package} is not in the layer order")


def planned(structure: Structure, src: Path = SRC) -> list[str]:
    """Modules the structure lists that do not exist yet."""
    present = {place(module, structure)[1] for module in module_files(src) if module != TOP}
    return sorted(name for name in structure.owner if name not in present)


def mapping_violations(files: dict[str, Path], structure: Structure) -> list[Violation]:
    found = []
    for module, path in files.items():
        package = package_of(module, structure)
        folder, name = place(module, structure)
        if package is None:
            found.append(Violation("orphan", f"{module} is not in the structure", path, 1))
        elif folder is not None and structure.owner.get(name, folder) != folder:
            message = f"{module} lives in {folder}; the structure puts it in {package}"
            found.append(Violation("misplaced", message, path, 1))
    return found


def import_violation(imp: Import, structure: Structure) -> Violation | None:
    # Every module loads the top package anyway, so importing it adds no dependency.
    if imp.imported == TOP:
        return None
    src_pkg = package_of(imp.importer, structure)
    dst_pkg = package_of(imp.imported, structure)
    if src_pkg is None or dst_pkg is None or src_pkg == dst_pkg:
        return None
    arrow = f"{imp.importer} ({src_pkg}) -> {imp.imported} ({dst_pkg})"
    if not imp.runtime:
        arrow += " [late]"
    if rank(dst_pkg, structure) < rank(src_pkg, structure):
        return Violation("upward", arrow, imp.file, imp.line)
    if rank(dst_pkg, structure) == rank(src_pkg, structure):
        return Violation("sibling", arrow, imp.file, imp.line)
    parts = imp.imported.split(".")
    if len(parts) > 2 and parts[1] in structure.about:
        return Violation("deep", f"{arrow}: import from odas.{dst_pkg}", imp.file, imp.line)
    return None


def check(structure: Structure, src: Path = SRC) -> list[Violation]:
    found = mapping_violations(module_files(src), structure)
    for imp in scan_imports(src):
        violation = import_violation(imp, structure)
        if violation:
            found.append(violation)
    return found
