#!/usr/bin/env python3
"""``commit-msg`` git hook: the message must follow Conventional Commits and be written in English.

Rule: branching guide, section 3 ("Message: Conventional Commits"). Used by pre-commit
(``stages: [commit-msg]``), which passes the path of the message file as the only argument.

Checks, on the header and the body:
    * ``<type>(<scope>)!: <summary>`` with type in feat, fix, perf, refactor, docs, test, ci, build,
      style, chore, revert; lowercase scope; summary starting in lowercase, no trailing period;
    * the header has at most 72 characters;
    * the body is separated from the header by a blank line and its lines have at most 100 characters;
    * the message is written in English (heuristic: Spanish words and characters are rejected).

Merge commits (``Merge ...``) are accepted: merging ``main`` into a branch is allowed by the guide.
"""

from __future__ import annotations

import re
import sys

TYPES = ("feat", "fix", "perf", "refactor", "docs", "test", "ci", "build", "style", "chore", "revert")
HEADER = re.compile(
    rf"(?P<type>{'|'.join(TYPES)})(?:\((?P<scope>[a-z0-9._/-]+)\))?(?P<bang>!)?: (?P<summary>[^\s](?:.*[^.\s])?)"
)
MAX_HEADER = 72
MAX_BODY_LINE = 100
SPANISH = frozenset(
    "el la los las del que para con una por como pero sus este esta debe deben cuando también donde entre sobre desde se es en".split()
)
ENGLISH = frozenset("the and of to is for with that this are be when from on as by an it or not in".split())
SPANISH_ONLY_CHARS = re.compile(r"[¿¡ñÑ]")


def looks_spanish(text: str) -> bool:
    if SPANISH_ONLY_CHARS.search(text):
        return True
    words = re.findall(r"[a-záéíóúñü]+", text.lower())
    spanish = sum(word in SPANISH for word in words)
    english = sum(word in ENGLISH for word in words)
    return spanish >= 3 and spanish > english


def clean(raw: str) -> str:
    """Drop the comment lines git adds to the message template."""
    return "\n".join(line for line in raw.splitlines() if not line.startswith("#")).strip("\n")


def validate(message: str) -> list[str]:
    if message.startswith("Merge "):
        return []
    lines = message.splitlines()
    header = lines[0] if lines else ""
    errors: list[str] = []
    if not header.strip():
        return ["the commit message is empty"]
    if len(header) > MAX_HEADER:
        errors.append(f"the header has {len(header)} characters, the maximum is {MAX_HEADER}")
    match = HEADER.fullmatch(header)
    if not match:
        errors.append(
            "the header must be '<type>(<scope>)!: <summary>' with type in "
            f"{{{', '.join(TYPES)}}}, lowercase scope and no trailing period"
        )
    elif match["summary"][0].isupper():
        errors.append("the summary must start in lowercase")
    if len(lines) > 1 and lines[1].strip():
        errors.append("separate the body from the header with a blank line")
    for number, line in enumerate(lines[1:], start=2):
        if len(line) > MAX_BODY_LINE and "://" not in line:
            errors.append(f"line {number} has {len(line)} characters, the maximum is {MAX_BODY_LINE}")
    if looks_spanish(message):
        errors.append("commit messages must be written in English")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: check_commit_msg.py <commit-message-file>", file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8") as handle:
        message = clean(handle.read())
    errors = validate(message)
    for error in errors:
        print(f"commit-msg: {error}", file=sys.stderr)
    if errors:
        print("See the branching guide, section 3 (Conventional Commits). Example: feat(orders): add orders endpoint", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
