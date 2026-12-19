"""The layer tool maps flat and moved modules alike and resolves relative imports."""

from __future__ import annotations

import ast

from tools.import_graph import resolve_from
from tools.layers import Layers, packages_of

LAYERS = Layers(
    order=[["web"], ["store"]],
    packages={"web": ["routes_*", "zaak_view"], "store": ["zaak*"]},
    root=["__main__"],
)


def from_node(source: str) -> ast.ImportFrom:
    node = ast.parse(source).body[0]
    assert isinstance(node, ast.ImportFrom)
    return node


def test_a_flat_module_maps_by_glob_and_a_moved_module_by_its_package() -> None:
    assert packages_of("odas.routes_zaak", LAYERS) == ["web"]
    assert packages_of("odas.store.anything", LAYERS) == ["store"]
    assert packages_of("odas.__main__", LAYERS) == ["root"]


def test_a_module_claimed_by_two_globs_maps_to_both() -> None:
    assert packages_of("odas.zaak_view", LAYERS) == ["web", "store"]


def test_relative_imports_resolve_from_the_module_or_the_package() -> None:
    assert resolve_from(from_node("from .cli import app"), "odas.__main__", False) == "odas.cli"
    assert resolve_from(from_node("from . import base"), "odas.fields", True) == "odas.fields"
    assert resolve_from(from_node("from ..zaak import Zaak"), "odas.store.x", False) == "odas.zaak"
