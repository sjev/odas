"""Public API of odas.clock. Other packages import only these names."""

from odas.clock.clock import local, now, stamp

__all__ = [
    "local",
    "now",
    "stamp",
]
