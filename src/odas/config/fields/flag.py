"""The `flag` kind: the day the work waits for the team. Markup in templates/fields/flag.html."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Annotated

from pydantic import BeforeValidator, NonNegativeInt

from odas.config.fields.base import _as_editable
from odas.config.fields.basic import DateField


class FlagField(DateField):
    """An IN sets it; only a person clears it, with the dialog on the zaak page.

    A method that compares with today takes it as an argument: the clock of the org
    reads the config, and the config loads this module.
    """

    type, widget = "flag", "flag"
    overview = False  # the overview draws it in a narrow column of its own
    hint: str = "JJJJ-MM-DD: actie nodig vanaf die dag, een IN zet het"
    days: NonNegativeInt = 1  # how long after today a new flag falls due
    # The dialog is its one control; the edit form leaves it be.
    editable: Annotated[frozenset[str], BeforeValidator(_as_editable)] = frozenset()

    def default_due(self, today: date) -> date:
        return today + timedelta(days=self.days)

    def due(self, value: str) -> date | None:
        """The date on disk; None when the value is empty or unreadable."""
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            return None

    def passed(self, value: str, today: date) -> bool:
        """The team must act now. An unreadable value counts, so no flag is ever lost."""
        if not value.strip():
            return False
        due = self.due(value)
        return due is None or due <= today

    def check(self, key: str, fm: dict[str, str]) -> None:
        super().check(key, fm)
        value = fm.get(key) or ""
        if value.strip() and self.due(value) is None:
            raise ValueError(f"Ongeldige datum voor '{key}': {value}. Gebruik JJJJ-MM-DD.")
