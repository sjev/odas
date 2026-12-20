# Mentions replace LOG mail

**Goal:** a note alerts a colleague through `@First.Last`; only `UIT` mail leaves the app, so an `indiener` reply never files as `LOG` (seen in zk-55583).

## Approach
1. The send form offers mail only for `UIT`. A `LOG` or `IN` entry is never sent. Old `LOG` threads keep the flow 6 rule.
2. A handle is built from the directory name: spaces become dots. "Vincent van Gogh" gives `@Vincent.van.Gogh`. The match ignores case.
3. Candidates are the team plus the case's `toegang` people. The `indiener` is never a candidate.
4. On create and edit of an entry, ODAS mails each named person once per save. Each notice writes an audit line.
5. An unknown handle refuses the save with a message. The text stays in the form (like a relay error now).
6. A failed notice does not undo the note. The page shows a warning, and the audit line says "niet verstuurd".
7. Typing `@` opens a hint list of all candidates; each next letter filters it. Enter or a click inserts the exact handle.

## Structure
```
src/odas/access/users.py          + handle(u: User) -> str
src/odas/mail/mention.py          new: find handles in text, resolve them, send the notice
src/odas/web/log/log_handlers.py  refuse unknown handles; notify after save; drop send for LOG
src/odas/web/log/routes_log.py    + GET /zaken/{ref}/personen  -> [{handle, naam}]
src/odas/static/mention.js        new: hint list on the log textareas
src/odas/templates/_log.html, log_bewerken.html   load mention.js; send only with UIT
tests/spec/test_mentions.py       new: notify, unknown handle, edit adds one, indiener absent
tests/spec/test_outgoing_mail.py  a LOG entry cannot be sent
tests/js/mention.test.js          new: filter and insert
handleiding.md, FLOWS.md          flow 5 changes; new flow "Mention a colleague"
```
`mention.notify(folder: Path, entry: Path, handles: list[str], by: str) -> list[str]` returns handles whose notice failed.

## Out of scope
Mentions in inbound mail, the JSON API and the CLI; repair of the misfiled zk-55583 entries (your hand, on the VPS).

## Risks
- Two people with the same name give the same handle. The hint shows both; the server refuses the ambiguous handle.
- A pocket-id outage blocks handle checks. Then the save keeps the note and warns, as in 6.

## Decided
1. The notice carries the note text plus the link. It has no Reply-To; its last line says to answer in ODAS.
