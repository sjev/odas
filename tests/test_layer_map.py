"""The layer tool maps flat and moved modules alike and resolves relative imports.

Module names are made up, so `tools/move.py` never rewrites these strings.
"""

from __future__ import annotations

import ast
from pathlib import Path

from tools.import_graph import resolve_from
from tools.layers import Structure, load_structure, mapping_violations, package_of

YAML = """\
layers:
  - [front]
  - [base]
root:
  __main__: Run it.
packages:
  front:
    about: The pages.
    modules:
      page_home: The home page.
  base:
    about: The records.
    modules:
      card: One record.
      parts:
        __init__: The part kinds.
        wheel: A wheel.
"""


def structure(tmp_path: Path) -> Structure:
    path = tmp_path / "structure.yaml"
    path.write_text(YAML, encoding="utf8")
    return load_structure(path)


def from_node(source: str) -> ast.ImportFrom:
    node = ast.parse(source).body[0]
    assert isinstance(node, ast.ImportFrom)
    return node


def test_the_yaml_tree_lists_subpackage_modules_with_their_job(tmp_path: Path) -> None:
    s = structure(tmp_path)
    assert s.owner == {
        "__main__": "root",
        "page_home": "front",
        "card": "base",
        "parts": "base",
        "parts.wheel": "base",
    }
    assert s.job["parts.wheel"] == "A wheel."


def test_a_module_maps_by_its_name_whether_flat_or_moved(tmp_path: Path) -> None:
    s = structure(tmp_path)
    assert package_of("odas.card", s) == "base"
    assert package_of("odas.base.card", s) == "base"
    assert package_of("odas.base.parts.wheel", s) == "base"
    assert package_of("odas.base", s) == "base"
    assert package_of("odas.__main__", s) == "root"


def test_a_module_in_the_wrong_folder_or_not_listed_is_a_violation(tmp_path: Path) -> None:
    files = {"odas.front.card": Path("card.py"), "odas.stray": Path("stray.py")}
    kinds = [v.kind for v in mapping_violations(files, structure(tmp_path))]
    assert kinds == ["misplaced", "orphan"]


def test_relative_imports_resolve_from_the_module_or_the_package() -> None:
    shell = resolve_from(from_node("from .shell import app"), "odas.__main__", False)
    assert shell == "odas.shell"
    assert resolve_from(from_node("from . import part"), "odas.parts", True) == "odas.parts"
    card = resolve_from(from_node("from ..card import Card"), "odas.base.x", False)
    assert card == "odas.card"
