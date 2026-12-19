#!/usr/bin/env python3
"""Read the odas import graph from source: who imports what, where, and which names.

Plain `ast`, so the report can name the file, the line and the names used.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
TOP = "odas"


@dataclass(frozen=True)
class Import:
    importer: str  # dotted module, e.g. odas.documents
    imported: str  # dotted module, e.g. odas.summary_jobs
    names: tuple[str, ...]  # names used from `imported`; empty when none are known
    file: Path
    line: int
    # An import inside a function or under TYPE_CHECKING does not run at import
    # time, so it cannot cause an import cycle. It is still a dependency.
    runtime: bool


def module_name(path: Path, src: Path) -> str:
    parts = list(path.relative_to(src).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def module_files(src: Path = SRC) -> dict[str, Path]:
    return {module_name(p, src): p for p in sorted((src / TOP).rglob("*.py"))}


def late_import_lines(tree: ast.Module) -> set[int]:
    """Lines of imports that do not run at import time."""
    late: set[int] = set()
    for node in ast.walk(tree):
        in_function = isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        type_only = (
            isinstance(node, ast.If)
            and isinstance(node.test, ast.Name)
            and node.test.id == "TYPE_CHECKING"
        )
        if not (in_function or type_only):
            continue
        for child in ast.walk(node):
            if isinstance(child, ast.Import | ast.ImportFrom):
                late.add(child.lineno)
    return late


def attributes_used(tree: ast.Module, alias: str) -> tuple[str, ...]:
    # shortcut: ignores scopes, so a local that shadows the alias adds names;
    # upgrade if the report shows names that do not exist.
    used = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Attribute) or not isinstance(node.value, ast.Name):
            continue
        if node.value.id == alias:
            used.add(node.attr)
    return tuple(sorted(used))


def resolve_from(node: ast.ImportFrom, importer: str, is_package: bool) -> str:
    """The absolute module a `from ... import` statement reads from."""
    if node.level == 0:
        return node.module or ""
    parts = importer.split(".")
    if not is_package:
        parts.pop()
    if node.level > 1:
        parts = parts[: len(parts) - (node.level - 1)]
    if node.module:
        parts.append(node.module)
    return ".".join(parts)


def file_imports(module: str, path: Path, modules: set[str]) -> list[Import]:
    tree = ast.parse(path.read_text(encoding="utf8"))
    late = late_import_lines(tree)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == TOP:
                    found.append(
                        Import(module, alias.name, (), path, node.lineno, node.lineno not in late)
                    )
        elif isinstance(node, ast.ImportFrom):
            base = resolve_from(node, module, path.name == "__init__.py")
            if base.split(".")[0] != TOP:
                continue
            runtime = node.lineno not in late
            names = []
            for alias in node.names:
                submodule = f"{base}.{alias.name}"
                if submodule in modules:
                    used = attributes_used(tree, alias.asname or alias.name)
                    found.append(Import(module, submodule, used, path, node.lineno, runtime))
                else:
                    names.append(alias.name)
            if names:
                found.append(Import(module, base, tuple(names), path, node.lineno, runtime))
    return found


def scan_imports(src: Path = SRC) -> list[Import]:
    files = module_files(src)
    found = []
    for module, path in files.items():
        found.extend(file_imports(module, path, set(files)))
    return found
