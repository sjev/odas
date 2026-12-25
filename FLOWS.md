# Flows

A flow is one outside event and what ODAS does with it, up to the disk.
Each flow names its why: the reason it has this shape.
Draft from `handleiding.md`, the specs and module docstrings. Mark (check) where the owner must confirm.

## Who starts a flow

| Actor | Enters through |
|---|---|
| Team member | Browser, after pocket-id login |
| Outside person in `toegang` | Browser, after pocket-id login |
| `indiener` | Public form, then the `/inzien-{token}` link. No account. |
| Anyone with mail | A zaak address |
| Import agent | JSON API |
| Owner | CLI on the server |

## 1. Open a page

1. The session cookie names the person. No session: login at pocket-id.
2. The case decides access: team sees all, else the address must be in `toegang`.
3. The page renders from the folder. No cache sits between.

**Why:** invariants 1 and 6. A wrong `toegang` edit takes effect on the next request.

## 2. Create a case

1. A team member gives a title and a `soort`.
2. ODAS makes `zaken/<prefix>NNNNN-slug/index.md` and an audit line.
3. The browser goes to the case page to fill in the rest.

**Why:** a title is enough. A case must exist before work starts, not after a form is complete.

## 3. Edit a case

Fields, summary, the follow-up flag, `toegang`, linked cases of a dossier.

1. The form posts only its own keys. Other frontmatter stays.
2. ODAS writes `index.md` and one audit line.
3. A linked case stays unchanged. Only the dossier's `zaken` field changes.

**Why:** status and deadline are the workflow (invariant 7). A dossier is only a case with a list.

## 4. Add a log entry

1. The person picks `LOG`, `UIT` or `IN`, a date, text and files.
2. ODAS files the entry under the date it happened, not the date of entry.
3. The files sit inside the entry folder. The documents list shows them, it does not copy them.
4. An `IN` entry sets the flag to a date: `days` after today, by default the next day. An earlier date stays.

**Why:** the logbook is the legal record. Its order must follow reality.

## 5. Send a log entry as mail

1. The person fills Aan or Cc on a `UIT` entry and presses send. A `LOG` or `IN` entry is never sent.
2. ODAS shows every recipient. Red marks an address that is not the `indiener` and not the team.
3. The relay takes the message first. Only then ODAS files it as `UIT` with its `.eml`.
4. On a relay error ODAS files nothing and keeps the text in the form.
5. Reply-To is the zaak address, so the answer comes back to flow 6.

**Why:** a filed `UIT` must mean "it left". A failed send must not look sent.
Only `UIT` leaves: a note mailed to the `indiener` filed their replies as `LOG` (zk-55583).

## 5a. Mention a colleague

1. In the text of any log entry the person types `@`. A list shows the team and the case's `toegang`.
2. A pick inserts `@First.Last`, built from the directory name. `@team` names the team group.
3. Before the save the browser lists who gets a mail; the person confirms. ODAS then checks each handle. An unknown or shared handle refuses the save.
4. After the write, each named person gets the text and a link. An edit tells them all again. The notice goes from `smtp.sender`, with the name and Reply-To of `smtp.noreply`.
5. Each notice writes an audit line. A failed notice keeps the note and warns the writer.

**Why:** a note must reach a colleague without leaving the app as mail that someone can answer.

## 6. Mail arrives at a zaak address

1. `odas mailin` takes the message for `<ref>@<domain>`. An unknown ref is refused (check).
2. The position of the zaak address sets the direction: To = `IN`, Bcc = `UIT`, Cc = `LOG`.
3. A message already in the case is not filed again. A Bcc and a forward file once.
4. A forward from the team keeps the original sender, date and subject. The remark becomes a note.
5. A reply to a held message loses its quote. Any other message stays whole.
6. A reply to a `LOG` entry is filed as `LOG`. Only older notes went out as mail (flow 5).
7. `IN` sets the flag (flow 4). The autoreply goes out at most once per sender, case and day.
8. A failed DKIM check files the message anyway and writes a warning to the mail log.

**Why:** a lost reply is worse than a stray one. Mail is the main input of a legal case.

## 7. Public intake

1. The form comes from the type that declares `public_intake`. `.app/intake.html` may replace it.
2. A guard refuses bots, stray file types and too many confirmations per address.
3. ODAS creates the case, files the attachments as one entry, and makes a token.
4. The `indiener` gets a confirmation with the `/inzien-{token}` link and the autoreply text.
5. The `indiening` entry records whether the confirmation went out, and why not.

**Why:** an `indiener` has no account. The link is the only key, so a failed mail must be visible to the team.

## 8. The `indiener` follows the case

1. The token opens one case. Only public fields show. Documents stay hidden.
2. A reaction is filed as `IN` and sets the flag (flow 4). ODAS sends no notice.
3. The `indiener` may edit a short whitelist of fields.

**Why:** read access without an account. The flag replaces a notice mail.

## 9. Import agent

`POST /api/zaken` creates a case. `POST /api/zaken/{ref}/log` adds an entry with files.
The same writers as flows 2 and 4 run. (check: who may call it, and how it authenticates)

## 10. Summarize a document

1. ODAS extracts the text into `<naam>.tekst.md` beside the document, when it is filed.
2. A press on "Samenvatten met AI" starts a job in memory.
3. The result goes into `<naam>.samenvatting.md`.
4. A restart drops a running job. The row goes quiet again.

**Why:** text is cheap to rebuild, a summary costs money. No queue on disk keeps the folder the only record.

## 11. Delete

A case moves to `prullenbak/`. A log entry moves to the `prullenbak/` inside its case.
Nothing removes bytes. A restore is a move by a person.

**Why:** invariant 5. A legal record must survive a wrong click.

## 12. Read out

| Out | Result |
|---|---|
| Download zaak | Zip of the folder |
| Zaak als tekst | One text: fields, summary, entries, file names, a legend for AI |
| Back-up (admin) | Password zip of the data dir, without earlier back-ups |
| CLI `show`, `list`, `files` | Short paths to what `grep` also finds (invariant 2) |

## 13. Start the app

1. ODAS reads `.app/config.yaml`. Nothing merges onto it.
2. An older layout: back up, run each migration, then serve.
3. A newer layout: refuse to start.

**Why:** invariants 3 and 9.

## 14. Laws

`odas wetten add` and `update` fetch law text into `wetten/`. The `/wetten` pages show it.
(check: does any flow link a case to a law article?)

