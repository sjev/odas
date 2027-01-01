# ODAS

ODAS is a sovereign, plain-file case management system. It is for
public-interest NGOs, jurists, and legal-aid workers. Their case files must
stay under their own control.

Each case (*zaak*) is a folder of Markdown files with YAML frontmatter, beside
the raw documents (`.pdf`, `.eml`). There is no database of record. If you
remove the application, `ls`, `grep` and a text editor still read every case.

## Why ODAS

Most case-management tools are SaaS products, or heavy municipal platforms
such as VNG ZGW / OpenZaak. Both are a bad fit for a small team with no
technical staff:

| Need | ODAS answer |
|---|---|
| Sovereignty | One organisation runs one instance on its own server. No case data goes through a third party. |
| No lock-in | The data is plain files in a documented layout. Any standard tool reads it. |
| Low cost | One container, no database, no queue, no client build step. |
| Easy to learn | Server-rendered pages. Status and deadline fields are the workflow. |

## What a zaak holds

- case data: title, status, deadline, reference number;
- a log of each contact with the submitter, in or out, with e-mail capture;
- documents with their extracted text, so you can search them;
- a token link, so a submitter (*indiener*) can follow the case with no account;
- an append-only audit trail of who changed what, and when.

For jurists, ODAS also keeps a local copy of law text, with its own search page.

Read a real example: [`tests/data/veenwacht/`](tests/data/veenwacht/).
Stichting Veenwacht and its zaken are invented.

## What is around the app

| Outside | Reaches ODAS through |
|---|---|
| Team member, or a person in `toegang` | Browser, after a login at pocket-id |
| *Indiener* | The public form, then the `/inzien-{token}` link. No account. |
| Anyone with mail | A case address: `odas mailin` on port 25 |
| Cron, once a day | `odas digest`, which mails the reminders |
| Owner or agent in a terminal | The `odas` CLI, or the files themselves |
| Import agent | The JSON API, in test mode only |

ODAS itself calls pocket-id (identity and the user directory), an SMTP relay, and
an AI provider when the data dir names one.

**Stack:** Python 3.12+, FastAPI, Jinja2 for server-rendered HTML, `aiosmtpd` for
mail capture, `dkimpy` for sender checks, pocket-id for identity. There is no
database of record, no queue and no client build step.

## Quick start

```bash
source init.sh     # install uv and the dependencies
./start_dev.sh     # serve on :8000 with auth bypassed
```

`start_dev.sh` copies the example data into `/tmp/odas-dev`. To start over,
run `rm -rf /tmp/odas-dev`. `./start_demo.sh` serves the public demo on :8001.

For a data dir of your own, run `odas init` in an empty folder. Then run
`odas config check`. `odas init` never writes into a dir that has `.app/`.

## Work on a local copy

The server leads. Your local data dir is a copy of it.

```bash
odas data pull HOST:DIR   # the first time, in an empty folder
odas data pull            # make the local copy equal to the server
odas data status          # list the local changes that are not sent
odas data push            # show the local changes, ask, then send them
```

- Only `push` changes the server. It never deletes a file there.
- `pull` keeps each file that it removes or replaces in `.sync/trash/`, for 30 days.
- `pull` stops when there are unsent changes. `pull --force` moves them to `.sync/trash/` too.
- `push` stops when the server also changed one of the files. Run `pull --force`, put your edit
  in the new file, and push again.
- `push` restarts the app when `.app/config.yaml` changed. `push --yes` does not ask.
- Secrets never move.

Both machines need `rsync` and `find`. The server also needs `sha256sum`. Put this file on the server one time:

```yaml
# .app/remote.yaml
host: my-vps            # ssh alias; each machine needs it in ~/.ssh/config
dir: /srv/data/odas
restart: cd /srv/stack && docker compose restart odas odas-mail
```

## Development

Read [`CLAUDE.md`](CLAUDE.md) first: it holds the commands, the invariants and the
place of each fact. [`CONTRIBUTING.md`](CONTRIBUTING.md) tells how to contribute.
The [user manual](src/odas/builtin/handleiding.md) is in Dutch.

At start, the app migrates a data dir with an old layout. `odas upgrade` shows the plan first.

## Deploy

```bash
inv ci           # lint + tests; no deploy step runs them for you
inv bump patch   # tag and push vX.Y.Z; GitHub builds ghcr.io/sjev/odas
inv deploy       # wait for that build, then restart the services
```

When GitHub Actions is down, use `inv deploy --local`. `inv --help deploy` explains it.

`inv deploy` reads `ODAS_DEPLOY_VPS` and `ODAS_DEPLOY_STACK` (see
[`.env.example`](.env.example)). Keep the services,
secrets and routing of each organisation in your own deployment repo.
[`docker-compose.example.yml`](docker-compose.example.yml) shows the shape.

## Licence

ODAS is free software under the [GNU AGPL, version 3 or later](LICENSE). If you
run a changed version for other people, you must offer them its source.
To report a vulnerability, follow [`SECURITY.md`](SECURITY.md).
