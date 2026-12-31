"""The surface tool follows each export to its definition, through every re-export."""

import pytest

from tools import surface
from tools.layers import load_structure


@pytest.mark.parametrize("package", load_structure().about)
def test_every_package_prints_its_surface(package: str) -> None:
    assert "## Exports" in surface.render_package(package)


def test_the_map_names_every_package() -> None:
    printed = surface.render_map()
    assert all(f"**{package}/**" in printed for package in load_structure().about)
