"""ショットを作る方式（backend: clip / image）。各モジュールは render(job) を持つ。"""

from __future__ import annotations

import importlib
from types import ModuleType


def get(name: str) -> ModuleType:
    return importlib.import_module(f"{__name__}.{name}")
