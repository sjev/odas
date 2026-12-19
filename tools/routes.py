#!/usr/bin/env python3
"""Read the routes of a web module from its source: method, path and handler.

Three forms: `@router.get(...)`, `@router.api_route(..., methods=[...])`, and
`@app.get(...)` inside `create_app`. `tools/surface.py` lists them.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass

from tools.import_graph import TOP
from tools.signatures import first_line

HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


@dataclass(frozen=True)
class Route:
    methods: str
    path: str
    module: str
    handler: str
    doc: str


def router_prefix(tree: ast.Module) -> str:
    """The `prefix=` of the module's `router = APIRouter(...)`, or no prefix."""
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            for keyword in node.value.keywords:
                if keyword.arg == "prefix" and isinstance(keyword.value, ast.Constant):
                    return str(keyword.value.value)
    return ""


def string_constants(tree: ast.Module) -> dict[str, str]:
    """Module-level `NAME = "text"`: a route path may be one of these."""
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
            for target in node.targets:
                if isinstance(target, ast.Name) and isinstance(node.value.value, str):
                    found[target.id] = node.value.value
    return found


def route_methods(call: ast.Call) -> str | None:
    """`GET` for `@router.get(...)`; the `methods=` list for `@router.api_route(...)`."""
    if not isinstance(call.func, ast.Attribute):
        return None
    if call.func.attr in HTTP_METHODS:
        return call.func.attr.upper()
    if call.func.attr == "api_route":
        for keyword in call.keywords:
            if keyword.arg == "methods":
                return ", ".join(ast.literal_eval(keyword.value))
    return None


def module_routes(module: str, tree: ast.Module) -> list[Route]:
    """The routes a web module declares, its router's prefix included."""
    prefix = router_prefix(tree)
    constants = string_constants(tree)
    found = []
    for node in ast.walk(tree):  # walk: create_app defines two routes inside itself
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        for deco in node.decorator_list:
            if not isinstance(deco, ast.Call) or not deco.args:
                continue
            methods = route_methods(deco)
            if methods is None or not isinstance(deco.func, ast.Attribute):
                continue
            owner = deco.func.value
            arg = deco.args[0]
            route_path = constants[arg.id] if isinstance(arg, ast.Name) else ast.literal_eval(arg)
            on_router = isinstance(owner, ast.Name) and owner.id == "router"
            full = prefix + route_path if on_router else route_path
            short = module.removeprefix(f"{TOP}.web.")
            found.append(Route(methods, full, short, node.name, first_line(node) or ""))
    return found
