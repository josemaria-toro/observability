"""Shared helpers for the Claude Code ``PreToolUse`` hooks of the harness (standard library only).

A hook receives the tool call as JSON on stdin and answers through its exit code:
    0 + no output   allow
    2 + stderr      block (the message is shown to the agent)
    0 + JSON        ask the user (``permissionDecision: "ask"``)
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import IO

SHELL_TOOLS = frozenset({"Bash", "PowerShell"})
PROTECTED_BRANCH = re.compile(r"(?:(?:origin|upstream)/)?(?:refs/heads/)?(?:main|release/.+)")


@dataclass(frozen=True)
class Decision:
    action: str  # "block" | "ask"
    reason: str


def read_event(stream: IO[str] | None = None) -> dict:
    try:
        event = json.load(stream or sys.stdin)
    except (json.JSONDecodeError, OSError):
        return {}
    return event if isinstance(event, dict) else {}


def tool_name(event: dict) -> str:
    return str(event.get("tool_name", ""))


def tool_input(event: dict) -> dict:
    value = event.get("tool_input")
    return value if isinstance(value, dict) else {}


def basename(token: str) -> str:
    return re.split(r"[\\/]", token.rstrip("\\/"))[-1]


def words(text: str) -> list[str]:
    """Split a shell command into words on whitespace, quotes, separators and ``=``."""
    return [word for word in re.split(r"[\s;|&<>()\"'`=,]+", text) if word]


def shell_segments(command: str) -> list[list[str]]:
    """Split a command into simple commands (on ``&&``, ``||``, ``;``, ``|``, parentheses), quote-aware."""
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        tokens = command.split()
    segments: list[list[str]] = [[]]
    for token in tokens:
        if token and all(char in "();<>|&" for char in token):
            segments.append([])
        else:
            segments[-1].append(token)
    return [segment for segment in segments if segment]


def current_branch(cwd: str | None) -> str:
    result = subprocess.run(
        ["git", "branch", "--show-current"], cwd=cwd or os.getcwd(), capture_output=True, text=True, encoding="utf-8", check=False
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def is_protected(branch: str) -> bool:
    return bool(branch) and PROTECTED_BRANCH.fullmatch(branch.lstrip("+")) is not None


def run_hook(decide: Callable[[dict], Decision | None]) -> int:
    decision = decide(read_event())
    if decision is None:
        return 0
    if decision.action == "block":
        print(decision.reason, file=sys.stderr)
        return 2
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "ask",
                    "permissionDecisionReason": decision.reason,
                }
            }
        )
    )
    return 0
