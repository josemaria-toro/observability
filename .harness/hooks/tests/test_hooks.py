"""Tests for the Claude Code hooks in .harness/hooks.

Run: python -m unittest discover -s .harness/hooks/tests
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOOKS))

import block_env  # noqa: E402
import block_git  # noqa: E402
import hook_common  # noqa: E402
import protect_guides  # noqa: E402


def call(tool: str, **tool_input) -> dict:
    return {"tool_name": tool, "tool_input": tool_input, "cwd": "."}


class BlockEnvTests(unittest.TestCase):
    def blocked(self, tool: str, **tool_input) -> bool:
        decision = block_env.decide(call(tool, **tool_input))
        return decision is not None and decision.action == "block"

    def test_blocked_paths(self) -> None:
        for path in (".env", "config/.env.local", "C:\\app\\.env.production", "prod.env", ".envrc", "/x/.env.staging"):
            self.assertTrue(self.blocked("Read", file_path=path), path)
        self.assertTrue(self.blocked("Edit", file_path="app/.env"))
        self.assertTrue(self.blocked("Glob", pattern="**/.env*"))
        self.assertTrue(self.blocked("Grep", pattern="token", path=".env"))
        self.assertTrue(self.blocked("NotebookEdit", notebook_path="a/.env"))

    def test_example_files_and_other_names_are_allowed(self) -> None:
        for path in (".env.example", "x/.env.sample", ".env.template", ".env.dist", "environment.py", "src/env.ts", ".gitignore"):
            self.assertFalse(self.blocked("Read", file_path=path), path)
        self.assertFalse(self.blocked("Grep", pattern="\\.env", path="src"))

    def test_shell_commands(self) -> None:
        for command in ("cat .env", "source .env", "docker run --env-file=.env app", "type .env.local", "Get-Content .\\.env", "cp .env /tmp/x", "cat *.env*", "cat \".env\""):
            self.assertTrue(self.blocked("Bash", command=command), command)
        for command in ("cat .env.example", "git status", "node -e \"console.log(process.env.X)\"", "ls -la", "echo environment", "ls .github/workflows/*", "grep -r x src/*", "git add -A"):
            self.assertFalse(self.blocked("Bash", command=command), command)
        self.assertTrue(self.blocked("PowerShell", command="Get-Content .env"))


class BlockGitTests(unittest.TestCase):
    def check(self, command: str, branch: str = "feature/x") -> bool:
        decision = block_git.decide(call("Bash", command=command), branch_of=lambda _dir: branch)
        return decision is not None and decision.action == "block"

    def test_push(self) -> None:
        for command in (
            "git push --force", "git push -f origin feature/x", "git push origin +feature/x", "git push --force-with-lease origin main",
            "git push origin main", "git push origin HEAD:main", "git push origin HEAD:release/1.4.2", "git push --delete origin feature/x",
            "git push origin :feature/x", "git push --tags", "git push origin v1.4.0", "git push origin refs/tags/v1.4.0", "git push -fu origin x",
        ):
            self.assertTrue(self.check(command), command)
        for command in ("git push -u origin feature/x", "git push --force-with-lease origin feature/x", "git push", "git push origin HEAD"):
            self.assertFalse(self.check(command), command)
        self.assertTrue(self.check("git push", branch="main"))
        self.assertTrue(self.check("git push origin HEAD", branch="release/1.4.2"))

    def test_hooks_and_protected_branch_commits(self) -> None:
        for command in ("git commit --no-verify -m x", "git commit -n -m x", "git push --no-verify", "git -c core.hooksPath=/dev/null commit -m x", "git merge --no-verify x"):
            self.assertTrue(self.check(command), command)
        self.assertFalse(self.check("git commit -m 'fix: x'"))
        self.assertFalse(self.check("git commit -am 'fix: x'"))
        self.assertTrue(self.check("git commit -m 'fix: x'", branch="main"))
        self.assertTrue(self.check("git merge feature/x", branch="release/1.4.2"))
        self.assertTrue(self.check("git cherry-pick -x abc123", branch="main"))
        self.assertFalse(self.check("git pull --ff-only", branch="main"))
        self.assertFalse(self.check("git switch main && git pull --ff-only", branch="feature/x"))

    def test_tags_and_branches(self) -> None:
        for command in ("git tag v1.0.0", "git tag -a v1.0.0 -m x", "git tag -d v1.0.0", "git tag -f v1.0.0", "git tag -s v1.0.0 -m x"):
            self.assertTrue(self.check(command), command)
        for command in ("git tag", "git tag -l", "git tag --list 'v1.*'", "git tag --contains abc"):
            self.assertFalse(self.check(command), command)
        for command in ("git branch -D main", "git branch -d release/1.4.0", "git branch -M main old", "git branch -f main HEAD~1"):
            self.assertTrue(self.check(command), command)
        for command in ("git branch -D feature/x", "git branch --show-current", "git branch -a"):
            self.assertFalse(self.check(command), command)

    def test_github_cli_and_chained_commands(self) -> None:
        for command in ("gh pr merge 12 --squash", "gh release create v1.0.0", "gh repo delete x", "git status && git push origin main", "echo ok; gh pr merge 3"):
            self.assertTrue(self.check(command), command)
        for command in ("gh pr create --draft", "gh pr view 3", "gh release list", "echo git push origin main"):
            self.assertFalse(self.check(command), command)

    def test_non_shell_tools_are_ignored(self) -> None:
        self.assertIsNone(block_git.decide(call("Read", file_path="git push origin main"), branch_of=lambda _dir: "main"))


class ProtectGuidesTests(unittest.TestCase):
    def action(self, tool: str, **tool_input) -> str | None:
        decision = protect_guides.decide(call(tool, **tool_input))
        return decision.action if decision else None

    def test_file_tools(self) -> None:
        for path in (".harness/guides/python.md", "C:\\repo\\.harness\\guides\\python.md.sha256", "/repo/.harness/guides/adr.md"):
            self.assertEqual(self.action("Edit", file_path=path), "ask", path)
        self.assertEqual(self.action("Write", file_path=".harness/guides/new.md"), "ask")
        self.assertIsNone(self.action("Edit", file_path="docs/README.md"))
        self.assertIsNone(self.action("Read", file_path=".harness/guides/python.md"))

    def test_shell_commands(self) -> None:
        for command in (
            "sed -i 's/a/b/' .harness/guides/python.md", "echo x >> .harness/guides/python.md", "rm .harness/guides/adr.md",
            "mv .harness/guides/a.md .harness/guides/b.md", "sha256sum python.md > .harness/guides/python.md.sha256",
            "Set-Content .harness\\guides\\python.md 'x'", "git checkout -- .harness/guides/python.md", "tee .harness/guides/x.md",
        ):
            self.assertEqual(self.action("Bash", command=command), "ask", command)
        for command in ("cat .harness/guides/python.md", "grep -n ADR .harness/guides/*.md", "ls .harness/guides", "sha256sum -c .harness/guides/adr.md.sha256", "rm docs/x.md"):
            self.assertIsNone(self.action("Bash", command=command), command)


class HookProtocolTests(unittest.TestCase):
    def run_script(self, script: str, event: dict) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(HOOKS / script)], input=json.dumps(event), capture_output=True, text=True, encoding="utf-8", check=False)

    def test_block_exit_code_and_message(self) -> None:
        result = self.run_script("block_env.py", call("Read", file_path=".env"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("environment files", result.stderr)

    def test_allow_exits_zero_silently(self) -> None:
        result = self.run_script("block_env.py", call("Read", file_path=".env.example"))
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_ask_prints_permission_decision(self) -> None:
        result = self.run_script("protect_guides.py", call("Edit", file_path=".harness/guides/python.md"))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_garbage_input_is_allowed(self) -> None:
        self.assertEqual(hook_common.read_event(io.StringIO("not json")), {})
        result = subprocess.run([sys.executable, str(HOOKS / "block_git.py")], input="", capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
