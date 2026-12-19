#!/usr/bin/env python3
"""Rewrite one Python source so it names modules at their new, packaged path.

`tools/move.py` calls this for every file. Edits work on byte offsets, because
`ast` columns count UTF-8 bytes and the sources hold Dutch text.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

TOP = "odas"


@dataclass(frozen=True)
class Move:
    package: str  # the new package, e.g. ai
    modules: dict[
        str, str
    ]  # old dotted module -> new, e.g. odas.summary_jobs -> odas.ai.summary_jobs

    @property
    def package_module(self) -> str:
        return f"{TOP}.{self.package}"


@dataclass
class Rewrite:
    text: str
    changed: bool = False
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Edit:
    start: int  # byte offset
    end: int
    text: str


def offset(lines: list[bytes], line: int, col: int) -> int:
    return sum(len(chunk) for chunk in lines[: line - 1]) + col


def node_edit(lines: list[bytes], node: ast.expr | ast.stmt, text: str) -> Edit:
    assert node.end_lineno is not None and node.end_col_offset is not None
    start = offset(lines, node.lineno, node.col_offset)
    end = offset(lines, node.end_lineno, node.end_col_offset)
    return Edit(start, end, text)


def alias_text(alias: ast.alias) -> str:
    return f"{alias.name} as {alias.asname}" if alias.asname else alias.name


def import_line(base: str, aliases: list[str]) -> str:
    return f"from {base} import {', '.join(aliases)}"


def rewrite_from(node: ast.ImportFrom, move: Move, deep_ok: bool) -> tuple[list[str], list[str]]:
    """New statements for one `from odas... import`, and the local names that now
    refer to the package instead of a module. No statements means no change."""
    base = node.module or ""
    if base in move.modules:
        new_base = move.modules[base] if deep_ok else move.package_module
        return [import_line(new_base, [alias_text(a) for a in node.names])], []
    if base != TOP:
        return [], []
    kept = []
    deep: dict[str, list[str]] = {}  # new parent module -> aliases, e.g. odas.web.core
    renamed = []
    needs_package = False
    for alias in node.names:
        old = f"{TOP}.{alias.name}"
        if old not in move.modules:
            kept.append(alias_text(alias))
        elif deep_ok:
            parent = move.modules[old].rpartition(".")[0]
            deep.setdefault(parent, []).append(alias_text(alias))
        else:
            # Another package reads the module's names off the package instead.
            needs_package = True
            local = alias.asname or alias.name
            if local != move.package:
                renamed.append(local)
    if not deep and not needs_package:
        return [], []
    if needs_package and move.package not in kept:
        kept.append(move.package)
    statements = [import_line(TOP, kept)] if kept else []
    for parent, aliases in deep.items():
        statements.append(import_line(parent, aliases))
    return statements, renamed


def string_edit(text: str, move: Move) -> str:
    for old, new in move.modules.items():
        text = re.sub(rf"(?<![\w.]){re.escape(old)}(?=[.:'\"])", new, text)
    return text


def rewrite_source(source: str, move: Move, deep_ok: bool) -> Rewrite:
    """`deep_ok` is True inside the moved package and outside src (tests, scripts)."""
    tree = ast.parse(source)
    lines = source.encode("utf8").splitlines(keepends=True)
    edits = []
    renamed: list[str] = []
    result = Rewrite(text=source)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0:
            statements, local_names = rewrite_from(node, move, deep_ok)
            if statements:
                joiner = "\n" + " " * node.col_offset
                edits.append(node_edit(lines, node, joiner.join(statements)))
                renamed.extend(local_names)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in move.modules:
                    result.warnings.append(f"line {node.lineno}: `import {alias.name}` by hand")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            segment = ast.get_source_segment(source, node) or ""
            new = string_edit(segment, move)
            if new != segment:
                edits.append(node_edit(lines, node, new))
    edits.extend(rename_edits(tree, lines, renamed, move.package, result.warnings))
    if not edits:
        return result
    data = b"".join(lines)
    for edit in sorted(edits, key=lambda e: e.start, reverse=True):
        data = data[: edit.start] + edit.text.encode("utf8") + data[edit.end :]
    return Rewrite(text=data.decode("utf8"), changed=True, warnings=result.warnings)


def rename_edits(
    tree: ast.Module, lines: list[bytes], renamed: list[str], package: str, warnings: list[str]
) -> list[Edit]:
    """Point `module.name` uses at the package: `summary_jobs.state` -> `ai.state`."""
    if not renamed:
        return []
    edits = []
    attribute_values = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Attribute) or not isinstance(node.value, ast.Name):
            continue
        if node.value.id in renamed:
            attribute_values.add(id(node.value))
            edits.append(node_edit(lines, node.value, package))
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in renamed and id(node) not in attribute_values:
            warnings.append(f"line {node.lineno}: bare use of module `{node.id}` by hand")
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and node.id == package:
            warnings.append(f"line {node.lineno}: `{package}` is already a local name")
        if isinstance(node, ast.arg) and node.arg == package:
            warnings.append(f"line {node.lineno}: `{package}` is already a parameter")
    return edits
