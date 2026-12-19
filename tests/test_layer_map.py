"""The layer tool maps each module by its folder, parts included, and resolves relative imports."""

from __future__ import annotations

import ast
from pathlib import Path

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


def structure(tmp_path: Path) -> Structure:
    (tmp_path / "structure.yaml").write_text(STRUCTURE, encoding="utf8")
    return load_structure(tmp_path / "structure.yaml")


def from_node(source: str) -> ast.ImportFrom:
    node = ast.parse(source).body[0]
    assert isinstance(node, ast.ImportFrom)
    return node


def test_a_package_is_one_line_or_a_map_with_parts(tmp_path: Path) -> None:
    s = structure(tmp_path)
    assert s.about == {"front": "The pages.", "base": "The records."}
    assert s.parts == {"front": {"pages": "Every page."}}


def test_a_module_maps_by_its_folder(tmp_path: Path) -> None:
    s = structure(tmp_path)
    assert package_of("odas.base.card", s) == "base"
    assert package_of("odas.base.wheels.spoke", s) == "base"
    assert package_of("odas.front.pages.page_home", s) == "front"
    assert package_of("odas.front.pages", s) == "front"
    assert package_of("odas.base", s) == "base"
    assert package_of("odas.__main__", s) == "root"
    assert package_of("odas.card", s) is None


def test_a_module_outside_a_part_or_outside_every_package_is_a_violation(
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
        ("misplaced", "page_home.py"),
        ("orphan", "stray.py"),
    ]


def test_relative_imports_resolve_from_the_module_or_the_package() -> None:
    shell = resolve_from(from_node("from .shell import app"), "odas.__main__", False)
    assert shell == "odas.shell"
    assert resolve_from(from_node("from . import part"), "odas.parts", True) == "odas.parts"
    card = resolve_from(from_node("from ..card import Card"), "odas.base.x", False)
    assert card == "odas.card"
