"""The layer tool maps flat and moved modules alike and resolves relative imports.

Module names are made up, so `tools/move.py` never rewrites these strings.
"""

from __future__ import annotations

import ast

from tools.import_graph import resolve_from
from tools.layers import Layers, packages_of

LAYERS = Layers(
    order=[["front"], ["base"]],
    packages={"front": ["page_*", "card_view"], "base": ["card*"]},
    root=["__main__"],
)


def from_node(source: str) -> ast.ImportFrom:
    node = ast.parse(source).body[0]
    assert isinstance(node, ast.ImportFrom)
    return node


def test_a_flat_module_maps_by_glob_and_a_moved_module_by_its_package() -> None:
    assert packages_of("odas.page_home", LAYERS) == ["front"]
    assert packages_of("odas.base.anything", LAYERS) == ["base"]
    assert packages_of("odas.__main__", LAYERS) == ["root"]


def test_a_module_claimed_by_two_globs_maps_to_both() -> None:
    assert packages_of("odas.card_view", LAYERS) == ["front", "base"]


def test_relative_imports_resolve_from_the_module_or_the_package() -> None:
    assert resolve_from(from_node("from .shell import app"), "odas.__main__", False) == "odas.shell"
    assert resolve_from(from_node("from . import part"), "odas.parts", True) == "odas.parts"
    assert resolve_from(from_node("from ..card import Card"), "odas.base.x", False) == "odas.card"
