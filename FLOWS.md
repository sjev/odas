# Flows

A flow is one outside event and what ODAS does with it, up to the disk.
Each flow names its why: the reason it has this shape.
Draft from `handleiding.md`, the specs and module docstrings. Mark (check) where the owner must confirm.

## Who starts a flow

| Actor | Enters through |
|---|---|
| Team member | Browser, after pocket-id login |
| Outside person in `toegang`, or `behandelaar` (planned) | Browser, after pocket-id login |
| `indiener` | Public form, then the `/inzien-{token}` link. No account. |
| Anyone with mail | A zaak address |
| Import agent | JSON API |
| Owner | CLI on the server |
| Clock | A daily cron job on the server (planned, flow 15) |

## 1. Open a page

1. The session cookie names the person. No session: login at pocket-id.
2. The case decides access: team sees all, else the address must be in `toegang` or be the `behandelaar` (planned, flow 3a).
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

## 3a. Hand over a case (planned)

1. A person with access picks the `behandelaar`. The list holds every pocket-id account, in or outside the team.
2. ODAS writes `Name <address>` in the `behandelaar` field, the same form as `van`, and one audit line.
3. The address opens the case for that person at the next request. `toegang` does not change.
4. The next handover ends that access, unless the person is in the team or in `toegang`.
5. A person who loses access by their own handover goes to the case list, not to the case.
6. A page for the `indiener` shows the name and never the address.
7. An older value without an address stays valid. It opens nothing; the team has access already.

**Why:** a case goes to an expert and comes back. One field says who acts now and lets that person in.
The address decides because two accounts can have the same name, and a person can change their own name (check).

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
2. A reaction is filed as `IN` and sets the flag (flow 4). ODAS sends no direct notice; the digest will list it (flow 15, planned).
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

## 15. Daily digest (planned)

Not built. Source: `ov-93507` in the AvdA data dir.

1. Each morning cron starts a CLI verb. No cron job means no digest.
2. ODAS reads the people from pocket-id and every case from disk. No directory: send nothing, exit with an error.
3. ODAS collects two kinds of item:
   - **Passed date:** the follow-up date is today or earlier. The flag decides. `opvolgen` and `status` are independent.
   - **New `IN`:** an `IN` entry that no earlier digest reported. Mail, form and hand-typed entries all count.
4. ODAS makes at most one mail per `behandelaar` and one for all intake coordinators.
5. A mail goes out when it holds a passed date or a new `IN`.
6. The notice goes from `smtp.sender`, with the name and Reply-To of `smtp.noreply`, as in flow 5a.
7. After the relay takes a mail, ODAS adds lines to `.app/digest.log`: one for the mail, with time and recipient, and one per new `IN`.
8. A failed mail adds no line and writes a warning to the mail log. The next run tries again.

Every mail has the same two sections. An empty section is left out.

| Section | Each line shows |
|---|---|
| Op te volgen | ref, title, `behandelaar`, days passed, link. Most days first. |
| Nieuwe berichten | ref, title, `behandelaar`, sender, date, link. An `indiening` is marked as a new case. |

Only the set of cases differs:

| Recipient | Cases |
|---|---|
| `behandelaar`, by address, or by name for an older value | Own cases |
| Coordinators, set on the Admin page. An empty list: no mail. | All cases, so also new cases and cases without a `behandelaar` |

A mail never shows the text of a message.

**The coordinators**

1. On the Admin page a team member types `@` and picks people, as in flow 5a. The list offers only the team.
2. Save checks each handle. An unknown or shared handle, or a person outside the team, refuses the save.
3. ODAS keeps the handles in `.app/digest.md`. `@team` names the whole team.
4. Each run checks the handles again. A handle that fails gets no mail, and the mail log and the Admin page name it.

**What repeats**

| Item | In the mail |
|---|---|
| Passed date | Every day, until a person clears the flag or moves the date |
| New `IN` | Once per kind of mail, also when the case gets another `behandelaar` |

- A recipient gets at most one mail of each kind per day. A second run sends only what failed.
- The first run records all existing `IN` as reported. It mails only passed dates.

**Exceptions**

- No `behandelaar`, an address without an account, or a name that matches no one or more than one person: only the coordinators get the case. Its line says "geen behandelaar".
- A case type without a flag or without a `behandelaar` field: only the parts it has.
- An unreadable follow-up date counts as passed.
- A coordinator who is also a `behandelaar` gets both mails.

**Why:** cases stay on `opvolgen` because nobody knows who must act, and when.
The flag decides because an `IN` on a closed case sets it too, and that reply needs an answer.
The record sits outside the case: an audit line stamps `gewijzigd`, and a digest changes no case.
A lost `digest.log` costs no case data. The next run then acts as a first run.
A passed date repeats to make the `behandelaar` clear the flag or choose a new date. That action is also the way to stop the mail.
Coordinators must be in the team because their mail shows every case.
