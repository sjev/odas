"""docs/surface.md is generated; a stale copy would hide an interface change."""

from tools import surface


def test_surface_file_matches_the_code() -> None:
    committed = surface.OUT.read_text(encoding="utf8")
    assert committed == surface.render(), "docs/surface.md is stale: run `inv surface`"
