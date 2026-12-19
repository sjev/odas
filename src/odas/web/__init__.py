"""Public API of odas.web. Other packages import only these names."""

from odas.web.core.server import main
from odas.web.log.log_handlers import audit_entry

__all__ = [
    "audit_entry",
    "main",
]
