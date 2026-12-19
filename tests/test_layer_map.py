"""The layer tool maps flat and moved modules alike, parts included, and resolves relative imports.

Module names are made up, so `tools/move.py` never rewrites these strings.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from tools.import_graph import resolve_from
from tools.layers import Structure, load_structure, mapping_violations, package_of

STRUCTURE = """\
layers:
  - [front]
  - [base]
packages:
  front:
    about: The pages.
    parts:
      pages: Every page.
  base: The records.
"""

PLACEMENT = """\
front.pages:
  - page_home
base:
  - card
  - wheels
"""


def structure(tmp_path: Path) -> Structure:
    (tmp_path / "structure.yaml").write_text(STRUCTURE, encoding="utf8")
    (tmp_path / "placement.yaml").write_text(PLACEMENT, encoding="utf8")
    return load_structure(tmp_path / "structure.yaml", tmp_path / "placement.yaml")


def from_node(source: str) -> ast.ImportFrom:
    node = ast.parse(source).body[0]
    assert isinstance(node, ast.ImportFrom)
    return node


def test_a_package_is_one_line_or_a_map_with_parts(tmp_path: Path) -> None:
    s = structure(tmp_path)
    assert s.about == {"front": "The pages.", "base": "The records."}
    assert s.parts == {"front": {"pages": "Every page."}}
    assert s.place == {"page_home": "front.pages", "card": "base", "wheels": "base"}


def test_a_module_maps_by_its_placement_while_flat_and_by_its_folder_once_moved(
    tmp_path: Path,
) -> None:
    s = structure(tmp_path)
    assert package_of("odas.card", s) == "base"
    assert package_of("odas.wheels.spoke", s) == "base"
    assert package_of("odas.base.card", s) == "base"
    assert package_of("odas.base.wheels.spoke", s) == "base"
    assert package_of("odas.front.pages.page_home", s) == "front"
    assert package_of("odas.front.pages", s) == "front"
    assert package_of("odas.base", s) == "base"
    assert package_of("odas.__main__", s) == "root"


def test_a_module_in_the_wrong_folder_outside_a_part_or_not_placed_is_a_violation(
    tmp_path: Path,
) -> None:
    files = {
        "odas.front.pages.card": Path("card.py"),
        "odas.front.page_home": Path("page_home.py"),
        "odas.stray": Path("stray.py"),
        "odas.front.pages": Path("__init__.py"),
    }
    found = [(v.kind, v.file.name) for v in mapping_violations(files, structure(tmp_path))]
    assert found == [
        ("misplaced", "card.py"),
        ("misplaced", "page_home.py"),
        ("orphan", "stray.py"),
    ]


def test_a_placement_in_a_package_with_parts_must_name_the_part(tmp_path: Path) -> None:
    structure(tmp_path)
    (tmp_path / "placement.yaml").write_text("front:\n  - page_home\n", encoding="utf8")
    with pytest.raises(ValueError, match="has parts"):
        load_structure(tmp_path / "structure.yaml", tmp_path / "placement.yaml")


def test_relative_imports_resolve_from_the_module_or_the_package() -> None:
    shell = resolve_from(from_node("from .shell import app"), "odas.__main__", False)
    assert shell == "odas.shell"
    assert resolve_from(from_node("from . import part"), "odas.parts", True) == "odas.parts"
    card = resolve_from(from_node("from ..card import Card"), "odas.base.x", False)
    assert card == "odas.card"
