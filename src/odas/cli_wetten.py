"""The `wetten` verbs: add, update and list the laws a data dir tracks."""

from __future__ import annotations

import typer

app = typer.Typer(help="Manage cached law text in the data dir.", no_args_is_help=True)


@app.command("add")
def wetten_add(bwb_id: str, slug: str) -> None:
    """Fetch a law by its BWB-ID (e.g. BWBR0045754) and track it under this slug."""
    from odas.config import Config
    from odas.wetten import add

    typer.echo(f"{slug}: {bwb_id} opzoeken in het register…")
    law = add(Config().wetten_dir, bwb_id, slug)
    typer.echo(
        f"{slug}: {law.title} ({len(law.articles)} artikelen, geldig vanaf {law.valid_from})"
    )
    typer.echo(f"  bron: {law.source}")


@app.command("update")
def wetten_update(
    slug: str = typer.Argument(None, help="Only this law; omit to refresh every tracked law."),
) -> None:
    """Refetch tracked law text to its current toestand."""
    from odas.config import Config
    from odas.wetten import tracked, update

    root = Config().wetten_dir
    rows = {row["slug"]: row for row in tracked(root)}
    slugs = [slug] if slug else list(rows)
    if not slugs:
        typer.echo("Geen wetten bijgehouden.")
        raise typer.Exit(code=1)
    for s in slugs:
        typer.echo(f"{s}: {rows.get(s, {}).get('bwb_id', s)} opzoeken in het register…")
        law = update(root, s)
        typer.echo(
            f"{s}: {law.title} ({len(law.articles)} artikelen, geldig vanaf {law.valid_from})"
        )
        typer.echo(f"  bron: {law.source}")


@app.command("list")
def wetten_list() -> None:
    """Show every law tracked in this data dir."""
    from odas.config import Config
    from odas.wetten import tracked

    root = Config().wetten_dir
    rows = tracked(root)
    if not rows:
        typer.echo("Geen wetten bijgehouden.")
        return
    for row in rows:
        typer.echo(
            f"{row['slug']}: {row['short_title']} "
            f"(geldig vanaf {row['valid_from']}, opgehaald {row['fetched_at']})"
        )
