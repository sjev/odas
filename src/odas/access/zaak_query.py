"""The read scope: which cases a viewer may see. One folder scan per request."""

from __future__ import annotations

from odas import zaken
from odas.access import access


def visible(v: access.Viewer) -> list[zaken.Zaak]:
    """The zaken this viewer may open.

    Access comes first, always: the overview narrows this list, so a term can
    never widen what a person sees.
    """
    return [z for z in zaken.list_all() if access.may_access(v, z)]
