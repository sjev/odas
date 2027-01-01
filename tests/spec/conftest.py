"""The `sandbox` and `server` fixtures. Their code is in `harness.py` and `server.py`."""

from __future__ import annotations

from pathlib import Path

import pytest

from spec.harness import Sandbox
from spec.server import Server


@pytest.fixture
def sandbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Sandbox:
    return Sandbox(tmp_path, monkeypatch)


@pytest.fixture
def server(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Server:
    return Server(tmp_path_factory.mktemp("server"), monkeypatch)
