"""The `sandbox` fixture. The harness itself is in `harness.py`."""

from __future__ import annotations

from pathlib import Path

import pytest

from spec.harness import Sandbox


@pytest.fixture
def sandbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Sandbox:
    return Sandbox(tmp_path, monkeypatch)
