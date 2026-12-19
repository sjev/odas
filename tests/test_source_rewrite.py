"""The mover points imports, module uses and patch paths at the packaged module.

Module names are made up, so `tools/move.py` never rewrites these strings.
"""

from __future__ import annotations

from tools.source_rewrite import Move, rewrite_source

MOVE = Move(
    package="robot",
    modules={"odas.robot": "odas.robot.robot", "odas.robot_jobs": "odas.robot.robot_jobs"},
)


def test_another_package_imports_names_from_the_package() -> None:
    source = "from odas.robot_jobs import state\n"
    assert rewrite_source(source, MOVE, deep_ok=False).text == "from odas.robot import state\n"


def test_another_package_reads_a_module_name_off_the_package() -> None:
    source = "from odas import robot, robot_jobs, zaak\n\nrobot_jobs.state(robot.configured())\n"
    expected = "from odas import zaak, robot\n\nrobot.state(robot.configured())\n"
    assert rewrite_source(source, MOVE, deep_ok=False).text == expected


def test_a_test_keeps_the_module_at_its_new_path() -> None:
    source = 'from odas import robot_jobs\n\npatch("odas.robot_jobs.state")\n'
    expected = 'from odas.robot import robot_jobs\n\npatch("odas.robot.robot_jobs.state")\n'
    assert rewrite_source(source, MOVE, deep_ok=True).text == expected


def test_a_module_inside_the_package_reads_its_sibling_by_full_path() -> None:
    source = "from odas.robot import summarize  # één\n"
    expected = "from odas.robot.robot import summarize  # één\n"
    assert rewrite_source(source, MOVE, deep_ok=True).text == expected


def test_a_module_in_a_part_is_imported_from_its_part() -> None:
    move = Move(
        package="shop",
        modules={"odas.till": "odas.shop.front.till", "odas.stock": "odas.shop.back.stock"},
    )
    source = "from odas import stock, till, zaak\n"
    expected = "from odas import zaak\nfrom odas.shop.back import stock\nfrom odas.shop.front import till\n"
    assert rewrite_source(source, move, deep_ok=True).text == expected
