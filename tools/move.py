#!/usr/bin/env python3
"""Move one layer package out of the flat src/odas, as tools/placement.yaml places it.

Run on a clean tree: `uv run python -m tools.move ai`. It runs `git mv`, writes
the package `__init__.py` and one per part, rewrites imports, patch paths and the
entry point, then sorts imports with ruff. A package that is already moved is left alone.
Undo a run with `git reset --hard`: the clean tree check makes that safe.
"""

from __future__ import annotations

import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from tools.check_layers import crossing
from tools.import_graph import ROOT, SRC, TOP, module_files, module_name, scan_imports
from tools.layers import Structure, load_structure, package_of
from tools.source_rewrite import Move, rewrite_source, string_edit

PACKAGE_DIR = SRC / TOP
OTHER_SOURCES = [ROOT / "tests", ROOT / "scripts"]


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True)
    return done.stdout


def flat_entries(package: str, structure: Structure) -> list[Path]:
    """The top-level modules and subpackages of src/odas that belong to `package`."""
    found = []
    for path in sorted(PACKAGE_DIR.iterdir()):
        is_module = path.suffix == ".py" and path.stem not in ("__init__", "__main__")
        is_subpackage = (path / "__init__.py").is_file()
        if (is_module or is_subpackage) and package_of(f"{TOP}.{path.stem}", structure) == package:
            found.append(path)
    return found


def folder_of(entry: Path, structure: Structure) -> Path:
    """The package folder, or its part folder, that a flat entry moves into."""
    return PACKAGE_DIR.joinpath(*structure.place[entry.stem].split("."))


def new_path(path: Path, entries: list[Path], structure: Structure) -> Path:
    for entry in entries:
        if path == entry or entry in path.parents:
            return folder_of(entry, structure) / path.relative_to(PACKAGE_DIR)
    return path


def write_part_inits(package: str, structure: Structure) -> list[Path]:
    """One `__init__.py` per part, holding the part's job from the structure."""
    written = []
    for part, job in structure.parts.get(package, {}).items():
        folder = PACKAGE_DIR / package / part
        folder.mkdir(exist_ok=True)
        init = folder / "__init__.py"
        init.write_text(f'"""{job}"""\n', encoding="utf8")
        written.append(init)
    return written


def exports(package: str, structure: Structure) -> dict[str, list[str]]:
    """Module -> names that other packages use. Exits on a name two modules export."""
    by_module: dict[str, set[str]] = defaultdict(set)
    for _, target, imp in crossing(scan_imports(), structure):
        if target == package and imp.names:
            by_module[imp.imported].update(imp.names)
    sources: dict[str, list[str]] = defaultdict(list)
    for module, names in by_module.items():
        for name in names:
            sources[name].append(module)
    clashes = {name: mods for name, mods in sources.items() if len(mods) > 1}
    if clashes:
        sys.exit(f"names exported by two modules, rename one first: {clashes}")
    return {module: sorted(names) for module, names in sorted(by_module.items())}


def init_text(package: str, names: dict[str, list[str]], move: Move) -> str:
    lines = [f'"""Public API of odas.{package}. Other packages import only these names."""', ""]
    for module, module_names in names.items():
        lines.append(f"from {move.modules[module]} import {', '.join(module_names)}")
    every = sorted(name for module_names in names.values() for name in module_names)
    lines += ["", "__all__ = ["]
    lines += [f'    "{name}",' for name in every]
    lines += ["]", ""]
    return "\n".join(lines)


def source_files() -> list[Path]:
    files = sorted(PACKAGE_DIR.rglob("*.py"))
    for folder in OTHER_SOURCES:
        files += sorted(folder.rglob("*.py"))
    return files


def main() -> None:
    package = sys.argv[1]
    structure = load_structure()
    if package not in structure.about:
        sys.exit(f"{package} is not a package in tools/structure.yaml")
    if (PACKAGE_DIR / package / "__init__.py").exists():
        print(f"odas.{package} is already moved")
        return
    if git("status", "--porcelain"):
        sys.exit("the tree has changes: commit or stash them first")
    entries = flat_entries(package, structure)
    modules = {
        name: module_name(new_path(path, entries, structure), SRC)
        for name, path in module_files().items()
        if new_path(path, entries, structure) != path
    }
    move = Move(package=package, modules=modules)
    names = exports(package, structure)

    rewritten: dict[Path, str] = {}
    for path in source_files():
        if path.is_relative_to(PACKAGE_DIR):
            deep_ok = package_of(module_name(path, SRC), structure) == package
        else:
            deep_ok = True
        result = rewrite_source(path.read_text(encoding="utf8"), move, deep_ok)
        for warning in result.warnings:
            print(f"{path.relative_to(ROOT)}: {warning}")
        if result.changed:
            rewritten[new_path(path, entries, structure)] = result.text

    (PACKAGE_DIR / package).mkdir()
    part_inits = write_part_inits(package, structure)
    for entry in entries:
        git("mv", str(entry), str(new_path(entry, entries, structure)))
    for path, text in rewritten.items():
        path.write_text(text, encoding="utf8")
    init = PACKAGE_DIR / package / "__init__.py"
    init.write_text(init_text(package, names, move), encoding="utf8")
    pyproject = ROOT / "pyproject.toml"
    pyproject.write_text(string_edit(pyproject.read_text(encoding="utf8"), move), encoding="utf8")
    touched = [str(p) for p in [*rewritten, init, *part_inits]]
    subprocess.run(
        ["ruff", "check", "--fix", "--select", "I,RUF022", *touched], cwd=ROOT, check=True
    )
    subprocess.run(["ruff", "format", *touched], cwd=ROOT, check=True)
    git("add", "-A", "src", "tests", "scripts", "pyproject.toml")
    print(f"moved {len(modules)} modules into odas.{package}, rewrote {len(rewritten)} files")


if __name__ == "__main__":
    main()
