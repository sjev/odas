"""The data dir set-up verbs: `init`, `upgrade`, `config show`, `config check`, `mail`."""

from __future__ import annotations

from typing import TYPE_CHECKING

import typer

if TYPE_CHECKING:
    from odas.fields import Field

app = typer.Typer(help="Inspect and validate the data dir's schema.", no_args_is_help=True)


def _fixup_dumped_fields(
    dumped_group: dict[str, dict[str, object]], group: dict[str, dict[str, Field]]
) -> None:
    """`type` is a ClassVar (model_dump never sees it); `editable` dumps as a frozenset,
    which yaml.safe_dump cannot serialize.
    """
    for section, fields in group.items():
        for key, f in fields.items():
            if f.type != "str":
                entry = dumped_group[section].setdefault(key, {})
                assert isinstance(entry, dict)
                entry["type"] = f.type
            entry = dumped_group[section].get(key)
            if isinstance(entry, dict) and isinstance(entry.get("editable"), frozenset):
                entry["editable"] = sorted(entry["editable"])


def _resolved_yaml() -> str:
    import yaml

    from odas.appconfig import get_config
    from odas.typeregistry import BASE_TYPE_SPECS

    # sort_keys=False: declaration order is the field order, on disk and in the UI.
    # exclude_defaults: only what the config actually sets, so the output stays readable.
    config = get_config()
    dumped = config.model_dump(exclude_defaults=True)
    _fixup_dumped_fields(dumped["fields"], config.fields)
    if "types" in dumped:
        _fixup_dumped_fields(dumped["types"], config.types)
        # Base fields are always re-injected on load; writing them back would collide.
        for entry in dumped["types"].values():
            for key in BASE_TYPE_SPECS:
                entry.pop(key, None)
    return yaml.safe_dump(dumped, sort_keys=False, allow_unicode=True)


@app.command("show")
def config_show() -> None:
    """Print the configuration this data dir carries, as the app understands it."""
    from odas import __version__
    from odas.configload import config_path
    from odas.dataversion import DATA_VERSION

    typer.echo(f"# app={__version__}, layout={DATA_VERSION}, config: {config_path()}")
    typer.echo(_resolved_yaml())


def _missing_credentials() -> list[str]:
    """Credentials a configured feature needs but the data dir does not carry."""
    from odas.appconfig import get_config
    from odas.appsecrets import get_secrets

    config, secrets = get_config(), get_secrets()
    needed = {
        "oidc_client_secret": bool(config.oidc.issuer),
        "pocket_id_api_key": bool(config.oidc.issuer),
        "smtp_pass": bool(config.smtp.user),
        "ai_api_key": config.ai is not None,
    }
    return [name for name, required in needed.items() if required and not getattr(secrets, name)]


@app.command("check")
def config_check() -> None:
    """Validate the configuration without starting the server."""
    from odas.appconfig import get_config
    from odas.appsecrets import secrets_path

    get_config()
    missing = _missing_credentials()
    if missing:
        typer.echo(f"Configuration is valid, but {secrets_path()} is missing:")
        for name in missing:
            typer.echo(f"  {name}")
        raise typer.Exit(code=1)
    typer.echo("Configuration is valid.")


def init(
    force: bool = typer.Option(False, help="Overwrite the existing schema."),
) -> None:
    """Give a new data dir its schema and an empty secrets file."""
    import os

    from odas import appsecrets
    from odas.config import Config
    from odas.configload import CONFIG_TEMPLATE

    config = Config()
    config.ensure_dirs()
    target = config.data_dir / "config.yaml"
    if target.exists() and not force:
        # The schema is what every zaak on disk is read through: never clobber it.
        typer.echo(f"{target} already exists; use --force to overwrite.")
        raise typer.Exit(code=1)
    # Copied verbatim, comments and all: the file is meant to be read and edited.
    target.write_text(CONFIG_TEMPLATE.read_text(encoding="utf8"), encoding="utf8")
    typer.echo(f"Written: {target}")

    # Never covered by --force: a rerun that wiped a credential would take the
    # deployment down, and the schema is the only thing --force is about.
    secrets = appsecrets.secrets_path()
    if not secrets.exists():
        secrets.write_text(appsecrets.SECRETS_TEMPLATE, encoding="utf8")
        os.chmod(secrets, appsecrets.FILE_MODE)
        typer.echo(f"Written: {secrets}")


def upgrade(
    apply: bool = typer.Option(False, help="Write the changes; without it the plan is printed."),
) -> None:
    """Take this data dir up to the layout the app needs.

    The app does this itself at start. Run it by hand to read the plan first, or
    against a volume whose container is not running.
    """
    from odas import dataversion, migrations
    from odas.configload import config_path

    data_dir = config_path().parent.parent
    version = dataversion.read_version()
    if version is None:
        typer.echo(f"{config_path()} declares no `version:`; see scripts/README.md.")
        raise typer.Exit(code=1)
    migrations.run(data_dir, version, dataversion.DATA_VERSION, apply=apply)


def mail_test(to: str) -> None:
    """Send one test message, to prove the transport from the machine that runs it."""
    from odas import mail
    from odas.appconfig import smtp
    from odas.logging import setup_logging

    setup_logging("app")  # the stack trace belongs in the log; the terminal gets the reason

    config = smtp()
    if not config.host:
        typer.echo("No transport: smtp.host is empty, so nothing is sent.")
        raise typer.Exit(code=1)

    where = f"{config.host}:{config.port}"
    body = f"This is a test message from ODAS. Transport: {where}."
    try:
        mail.send([to], "ODAS test", body)
    except mail.MailError as e:
        typer.echo(f"Not sent over {where}: {e}")
        raise typer.Exit(code=1) from e
    typer.echo(f"Sent to {to} over {where}.")
