"""Tests for the commit-msg hook. Run: python -m unittest discover -s .harness/hooks/tests"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOOKS))

import check_commit_msg as hook  # noqa: E402


class ValidateTests(unittest.TestCase):
    def test_valid_messages(self) -> None:
        for message in (
            "feat(orders): add orders endpoint",
            "fix(payments): retry on gateway timeout",
            "feat(api)!: rename customerId to clientId",
            "chore(deps): bump http-client to 2.3",
            "fix: a",
            "feat(orders): add orders endpoint\n\nExplains why the endpoint is needed.\n\nRefs: ABC-123",
            "Merge branch 'main' into feature/x",
        ):
            self.assertEqual(hook.validate(message), [], message)

    def test_invalid_messages(self) -> None:
        for message in (
            "Add orders endpoint",
            "fix: Fixed the bug.",
            "feature: new stuff",
            "WIP",
            "fix(Orders): upper scope",
            "feat: " + "x" * 80,
            "fix: ok\nno blank line",
            "fix: ok\n\n" + "y" * 101,
            "",
            "fix: corregir el total de los pedidos para los clientes",
            "fix: handle ñ",
        ):
            self.assertTrue(hook.validate(message), message)

    def test_comment_lines_are_dropped(self) -> None:
        self.assertEqual(hook.clean("fix: ok\n# Please enter the commit message\n"), "fix: ok")


class CommandLineTests(unittest.TestCase):
    def run_hook(self, message: str) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "COMMIT_EDITMSG"
            path.write_text(message, encoding="utf-8")
            return subprocess.run([sys.executable, str(HOOKS / "check_commit_msg.py"), str(path)], capture_output=True, text=True, encoding="utf-8", check=False)

    def test_exit_codes(self) -> None:
        self.assertEqual(self.run_hook("feat(orders): add orders endpoint\n").returncode, 0)
        failed = self.run_hook("Add orders\n")
        self.assertEqual(failed.returncode, 1)
        self.assertIn("Conventional Commits", failed.stderr)


if __name__ == "__main__":
    unittest.main()
