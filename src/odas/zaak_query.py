"""The read scope: which cases a viewer may see. One folder scan per request."""

from __future__ import annotations

from odas import access, zaak


def visible(v: access.Viewer) -> list[zaak.Zaak]:
    """The zaken this viewer may open.

    Access comes first, always: the overview narrows this list, so a term can
    never widen what a person sees.
    """
    return [z for z in zaak.list_all() if access.may_access(v, z)]
