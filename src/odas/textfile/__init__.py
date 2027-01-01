"""Public API of odas.textfile. Other packages import only these names."""

from odas.textfile.textfile import parse, parse_or_raw, read, read_body, write, write_text

__all__ = [
    "parse",
    "parse_or_raw",
    "read",
    "read_body",
    "write",
    "write_text",
]
