#!/usr/bin/env python3
"""Map odas modules to layer packages and find imports that break the layer order.

`tools/structure.yaml` holds the decision; this module only reads it.
The folder a module lives in is its place.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml

from tools.import_graph import ROOT, SRC, TOP, Import, module_files, scan_imports

STRUCTURE_YAML = ROOT / "tools" / "structure.yaml"
ROOT_PACKAGE = "root"
ROOT_MODULES = {"__main__"}  # stay in the top package

ViolationKind = Literal["orphan", "misplaced", "upward", "sibling", "deep"]


@dataclass(frozen=True)
class Structure:
    order: list[list[str]]  # highest layer first
    about: dict[str, str]  # package -> its job
    parts: dict[str, dict[str, str]]  # package -> part -> its job, for a package with parts


@dataclass(frozen=True)
class Violation:
    kind: ViolationKind
    message: str
    file: Path
    line: int


def read_packages(data: dict[str, Any]) -> tuple[dict[str, str], dict[str, dict[str, str]]]:
    """A package is one line of text, or a map with `about` and `parts`."""
    about: dict[str, str] = {}
    parts: dict[str, dict[str, str]] = {}
    for name, spec in data["packages"].items():
        if isinstance(spec, str):
            about[str(name)] = spec
            continue
        about[str(name)] = str(spec["about"])
        parts[str(name)] = {str(part): str(job) for part, job in spec["parts"].items()}
    return about, parts


def load_structure(path: Path = STRUCTURE_YAML) -> Structure:
    data = yaml.safe_load(path.read_text(encoding="utf8"))
    order = [[str(name) for name in layer] for layer in data["layers"]]
    about, parts = read_packages(data)
    if {name for layer in order for name in layer} != set(about):
        raise ValueError(f"{path}: layers and packages name different packages")
    return Structure(order=order, about=about, parts=parts)


def location(module: str, structure: Structure) -> tuple[str | None, str]:
    """The folder a module lives in (None for a top-level module) and its top name there.

    `odas.web.zaken.zaak_view` -> (`web.zaken`, `zaak_view`); a part's own
    `__init__` has the name `__init__`; `odas.fields.base` -> (None, `fields`).
    """
    names = module.split(".")[1:]
    if len(names) < 2 or names[0] not in structure.about:
        return None, names[0]
    package = names[0]
    rest = names[1:]
    if rest[0] in structure.parts.get(package, {}):
        name = rest[1] if len(rest) > 1 else "__init__"
        return f"{package}.{rest[0]}", name
    return package, rest[0]


def package_of(module: str, structure: Structure) -> str | None:
    """The package of a module: the folder it lives in. None for a stray top-level module."""
    if module == TOP:
        return ROOT_PACKAGE
    folder, name = location(module, structure)
    if folder is not None:
        return folder.partition(".")[0]
    if name in ROOT_MODULES:
        return ROOT_PACKAGE
    if name in structure.about:
        return name  # the package's own __init__
    return None


def rank(package: str, structure: Structure) -> int:
    """Lower is higher in the stack. The root sits above every layer."""
    if package == ROOT_PACKAGE:
        return -1
    for index, layer in enumerate(structure.order):
        if package in layer:
            return index
    raise ValueError(f"package {package} is not in the layer order")


def mapping_violations(files: dict[str, Path], structure: Structure) -> list[Violation]:
    found = []
    for module, path in files.items():
        if module == TOP:
            continue
        package = package_of(module, structure)
        folder, _ = location(module, structure)
        if package is None:
            found.append(Violation("orphan", f"{module} is not in the structure", path, 1))
        elif folder in structure.parts:
            message = f"{module} lives in {folder}, outside its parts"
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
