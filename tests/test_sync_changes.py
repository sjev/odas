"""The rules of the sync without a server: what a change is, and which lines are unsent."""

from __future__ import annotations

import pytest

from odas.sync.changes import Change, local_changes
from odas.sync.files import parse_hashes
from odas.sync.remote import SyncError, find_remote
from odas.sync.trails import unsent_lines

CASE = "zaken/zk-1-schuur"
INDEX = f"{CASE}/index.md"
TRAIL = f"{CASE}/audit.log"


@pytest.mark.parametrize(
    ("base", "here", "server", "expected"),
    [
        ("1", "1", "1", None),
        ("1", "1", "2", None),  # only the server changed
        ("1", "2", "2", None),  # an interrupted push or pull
        ("1", None, "1", None),  # deleted here: it comes back
        ("1", "1", None, None),  # deleted on the server
        (None, "1", None, Change("a", is_new=True, clashes=False)),
        ("1", "2", "1", Change("a", is_new=False, clashes=False)),
        ("1", "2", "3", Change("a", is_new=False, clashes=True)),
        ("1", "2", None, Change("a", is_new=False, clashes=True)),
        (None, "1", "2", Change("a", is_new=False, clashes=True)),
    ],
)
def test_a_local_change_differs_from_the_last_sync_and_from_the_server(
    base: str | None, here: str | None, server: str | None, expected: Change | None
) -> None:
    sides = [{"a": value} if value else {} for value in (base, here, server)]
    assert local_changes(*sides) == ([expected] if expected else [])


def test_a_trail_never_clashes_and_a_token_is_never_a_change() -> None:
    base = {TRAIL: "1", f"{CASE}/.access-token": "1", ".app/logs/app.log": "1"}
    here = dict.fromkeys(base, "2")
    server = dict.fromkeys(base, "3")
    assert local_changes(base, here, server) == [Change(TRAIL, is_new=False, clashes=False)]


def test_a_new_file_clashes_when_its_case_left_the_server() -> None:
    here = {INDEX: "1", f"{CASE}/brief.pdf": "1"}
    assert local_changes({INDEX: "1"}, here, {}) == [
        Change(f"{CASE}/brief.pdf", is_new=True, clashes=True)
    ]


def test_unsent_lines_keep_their_order_and_their_number() -> None:
    assert unsent_lines(b"a\nb\nb\nc\n", b"b\nx\na\n") == b"b\nc\n"
    assert unsent_lines(b"a\n", b"a\nx\n") == b""
    assert unsent_lines(b"a\n", b"x") == b"\na\n"  # never glue a line to a cut-off one


@pytest.mark.parametrize("address", ["-oProxyCommand=x:/data", "a/b:/data", "host:data", "host"])
def test_an_address_that_is_an_option_or_a_local_path_is_refused(address: str) -> None:
    with pytest.raises(SyncError, match="is not HOST:DIR"):
        find_remote(address)


def test_a_folder_with_the_name_of_a_file_on_the_other_side_clashes() -> None:
    note, document = f"{CASE}/stuk", f"{CASE}/stuk/brief.pdf"
    assert local_changes({}, {note: "1"}, {document: "2"}) == [
        Change(note, is_new=True, clashes=True)
    ]
    assert local_changes({}, {document: "1"}, {note: "2"}) == [
        Change(document, is_new=True, clashes=True)
    ]


def test_a_file_list_without_its_last_end_mark_is_not_complete() -> None:
    with pytest.raises(SyncError, match="not complete"):
        parse_hashes(b"0" * 64 + b"  ./zaken/zk-1/ind", "server")
