#!/usr/bin/env python3
"""Print what ODAS does: one line per spec in tests/spec/, grouped by area.

The test name is the sentence, so the list cannot drift from the specs.
Run: `inv spec`.
"""

from __future__ import annotations

import ast
from pathlib import Path

from tools.import_graph import ROOT

SPEC_DIR = ROOT / "tests" / "spec"

HEADER = """\
# ODAS behaviour

One line per spec: what ODAS does when. Each spec reads `# given`, `# when`, `# then`.
A spec marked *fails* is a known bug; its reason names it.
"""


def sentence(test_name: str) -> str:
    words = test_name.removeprefix("test_").replace("_", " ")
    return words[0].upper() + words[1:]


def xfail_reason(test: ast.FunctionDef) -> str | None:
    """The reason of an `@pytest.mark.xfail(reason=...)` on this test, if it has one."""
    for decorator in test.decorator_list:
        if not isinstance(decorator, ast.Call) or not ast.unparse(decorator.func).endswith("xfail"):
            continue
        for keyword in decorator.keywords:
            if keyword.arg == "reason" and isinstance(keyword.value, ast.Constant):
                return str(keyword.value.value)
        return ""
    return None


def area_section(path: Path) -> list[str]:
    module = ast.parse(path.read_text(encoding="utf8"))
    doc = (ast.get_docstring(module) or path.stem).splitlines()[0]
    title, _, about = doc.partition(": ")
    link = f"`{path.relative_to(ROOT)}`"
    about = about[:1].upper() + about[1:]
    lines = [f"## {title}", "", f"{about} {link}".strip(), ""]
    for node in module.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            line = f"- {sentence(node.name)}"
            reason = xfail_reason(node)
            if reason is not None:
                line += f" — *fails: {reason}*"
            lines.append(line)
    return [*lines, ""]


def render() -> str:
    lines = [HEADER]
    for path in sorted(SPEC_DIR.glob("test_*.py")):
        lines += area_section(path)
    return "\n".join(lines).rstrip("\n") + "\n"


def main() -> None:
    print(render(), end="")


if __name__ == "__main__":
    main()
