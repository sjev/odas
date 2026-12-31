#!/usr/bin/env python3
"""Print the map of src/odas, or the public surface of one package.

Without a package: the layers and the job of each module. With one: its modules and
exports, plus the routes for `web` and the verbs for `cli`. Nothing is written to
disk, so nothing goes stale. Run: `inv surface` or `inv surface -p mail`.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import typer
from typer.core import TyperArgument, TyperCommand, TyperGroup, TyperOption

from odas.cli import app as cli_app
from tools.import_graph import SRC, TOP, module_files
from tools.layers import Structure, load_structure
from tools.routes import module_routes
from tools.signatures import definition_lines, exported_names, first_line, imported_from

PACKAGE_DIR = SRC / TOP
MAX_HOPS = 5  # re-exports followed before a name counts as not found


def parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf8"))


def structure_section(structure: Structure) -> list[str]:
    lines = [
        "## Structure",
        "",
        "From `tools/structure.yaml`. Layers top down: a package imports only lower layers.",
        "",
    ]
    for number, layer in enumerate(structure.order, start=1):
        lines.append(f"{number}. {', '.join(layer)}")
    return [*lines, ""]


def folder_job(folder: Path, structure: Structure) -> str:
    """A package or part says its job in the structure; another folder in its `__init__`."""
    names = folder.relative_to(PACKAGE_DIR).parts
    if len(names) == 1 and names[0] in structure.about:
        return structure.about[names[0]]
    if len(names) == 2 and names[1] in structure.parts.get(names[0], {}):
        return structure.parts[names[0]][names[1]]
    return first_line(parse(folder / "__init__.py")) or ""


def tree_lines(folder: Path, depth: int, structure: Structure) -> list[str]:
    lines = []
    indent = "  " * depth
    for path in sorted(folder.iterdir()):
        if path.suffix == ".py" and path.name != "__init__.py":
            lines.append(f"{indent}- `{path.name}` {first_line(parse(path)) or ''}".rstrip())
        elif (path / "__init__.py").is_file():
            lines.append(f"{indent}- **{path.name}/** {folder_job(path, structure)}".rstrip())
            lines += tree_lines(path, depth + 1, structure)
    return lines


def tree_section(folder: Path, structure: Structure) -> list[str]:
    root = folder.relative_to(SRC.parent)
    lines = ["## Modules", "", f"Each module's job, from its docstring. Root: `{root}/`.", ""]
    return [*lines, *tree_lines(folder, 0, structure), ""]


def export_lines(name: str, module: str, files: dict[str, Path]) -> list[str]:
    """The signature of an exported name, found by following the imports that re-export it."""
    for _ in range(MAX_HOPS):
        tree = parse(files[module])
        found = definition_lines(name, tree)
        if found:
            return found
        source = imported_from(name, tree)
        if source is None:
            break
        module, name = source
        if f"{module}.{name}" in files:
            doc = first_line(parse(files[f"{module}.{name}"])) or ""
            return [f"{name}  # module: {doc}".rstrip()]
    raise ValueError(f"{module}: cannot find where {name} is defined")


def exports_section(package: str, files: dict[str, Path]) -> list[str]:
    module = f"{TOP}.{package}"
    names = exported_names(parse(files[module]))
    blocks = ["\n".join(export_lines(name, module, files)) for name in names]
    lines = ["## Exports", "", "Signatures without defaults.", ""]
    return [*lines, "```python", "\n\n".join(blocks), "```", ""]


def routes_section(files: dict[str, Path]) -> list[str]:
    routes = []
    for module, path in files.items():
        if module.startswith(f"{TOP}.web."):
            routes += module_routes(module, parse(path))
    routes.sort(key=lambda r: (r.path, r.methods))
    lines = ["## Routes", "", "| Method | Path | Handler | Job |", "|---|---|---|---|"]
    for r in routes:
        lines.append(f"| {r.methods} | `{r.path}` | `{r.module}.{r.handler}` | {r.doc} |")
    return [*lines, ""]


def usage(command: TyperCommand) -> str:
    pieces = []
    for param in command.params:
        if isinstance(param, TyperArgument):
            pieces.append(param.human_readable_name)
        elif isinstance(param, TyperOption):
            pieces.append(f"[{param.opts[0]}]")
    return " ".join(pieces)


def verb_lines(group: TyperGroup, words: str) -> list[str]:
    lines = []
    for name, command in group.commands.items():
        if command.hidden:
            continue
        verb = f"{words} {name}"
        if isinstance(command, TyperGroup):
            lines += verb_lines(command, verb)
            continue
        assert isinstance(command, TyperCommand)
        text = " ".join((command.help or "").split("\n\n")[0].split())
        line = f"{verb} {usage(command)}".rstrip()
        lines.append(f"| `{line}` | {text} |")
    return lines


def verbs_section() -> list[str]:
    group = typer.main.get_command(cli_app)
    assert isinstance(group, TyperGroup)
    lines = ["## CLI verbs", "", "| Verb | Job |", "|---|---|"]
    return [*lines, *verb_lines(group, "odas"), ""]


def render_map() -> str:
    structure = load_structure()
    return "\n".join([*structure_section(structure), *tree_section(PACKAGE_DIR, structure)])


def render_package(package: str) -> str:
    structure = load_structure()
    if package not in structure.about:
        raise SystemExit(f"No package {package!r}. Choose from: {', '.join(structure.about)}")
    files = module_files()
    lines = [f"# {TOP}.{package}: {structure.about[package]}", ""]
    lines += tree_section(PACKAGE_DIR / package, structure)
    lines += exports_section(package, files)
    if package == "web":
        lines += routes_section(files)
    if package == "cli":
        lines += verbs_section()
    return "\n".join(lines)


def main() -> None:
    print(render_package(sys.argv[1]) if len(sys.argv) > 1 else render_map())


if __name__ == "__main__":
    main()
