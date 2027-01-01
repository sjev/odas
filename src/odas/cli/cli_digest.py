"""`odas digest`: mail each person the cases that wait for them. Cron runs it once a day.

On a copy of a data dir that holds mail credentials, a run mails real people. Use
`--dry-run` there.
"""

from __future__ import annotations

import logging

import typer

from odas import access, mail, migrations, notices
from odas.config import setup_logging

log = logging.getLogger(__name__)


def digest(
    dry_run: bool = typer.Option(False, "--dry-run", help="Print the mails, send nothing."),
) -> None:
    """Mail each person their cases with a passed follow-up date. Each run mails everyone."""
    setup_logging("mail")  # nobody watches a cron job: a failed mail has to be on disk
    migrations.ensure()
    if not notices.site_url():
        typer.echo("Not sent: oidc.redirect_uri is empty, so a mail cannot link to a case.")
        raise typer.Exit(code=1)
    team = access.mentionable(set())
    if not team:
        typer.echo("Not sent: the directory did not answer, or its team is empty.")
        raise typer.Exit(code=1)

    digests = notices.collect_digests(team)
    if dry_run:
        for d in digests:
            typer.echo(f"To: {d.to}\nSubject: {d.subject}\n\n{d.text()}")
        typer.echo(f"Dry run: {len(digests)} mail(s), nothing sent.")
        return

    failed = 0
    for d in digests:
        try:
            notices.send_digest(d)
        except mail.MailError as e:
            log.warning(f"Digest failed: to={d.to!r} reason={e}")
            typer.echo(f"FAILED {d.to}: {e}")
            failed += 1
            continue
        typer.echo(f"{d.to}: {len(d.cases)} case(s)")
    typer.echo(f"Sent {len(digests) - failed} of {len(digests)} mail(s) to {mail.destination()}")
    if failed:
        raise typer.Exit(code=1)
