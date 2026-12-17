"""The log as the page draws it: newest first, one group per day."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from odas.zaak import LogEntry

# Fixed Dutch names: the system locale differs per server and is shared by threads.
_DAYS = ["ma", "di", "wo", "do", "vr", "za", "zo"]
_MONTHS = ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]


@dataclass
class LogDay:
    datum: str  # JJJJ-MM-DD
    label: str  # "zo 20 sep 2026"
    entries: list[LogEntry] = field(default_factory=list)


def day_label(datum: str) -> str:
    """A day as a person reads it above the log; the raw text when it is no date."""
    try:
        d = date.fromisoformat(datum)
    except ValueError:
        return datum
    return f"{_DAYS[d.weekday()]} {d.day} {_MONTHS[d.month - 1]} {d.year}"


def log_days(entries: list[LogEntry]) -> list[LogDay]:
    """The entries newest first, grouped by day; the order within a day is kept."""
    days: list[LogDay] = []
    for entry in reversed(entries):
        if not days or days[-1].datum != entry.datum:
            days.append(LogDay(entry.datum, day_label(entry.datum)))
        days[-1].entries.append(entry)
    return days


def direction_counts(entries: list[LogEntry], directions: list[str]) -> list[tuple[str, int]]:
    """How many entries each direction has, in the order given."""
    return [(d, sum(1 for e in entries if e.direction == d)) for d in directions]
