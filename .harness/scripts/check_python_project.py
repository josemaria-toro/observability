#!/usr/bin/env python3
"""Project conventions of the Python guide (sections 1, 5, 6, 8, 12, 13). Standard library only.

    files        single pyproject.toml, no scattered config files, .python-version >= 3.14, uv.lock committed,
                 no ``src/`` folder, package at the root, tests/{unit,integration,e2e}
    pyproject    dev dependency group, ruff rules, mypy strict, pytest markers, coverage >= 80 % with branch
                 coverage, import-linter hexagonal contracts, forbidden libraries (warning for discouraged ones)
    precommit    .pre-commit-config.yaml runs ruff, mypy, lint-imports, the class-layout checker, unit tests with
                 coverage and the commit-msg hook
    env          environment files are not tracked, .gitignore covers them, the example file documents every
                 field of the Settings class

Usage: check_python_project.py [--root DIR] [--print-package]
"""

from __future__ import annotations

import argparse
import ast
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

MIN_PYTHON = (3, 14)
MIN_COVERAGE = 80
SCATTERED = ("setup.py", "setup.cfg", ".flake8", "tox.ini", "mypy.ini", "pytest.ini", ".coveragerc", "ruff.toml", ".ruff.toml", ".pylintrc")
RUFF_RULES = ("E", "W", "N", "D", "F", "I", "B", "UP", "SIM", "S", "C4", "PT", "RUF", "ASYNC")
FORBIDDEN = {
    "psycopg": "asyncpg is the only PostgreSQL driver", "psycopg2": "asyncpg is the only PostgreSQL driver",
    "psycopg2-binary": "asyncpg is the only PostgreSQL driver", "psycopg-binary": "asyncpg is the only PostgreSQL driver",
    "aiopg": "asyncpg is the only PostgreSQL driver", "pika": "aio-pika is the only RabbitMQ library",
    "aiormq": "aio-pika is the only RabbitMQ library (do not use aiormq directly)", "kombu": "aio-pika is the only RabbitMQ library",
    "celery": "aio-pika is the only RabbitMQ library", "faststream": "aio-pika is the only RabbitMQ library",
}
DISCOURAGED = {"requests": "it blocks the event loop: use httpx.AsyncClient"}
PRECOMMIT = {"ruff": "ruff", "mypy": "mypy", "lint-imports": "lint-imports", "the class-layout checker": "class_layout", "unit tests with coverage": "--cov", "the commit-msg hook": "commit-msg"}
EXCLUDED_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "build", "dist", ".harness", "migrations", "tests", "scripts"}
SAFE_SUFFIXES = (".example", ".sample", ".template", ".dist")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def emit(self) -> int:
        github = os.environ.get("GITHUB_ACTIONS") == "true"
        for level, messages in (("warning", self.warnings), ("error", self.errors)):
            for message in messages:
                print(f"::{level}::{message}" if github else f"{level.upper()}: {message}", file=sys.stdout if github else sys.stderr)
        if not self.errors:
            print("OK: Python project conventions")
        return 1 if self.errors else 0


def version(text: str) -> tuple[int, int]:
    match = re.search(r"(\d+)\.(\d+)", text or "")
    return (int(match[1]), int(match[2])) if match else (0, 0)


def load(root: Path) -> dict:
    path = root / "pyproject.toml"
    return tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def root_package(root: Path, data: dict) -> str | None:
    declared = data.get("tool", {}).get("importlinter", {}).get("root_package")
    if declared:
        return declared
    found = [c.name for c in sorted(root.iterdir()) if c.is_dir() and (c / "__init__.py").is_file() and c.name not in EXCLUDED_DIRS]
    return found[0] if len(found) == 1 else None


def requirement_name(requirement: str) -> str:
    return re.split(r"[\s\[<>=!~;@(]", requirement.strip(), maxsplit=1)[0].lower().replace("_", "-")


def check_files(root: Path, data: dict, report: Report) -> None:
    if not data:
        report.error("pyproject.toml is missing: the project has a single pyproject.toml with all the configuration")
        return
    for name in SCATTERED:
        if (root / name).exists():
            report.error(f"'{name}' must not exist: all the configuration lives in pyproject.toml")
    pinned = root / ".python-version"
    if not pinned.is_file() or version(pinned.read_text(encoding="utf-8")) < MIN_PYTHON:
        report.error(f".python-version must exist and pin Python >= {MIN_PYTHON[0]}.{MIN_PYTHON[1]}")
    requires = data.get("project", {}).get("requires-python", "")
    if version(requires) < MIN_PYTHON:
        report.error(f"requires-python must be '>={MIN_PYTHON[0]}.{MIN_PYTHON[1]}' or higher (found '{requires}')")
    if not (root / "uv.lock").is_file():
        report.error("uv.lock must be committed (install with 'uv sync --frozen' in CI)")
    if (root / "src").exists():
        report.error("the 'src/' folder is not used: the package lives at the root of the project")
    package = root_package(root, data)
    if not package or not (root / package / "__init__.py").is_file():
        report.error("application package not found at the project root (set [tool.importlinter] root_package)")
    for level in ("unit", "integration", "e2e"):
        if not (root / "tests" / level).is_dir():
            report.error(f"tests/{level}/ is missing")


def check_pyproject(data: dict, report: Report) -> None:
    tool = data.get("tool", {})
    if not data.get("dependency-groups", {}).get("dev"):
        report.error("development dependencies go in [dependency-groups] dev")
    ruff = tool.get("ruff", {})
    selected = ruff.get("lint", {}).get("select", [])
    missing = [rule for rule in RUFF_RULES if rule not in selected]
    if missing:
        report.error(f"[tool.ruff.lint] select must include: {', '.join(missing)}")
    if ruff.get("lint", {}).get("pydocstyle", {}).get("convention") != "google":
        report.error("[tool.ruff.lint.pydocstyle] convention must be 'google'")
    target = re.fullmatch(r"py(\d)(\d+)", ruff.get("target-version", ""))
    if not target or (int(target[1]), int(target[2])) < MIN_PYTHON:
        report.error("[tool.ruff] target-version must be 'py314' or higher")
    mypy = tool.get("mypy", {})
    if mypy.get("strict") is not True:
        report.error("[tool.mypy] strict must be true")
    if version(str(mypy.get("python_version", ""))) < MIN_PYTHON:
        report.error("[tool.mypy] python_version must be '3.14' or higher")
    pytest = tool.get("pytest", {}).get("ini_options", {})
    if "--strict-markers" not in pytest.get("addopts", ""):
        report.error("[tool.pytest.ini_options] addopts must include --strict-markers")
    markers = " ".join(pytest.get("markers", []))
    for marker in ("integration", "e2e"):
        if not re.search(rf"\b{marker}\b", markers):
            report.error(f"[tool.pytest.ini_options] markers must declare '{marker}'")
    coverage = tool.get("coverage", {})
    if coverage.get("run", {}).get("branch") is not True:
        report.error("[tool.coverage.run] branch must be true")
    threshold = coverage.get("report", {}).get("fail_under", 0)
    if not isinstance(threshold, (int, float)) or threshold < MIN_COVERAGE:
        report.error(f"[tool.coverage.report] fail_under must be at least {MIN_COVERAGE}")
    importlinter = tool.get("importlinter", {})
    types = {contract.get("type") for contract in importlinter.get("contracts", [])}
    if not importlinter.get("root_package"):
        report.error("[tool.importlinter] root_package is missing")
    if "layers" not in types:
        report.error("import-linter needs a 'layers' contract: adapters > application > domain")
    if not types & {"independence", "forbidden"}:
        report.error("import-linter needs an 'independence' contract between adapters/inbound and adapters/outbound")

    project = data.get("project", {})
    requirements = list(project.get("dependencies", []))
    for group in project.get("optional-dependencies", {}).values():
        requirements += group
    for group in data.get("dependency-groups", {}).values():
        requirements += [item for item in group if isinstance(item, str)]
    for requirement in requirements:
        name = requirement_name(requirement)
        if name in FORBIDDEN:
            report.error(f"dependency '{name}' is not allowed: {FORBIDDEN[name]}")
        elif name in DISCOURAGED:
            report.warn(f"dependency '{name}': {DISCOURAGED[name]}")
    for requirement in project.get("dependencies", []):
        if not any(token in requirement for token in ("<", "==", "~=")):
            report.warn(f"dependency '{requirement}' has no upper bound: use compatible ranges '>=x.y,<z'")


def check_precommit(root: Path, report: Report) -> None:
    config = root / ".pre-commit-config.yaml"
    if not config.is_file():
        report.error(".pre-commit-config.yaml is missing (pre-commit runs on every commit)")
        return
    text = config.read_text(encoding="utf-8")
    for label, needle in PRECOMMIT.items():
        if needle not in text:
            report.error(f".pre-commit-config.yaml must run {label}")


def is_env_file(name: str) -> bool:
    base = Path(name).name
    return (base in (".env", ".envrc") or base.startswith(".env.") or base.endswith(".env")) and not base.endswith(SAFE_SUFFIXES)


def settings_variables(root: Path, package: str) -> list[tuple[str, str]]:
    variables = []
    for path in sorted((root / package).rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
            if not any(getattr(b, "id", getattr(b, "attr", "")) == "BaseSettings" for b in node.bases):
                continue
            prefix = ""
            for statement in node.body:
                if isinstance(statement, ast.Assign) and any(getattr(t, "id", "") == "model_config" for t in statement.targets):
                    for call in ast.walk(statement.value):
                        if isinstance(call, ast.keyword) and call.arg == "env_prefix" and isinstance(call.value, ast.Constant):
                            prefix = str(call.value.value)
            for statement in node.body:
                if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name) and statement.target.id != "model_config":
                    variables.append(((prefix + statement.target.id).upper(), path.relative_to(root).as_posix()))
    return variables


def check_env(root: Path, package: str | None, report: Report) -> None:
    tracked = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, encoding="utf-8", check=False)
    for name in tracked.stdout.splitlines() if tracked.returncode == 0 else []:
        if is_env_file(name):
            report.error(f"'{name}' is tracked by git: no secret and no environment file may be committed (only the example)")
    gitignore = root / ".gitignore"
    lines = [line.strip() for line in gitignore.read_text(encoding="utf-8").splitlines()] if gitignore.is_file() else []
    if not any(line in {".env", ".env*", ".env.*", "*.env", "**/.env"} for line in lines):
        report.error(".gitignore must ignore the environment files (all .env* except the example)")
    example = root / ".env.example"
    if not example.is_file():
        report.error(".env.example is missing: it documents every configuration variable")
        return
    declared = set(re.findall(r"(?m)^\s*#?\s*([A-Z][A-Z0-9_]*)\s*=", example.read_text(encoding="utf-8")))
    if package and (root / package).is_dir():
        for variable, source in settings_variables(root, package):
            if variable not in declared:
                report.error(f"Settings field '{variable}' ({source}) is not documented in .env.example")


def run(root: Path) -> Report:
    report = Report()
    data = load(root)
    check_files(root, data, report)
    if data:
        check_pyproject(data, report)
    check_precommit(root, report)
    check_env(root, root_package(root, data) if data else None, report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--print-package", action="store_true", help="print the application package and exit")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.print_package:
        package = root_package(root, load(root))
        print(package or "")
        return 0 if package else 1
    return run(root).emit()


if __name__ == "__main__":
    sys.exit(main())
