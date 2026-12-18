"""The `spec` fixture. The harness itself is in `harness.py`."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from spec.harness import Spec


@pytest.fixture
def spec(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Spec]:
    s = Spec(tmp_path, monkeypatch)
    yield s
    unchecked = [line for fx in s.seen for line in fx.unchecked()]
    assert not unchecked, "effects the spec did not check:\n  " + "\n  ".join(unchecked)
