"""Shared Jinja2 environment (filters, globals) for all route modules."""

from __future__ import annotations

from datetime import date, datetime
from email.utils import parseaddr
from typing import Any

import markdown as _md
import nh3
from fastapi import Request
from fastapi.templating import Jinja2Templates
from markupsafe import Markup

from odas import PACKAGE_DIR, __version__, config
from odas.config import AnalyticsSettings, Config, get_config, log_fields
from odas.web.core.forms import form_sections, log_form_fields, log_mail_fields
from odas.web.log.log_reply import mailable
from odas.web.zaken import zaak_columns
from odas.wetten import has_wetten

_BASE_DIR = PACKAGE_DIR


def _analytics_for(request: Request) -> AnalyticsSettings | None:
    """The counter for this page, or None when this page must not be counted.

    A counter files the path it loaded on. `/inzien-{token}` carries the key that
    opens a zaak, so tagging that page would put the key in the counter's own
    database. The indiener's pages are therefore never counted.
    """
    if request.url.path.startswith("/inzien-"):
        return None
    return get_config().analytics


def _org_context(request: Request) -> dict[str, object]:
    """Expose the active org profile to every template, resolved per request.

    `demo` rides along: the banner belongs on every page, so no route carries it.
    `analytics` likewise, and it is the only value here that a page may refuse.
    """
    return {"org": Config().org, "demo": get_config().demo, "analytics": _analytics_for(request)}


def addr_name(value: str) -> str:
    """The name out of `Naam <adres>`; the value itself when it carries none.

    A person reads a name. The address stays on disk, where a grep finds it.
    """
    name, addr = parseaddr(value or "")
    return name or addr or value


def fmt_date(value: Any) -> str:
    """Format an ISO date/datetime (or string) as 'YYYY.MM.DD'."""
    if value is None or value == "":
        return ""
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.fromisoformat(str(value))
        except ValueError:
            return str(value)
    if dt.tzinfo is not None:  # a stamp in UTC: the day is the one on the clock of the org
        dt = config.local(dt)
    return f"{dt.year}.{dt.month:02d}.{dt.day:02d}"


def today() -> date:
    """The day on the clock of the org."""
    return config.now().date()


templates = Jinja2Templates(
    directory=str(_BASE_DIR / "templates"), context_processors=[_org_context]
)
templates.env.globals["version"] = __version__
# Callables, not values: an imported macro bypasses context processors, and the
# log form must follow whatever `fields.log` declares for this data dir.
templates.env.globals["log_fields"] = log_fields
templates.env.globals["log_form_fields"] = log_form_fields
templates.env.globals["log_mail_fields"] = log_mail_fields
templates.env.globals["form_sections"] = form_sections
# The table falls back to the config's columns, so a dossier's members need no
# route to pass them; the overview passes the columns a person picked.
templates.env.globals["default_columns"] = zaak_columns.defaults
# A row carries the list it came from, so the back link restores the filter and
# the order. The address is untrusted input; this holds it on this site.
templates.env.globals["same_site"] = zaak_columns.same_site
# A callable: the day changes while the app runs.
templates.env.globals["today"] = today
# The `wetten/` folder is the declaration, so the menu entry follows the disk and
# not a flag. A callable: a law can be fetched long after the app started.
templates.env.globals["has_wetten"] = has_wetten
# A callable, not a dict: imported macros bypass context processors, and the
# badge table now follows the configured schema rather than an import-time copy.
templates.env.filters["dt"] = fmt_date
templates.env.filters["naam"] = addr_name
templates.env.filters["mailable"] = mailable
# nh3 strips raw HTML that python-markdown passes through unchanged; zaak and
# log bodies carry unauthenticated indiener input, so this guards against XSS.
# A link opens a new tab, so a reader who checks a source keeps the zaak page.
templates.env.filters["md"] = lambda text: Markup(
    nh3.clean(
        _md.markdown(text or "", extensions=["nl2br", "tables"]),
        set_tag_attribute_values={"a": {"target": "_blank"}},
    )
)
