"""Command-line interface for odas."""

from __future__ import annotations

import typer

# cli_summaries registers `summarize` and `summary` on the Typer cli_documents owns.
from odas.cli import (  # noqa: F401
    cli_agent,
    cli_clean,
    cli_config,
    cli_data,
    cli_demo,
    cli_digest,
    cli_documents,
    cli_log,
    cli_summaries,
    cli_wetten,
    cli_zaak,
)

app = typer.Typer(help="ODAS: web server and zaken validation.", no_args_is_help=True)


def serve(
    no_auth: bool = typer.Option(False, "--no-auth", help="Local dev: skip the sign-in."),
    port: int | None = typer.Option(None, help="Override the port the data dir declares."),
) -> None:
    """Run the FastAPI web server (uvicorn)."""
    import os

    from odas import web

    # A real data dir points the identity provider back at the deployed host, so
    # a local run has to answer for itself who is signed in.
    if no_auth:
        os.environ["ODAS_TEST_MODE"] = "1"
    web.main(port=port)


def mailin() -> None:
    """Receive mail on the zaak addresses and file it (SMTP daemon)."""
    from odas import access, migrations
    from odas.config import setup_logging
    from odas.mail import run

    setup_logging("mail")  # nobody watches this process: what it filed has to be on disk
    access.join_security_log()
    migrations.ensure()
    run()


# Declaration order is the order `odas --help` lists the verbs in.
app.add_typer(cli_config.app, name="config")
app.add_typer(cli_wetten.app, name="wetten")
app.add_typer(cli_documents.app, name="index")
app.add_typer(cli_agent.app, name="agent")
app.add_typer(cli_demo.app, name="demo")
app.add_typer(cli_log.app, name="log")
app.add_typer(cli_data.app, name="data")
# Reading a case is the common job, so these verbs sit at the top level.
app.command("info")(cli_agent.info)
app.command("list")(cli_zaak.list_)
app.command("show")(cli_zaak.show)
app.command("files")(cli_zaak.files)
app.command("clean-log")(cli_clean.clean_log)
app.command("init")(cli_config.init)
app.command("serve")(serve)
app.command("mailin")(mailin)
app.command("digest")(cli_digest.digest)
app.command("upgrade")(cli_config.upgrade)
app.command("mail")(cli_config.mail_test)
app.command("check")(cli_zaak.check)
