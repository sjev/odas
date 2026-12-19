"""The search box grammar: terms, and quoted phrases that hold together."""

from __future__ import annotations

import shlex


def terms(q: str) -> list[str]:
    """Split the box into terms. Quotes hold a phrase together.

    Public because the wetten box speaks the same grammar: a person learns one
    box, not two.
    """
    try:
        split = [t for t in shlex.split(q) if t]
    except ValueError:  # an unclosed quote, while a person is still typing
        split = [t for t in q.replace('"', " ").replace("'", " ").split() if t]
    found: list[str] = []
    for t in split:  # `status: nieuw` is one term: the space after the colon is habit
        if found and found[-1].endswith(":"):
            found[-1] += t
        else:
            found.append(t)
    return found
