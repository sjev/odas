"""The case list: narrowing by the search box, the order, and the tab counts.

The overview page renders whatever these return, so narrowing and ordering are
decided here and not in a template. `zaak_query.visible` reads the store once
per request; these cut the list it returns. Neither needs an index.

Narrowing finds a known item or filters a facet over frontmatter the app already
parses.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from odas.config import (
    Option,
    RefField,
    RefListField,
    StatusField,
    all_types,
    declared_key,
    default_type_name,
    type_fields,
    type_label,
)
from odas.web.zaken import zaak_columns
from odas.zaken import Zaak, terms


def _newest_first(when: datetime | None) -> tuple[int, float]:
    """Newest first. A zaak without the stamp comes last."""
    return (0, -when.timestamp()) if when else (1, 0.0)


def _flag_first(z: Zaak) -> tuple[int, date]:
    """The earliest day first. An unreadable day is on top, a zaak without a flag last."""
    if z.follow_up is None:
        return (1, date.min)
    return (0, z.follow_up.due or date.min)


# The orders every soort offers, whatever it declares. Every other order is a
# field a person may show as a column. Each key leads with 0 for a value, 1 or
# more for none, so a turned-round order can keep the empty ones last.
BASE_SORTS: dict[str, Callable[[Zaak], Any]] = {
    "aangemaakt": lambda z: _newest_first(z.created),
    "gewijzigd": lambda z: _newest_first(z.modified),
    "ref": lambda z: (0, z.ref),
    "titel": lambda z: (0, z.titel.casefold()),
    zaak_columns.FLAGGED: _flag_first,
}
REF_KEYS = ("zaak", "ref")  # what a person calls the ref in the box
OVERIG = "overig"  # the entry for a soort the config no longer declares
STATUS = "status"  # the kind whose values the search help lists


def _matches(z: Zaak, term: str) -> bool:
    """One term against one zaak. A `sleutel:waarde` term names a key on disk."""
    key, _, value = term.partition(":")
    key, value = key.casefold(), value.casefold()
    if value and key in REF_KEYS:
        return value in z.ref.casefold()
    if value and key in z.frontmatter:
        return value in str(z.frontmatter.get(key) or "").casefold()
    needle = term.casefold()
    return any(needle in h.casefold() for h in (z.ref, z.titel, z.id, *_values(z)))


def _values(z: Zaak) -> list[str]:
    """What a plain word also searches: a person knows the value, not its key.

    Not a secret or an access list, which the overview never shows. Not a ref
    to another zaak: a search for a ref finds that zaak, not its dossier.
    """
    return [
        str(z.frontmatter.get(key) or "")
        for key, f in type_fields(z.soort).items()
        if f.overview and not isinstance(f, RefField | RefListField)
    ]


def status_options() -> list[tuple[str, str]]:
    """(value, label) per status declared; empty when none is.

    The search help lists them: a person types the value on disk, not the label.
    """
    found: dict[str, str] = {}
    for name in all_types():
        for f in type_fields(name).values():
            if f.type == STATUS:
                found.update({o.value: o.label for o in f.options})
    return list(found.items())


def status_counts(zaken: list[Zaak], soort: str) -> list[tuple[Option, int]]:
    """(status, count) per status this soort declares, in that order; empty without one.

    A status without a zaak stays at zero, so the badges never move. A zaak whose
    status is empty or undeclared is in no count, and no badge can hide it.
    """
    fields = type_fields(soort)
    status = fields.get(declared_key(fields, StatusField))
    if status is None:
        return []
    return [(o, len([z for z in zaken if z.status == o.value])) for o in status.options]


def _order(sort: str) -> Callable[[Zaak], Any]:
    """What the list is ordered on. Anything else falls back to the last change: a
    hand-typed address must never produce an error page."""
    if sort in BASE_SORTS:
        return BASE_SORTS[sort]
    f = zaak_columns.candidates().get(sort)
    if f is None:
        return BASE_SORTS[zaak_columns.DEFAULT_SORT]
    return lambda z: f.sort_key(sort, z.frontmatter)


def narrow(zaken: list[Zaak], q: str = "", sort: str = "") -> list[Zaak]:
    """Cut an already-scanned, access-filtered list by the box and the order.

    Split out of `visible` so one page can narrow the same scan twice: once for
    the rows, once loosely for which tabs stand. One folder scan still feeds
    the request.
    """
    for term in terms(q):
        zaken = [z for z in zaken if _matches(z, term)]
    order = _order(sort.removeprefix("-"))
    zaken.sort(key=order, reverse=sort.startswith("-"))
    zaken.sort(key=lambda z: order(z)[0])  # stable: a zaak without a value stays last
    return zaken


def of_soort(zaken: list[Zaak], soort: str) -> list[Zaak]:
    """One page's rows. Empty is every soort; `overig` is every retired one."""
    if not soort:
        return zaken
    if soort == OVERIG and soort not in all_types():
        return [z for z in zaken if z.soort not in all_types()]
    return [z for z in zaken if z.soort == soort]


def soort_counts(zaken: list[Zaak], chosen: str = "") -> list[tuple[str, str, int]]:
    """(soort, label, count) per soort that has zaken: the entries on offer.

    Takes an already-narrowed list, so the counts follow the box and one folder
    scan feeds both the rows and the entries. A soort the config no longer
    declares gets a trailing "Overig": data outlives the schema that made it.
    The soort a person picked stays on the list at zero, so a narrowing that
    empties it never traps them inside it.
    """
    counts = [(name, type_label(name), len(of_soort(zaken, name))) for name in all_types()]
    orphans = [z for z in zaken if z.soort not in all_types()]
    if orphans or chosen == OVERIG:
        counts.append((OVERIG, type_label(OVERIG), len(orphans)))
    return [c for c in counts if c[2] or c[0] == chosen]


def tab_counts(
    zaken: list[Zaak], found: list[Zaak], chosen: str = ""
) -> list[tuple[str, str, int]]:
    """(soort, label, count) per tab. The unnarrowed list decides which tabs stand;
    the narrowed one only counts.

    A search that empties a tab shows it at zero: a missing tab reads as a soort
    that does not exist.
    """
    return [
        (name, label, len(of_soort(found, name))) for name, label, _ in soort_counts(zaken, chosen)
    ]


def open_soort(zaken: list[Zaak], picked: str) -> str:
    """The tab the page opens on: the one a person picked, else the first with zaken.

    There is no tab for every soort at once, so a search that finds only dossiers
    must open on the dossiers, not on an empty first tab.
    """
    if picked:
        return picked
    return next((name for name, _, count in soort_counts(zaken) if count), default_type_name())
