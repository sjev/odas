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
- an append-only audit trail of who changed what, and when;
- for jurists, links to the law text that applies.

Read a real example: [`tests/data/veenwacht/`](tests/data/veenwacht/).
Stichting Veenwacht and its zaken are invented.

## How it fits together

Boxes are packages of `src/odas`. [`tools/structure.yaml`](tools/structure.yaml) sets their layer order.

```mermaid
flowchart TB
    team[Jurist / team / indiener<br/>browser]
    client[Own mail client<br/>Bcc, or a forwarded letter]
    pocketid[pocket-id<br/>identity + user directory]
    relay[SMTP relay]
    agent[Agent or terminal<br/>read only, optional]
    cron[Cron<br/>once a day]
    subgraph serve[odas serve]
        web[web<br/>pages, routes, templates] --> access[access<br/>session, read scope, access rule]
    end
    mail[mail<br/>in: odas mailin on port 25<br/>out: notices from odas serve,<br/>reminders from odas digest]
    zaken[zaken<br/>cases, logs, audit, schema]
    cfg[config<br/>types, settings, secrets, layout version]
    team -- HTTPS --> web
    access -. OIDC .-> pocketid
    web --> mail
    mail -- notices + a typed log entry --> relay
    client -- SMTP --> mail
    cron -- odas digest --> mail
    mail -. sender check .-> pocketid
    access --> zaken
    mail --> zaken
    zaken --> cfg
    zaken <--> datadir[(ODAS_DATA_DIR<br/>zaken/ + wetten/ + .app/)]
    agent -.-> datadir
```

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

## Documentation

| File | Content |
|---|---|
| [`CLAUDE.md`](CLAUDE.md) | Invariants, and where each fact lives |
| [`src/odas/builtin/handleiding.md`](src/odas/builtin/handleiding.md) | User manual (Dutch), served by the app |
| [`wip/backlog.md`](wip/backlog.md) | Known gaps and open work |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | How to contribute |
| [`scripts/README.md`](scripts/README.md) | Helpers outside the app |

## Development

```bash
inv ci                     # lint + tests
inv check                  # validate the zaken in a data dir
inv format                 # format code
uv run odas config check   # in a data dir, or set ODAS_DATA_DIR
```

Each change starts with a test; see [`CLAUDE.md`](CLAUDE.md). At start, the
app migrates a data dir with an old layout. `odas upgrade` shows the plan first.

## Deploy

```bash
inv ci           # lint + tests; no deploy step runs them for you
inv bump patch   # tag and push vX.Y.Z; GitHub builds ghcr.io/sjev/odas
inv deploy       # wait for that build, then restart the services
```

When GitHub Actions is down, use `inv deploy --local` instead. It builds the
image on your machine and copies it to the VPS over ssh. The registry keeps
the old image until GitHub builds the tag, so a `docker compose pull` before that
brings the old version back.

`inv deploy` reads `ODAS_DEPLOY_VPS` and `ODAS_DEPLOY_STACK` (see
[`.env.example`](.env.example)). Keep the services,
secrets and routing of each organisation in your own deployment repo.
[`docker-compose.example.yml`](docker-compose.example.yml) shows the shape.

## Licence

ODAS is free software under the [GNU AGPL, version 3 or later](LICENSE). If you
run a changed version for other people, you must offer them its source.
To report a vulnerability, follow [`SECURITY.md`](SECURITY.md).
