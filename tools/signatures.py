#!/usr/bin/env python3
"""Render one Python definition as its signature: no bodies, no defaults.

`tools/surface.py` uses this for every name a package exports.
"""

from __future__ import annotations

import ast
import copy

SHORT_VALUE = 60  # a longer constant value is shown as `...`


def is_public(name: str) -> bool:
    return not name.startswith("_")


def first_line(node: ast.AST) -> str | None:
    """The first paragraph of a docstring on one line, or None when there is none."""
    if not isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
        return None
    doc = ast.get_docstring(node)
    if not doc:
        return None
    paragraph = doc.strip().split("\n\n")[0]
    return " ".join(paragraph.split())


def signature(fn: ast.FunctionDef | ast.AsyncFunctionDef, indent: str) -> list[str]:
    # Defaults are dropped: typer and FastAPI put help text and Depends() there,
    # which buries the types a reader is looking for.
    args = copy.deepcopy(fn.args)
    args.defaults = []
    args.kw_defaults = [None] * len(args.kwonlyargs)
    lines = []
    for deco in fn.decorator_list:
        lines.append(f"{indent}@{ast.unparse(deco)}")
    prefix = "async def" if isinstance(fn, ast.AsyncFunctionDef) else "def"
    returns = f" -> {ast.unparse(fn.returns)}" if fn.returns else ""
    doc = first_line(fn)
    body = f'\n{indent}    """{doc}"""' if doc else " ..."
    lines.append(f"{indent}{prefix} {fn.name}({ast.unparse(args)}){returns}:{body}")
    return lines


def class_lines(cls: ast.ClassDef) -> list[str]:
    lines = [f"@{ast.unparse(d)}" for d in cls.decorator_list]
    bases = ", ".join(ast.unparse(b) for b in cls.bases)
    lines.append(f"class {cls.name}({bases}):" if bases else f"class {cls.name}:")
    doc = first_line(cls)
    if doc:
        lines.append(f'    """{doc}"""')
    for item in cls.body:
        if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
            lines.append(f"    {item.target.id}: {ast.unparse(item.annotation)}")
        elif isinstance(item, ast.Assign):
            # Enum members and class constants: the names are the interface.
            for target in item.targets:
                if isinstance(target, ast.Name) and is_public(target.id):
                    lines.append(f"    {target.id} = ...")
        elif isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef) and (
            is_public(item.name) or item.name == "__init__"
        ):
            lines.extend(signature(item, "    "))
    if len(lines) == len(cls.decorator_list) + 1:
        lines.append("    ...")
    return lines


def assign_line(name: str, node: ast.Assign | ast.AnnAssign) -> str:
    """`NAME: type` or `NAME = value`; a long value becomes `...`."""
    if isinstance(node, ast.AnnAssign):
        return f"{name}: {ast.unparse(node.annotation)}"
    value = ast.unparse(node.value)
    if len(value) > SHORT_VALUE:
        value = "..."
    return f"{name} = {value}"


def definition_lines(name: str, tree: ast.Module) -> list[str] | None:
    """The signature of `name` as `tree` defines it at top level, or None."""
    for node in tree.body:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == name:
            return signature(node, "")
        if isinstance(node, ast.ClassDef) and node.name == name:
            return class_lines(node)
        if isinstance(node, ast.Assign | ast.AnnAssign):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = [target.id for target in targets if isinstance(target, ast.Name)]
            if name in names:
                return [assign_line(name, node)]
    return None


def imported_from(name: str, tree: ast.Module) -> tuple[str, str] | None:
    """(module, original name) when `tree` imports `name` with an absolute import."""
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            for alias in node.names:
                if (alias.asname or alias.name) == name:
                    return node.module, alias.name
    return None


def exported_names(tree: ast.Module) -> list[str]:
    """The names in `__all__`."""
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.List | ast.Tuple):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if targets == ["__all__"]:
                return [ast.literal_eval(item) for item in node.value.elts]
    return []
