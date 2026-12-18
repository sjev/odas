# ODAS architecture

This file holds the durable technical context. Behaviour is in the Dutch
[manual](src/odas/builtin/handleiding.md). Detail is in the code, the tests and
the example data. Known work is in the [backlog](wip/backlog.md).

## Purpose

ODAS keeps a legal case file usable after the application is gone.

## Shape

```mermaid
flowchart TB
    team[Jurist / team / indiener<br/>browser]
    client[Own mail client<br/>Bcc, or a forwarded letter]
    pocketid[pocket-id<br/>identity + user directory]
    relay[SMTP relay]
    agent[Agent or terminal<br/>read only, optional]
    subgraph serve[odas serve]
        web[Web layer<br/>auth, routes, templates] --> appl[Application layer<br/>read scope + access rule] --> store[Store + schema<br/>zaken, logs, audit, field kinds]
    end
    mailin[odas mailin<br/>mail capture, SMTP on port 25]
    cfg[Config<br/>types, capabilities, secrets]
    team -- HTTPS --> web
    web -. OIDC .-> pocketid
    appl -- notices + a typed log entry --> relay
    client -- SMTP --> mailin --> store
    mailin -. sender check .-> pocketid
    cfg --> serve
    cfg --> mailin
    store <--> datadir[(ODAS_DATA_DIR<br/>zaken/ + wetten/ + .app/)]
    agent -.-> datadir
```

**Stack:** Python 3.12+, FastAPI, Jinja2 for server-rendered HTML, `aiosmtpd` for
mail capture, `dkimpy` for sender checks, pocket-id for identity. There is no
database of record, no queue and no client build step.

## Invariants

1. **The disk is the source of truth.** A case is a folder of plain files. The
   `index.md` frontmatter is its state. No database, cache or service is ever
   the only holder of case information. Derived data must be rebuildable from
   the folder. Each page is rendered from disk, so the screen cannot be stale.
2. **Code supplies mechanisms; the data dir chooses them.** Files in the data
   dir switch each mechanism on and fill it. No code path checks an
   organisation name.
3. **Every write leaves an audit line.** The browser, inbound mail and the
   command line use the same writers. The audit trail is append-only. A delete
   moves the case to `prullenbak`.
4. **Access is decided from the case on each request.** pocket-id gives
   identity. A share token gives read access to one case.
5. **No workflow engine.** Fields such as status and deadline are the workflow.

## Test configurations

| Data dir | Use |
|---|---|
| `solo` | One person who handles procedures. |
| `vms` | A small team that tracks laws. |
| `veenwacht` | A helpdesk with public intake. |

These are configurations, not editions. Test a change against the data dir
that declares the capability.
