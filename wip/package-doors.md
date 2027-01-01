# Package doors

## Goal
The owner can read any caller without opening the package it calls, as with `http.get(url)`.

## Rules
1. A package has one job, and its name says which.
2. A package exports only what high-level use needs. `package.name(...)`, read aloud, says what happens.
3. An effect that must always happen sits behind the door. A caller never has to remember it.
4. A name does not hide a failure, or an effect outside the case: a mail that leaves is called `send`.

`ai` (5 exports) and `wetten` (9) already follow these rules. Copy them.

## Approach
1. **Pilot:** `zaken.file_entry` replaces `create_log_entry` and `write_log_entry`. **Then stop: the owner reads the callers.**
2. **Move misfits:** the back-up, the notices to colleagues and the text-file helpers each get a package.
3. **Finish `zaken`:** change and delete write their own audit line. `zaken.write` gets a name that says "audit".
4. **Close `access`:** login becomes two calls, start and finish. First write the callback test from `backlog.md`.
5. **`config` last:** it holds settings, field kinds, migrations and the clock. Propose a split then; do not start it.

One package per commit. Existing specs stay unchanged and green.

## Structure
```
src/odas/            layers, top down
  cli/
  web/
  notices/           NEW  Mail to colleagues: mentions and the daily digest
  mail/ wetten/ ai/       mail keeps the mail of a case, and the autoreply
  backup/            NEW  An encrypted zip of the data dir (same layer as mail)
  access/
  zaken/             A case: find, read, change, file an entry, delete
  config/
  textfile/          NEW  Read and write a text file with frontmatter
```
```python
@dataclass(frozen=True)
class LogDraft:
    direction: Direction                   # Literal["IN", "UIT", "LOG"], new
    day: str                               # the day it happened; empty is today
    fields: dict[str, str]
    body: str
    sender: str                            # `Naam <adres>`; fills an empty `van`
    files: list[tuple[str, bytes]]
    at: datetime | None                    # a message brings its own moment

def file_entry(folder: Path, draft: LogDraft, by: str, act: str = "") -> Path
```
`file_entry` writes the entry, the flag and the audit line `<act>: <subject, or the entry name>`, in that order. Without an `act` the text is `log-item aangemaakt (<direction>)`.

## Out of scope
Splitting `web`, new features, the disk layout, B2 and B3.

## Open questions for the owner, at the stop after step 1
1. Do `notices`, `backup` and `textfile` each become a package? `tools/structure.yaml` needs this approval before step 2. - Answer: yes.
2. Does a log field in a production config have `required: true`? See "Validation" below. - Answer: no, in the local copies of AvdA, VMS and Jev.

## Hand-over (2027-01-01)

Step 1 is built and not committed. `inv ci` is green: 1014 passed, 2 xfailed (B2, B3). The review is not finished.

**Review:** an agent reviews with `wip/review_rules.md`, one caller at a time. The owner gets one question at a time.

**Open in step 1:**
- `log_create` in `web/log/routes_log.py` failed the owner's review: it is too long, and it holds the nested function `refused`.
- `reply_submit` in `web/public/routes_inzien.py` reads `values["bericht"]`. Use plain names; keep `values` only to fill the form again. The owner did not answer this proposal.
- The other callers in the table below have no review by these rules yet.
- `handle_log_edit` breaks the same rules. Step 3 rewrites it.

**Open fault, older than this work:** a newline in the subject or the name of a public reaction forges an audit line. Reproduced through `/inzien-{token}` with the subject. Proposed fix: `audit.write` replaces each newline in the text and the name with a space. It needs the owner's approval and its own commit, before step 2.

**Second open fault, older than this work:** the browser mails a typed entry before it checks the day. With a bad day the mail leaves, and nothing is filed. Reproduced with `entry_date=03-01-2025`. Proposed fix: check the day before the send.

**Callers moved in step 1**

| Caller | `act` today |
|---|---|
| `web/log/routes_log.py` `log_create` | `log-item aangemaakt (<direction>)` |
| `mail/mail_sent.py` `file_sent` | `e-mail verstuurd (<direction>)` |
| `mail/mailin_store.py` `file_message` | `e-mail vastgelegd (<direction>)` |
| `web/public/routes_inzien.py` `reply_submit` | `reactie ontvangen` |
| `cli/cli_log.py` | `log-item aangemaakt (<direction>)` |
| `web/api/routes_api.py` `create_log_entry` | none: the bug below |
| `cli/demo_seed_cases.py`, `cli/demo_seed_woo.py` | none |
| `zaken/zaak_create.py` `create_zaak` | none, and it stays so |

**Facts that shape `file_entry`**
- **The bug:** a `UIT` or `LOG` entry through the API leaves no audit line, against invariant 5. Confirmed by running it. The API works only in test mode. Test the fix in `tests/test_api.py`.
- **`create_zaak`:** it files the first entry after its own line `zaak aangemaakt`. The specs assert the full trail, so it must not gain a line. It sits inside `zaken` and can call the inner writer.
- **Sender:** `van` falls back to `access.sender(by)`. `zaken` sits below `access` and cannot look it up, so the caller gives it as `sender`. The store puts it in `van` only when the data dir declares that key.
- **Validation:** only `create_log_entry` runs `schema.validate`. The builtin config and the three example data dirs require no log field. Production is not checked. A required field would make `file_entry` refuse a public reaction.
- **Undeclared keys:** `mailin_store`, `message_fields` and `write_log_entry` drop keys the data dir does not declare. `create_log_entry` keeps them. Never drop a key a person typed.
- **Entry without a subject:** the browser logs the file name with `.md`, the CLI without, and mail logs nothing. Use the name without `.md`, and report this small change.
- **Round trip:** callers `dump` fields to text and `create_log_entry` parses it again. `LogDraft` removes that. Only the CLI starts from raw text.
- **Tests:** about 30 calls in `tests/` use the two old writers directly. Move them too.
- `web.audit_entry` is exported only for `cli_log.py`. That export goes. Edit and delete still use the function until step 3.

**Facts for the later steps**
- `zaken.run`, `start`, `delete`, `find_backup`, `list_backups` and `RUNNING` are the back-up. `backup.py` imports only `config`; only `routes_admin.py` calls it.
- `mention.py`, `digest.py`, `digest_settings.py` and `digest.html` become `notices`. They import `mail`; no other module in `mail` imports them, so there is no cycle.
- `parse`, `parse_or_raw`, `frontmatter` and `write_text_atomic` need no `config`. `dump`, `validate` and `undeclared` use `Field`, so they stay in `zaken`.
- `zaak_delete` writes its audit line before the move, so the line travels with the folder. `log_delete` writes it after. Keep both orders.
- `audit.write` also stamps `gewijzigd` in `index.md`. Its new docstring or name must say so.

**Working rules**
- `tests/arch/` enforces the layers and fails on an export without an outside caller. Do not add to `KNOWN`.
- Report the exports per package before and after. Before step 1: `zaken` 61, `config` 49, `mail` 34, `access` 34, `web` 2. After: `zaken` 63, `web` 1, the others the same. The count is a signal; the owner's reading is the test.
- Do not hide many options behind one function to lower the count.
- Commit only when the owner asks. Delete this file in the commit that ships the last step.
