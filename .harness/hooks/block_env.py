#!/usr/bin/env python3
"""PreToolUse hook: AI agents must not read, show, copy, edit or index ``.env`` files.

Rule: python guide, section 5 ("Agents (AI): reading `.env` is forbidden"). It blocks any call to
Read, Edit, Write, NotebookEdit, Glob, Grep, Bash or PowerShell whose path or command references an
environment file (``.env``, ``.env.<suffix>``, ``prod.env``, ``.envrc``, wildcards such as ``.env*`` and
arguments such as ``--env-file=.env`` or ``source .env``). Example files stay allowed: the suffixes
``.example``, ``.sample``, ``.template`` and ``.dist``.

Limitation: it inspects the arguments of the call, not the content, so it cannot see indirect access
(``cat $(ls -a | grep env)``, a script that reads the file, a recursive Grep over a directory).
"""

from __future__ import annotations

import fnmatch
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from hook_common import SHELL_TOOLS, Decision, basename, run_hook, tool_input, tool_name, words  # noqa: E402

SAFE_SUFFIXES = (".example", ".sample", ".template", ".dist")
SAMPLES = (".env", ".env.local", ".env.production", ".envrc", "prod.env")
GLOB_CHARS = "*?["

# Tool -> input fields that hold a path or a path pattern (Grep's ``pattern`` is a content regex: not checked).
PATH_FIELDS = {
    "Read": ("file_path",),
    "Edit": ("file_path",),
    "Write": ("file_path",),
    "NotebookEdit": ("notebook_path",),
    "Glob": ("path", "pattern"),
    "Grep": ("path", "glob"),
}

REASON = (
    "Blocked: environment files (.env, .env.*, *.env, .envrc) may contain secrets and agents must not "
    "read, show, copy or edit them (python guide, section 5). Consult .env.example or the Settings class; "
    "if you need a value to diagnose a failure, ask the developer for it (without the secret) or use test values."
)


def is_env_reference(token: str) -> bool:
    name = basename(token).lower()
    if not name or name.endswith(SAFE_SUFFIXES):
        return False
    if any(char in name for char in GLOB_CHARS):
        # A wildcard only counts when it targets environment files (it mentions "env"): a bare "*" does not.
        return "env" in name and any(fnmatch.fnmatchcase(sample, name) for sample in SAMPLES)
    return name in (".env", ".envrc") or name.startswith(".env.") or name.endswith(".env")


def decide(event: dict) -> Decision | None:
    tool, data = tool_name(event), tool_input(event)
    if tool in SHELL_TOOLS:
        candidates = words(str(data.get("command", "")))
    else:
        candidates = [str(data[field]) for field in PATH_FIELDS.get(tool, ()) if data.get(field)]
    if any(is_env_reference(candidate) for candidate in candidates):
        return Decision("block", REASON)
    return None


if __name__ == "__main__":
    sys.exit(run_hook(decide))
