"""ORION — modular AI assistant backend with composable intelligence primitives.

Author: AXIOM GUARD
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from orion.sdk import Orion, OrionSystem, MemoryHandle, SystemBuilder

__version__ = "1.0.5"
__author__ = "AXIOM GUARD"
__company__ = "AXIOM GUARD"

__all__ = ["Orion", "OrionSystem", "MemoryHandle", "SystemBuilder", "__version__"]

_SDK_EXPORTS = {"Orion", "OrionSystem", "MemoryHandle", "SystemBuilder"}


def __getattr__(name: str) -> Any:
    """Load SDK exports lazily so lightweight CLI diagnostics can start safely."""
    if name not in _SDK_EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    from orion import sdk

    value = getattr(sdk, name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | _SDK_EXPORTS)
