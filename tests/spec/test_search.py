"""Search: the box on the case list finds cases by word, phrase or field value."""

from __future__ import annotations

from urllib.parse import urlencode

from spec.harness import Sandbox, listed


def test_a_word_finds_a_case_by_any_field_whatever_its_case(sandbox: Sandbox) -> None:
    # given: Hubbeling is the contact of zk-67234, and in no title
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")

    # when: a team member searches in capitals
    r = sandbox.client.get("/zaken?" + urlencode({"q": "HUBBELING"}))

    # then: the list holds that case alone
    assert [z.ref for z in listed(r)] == ["zk-67234"]
    assert sandbox.changed_files() == {}


def test_a_quoted_phrase_finds_only_cases_with_those_words_in_sequence(sandbox: Sandbox) -> None:
    # given: zk-93810 is titled "Kapvergunning euromast rotterdam"
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")

    # when: a team member searches both words as a phrase, in the other order
    r = sandbox.client.get("/zaken?" + urlencode({"q": '"rotterdam euromast"'}))

    # then: no case matches, although zk-93810 holds both words
    assert listed(r) == []
    assert sandbox.changed_files() == {}


def test_field_terms_combine_and_a_date_term_matches_a_month(sandbox: Sandbox) -> None:
    # given: three cases are in_behandeling; one of them was created in June 2026
    sandbox.datadir("veenwacht", now="2026-08-01 09:00")

    # when: a team member searches on status and month together
    r = sandbox.client.get(
        "/zaken?" + urlencode({"q": "status:in_behandeling aangemaakt: 2026-06"})
    )

    # then: only the case that meets both terms is listed
    assert [z.ref for z in listed(r)] == ["zk-67234"]
    assert sandbox.changed_files() == {}
