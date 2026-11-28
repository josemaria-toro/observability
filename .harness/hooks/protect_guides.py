#!/usr/bin/env python3
"""PreToolUse hook: finalized guides cannot be modified by an AI agent without the user's approval.

Rule: governance section of every guide in ``.harness/guides/`` (a Final guide is immutable; changes go
in a new version approved by the architecture team) and the "AI agents" restrictions. The hook asks the
user before any Edit, Write or NotebookEdit on ``.harness/guides/`` (guides and their ``.sha256``) and
before a shell command that writes there (redirections, ``sed -i``, ``tee``, ``mv``, ``rm``, ``cp``,
``Set-Content``, ``Remove-Item``, ``git checkout/restore/rm``...). Read-only commands are allowed.

Limitation: it parses the command text; it cannot see what a script writes.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from hook_common import SHELL_TOOLS, Decision, run_hook, tool_input, tool_name  # noqa: E402

GUIDES = ".harness/guides"
FILE_FIELDS = {"Edit": "file_path", "Write": "file_path", "NotebookEdit": "notebook_path"}
WRITE_COMMAND = re.compile(
    r"(?:^|[\s;&|(])(?:sed\s+(?:-[a-zA-Z]*i|--in-place)|perl\s+-[a-zA-Z]*i|tee|mv|rm|cp|truncate|install|ln|dd|"
    r"git\s+(?:checkout|restore|rm|mv|reset|stash|apply|am)|"
    r"Set-Content|Add-Content|Out-File|Clear-Content|Remove-Item|Move-Item|Copy-Item|Rename-Item|New-Item)(?=$|[\s;&|)])",
    re.I,
)
REDIRECT_TO_GUIDES = re.compile(r"(?<![0-9&])>>?\s*[\"']?[^\s;&|]*\.harness/guides")

REASON = (
    "Final guides are immutable (governance section of each guide). Any change, even a typo fix, goes in a new "
    "version of the guide approved by the architecture team, with a new hash. Approve only if the user asked for it."
)


def normalize(text: str) -> str:
    return text.replace("\\", "/")


def decide(event: dict) -> Decision | None:
    tool, data = tool_name(event), tool_input(event)
    if tool in FILE_FIELDS:
        path = normalize(str(data.get(FILE_FIELDS[tool], "")))
        if path.startswith(f"{GUIDES}/") or f"/{GUIDES}/" in path:
            return Decision("ask", REASON)
    elif tool in SHELL_TOOLS:
        command = normalize(str(data.get("command", "")))
        if GUIDES in command and (WRITE_COMMAND.search(command) or REDIRECT_TO_GUIDES.search(command)):
            return Decision("ask", REASON)
    return None


if __name__ == "__main__":
    sys.exit(run_hook(decide))
