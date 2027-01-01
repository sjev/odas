"""Send a log entry as mail, new or saved before.

The send and the filing are one act: the message leaves first, and only a message
the relay took is filed. The zaak address is the Reply-To, so the answer comes back
into this same log.
"""

from __future__ import annotations

from email.message import EmailMessage
from pathlib import Path

from starlette.concurrency import run_in_threadpool

from odas import access, mail, zaken
from odas.config import mailin_address

# A note reaches a colleague through a mention, so it never leaves as mail and an
# answer to it never comes back as one.
ONLY_UIT = "Alleen een UIT-item gaat als e-mail weg. Noem een collega met @ in een notitie."
ALREADY_SENT = "Dit bericht is al verstuurd."


async def _send(
    ref: str,
    entry: zaken.LogDraft | zaken.LogChange,
    files: list[tuple[str, bytes]],
    by: str,
) -> EmailMessage:
    """Put a typed entry on the wire. Raises `mail.MailError`, in words a person reads.

    `files` is every document of the entry: what the entry holds is what the
    recipient gets. The relay runs in a worker thread: a relay that does not
    answer must hold this one request and no other.
    """
    to = mail.parse_addresses(entry.fields.get("aan", ""))
    cc = mail.parse_addresses(entry.fields.get("cc", ""))
    if not to and not cc:
        raise mail.MailError("Vul bij Aan of Cc een adres in, of kies Opslaan.")
    try:
        return await run_in_threadpool(
            mail.send,
            to,
            entry.fields.get("onderwerp") or ref,
            entry.body,
            files,
            reply_to=mailin_address(ref),
            cc=cc,
            from_name=access.display_name(by),
        )
    except mail.MailError as e:
        raise mail.MailError(f"Versturen is niet gelukt: {e} De tekst staat er nog.") from e


async def send_and_file(folder: Path, ref: str, draft: zaken.LogDraft, by: str) -> Path:
    """Mail a typed entry, then file the message itself, so the log holds its bytes.

    The wire first: an entry that claims it went out when it did not is the one
    state a person cannot recover from.
    """
    draft.check()  # a mail that left cannot be refused any more
    msg = await _send(ref, draft, draft.files, by)
    return await run_in_threadpool(mail.file_sent, folder, msg, draft, by)


async def send_and_file_edit(
    folder: Path, ref: str, change: zaken.LogChange, by: str
) -> zaken.LogChange:
    """Mail an entry that was only saved before, then file the message with it.

    The wire first, as in `send_and_file`. Returns what the entry now holds.
    """
    change.check()  # a mail that left cannot be refused any more
    files = [*_kept_files(folder, change), *change.add]
    msg = await _send(ref, change, files, by)
    return await run_in_threadpool(mail.file_sent_edit, folder, msg, change, by)


def _kept_files(folder: Path, change: zaken.LogChange) -> list[tuple[str, bytes]]:
    """The files an entry still holds after this change, as bytes, so a send can carry them.

    `bericht.eml` is proof of an earlier message, never a document of this one.
    """
    entry = zaken.find_entry(folder, change.name)
    if entry is None:
        raise FileNotFoundError(change.name)
    dropped = {Path(name).name for name in change.remove} | {mail.RAW_NAME}
    kept = [folder / rel for rel in entry.attachments if Path(rel).name not in dropped]
    return [(path.name, path.read_bytes()) for path in kept]
