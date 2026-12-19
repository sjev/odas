"""Public API of odas.wetten. Other packages import only these names."""

from odas.wetten.wetten import add, tracked, update
from odas.wetten.wetten_read import article, has_wetten, law, laws, search, toc

__all__ = [
    "add",
    "article",
    "has_wetten",
    "law",
    "laws",
    "search",
    "toc",
    "tracked",
    "update",
]
