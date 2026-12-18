# Mail capture

Tests read: `tests/test_mailin.py`, `tests/test_mailin_forward.py`, `tests/test_log_threads.py`

## What the area does

Each case has one address: `<ref>@<mailin.domain>`. `odas mailin` listens on SMTP and files every message sent to an existing case.
The place of the case address sets the direction: To is `IN`, Cc is `LOG`, no header (a Bcc) is `UIT`. An answer to a `LOG` entry is `LOG` too.
Each message becomes `log/<datum>-<letter>-<richting>-<slug>/` with `index.md`, the raw `bericht.eml` and each attachment.
A forward from the team or the org mailbox is filed as the letter it carries. A forward from anyone else stays that person's message.
A quote of a message the case already holds is cut from the body. The `.eml` stays whole.
The same `Message-ID` is filed once. A second copy adds only an audit line.
The DKIM check never refuses mail. An unproven sender is a WARNING in the mail log.
Refusals: an unknown domain or case (550, at RCPT), a message over `mailin.max_bytes` (552).

**Entry point for the DSL.** Drive `mailin_server.Handler` without a socket: `handle_RCPT` per recipient, then `handle_DATA`, with a plain envelope and session object (see `tests/test_mailin.py:717`). This covers the RCPT refusal and the multi-recipient rule. `mailin.deliver(rcpt, raw)` alone skips the RCPT stage. Stub the DKIM result (`mailin.verify_dkim`), because a real check needs DNS.

**Defaults for every scenario below.**
- Each audit line also sets `gewijzigd:` in `index.md` to now. So `index.md` is "changed" in `sandbox.changed_files()`.
- Document text sidecars (`*.tekst.md`) are "created" in `sandbox.changed_files()`. Do not assert their content: extraction is disposable.
- Mail log: assert WARNING lines. Ignore INFO lines. `sandbox.changed_files()` skips `.app/logs/`.
- veenwacht ships no `.app/autoreply.md`, so an `IN` sends no mail. The autoreply belongs to its own area (`tests/test_autoreply.py`).

## Proposed scenarios

### 1. A Bcc copy of a sent message is filed as an outgoing entry, byte for byte
- data dir: `veenwacht`
- given: signature check yields `veenwacht.example.nl`
- when: a message arrives for `zk-48595@odas.veenwacht.example.nl`. From `Marijke Dekker <m.dekker@veenwacht.example.nl>`, To `griffie@rechtbank.example.nl`, Cc `collega@veenwacht.example.nl`, no zaak address in any header. Subject `Bezwaarschrift kapvergunning`, Date `Wed, 20 May 2026 09:14:00 +0200`, Message-ID `<bezwaar-001@veenwacht.example.nl>`, body `Hierbij het bezwaarschrift.`, attachment `bezwaar.pdf`
- then: SMTP reply `250`
- then: new `log/2026-05-20-A-UIT-bezwaarschrift-kapvergunning/index.md` with `van: m.dekker@…`, `aan: griffie@…`, `cc: collega@…`, `message_id: <bezwaar-001@…>`, `onderwerp: Bezwaarschrift kapvergunning`, `aangemaakt` from the Date header; body `Hierbij het bezwaarschrift.`
- then: `bericht.eml` in that folder equals the received bytes
- then: `bezwaar.pdf` in that folder equals the attachment bytes
- then: audit line `[m.dekker@veenwacht.example.nl] e-mail vastgelegd (UIT): Bezwaarschrift kapvergunning`
- then: no `opvolgen` change, no mail sent
- covered by: `tests/test_mailin.py::test_a_bcc_copy_is_filed_as_the_message_that_was_sent`, `::test_a_filed_message_is_a_line_in_the_history_of_the_zaak`

### 2. An unsigned letter from a stranger is filed as incoming and flags the case
- data dir: `veenwacht`
- given: signature check yields nothing (unsigned)
- when: a message arrives for `zk-48595@odas.veenwacht.example.nl`. From `vlier3@delta.example.nl`, To the case address, Subject `Re: uw zaak`, Date `Sat, 26 Sep 2026 10:33:00 +0200`, body `Hierbij de gevraagde stukken.`
- then: SMTP reply `250`
- then: new `log/2026-09-26-A-IN-re-uw-zaak/index.md` with `van: vlier3@delta.example.nl`, body `Hierbij de gevraagde stukken.`, and `bericht.eml`
- then: `index.md` of the case gets `opvolgen: ja`
- then: audit line `[vlier3@delta.example.nl] Opvolgen gewijzigd: — → ja`
- then: audit line `[vlier3@delta.example.nl] e-mail vastgelegd (IN): Re: uw zaak`
- then: mail log WARNING `Unproven sender filed` naming `vlier3@delta.example.nl`
- covered by: `tests/test_mailin.py::test_an_unsigned_letter_from_a_stranger_is_filed`, `::test_an_unproven_sender_is_filed_with_a_warning_in_the_mail_log`

### 3. The case address in Cc files a note, and a direct answer to that note is a note too
- data dir: `veenwacht`
- given: signature check yields the sender's domain
- when: a message arrives. From `m.dekker@veenwacht.example.nl`, To `jan@visser.example.nl`, Cc the case address, Subject `Intern overleg`, Date `Wed, 20 May 2026 09:14:00 +0200`, Message-ID `<intern-1@veenwacht.example.nl>`
- when: then a second message arrives. From `jan@visser.example.nl`, To the case address, Subject `Re: Intern overleg`, Date `Wed, 20 May 2026 10:02:00 +0200`, In-Reply-To `<intern-1@veenwacht.example.nl>`
- then: two SMTP replies `250`
- then: two new entries, both `LOG`: `2026-05-20-A-LOG-intern-overleg/` and `2026-05-20-B-LOG-re-intern-overleg/`, each with `index.md` and `bericht.eml`
- then: audit lines `e-mail vastgelegd (LOG): Intern overleg` and `e-mail vastgelegd (LOG): Re: Intern overleg`
- then: no `opvolgen` change, no mail sent
- covered by: `tests/test_mailin.py::test_the_zaak_address_in_the_cc_files_a_note`, `::test_an_answer_to_a_note_is_a_note`

### 4. Mail to an address the daemon does not serve is refused, and nothing is filed
- data dir: `veenwacht`
- given: `mailin.max_bytes: 100` for the last row only
- when: a message is offered to each address below

| Recipient | Stage | Reply | Mail log |
|---|---|---|---|
| `zk-99999@odas.veenwacht.example.nl` | RCPT | `550 5.1.1 Onbekende zaak: zk-99999` | WARNING (looks like a ref) |
| `info@odas.veenwacht.example.nl` | RCPT | `550 5.1.1 Onbekende zaak: info` | INFO (ignored) |
| `uit.zk-48595@odas.veenwacht.example.nl` | RCPT | `550 5.1.1 Onbekende zaak: uit.zk-48595` | INFO (ignored) |
| `zk-48595@ergensanders.nl` | RCPT | `550 5.1.1 Onbekende ontvanger` | INFO (ignored) |
| `zk-48595@odas.veenwacht.example.nl`, message over 100 bytes | DATA | `552 5.3.4 Bericht te groot` | WARNING `Mail refused` |

- then: the reply in the table
- then: no file changes in any case, no audit lines, no mail sent
- covered by: `tests/test_mailin.py::test_an_address_we_do_not_serve_is_refused`, `::test_a_message_over_the_size_limit_is_refused`, `::test_a_mistyped_reference_is_recorded_before_any_body_arrives`, `::test_a_port_scan_is_recorded_without_raising_a_warning`

### 5. The same message arriving twice is filed once, and the trail says it came again
- data dir: `veenwacht`
- given: the message of scenario 1 is already filed on `zk-48595`
- when: the same bytes arrive again for `zk-48595@odas.veenwacht.example.nl`
- then: SMTP reply `250` (`deliver` says `Al eerder ontvangen`; the handler says `Vastgelegd`)
- then: no new log entry
- then: audit line `[m.dekker@veenwacht.example.nl] e-mail al eerder ontvangen: Bezwaarschrift kapvergunning`
- covered by: `tests/test_mailin.py::test_the_same_message_arriving_twice_is_filed_once`, `::test_a_second_copy_of_one_message_says_so_on_the_same_trail`

### 6. A team member forwards a letter, and the entry is that letter
- data dir: `veenwacht`
- given: `m.dekker@veenwacht.example.nl` is a team member; signature check yields the sender's domain
- when: a message arrives. From `m.dekker@…`, To the case address, Subject `FW: Besluit op uw verzoek`, Date `Mon, 10 Aug 2026 11:10:00 +0200`, body `Ter behandeling.`. It carries an attached message: From `Woo-functionaris <woo@gemeente.example.nl>`, To `jan@visser.example.nl`, Subject `Besluit op uw verzoek`, Date `Fri, 07 Aug 2026 10:49:00 +0200`, Message-ID `<brief-1@gemeente.example.nl>`, body `Hierbij het besluit.`, attachment `besluit.pdf`
- then: SMTP reply `250`
- then: new `log/2026-08-07-A-IN-besluit-op-uw-verzoek/index.md` with `van: woo@gemeente.example.nl`, `aan: jan@visser.example.nl`, `onderwerp: Besluit op uw verzoek`, `message_id: <brief-1@gemeente.example.nl>`; body starts `Ter behandeling.` and holds `Hierbij het besluit.`
- then: `bericht.eml` (the whole forward) and `besluit.pdf` in that folder
- then: `opvolgen: ja`; audit lines `[m.dekker@…] Opvolgen gewijzigd: — → ja` and `[m.dekker@…] e-mail vastgelegd (IN): Besluit op uw verzoek`
- covered by: `tests/test_mailin.py::test_a_letter_attached_whole_is_read_from_its_own_headers`, `tests/test_mailin_forward.py::test_a_forward_from_us_is_filed_as_the_letter_it_carries`

### 7. An outsider forwards a letter, and the entry stays theirs
- data dir: `veenwacht`
- given: `a.kok@example.nl` has no account; the directory knows `m.dekker@…` only
- when: the message of scenario 6 arrives, but From `a.kok@example.nl`, Subject `Fwd: Besluit op uw verzoek`
- then: SMTP reply `250`
- then: new `log/2026-08-10-A-IN-fwd-besluit-op-uw-verzoek/index.md` with `van: a.kok@example.nl`, `onderwerp: Fwd: Besluit op uw verzoek`, `message_id` of the forward; body is the note, then `Doorgestuurd bericht:` with `Van: woo@gemeente.example.nl`, `Datum: 2026-08-07`, `Aan: …`, `Onderwerp: …`, then the letter text
- then: `bericht.eml` and `besluit.pdf` in that folder
- then: `opvolgen: ja`; audit lines by `a.kok@example.nl` as in scenario 6
- covered by: `tests/test_mailin_forward.py::test_an_indiener_who_forwards_a_letter_stays_the_sender`

### 8. A reply drops its quote of a message the case holds, and keeps the original whole
- data dir: `veenwacht`
- given: `zk-48595` holds an `IN` entry with Message-ID `<vraag-1@provincie.example.nl>` and text `Mag ik vandaag van u vernemen?`
- when: a Bcc copy arrives. From `m.dekker@…`, To `woo@gemeente.example.nl`, Subject `RE: Antwoord op het verzoek`, In-Reply-To `<vraag-1@provincie.example.nl>`, body of own words and a sign-off, then a `> ` quote of the held message
- then: SMTP reply `250`
- then: new `…-UIT-re-antwoord-op-het-verzoek/index.md`; body keeps the own words and sign-off, ends with `*[eerder bericht weggelaten]*`, holds no quoted line
- then: `bericht.eml` equals the received bytes, quote included
- then: audit line `[m.dekker@…] e-mail vastgelegd (UIT): RE: Antwoord op het verzoek`
- covered by: `tests/test_mailin.py::test_a_reply_does_not_repeat_the_message_it_quotes`, `::test_a_shortened_entry_says_that_text_was_removed`, `::test_the_original_message_is_kept_beside_a_shortened_entry`

### 9. One message to several cases is filed on each case that exists
- data dir: `veenwacht`
- given: signature check yields the sender's domain
- when: the message of scenario 1 is offered to `zk-48595@…`, `ds-4886@…` and `zk-99999@…`, then sent
- then: RCPT replies `250 OK`, `250 OK`, `550 5.1.1 Onbekende zaak: zk-99999`
- then: DATA reply `250 2.0.0 Vastgelegd`
- then: a `UIT` entry with `bericht.eml` and `bezwaar.pdf` on `zk-48595` and on `ds-4886`
- then: audit line `e-mail vastgelegd (UIT): Bezwaarschrift kapvergunning` on each of the two
- then: mail log WARNING for `zk-99999`
- covered by: none (`tests/test_mailin.py::test_a_dossier_captures_mail_like_any_zaak` covers the dossier alone)

## Untested or contradictory

- Mail and web writes on one case race across processes. `_naming` is a thread lock, but `odas mailin` and `odas serve` are separate processes. Two entries can take one letter, or a flat entry can be overwritten. `tests/test_log_threads.py` covers threads in one process only. — `src/odas/log_write.py:16`, `:68-79`
- The autoreply goes to the `From` even when DKIM does not prove it. A forged sender gets backscatter, once a day per case. — `src/odas/mailin.py:88-100`
- A Bcc from a stranger, or a server-side redirect to the case address, files as `UIT`. It sets no `opvolgen` and sends no autoreply. Untested. — `src/odas/mailin_store.py:289-299`
- Mail to a case in `prullenbak` bounces as `Onbekende zaak`, because lookup reads `zaken/` only. A late answer is lost to the sender's bounce. Untested; may be intended. — `src/odas/folder_store.py:31-38`
- Deduplication needs a declared `message_id` log field, and a Message-ID on the message. Without either, every copy files again. `solo` declares no `message_id`. — `src/odas/mailin_store.py:323-329`, `:414-417`
- A duplicate arrival writes an audit line, which bumps `gewijzigd`. The case looks changed although nothing changed. — `src/odas/mailin_store.py:411`, `src/odas/audit.py:46`
- A mistyped dossier ref (`ds-4886` has 4 digits) is logged INFO, not WARNING. The ref check wants exactly 5 digits. — `src/odas/naming.py:50`, `src/odas/mailin_server.py:206`
- `odas mailin` on a data dir without `mailin.domains` (`solo`, `vms`) exits with a Dutch message. Untested. — `src/odas/mailin_server.py:224-225`
- `ours()` catches bare `Exception` for a directory outage, against the "catch specific exceptions" rule. — `src/odas/mailin_store.py:352-356`
