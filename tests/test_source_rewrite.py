"""The mover points imports, module uses and patch paths at the packaged module."""

from __future__ import annotations

from tools.source_rewrite import Move, rewrite_source

MOVE = Move(
    package="ai",
    modules={"odas.ai": "odas.ai.ai", "odas.summary_jobs": "odas.ai.summary_jobs"},
)


def test_another_package_imports_names_from_the_package() -> None:
    source = "from odas.summary_jobs import state\n"
    assert rewrite_source(source, MOVE, deep_ok=False).text == "from odas.ai import state\n"


def test_another_package_reads_a_module_name_off_the_package() -> None:
    source = "from odas import ai, summary_jobs, zaak\n\nsummary_jobs.state(ai.configured())\n"
    expected = "from odas import zaak, ai\n\nai.state(ai.configured())\n"
    assert rewrite_source(source, MOVE, deep_ok=False).text == expected


def test_a_test_keeps_the_module_at_its_new_path() -> None:
    source = 'from odas import summary_jobs\n\npatch("odas.summary_jobs.state")\n'
    expected = 'from odas.ai import summary_jobs\n\npatch("odas.ai.summary_jobs.state")\n'
    assert rewrite_source(source, MOVE, deep_ok=True).text == expected


def test_a_module_inside_the_package_reads_its_sibling_by_full_path() -> None:
    source = "from odas.ai import summarize  # één\n"
    expected = "from odas.ai.ai import summarize  # één\n"
    assert rewrite_source(source, MOVE, deep_ok=True).text == expected
