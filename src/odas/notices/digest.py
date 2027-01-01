"""The daily digest: each person gets one mail with the cases that wait for them.

A case waits when its follow-up date has passed. A coordinator gets every case. A
`behandelaar` gets their own cases when the Admin page says so. ODAS keeps no
record of a digest: each run mails everyone. It changes no case, because an audit
line would stamp `gewijzigd`.

The flag alone decides, not the status: an `IN` on a closed case sets the flag too,
and that message needs an answer. A case repeats each day on purpose. The way to
stop the mail is to clear the flag or to choose a new date.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from jinja2 import Environment, FileSystemLoader

from odas import config, mail, zaken
from odas.access import User, handle
from odas.config import get_config
from odas.notices.digest_settings import load_digest_settings
from odas.notices.mention import SUBJECT_TAG, handles_in, resolve

log = logging.getLogger(__name__)

# Written out here: `strftime` follows the locale of the server, which may not be Dutch.
MONTHS = (
    "januari", "februari", "maart", "april", "mei", "juni",
    "juli", "augustus", "september", "oktober", "november", "december",
)  # fmt: skip
STAYS = (
    "Een zaak blijft in dit overzicht staan tot iemand de datum bij Opvolgen wijzigt of verwijdert."
)
AUTOMATIC = (
    "Dit is een automatisch bericht. Werk de zaak bij in ODAS en beantwoord deze e-mail niet."
)


@dataclass
class WaitingCase:
    """One row of the mail."""

    ref: str
    titel: str
    behandelaar: str  # as the mail shows it, with the reason when that person gets no mail
    owner: User | None  # None when the field names no one, or not one team member
    due: date | None  # None when the date on disk is unreadable
    age: str
    link: str


@dataclass
class Digest:
    """One mail to one person."""

    to: str
    subject: str
    heading: str
    intro: str
    footer: list[str]  # one item per line; the first says why this person gets the mail
    cases: list[WaitingCase]

    def text(self) -> str:
        """The plain text, for a dry run and for a mail program without HTML."""
        lines = [self.heading, "", self.intro, ""]
        for c in self.cases:
            lines += [f"- {c.ref} {c.titel}", f"  {c.behandelaar}, {c.age}", f"  {c.link}"]
        return "\n".join([*lines, "", "--", *self.footer, ""])


def site_url() -> str:
    """The address people open ODAS at. A cron job has no request to read it from."""
    parts = urlsplit(get_config().oidc.redirect_uri)
    return f"{parts.scheme}://{parts.netloc}" if parts.netloc else ""


def _owner(z: zaken.Zaak, team: list[User]) -> tuple[User | None, str]:
    """The team member the `behandelaar` field names in full, and the words for the mail."""
    name = " ".join((z.behandelaar or "").split())
    if not name:
        return None, "geen behandelaar"
    named = [u for u in team if handle(u).lower() == name.replace(" ", ".").lower()]
    if not named:
        return None, f"{name} (niet in team)"
    if len(named) > 1:
        return None, f"{name} (naam dubbel in team)"
    return named[0], name


def _age(due: date | None) -> str:
    if due is None:
        return "datum onleesbaar"
    days = (config.now().date() - due).days
    if days == 0:
        return "vandaag"
    return "1 dag" if days == 1 else f"{days} dagen"


def _waiting_cases(team: list[User]) -> list[WaitingCase]:
    """Every case with a passed follow-up date, the oldest date first."""
    cases = []
    for z in zaken.list_all():
        if z.error:
            log.warning(f"Digest skips a case: ref={z.ref!r} error={z.error}")
            continue
        flag = z.follow_up
        if flag is None or not flag.passed:
            continue
        owner, behandelaar = _owner(z, team)
        cases.append(
            WaitingCase(
                ref=z.ref,
                titel=" ".join(z.titel.split()),  # a line break would split the row in the text
                behandelaar=behandelaar,
                owner=owner,
                due=flag.due,
                age=_age(flag.due),
                link=f"{site_url()}/zaken/{z.ref}",
            )
        )
    # An unreadable date goes first: a person must repair it.
    cases.sort(key=lambda c: (c.due or date.min, c.ref))
    return cases


def _coordinators(handles: str, team: list[User]) -> list[User]:
    found, unclear = resolve(handles_in(handles), team)
    if unclear:
        log.warning(f"Digest coordinators without a mail, no single team member: {unclear}")
    return found


def _compose(to: str, cases: list[WaitingCase], coordinator: bool) -> Digest:
    """The words around the cases. A `behandelaar` reads that the cases are their own."""
    one = len(cases) == 1
    count = "1 zaak" if one else f"{len(cases)} zaken"
    if coordinator:
        reason = "Je ontvangt deze e-mail omdat je coördinator bent in ODAS."
    else:
        count += " op jouw naam"
        which = "deze zaak" if one else "deze zaken"
        reason = f"Je ontvangt deze e-mail omdat je behandelaar bent van {which}."
    today = config.now().date()
    return Digest(
        to=to,
        subject=f"{SUBJECT_TAG} {count} op te volgen",
        heading=f"ODAS-zakenoverzicht van {today.day} {MONTHS[today.month - 1]} {today.year}",
        intro=f"{count} {'wacht' if one else 'wachten'} op opvolging.",
        footer=[reason, STAYS, AUTOMATIC],
        cases=cases,
    )


def collect_digests(team: list[User]) -> list[Digest]:
    """One mail for each recipient who has a waiting case."""
    waiting = _waiting_cases(team)
    settings = load_digest_settings()
    coordinators = _coordinators(settings.coordinators, team)
    recipients = team if settings.behandelaars else coordinators
    digests = []
    for u in recipients:
        coordinator = u in coordinators
        cases = waiting if coordinator else [c for c in waiting if c.owner == u]
        if cases:
            digests.append(_compose(u.email, cases, coordinator))
    return digests


def _html(d: Digest) -> str:
    # Titles come from the public form, so the template escapes every value.
    env = Environment(loader=FileSystemLoader(Path(__file__).parent), autoescape=True)
    return env.get_template("digest.html").render(d=d)


def send_digest(d: Digest) -> None:
    """Send one mail. Raises `MailError` when it did not go."""
    mail.send([d.to], d.subject, d.text(), via="noreply", html=_html(d))
