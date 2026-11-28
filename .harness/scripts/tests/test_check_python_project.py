"""Tests for check_python_project.py. Run: python -m unittest discover -s .harness/scripts/tests"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_python_project as cpp  # noqa: E402

PYPROJECT = """
[project]
name = "my-project"
requires-python = ">=3.14"
dependencies = ["fastapi>=0.115,<1", "asyncpg>=0.30,<1"]

[dependency-groups]
dev = ["pytest>=8,<9"]

[tool.ruff]
target-version = "py314"

[tool.ruff.lint]
select = ["E", "W", "N", "D", "F", "I", "B", "UP", "SIM", "S", "C4", "PT", "RUF", "ASYNC"]

[tool.ruff.lint.pydocstyle]
convention = "google"

[tool.mypy]
strict = true
python_version = "3.14"

[tool.importlinter]
root_package = "myproject"

[[tool.importlinter.contracts]]
name = "Hexagonal architecture"
type = "layers"
layers = ["myproject.adapters", "myproject.application", "myproject.domain"]

[[tool.importlinter.contracts]]
name = "Inbound and outbound adapters are independent"
type = "independence"
modules = ["myproject.adapters.inbound", "myproject.adapters.outbound"]

[tool.pytest.ini_options]
addopts = "-ra --strict-markers"
markers = ["integration: real services", "e2e: full flow"]

[tool.coverage.run]
branch = true

[tool.coverage.report]
fail_under = 80
"""
PRECOMMIT = "hooks: [ruff, mypy, lint-imports, check_class_layout, 'pytest tests/unit --cov', commit-msg]\n"
SETTINGS = '''
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", frozen=True)

    database_url: str
    log_level: str = "INFO"
'''


class ProjectTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.write("pyproject.toml", PYPROJECT)
        self.write(".python-version", "3.14\n")
        self.write("uv.lock", "")
        self.write(".gitignore", ".env*\n!.env.example\n")
        self.write(".env.example", "APP_DATABASE_URL=\nAPP_LOG_LEVEL=INFO\n")
        self.write(".pre-commit-config.yaml", PRECOMMIT)
        self.write("myproject/__init__.py", "")
        self.write("myproject/settings.py", SETTINGS)
        for level in ("unit", "integration", "e2e"):
            self.write(f"tests/{level}/.gitkeep", "")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self, name: str, content: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def errors(self) -> str:
        return "\n".join(cpp.run(self.root).errors)

    def test_valid_project(self) -> None:
        self.assertEqual(self.errors(), "")
        self.assertEqual(cpp.root_package(self.root, cpp.load(self.root)), "myproject")

    def test_scattered_config_src_and_versions(self) -> None:
        self.write("setup.py", "")
        (self.root / "src").mkdir()
        self.write(".python-version", "3.12\n")
        text = self.errors()
        for expected in ("setup.py", "'src/' folder", ".python-version"):
            self.assertIn(expected, text)

    def test_pyproject_rules(self) -> None:
        bad = (
            PYPROJECT.replace("strict = true", "strict = false").replace("fail_under = 80", "fail_under = 60").replace('"S", ', "")
            .replace('"asyncpg>=0.30,<1"', '"asyncpg>=0.30,<1", "psycopg2-binary", "requests"')
            .replace('markers = ["integration: real services", "e2e: full flow"]', "markers = []")
        )
        self.write("pyproject.toml", bad)
        text = self.errors()
        for expected in ("strict must be true", "at least 80", "must include: S", "psycopg2-binary", "declare 'integration'"):
            self.assertIn(expected, text)
        self.assertTrue(any("requests" in w for w in cpp.run(self.root).warnings))

    def test_precommit_and_settings_example(self) -> None:
        self.write(".pre-commit-config.yaml", "repos: []\n")
        self.assertIn("must run mypy", self.errors())
        self.write(".pre-commit-config.yaml", PRECOMMIT)
        self.write(".env.example", "APP_DATABASE_URL=\n")
        self.assertIn("APP_LOG_LEVEL", self.errors())

    def test_tracked_environment_file(self) -> None:
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.write(".env", "VALUE=1\n")
        subprocess.run(["git", "add", "-f", ".env"], cwd=self.root, check=True)
        self.assertIn("'.env' is tracked", self.errors())
        self.assertTrue(cpp.is_env_file("config/.env.production"))
        self.assertFalse(cpp.is_env_file(".env.example"))


if __name__ == "__main__":
    unittest.main()
