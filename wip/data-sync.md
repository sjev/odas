# Proposal: `odas data pull` and `odas data push`

Status: approved on 2027-01-01, with the specs and the package `sync`. Steps 1 and 2 are built.

## Verdict

Move the sync into the CLI. One installed tool replaces the script copies in each data dir.
Do not port `sync.sh` as it is. Its method has faults that a port would keep.

## Faults of `sync.sh`

Each fault was reproduced on 2027-01-01 with the newest version, on a throwaway copy.

| Fault | Cause |
|---|---|
| One command reads and writes the server. | Each run does a push and then a pull. |
| A new local file with an old date is removed (to `.sync-trash/`). It never reaches the server. | "Changed here" means "newer than the last run". A saved attachment or `cp -p` keeps its old date. |
| A PDF changed on both sides: the server version is lost, without a warning. | Clashes come from `git diff` on the server, and git ignores binaries there. |
| An audit line from a local CLI write is lost. This breaks invariant 5. | `audit.log` is never sent, and the pull overwrites it. |
| A data dir at layout 13 overwrites the config of a server at layout 14. | Only `push_config.sh` compares `version:`. |
| The copies differ. | The script is itself a file in the synced dir. |

## Model

The server leads. The local dir is a copy of it. A local change is an exception, and it goes up with `push`.

| Command | Does | Server |
|---|---|---|
| `odas data pull` | makes the local dir equal to the server | read only |
| `odas data status` | lists the local changes not yet sent | read only |
| `odas data push` | sends the local changes | changed |

There are two options: `pull --force` and `push --yes`.

## Pull

- It gets each new and changed file, and removes each file that the server does not have.
- It keeps each file that it removes or replaces in `.sync/trash/<time>/`, for 30 days.
- If there are unsent local changes, it stops and lists them. Push them, or use `--force`.
- `pull --force` also moves the unsent changes there.
- First time on a machine: `odas data pull HOST:DIR`. Later, `.app/remote.yaml` gives the address.

## Push

```
$ odas data push
Server: my-vps:/srv/data/odas
  new      zaken/zk-1/log/2027-01-01-uit-brief/brief.pdf
  changed  .app/config.yaml
Send 2 files and restart the app? [y/N]
```

- It sends only files that are new or changed here. `--yes` skips the question, for an agent.
- It stops, and sends nothing, if:
  - the server also changed one of these files since the last pull or push,
  - `version:` differs between the two sides,
  - `.app/config.yaml` is in the list, and it does not load or a case does not fit it.
- It restarts the app only if `.app/config.yaml` is in the list. This replaces `push_config.sh`.
- It never deletes on the server. Delete in the app. A file deleted only here comes back with the next pull.
- The server keeps each replaced file in `.backups/`.

**The same file changed on both sides:** run `pull --force`. Take your edit from `.sync/trash/`, put it
in the new file, and push.

## How it finds a local change

`.sync/base.json` holds the hash of each file at the last pull or push. A file with another hash is
changed here. File dates do not count. A file equal to the server is never a change, so a run
that was interrupted repairs itself.

| File | Exception |
|---|---|
| `audit.log` | `push` adds the new local lines to the server file. It never replaces that file. |
| `.access-token`, `.app/logs/` | `pull` gets them. `push` never sends them. |
| Secrets, keys, `.git/`, `.backups/`, `.sync/` | Never move. |
| `.claude/` | Only `skills/` moves. |

## Configuration

```yaml
# .app/remote.yaml — on the server, and synced
host: my-vps            # ssh alias; each machine needs it in ~/.ssh/config
dir: /srv/data/odas
restart: cd /srv/stack && docker compose restart odas odas-mail
```

Not in `.app/config.yaml`: an app that does not know the key refuses to start.

## Code

New package `src/odas/sync/`, in the layer of `backup`. The verbs are in `cli/cli_data.py`.

| Part | Job |
|---|---|
| remote | `.app/remote.yaml`, `HOST:DIR`, and a command over `ssh`. |
| files | Which files move. A `{path: sha256}` map of each side. Read and write `.sync/base.json`. |
| changes | Pure function: the local changes, from base, here and server. |
| pull, push | The two verbs. |

Rules the code must keep:

- **Guard.** Stop if the server dir has no `.app/config.yaml` or no `.app/remote.yaml`. A wrong address
  must never empty the local dir.
- **Hash on the server** with one `ssh` call: `find -exec sha256sum -z {} +`. A pipe to `xargs` hides a folder that `find` cannot read. A name can hold spaces,
  quotes, newlines and non-ASCII. Quote each path for the remote shell. Refuse a host that starts with `-`.
- **`rsync` gets an exact list** (`--files-from`, `--from0`) and `--ignore-times`: by default it skips
  a file of equal size and date with other content. It never gets `--delete`.
- **Pull order:** move unsent and removed files to the trash, receive, write the base. Remove a folder
  that becomes empty: an empty case folder is a fault for `odas check`.
- **`pull --force` works with a broken local config.** It is the way out. `clock.now()` reads the config,
  so use the machine clock when the config does not load.
- **Push order:** check all, ask, compare and check again, write the audit lines
  here, send files, append audit lines, write the base, restart. A line that exists without its file is a smaller fault than a file without its line.
- **Audit append:** the lines here that the server file lacks, as a multiset and in order. After a push
  without a pull the local file misses the new server lines; a second push must not send a line twice.
- **A new function in `zaken/audit.py`** writes a line without `gewijzigd:`. `add_audit_line` uses it.
- **Failure:** each `ssh` or `rsync` fault, and a missing program, gives one clear message and exit code 1.
- **Also never move:** `out/`, `__pycache__/`, `*.aux`, `.migrating`, `.app/backups/`, `.app/app-data/`.

Cost: each command hashes all files. Measured on the live server: 1.4 s (139 MB) to 9.7 s (1.3 GB).
Both sides can hash at the same time.

## Alternatives

| Option | Why not |
|---|---|
| One shared `sync.sh` in this repo | Stops the drift only. The other faults stay. |
| Git for the sync | Was in use before. `audit.log` conflicts on each merge, and binaries do not fit. |
| Unison or Syncthing | Syncs both ways. Layout check, `audit.log` and restart still need our own script. |

## Limits

- An app write in the seconds between the check and the transfer can be overwritten, as today.
  `.backups/` then holds the lost version.
- Each app write sets `gewijzigd:` in `index.md`. A local edit and a new mail in the same case thus
  give a conflict. To prevent most of these: pull, edit, push, without a long wait.

- If the server writes the same file during a pull and again after it, the next pull reports a local
  change that nobody made. Nothing is lost. `pull --force` solves it.

## Steps

1. `pull` and `status`. They cannot change the server.
2. `push`.
3. Put `.app/remote.yaml` on each server, by hand, once.
4. On each machine, for each data dir: send open local changes with the old script. Then run
   `odas data pull --force HOST:DIR`, and read `.sync/trash/`.
5. When all machines are done, delete:
   - in each data dir, here and on the server: `sync.sh`, `sync_config.sh`, `push_config.sh`, `.sync-stamp*`
   - in this repo: `deploy/sync.sh`, `deploy/push_config.sh`, `scripts/get_data.sh`, `DEV_REMOTE`
   - on the server: the `refs/sync/*` refs

The commit script on the server stays. It gives the history, and the sync does not need it.

## Owner decisions

Decided on 2027-01-01:

- The server leads. A pull makes the local dir equal to it.
- A pull stops when there are unsent local changes.
- `remote.yaml` is on the server and syncs.
- The specs in `tests/spec/test_sync.py`, with the audit line for hand edits.
- The new package `sync`.
- Each pull keeps what it removes or replaces in `.sync/trash/`, for 30 days.
