#!/usr/bin/env python3
"""Open `.eml` files in the browser, one tab each.

    scripts/show_mail.py                                 # the newest mail in the outbox
    scripts/show_mail.py /tmp/odas-dev/.app/outbox/*.eml

The outbox is `.app/outbox` in $ODAS_DATA_DIR, by default /tmp/odas-dev.
"""

from __future__ import annotations

import os
import sys
import tempfile
import webbrowser
from email import message_from_bytes, policy
from email.message import EmailMessage
from html import escape
from pathlib import Path

HEADERS = ["From", "Reply-To", "To", "Cc", "Subject", "Date"]


def newest_mail() -> list[Path]:
    outbox = Path(os.environ.get("ODAS_DATA_DIR", "/tmp/odas-dev")) / ".app/outbox"
    mails = sorted(outbox.glob("*.eml"))  # a name starts with the time of sending
    if not mails:
        sys.exit(f"No mail in {outbox}")
    return mails[-1:]


def as_page(msg: EmailMessage) -> str:
    """The headers, and below them the body as a mail program shows it."""
    rows = "".join(
        f"<tr><th align=left>{name}</th><td>{escape(str(msg[name]))}</td></tr>"
        for name in HEADERS
        if msg[name]
    )
    part = msg.get_body(("html", "plain"))
    body = part.get_content() if part else "(no text)"
    if part is None or part.get_content_type() == "text/plain":
        body = f"<pre>{escape(body)}</pre>"
    # The empty sandbox blocks scripts: the text of a mail can come from a stranger.
    return (
        f'<!DOCTYPE html><meta charset="utf-8"><title>{escape(str(msg["Subject"]))}</title>'
        f"<table>{rows}</table><hr>"
        f'<iframe sandbox="" srcdoc="{escape(body)}" style="width:100%;height:80vh;border:0">'
        "</iframe>"
    )


def main() -> None:
    folder = Path(tempfile.mkdtemp(prefix="show-mail-"))
    for path in [Path(arg) for arg in sys.argv[1:]] or newest_mail():
        msg = message_from_bytes(path.read_bytes(), policy=policy.default)
        page = folder / f"{path.stem}.html"
        page.write_text(as_page(msg), encoding="utf8")
        print(page)
        webbrowser.open(page.as_uri())


if __name__ == "__main__":
    main()
