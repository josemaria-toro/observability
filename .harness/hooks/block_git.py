#!/usr/bin/env python3
"""PreToolUse hook: git and GitHub operations that the branching guide forbids to AI agents.

Rule: branching guide, section 7 and section 8 ("Agent hooks"). For Bash and PowerShell it blocks:
    * ``git push`` with force (``--force``, ``-f``, ``+refspec``; ``--force-with-lease`` only on a temporary
      branch), ``--delete``, ``--mirror``, ``--tags``/``--follow-tags``, or a push to ``main`` or ``release/*``
      (including a bare push while a protected branch is checked out);
    * ``--no-verify``, ``git commit -n`` and ``-c core.hooksPath=...`` (skipping hooks);
    * commits, merges, cherry-picks, reverts, rebases and ``am`` while ``main`` or ``release/*`` is checked out;
    * creating, moving or deleting tags (listing is allowed);
    * deleting, renaming or force-moving ``main`` or ``release/*``;
    * ``gh pr merge``, ``gh release create|delete|edit|upload`` and ``gh repo delete``.

Limitation: it parses the command text; it cannot see what a script or an alias runs.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from hook_common import SHELL_TOOLS, Decision, basename, current_branch, is_protected, run_hook, shell_segments, tool_input, tool_name  # noqa: E402

TAG_REF = re.compile(r"(?:refs/tags/.*|v\d+\.\d+\.\d+.*)")
TAG_READ_FLAGS = {"-l", "--list", "-n", "--contains", "--no-contains", "--merged", "--no-merged", "--points-at", "-v", "--verify", "--column", "--no-column"}
TAG_WRITE_FLAGS = {"-d", "--delete", "-f", "--force", "-a", "--annotate", "-s", "--sign", "-u", "--local-user", "-m", "--message", "-F", "--file"}
COMMIT_LIKE = {"commit", "merge", "cherry-pick", "revert", "rebase", "am"}
GH_BLOCKED = {("pr", "merge"), ("release", "create"), ("release", "delete"), ("release", "edit"), ("release", "upload"), ("repo", "delete")}


def block(why: str) -> Decision:
    return Decision("block", f"Blocked by the branching guide (section 7): {why}. Ask the user to do it, or to explicitly authorize it.")


def clusters(args: list[str], letter: str) -> bool:
    """True when a short-flag cluster such as ``-fu`` contains ``letter``."""
    return any(a.startswith("-") and not a.startswith("--") and letter in a[1:] for a in args)


def parse_git(segment: list[str]) -> tuple[str, list[str], list[str], str | None]:
    """Return ``(subcommand, args, config values given with -c, directory given with -C)``."""
    index = next(i for i, token in enumerate(segment) if basename(token).lower() in ("git", "git.exe"))
    rest, configs, directory, i = segment[index + 1 :], [], None, 0
    while i < len(rest) and rest[i].startswith("-"):
        if rest[i] == "-C" and i + 1 < len(rest):
            directory, i = rest[i + 1], i + 2
        elif rest[i] == "-c" and i + 1 < len(rest):
            configs.append(rest[i + 1]); i += 2
        else:
            i += 1
    return (rest[i], rest[i + 1 :], configs, directory) if i < len(rest) else ("", [], configs, directory)


def check_push(args: list[str], branch: str) -> Decision | None:
    flags = [a for a in args if a.startswith("-")]
    positionals = [a for a in args if not a.startswith("-")]
    if any(a == "--force" or a.startswith("--force=") for a in flags) or clusters(args, "f"):
        return block("force push is forbidden (use --force-with-lease only on your own temporary branch)")
    if any(a in ("--delete", "--mirror", "--tags", "--follow-tags", "--prune") for a in flags) or clusters(args, "d"):
        return block("deleting remote refs, mirroring or pushing tags is forbidden: tags are created by the release process")
    refspecs = positionals[1:]
    for refspec in refspecs:
        if refspec.startswith("+"):
            return block("forced refspec (+) is forbidden")
        source, _, destination = refspec.partition(":")
        if refspec.startswith(":"):
            return block("deleting a remote ref is forbidden")
        target = (destination or source).removeprefix("refs/heads/")
        if TAG_REF.fullmatch(target):
            return block("pushing tags is forbidden: tags are created by the release process")
        if target == "HEAD":
            target = branch
        if is_protected(target):
            return block(f"pushing to '{target}' is forbidden: everything enters protected branches through a PR")
    if not refspecs and is_protected(branch):
        return block(f"'{branch}' is a protected branch: work on a temporary branch and open a PR")
    return None


def check_tag(args: list[str]) -> Decision | None:
    flags = [a.split("=")[0] for a in args if a.startswith("-")]
    positionals = [a for a in args if not a.startswith("-")]
    if any(f in TAG_WRITE_FLAGS for f in flags) or clusters(args, "d") and not any(f in TAG_READ_FLAGS for f in flags):
        return block("creating, moving or deleting tags is forbidden")
    if positionals and not any(f in TAG_READ_FLAGS for f in flags):
        return block("creating tags is forbidden: only the release process creates them")
    return None


def check_branch(args: list[str]) -> Decision | None:
    positionals = [a for a in args if not a.startswith("-")]
    risky = clusters(args, "d") or clusters(args, "D") or clusters(args, "m") or clusters(args, "M") or clusters(args, "f") or any(
        a in ("--delete", "--move", "--force") for a in args
    )
    if risky and any(is_protected(name) for name in positionals):
        return block("deleting, renaming or force-moving main or release/* branches is forbidden")
    return None


def check_git(segment: list[str], branch_of: Callable[[str | None], str], cwd: str | None) -> Decision | None:
    sub, args, configs, directory = parse_git(segment)
    if any(c.lower().startswith("core.hookspath") for c in configs):
        return block("overriding core.hooksPath skips the hooks")
    if "--no-verify" in args or (sub == "commit" and "-n" in args) or (sub == "commit" and clusters(args, "n") and not clusters(args, "m")):
        return block("skipping hooks (--no-verify) is forbidden")
    branch = branch_of(directory or cwd) if sub in COMMIT_LIKE or sub == "push" else ""
    if sub == "push":
        return check_push(args, branch)
    if sub in COMMIT_LIKE and is_protected(branch):
        return block(f"'{branch}' is a protected branch: no direct commits; work on a temporary branch and open a PR")
    if sub == "tag":
        return check_tag(args)
    if sub == "branch":
        return check_branch(args)
    return None


def check_gh(segment: list[str]) -> Decision | None:
    index = next(i for i, token in enumerate(segment) if basename(token).lower() in ("gh", "gh.exe"))
    command = tuple(token for token in segment[index + 1 :] if not token.startswith("-"))[:2]
    if command in GH_BLOCKED:
        return block(f"'gh {' '.join(command)}' is forbidden for agents: merging PRs and publishing releases are human decisions")
    return None


def decide(event: dict, branch_of: Callable[[str | None], str] = current_branch) -> Decision | None:
    if tool_name(event) not in SHELL_TOOLS:
        return None
    command = str(tool_input(event).get("command", ""))
    cwd = event.get("cwd")
    for segment in shell_segments(command):
        # The command is the first word, after any VAR=value assignments.
        segment = segment[next((i for i, token in enumerate(segment) if "=" not in token or token.startswith("-")), len(segment)) :]
        name = basename(segment[0]).lower() if segment else ""
        decision = None
        if name in ("git", "git.exe"):
            decision = check_git(segment, branch_of, cwd if isinstance(cwd, str) else None)
        elif name in ("gh", "gh.exe"):
            decision = check_gh(segment)
        if decision:
            return decision
    return None


if __name__ == "__main__":
    sys.exit(run_hook(decide))
