"""Layout 13 → 14: the flag on a zaak is a date.

`opvolgen: ja` marked a zaak that waits for the team. The key now holds the day
the team must act, so the overview can tell an old flag from a new one.

This script gives each `ja` the day after the flag was set, which is what an IN
does in a data dir that declares no `days:`. The audit trail holds the day it was
set. The step to layout 13 set flags without an audit line; there the newest IN
is the day. A flag with neither gets today. `prullenbak/` is migrated too.

Stdlib only, so a migration keeps running against a data dir the app cannot load.
Dry run by default; pass `apply` to write. Idempotent: a second run reports zero
actions.
"""

from __future__ import annotations

import re
import sys
from datetime import date, timedelta
from pathlib import Path

VERSION_RE = re.compile(r"^version:\s*13\b", re.MULTILINE)
STORES = ("zaken", "prullenbak")
# The whole line: the hint comment behind the value describes the old one.
FLAG = re.compile(r"^opvolgen:[ \t]*[\"']?ja[\"']?[ \t]*(?:#.*)?$", re.MULTILINE)
# `Opvolgen gewijzigd: — → ja`, or the same change inside an `index bewerkt (…)` line.
SET = re.compile(r"^(\d{4}-\d{2}-\d{2}) .*\bOpvolgen(?: gewijzigd)?: — → ja\b", re.MULTILINE)
# JJJJ-MM-DD-A-IN-slug; a legacy name has no letter.
ENTRY_IN = re.compile(r"^(\d{4}-\d{2}-\d{2})-(?:[A-Za-z]-)?IN-")


def folders(data_dir: Path) -> list[Path]:
    """Every record folder that holds an index.md, in both stores."""
    return sorted(
        p
        for store in STORES
        if (data_dir / store).is_dir()
        for p in (data_dir / store).iterdir()
        if p.is_dir() and (p / "index.md").is_file()
    )


def _day(text: str) -> date | None:
    """A hand-made name can hold a day that does not exist; it must not stop the upgrade."""
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _set_by_audit(folder: Path) -> date | None:
    """The last time the trail says the flag went up."""
    trail = folder / "audit.log"
    if not trail.is_file():
        return None
    found = SET.findall(trail.read_text(encoding="utf8", errors="replace"))
    return _day(found[-1]) if found else None


def _newest_in(folder: Path) -> date | None:
    log = folder / "log"
    if not log.is_dir():
        return None
    matches = [ENTRY_IN.match(p.name) for p in log.iterdir()]
    days = [_day(m.group(1)) for m in matches if m]
    return max((d for d in days if d), default=None)


def due(folder: Path) -> date:
    """The day after the flag was set."""
    was_set = _set_by_audit(folder) or _newest_in(folder) or date.today()
    return was_set + timedelta(days=1)


def date_record(folder: Path, apply: bool) -> int:
    """Put the date in place of `ja`; the next save writes the hint behind it."""
    index = folder / "index.md"
    text = index.read_text(encoding="utf8")
    head, fence, rest = text.partition("\n---")
    if not text.startswith("---") or not fence or not FLAG.search(head):
        return 0
    line = f"opvolgen: {due(folder).isoformat()}"
    if apply:
        index.write_text(FLAG.sub(line, head) + fence + rest, encoding="utf8")
    print(f"  {'' if apply else '[dry] '}{line} {index}")
    return 1


def stamp(config: Path, apply: bool) -> int:
    text = config.read_text(encoding="utf8")
    new = VERSION_RE.sub("version: 14", text)
    if new == text:
        return 0
    if apply:
        config.write_text(new, encoding="utf8")
    print(f"  {'' if apply else '[dry] '}version 14 {config}")
    return 1


def main(data_dir: Path, apply: bool) -> int:
    config = data_dir / ".app" / "config.yaml"
    if not config.is_file():
        sys.exit(f"ERROR: {config} not found. Is {data_dir} an ODAS data dir?")

    found = folders(data_dir)
    print(f"Data dir: {data_dir}  ({len(found)} record folders)\n")
    changed = sum(date_record(f, apply) for f in found) + stamp(config, apply)

    print(f"\n{changed} file(s) {'changed' if apply else 'to change'}.")
    if not apply and changed:
        print("Dry run — pass --apply to write.")
    return changed
