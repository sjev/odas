#!/usr/bin/env python3
"""Print the layer report for src/odas: violations, cross-package names, cycles.

A dry run: it reads `tools/structure.yaml` and `tools/placement.yaml` and changes
nothing. To try a design option, pass another structure yaml path. Run: `uv run python -m tools.check_layers [path]`.
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

from tools.import_graph import ROOT, TOP, Import, module_files, scan_imports
from tools.layers import (
    STRUCTURE_YAML,
    Structure,
    Violation,
    check,
    load_structure,
    package_of,
    planned,
)


def crossing(imports: list[Import], structure: Structure) -> list[tuple[str, str, Import]]:
    """Imports between two different packages, as (source, target, import)."""
    found = []
    for imp in imports:
        if imp.imported == TOP:
            continue
        source = package_of(imp.importer, structure)
        target = package_of(imp.imported, structure)
        if source and target and source != target:
            found.append((source, target, imp))
    return found


def mapping_section(structure: Structure) -> list[str]:
    members: dict[str, list[str]] = defaultdict(list)
    for module in module_files():
        if module != TOP:
            members[package_of(module, structure) or "?"].append(module.removeprefix("odas."))
    lines = ["## Mapping", ""]
    for package in sorted(members):
        modules = members[package]
        lines.append(f"- **{package}** ({len(modules)}): {', '.join(modules)}")
    return [*lines, ""]


def planned_section(structure: Structure) -> list[str]:
    names = planned(structure)
    lines = [f"## Planned modules, not written yet ({len(names)})", ""]
    for name in names:
        lines.append(f"- {structure.place[name]}.{name}")
    return [*lines, ""]


def violation_section(violations: list[Violation]) -> list[str]:
    lines = [f"## Violations ({len(violations)})", ""]
    for v in sorted(violations, key=lambda v: (v.kind, str(v.file), v.line)):
        where = f"{v.file.relative_to(ROOT)}:{v.line}"
        lines.append(f"- {v.kind}: {v.message} — `{where}`")
    return [*lines, ""]


def names_section(cross: list[tuple[str, str, Import]]) -> list[str]:
    # target package -> "module.name" -> importing packages
    used: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for source, target, imp in cross:
        short = imp.imported.removeprefix("odas.")
        for name in imp.names or ("(whole module)",):
            used[target][f"{short}.{name}"].add(source)
    lines = ["## Names used by another package", ""]
    for target in sorted(used):
        names = used[target]
        lines.append(f"### {target} ({len(names)})")
        lines.append("")
        for name in sorted(names):
            lines.append(f"- `{name}` ← {', '.join(sorted(names[name]))}")
        lines.append("")
    return lines


def reaches(start: str, goal: str, edges: set[tuple[str, str]]) -> bool:
    seen = {start}
    todo = [start]
    while todo:
        node = todo.pop()
        if node == goal:
            return True
        for a, b in edges:
            if a == node and b not in seen:
                seen.add(b)
                todo.append(b)
    return False


def cycle_section(cross: list[tuple[str, str, Import]]) -> list[str]:
    """Package edges on a cycle of runtime imports: these break once __init__ re-exports."""
    edges = {(source, target) for source, target, imp in cross if imp.runtime}
    on_cycle = sorted((a, b) for a, b in edges if reaches(b, a, edges))
    lines = ["## Package edges on a runtime import cycle", ""]
    for a, b in on_cycle:
        sites = {
            (imp.file, imp.line)
            for source, target, imp in cross
            if (source, target) == (a, b) and imp.runtime
        }
        lines.append(f"- {a} → {b}: {len(sites)} import statements")
    if not on_cycle:
        lines.append("None.")
    return [*lines, ""]


def graph_section(cross: list[tuple[str, str, Import]]) -> list[str]:
    counts: dict[tuple[str, str], int] = defaultdict(int)
    for source, target, _ in cross:
        counts[(source, target)] += 1
    lines = ["## Package edges (import statements)", ""]
    for (a, b), count in sorted(counts.items()):
        lines.append(f"- {a} → {b}: {count}")
    return [*lines, ""]


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else STRUCTURE_YAML
    structure = load_structure(path)
    imports = scan_imports()
    cross = crossing(imports, structure)
    lines = ["# Layer report", "", f"Decision file: `{path}`", ""]
    lines += mapping_section(structure)
    lines += violation_section(check(structure))
    lines += planned_section(structure)
    lines += graph_section(cross)
    lines += cycle_section(cross)
    lines += names_section(cross)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
