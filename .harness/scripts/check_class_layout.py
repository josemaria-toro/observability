#!/usr/bin/env python3
"""One type per file and member order (python guide, "Organization of files and classes").

Neither ruff nor mypy check these rules, so this checker (standard library only) does:

    CLS001  more than one type in the file (or a type in ``__init__.py``)
    CLS002  member groups out of order (fields -> special methods -> properties -> methods)
    CLS003  order inside a group: public first, then protected, then private; alphabetical
    CLS004  ``__init__`` is not the first special method
    CLS005  the class suffix does not match the directory of its role
    CLS006  the file name is not the class name in snake_case

A justified exception goes on the line of the class or function: ``# nolayout: CLS003 - reason``.
Tests are not checked. Usage: check_class_layout.py PATH [PATH ...]
"""

from __future__ import annotations

import argparse
import ast
import os
import re
import sys
from pathlib import Path

NOLAYOUT = re.compile(r"#\s*nolayout:\s*(?P<codes>CLS\d{3}(?:\s*,\s*CLS\d{3})*)\s*-\s*\S")
EXCLUDED_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "build", "dist", "migrations", "tests"}

# Role directory (as a path suffix) -> allowed class suffixes.
ROLE_DIRECTORIES: dict[tuple[str, ...], frozenset[str]] = {
    ("entities",): frozenset({"Entity"}),
    ("value_objects",): frozenset({"ValueObject"}),
    ("events",): frozenset({"Event"}),
    ("errors",): frozenset({"Error"}),
    ("commands",): frozenset({"Command", "UseCase"}),
    ("queries",): frozenset({"Query", "UseCase", "View"}),
    ("ports",): frozenset({"Repository", "Gateway", "Reader", "UnitOfWork", "Publisher", "Service"}),
    ("persistence", "models"): frozenset({"Model"}),
}

FIELDS, SPECIAL, PROPERTIES, METHODS = 0, 1, 2, 3
GROUP_NAMES = {FIELDS: "fields", SPECIAL: "special methods", PROPERTIES: "properties", METHODS: "methods"}


def snake_case(name: str) -> str:
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", name).lower()


def is_special(name: str) -> bool:
    return name.startswith("__") and name.endswith("__")


def visibility(name: str) -> int:
    if name.startswith("__"):
        return 2
    return 1 if name.startswith("_") else 0


def decorator_names(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    names = []
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        names.append(target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", ""))
    return names


def member_group(node: ast.stmt) -> int | None:
    """Group of a class member, or None for members that are not ordered on their own."""
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        return FIELDS
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        names = decorator_names(node)
        if "overload" in names or "setter" in names or "deleter" in names:
            return None  # they accompany their implementation / getter
        if is_special(node.name):
            return SPECIAL
        return PROPERTIES if "property" in names else METHODS
    return None


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []

    def error(self, message: str, file: str, line: int | None) -> None:
        self.errors.append(f"{file}:{line}: {message}" if line else f"{file}: {message}")

    def emit(self) -> int:
        github = os.environ.get("GITHUB_ACTIONS") == "true"
        for error in self.errors:
            print(f"::error::{error}" if github else f"ERROR: {error}", file=sys.stderr if not github else sys.stdout)
        if not self.errors:
            print("OK: one type per file and member order")
        return 1 if self.errors else 0


class FileChecker:
    def __init__(self, path: Path, shown: str, source: str, report: Report) -> None:
        self.path, self.shown, self.lines, self.report = path, shown, source.splitlines(), report

    def allowed(self, code: str, node: ast.AST) -> bool:
        line = self.lines[node.lineno - 1] if 0 < node.lineno <= len(self.lines) else ""
        match = NOLAYOUT.search(line)
        return bool(match and code in re.split(r"\s*,\s*", match["codes"]))

    def error(self, code: str, node: ast.AST, message: str) -> None:
        if not self.allowed(code, node):
            self.report.error(f"{code} {message}", self.shown, node.lineno)

    def check(self, tree: ast.Module) -> None:
        classes = sorted((n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)), key=lambda n: n.lineno)
        for index, node in enumerate(classes):
            if self.path.name == "__init__.py":
                self.error("CLS001", node, f"'{node.name}': __init__.py only re-exports, it must not define types")
            elif index > 0:
                self.error("CLS001", node, f"'{node.name}': a file defines a single type (the first one is '{classes[0].name}')")
        if not classes or self.path.name == "__init__.py":
            return
        first = classes[0]
        if self.path.stem != snake_case(first.name):
            self.error("CLS006", first, f"file '{self.path.name}' must be named '{snake_case(first.name)}.py' after the class '{first.name}'")
        self.check_suffix(first)
        for node in classes:
            self.check_members(node)

    def check_suffix(self, node: ast.ClassDef) -> None:
        parts = self.path.parent.parts
        for suffix_path, suffixes in ROLE_DIRECTORIES.items():
            size = len(suffix_path)
            if any(parts[i : i + size] == suffix_path for i in range(len(parts) - size + 1)):
                if not any(node.name.endswith(suffix) for suffix in suffixes):
                    self.error("CLS005", node, f"'{node.name}' lives in '{'/'.join(suffix_path)}/' and must end with {' or '.join(sorted(suffixes))}")
                return

    def check_members(self, node: ast.ClassDef) -> None:
        members = [(m, g) for m in node.body if (g := member_group(m)) is not None]
        highest = -1
        for member, group in members:
            if group < highest:
                self.error("CLS002", member, f"'{getattr(member, 'name', 'field')}' ({GROUP_NAMES[group]}) must come before {GROUP_NAMES[highest]}: fields, special methods, properties, methods")
            highest = max(highest, group)

        special = [m for m, g in members if g == SPECIAL]
        names = [m.name for m in special]
        if "__init__" in names and names[0] != "__init__":
            self.error("CLS004", special[names.index("__init__")], "__init__ must be the first special method")
        self.check_sorted([m for m in special if m.name != "__init__"], lambda m: m.name, "special methods")
        for group, what in ((PROPERTIES, "properties"), (METHODS, "methods")):
            self.check_sorted([m for m, g in members if g == group], lambda m: (visibility(m.name), m.name), what)

    def check_sorted(self, nodes: list, key, what: str) -> None:
        for previous, current in zip(nodes, nodes[1:]):
            if key(current) < key(previous):
                self.error("CLS003", current, f"'{current.name}' is out of order among the {what}: public first, then protected and private, alphabetical (after '{previous.name}')")
                return


def python_files(base: Path):
    if base.is_file():
        yield base
        return
    for path in sorted(base.rglob("*.py")):
        if not any(part in EXCLUDED_DIRS or part.startswith(".") for part in path.relative_to(base).parts[:-1]):
            yield path


def check_paths(paths: list[Path], root: Path | None = None) -> Report:
    report = Report()
    for base in paths:
        for path in python_files(base):
            source = path.read_text(encoding="utf-8")
            shown = path.relative_to(root).as_posix() if root and path.is_relative_to(root) else path.as_posix()
            try:
                tree = ast.parse(source)
            except SyntaxError as error:
                report.error(f"syntax error: {error.msg}", shown, error.lineno)
                continue
            FileChecker(path, shown, source, report).check(tree)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args(argv)
    return check_paths(args.paths, Path.cwd()).emit()


if __name__ == "__main__":
    sys.exit(main())
