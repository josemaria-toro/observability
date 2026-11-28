#!/usr/bin/env python3
"""ADR checks (ADR guide, section 9). Standard library only.

Fails when, in ``docs/adr/``:
    * a file name does not match ``NNNN-title-in-kebab-case.md``, a number is repeated or the sequence has gaps;
    * the header table lacks a field of the template, or ``Status``/``Type`` have a value that is not allowed;
    * an ADR is missing from the index (``docs/adr/README.md``), or the index lists a file that does not exist;
    * ``Supersedes`` and ``Superseded by`` do not point at each other, or a *Superseded* ADR has no successor;
    * an ADR of type ``exception`` has no *Compliance* section with a review date, or the date has passed.

With ``--base`` (a git revision, e.g. the base SHA of a PR) it also fails when:
    * an ADR that was already Accepted/Deprecated/Superseded changes anything but ``Status`` and ``Superseded by``;
    * the PR changes files under ``docs/adr/`` and also files outside it (only ADRs and the index belong in an ADR PR);
and warns when a changed ADR is still *Proposed* (it must be Accepted or Rejected before merging).

Usage: check_adr.py [--root DIR] [--base REVISION] [--today YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import subprocess
import sys
from pathlib import Path

FILE_NAME = re.compile(r"(?P<number>[0-9]{4})-[a-z0-9]+(?:-[a-z0-9]+)*\.md")
FIELDS = ("Status", "Type", "Date", "Deciders", "Supersedes", "Superseded by", "Related")
STATUSES = {"Proposed", "Accepted", "Rejected", "Deprecated", "Superseded"}
TYPES = {"decision", "exception"}
FROZEN = {"Accepted", "Deprecated", "Superseded"}
MUTABLE_FIELDS = ("Status", "Superseded by")
ROW = re.compile(r"^\|\s*\*\*(?P<field>[^*|]+)\*\*\s*\|\s*(?P<value>.*?)\s*\|\s*$", re.M)
ADR_REF = re.compile(r"ADR-(\d{4})")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str, file: str | None = None) -> None:
        self.errors.append(f"{file}: {message}" if file else message)

    def warn(self, message: str, file: str | None = None) -> None:
        self.warnings.append(f"{file}: {message}" if file else message)

    def emit(self) -> int:
        github = os.environ.get("GITHUB_ACTIONS") == "true"
        for level, messages in (("warning", self.warnings), ("error", self.errors)):
            for message in messages:
                print(f"::{level}::{message}" if github else f"{level.upper()}: {message}", file=sys.stdout if github else sys.stderr)
        if not self.errors:
            print("OK: ADR checks passed")
        return 1 if self.errors else 0


def header_fields(text: str) -> dict[str, str]:
    return {m["field"].strip(): m["value"].strip() for m in ROW.finditer(text)}


def refs(value: str) -> set[str]:
    return set(ADR_REF.findall(value))


def adr_files(adr_dir: Path) -> list[Path]:
    return sorted(p for p in adr_dir.glob("*.md") if p.name not in ("README.md", "0000-template.md"))


def check_names(adr_dir: Path, files: list[Path], report: Report) -> dict[str, Path]:
    numbers: dict[str, Path] = {}
    for path in files:
        match = FILE_NAME.fullmatch(path.name)
        if not match:
            report.error("the name must match NNNN-title-in-kebab-case.md", f"docs/adr/{path.name}")
            continue
        if match["number"] in numbers:
            report.error(f"number {match['number']} is repeated ({numbers[match['number']].name})", f"docs/adr/{path.name}")
        numbers[match["number"]] = path
    expected = [f"{i:04d}" for i in range(1, len(numbers) + 1)]
    if sorted(numbers) != expected and numbers:
        missing = sorted(set(expected) - set(numbers))
        report.error(f"the numbering has gaps or does not start at 0001 (missing: {', '.join(missing) or 'n/a'})")
    return numbers


def check_adr(path: Path, today: dt.date, report: Report) -> dict[str, str]:
    shown = f"docs/adr/{path.name}"
    text = path.read_text(encoding="utf-8")
    fields = header_fields(text)
    for name in FIELDS:
        if name not in fields:
            report.error(f"the header table lacks the '{name}' field", shown)
    if fields.get("Status") and fields["Status"] not in STATUSES:
        report.error(f"Status '{fields['Status']}' is not one of {', '.join(sorted(STATUSES))}", shown)
    if fields.get("Type") and fields["Type"] not in TYPES:
        report.error(f"Type '{fields['Type']}' is not one of {', '.join(sorted(TYPES))}", shown)
    if fields.get("Type") == "exception":
        section = re.search(r"(?ims)^##\s+Compliance\s*$(?P<body>.*?)(?=^##\s|\Z)", text)
        review = DATE.search(section["body"]) if section else None
        if not section:
            report.error("an ADR of type exception needs a Compliance section", shown)
        elif not review:
            report.error("the Compliance section needs a review date (YYYY-MM-DD)", shown)
        elif dt.date.fromisoformat(review.group(0)) < today and fields.get("Status") == "Accepted":
            report.error(f"the review date {review.group(0)} has passed: renew the exception with a new ADR or comply with the guide", shown)
    return fields


def check_links(numbers: dict[str, Path], all_fields: dict[str, dict[str, str]], report: Report) -> None:
    for number, fields in all_fields.items():
        shown = f"docs/adr/{numbers[number].name}"
        for target in refs(fields.get("Supersedes", "")):
            if target not in all_fields:
                report.error(f"Supersedes points to ADR-{target}, which does not exist", shown)
            elif number not in refs(all_fields[target].get("Superseded by", "")):
                report.error(f"Supersedes ADR-{target}, but ADR-{target} does not list ADR-{number} in 'Superseded by'", shown)
        for target in refs(fields.get("Superseded by", "")):
            if target not in all_fields:
                report.error(f"Superseded by points to ADR-{target}, which does not exist", shown)
            elif number not in refs(all_fields[target].get("Supersedes", "")):
                report.error(f"Superseded by ADR-{target}, but ADR-{target} does not list ADR-{number} in 'Supersedes'", shown)
        if fields.get("Status") == "Superseded" and not refs(fields.get("Superseded by", "")):
            report.error("a Superseded ADR must name its successor in 'Superseded by'", shown)


def check_index(adr_dir: Path, files: list[Path], report: Report) -> None:
    index = adr_dir / "README.md"
    if not index.is_file():
        report.error("docs/adr/README.md (the index) is missing")
        return
    listed = set(re.findall(r"\]\(\.?/?([0-9]{4}-[^)\s#]+\.md)", index.read_text(encoding="utf-8")))
    for path in files:
        if path.name not in listed:
            report.error("not listed in the index docs/adr/README.md", f"docs/adr/{path.name}")
    for name in sorted(listed - {p.name for p in files}):
        report.error(f"the index lists '{name}', which does not exist", "docs/adr/README.md")


def git(root: Path, *args: str) -> str | None:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", check=False)
    return result.stdout if result.returncode == 0 else None


def check_history(root: Path, base: str, report: Report) -> None:
    changed = (git(root, "diff", "--name-only", "--no-renames", f"{base}...HEAD") or "").split()
    adr_changes = [f for f in changed if f.startswith("docs/adr/")]
    if adr_changes:
        outside = [f for f in changed if not f.startswith("docs/adr/")]
        if outside:
            report.error(f"a PR that touches docs/adr/ must contain only ADRs and the index; also changed: {', '.join(outside[:5])}")
    for name in adr_changes:
        if not FILE_NAME.fullmatch(Path(name).name):
            continue
        before = git(root, "show", f"{base}:{name}")
        path = root / name
        if not path.is_file():
            report.error("an ADR must not be deleted (supersede it with a new one)", name)
            continue
        after = path.read_text(encoding="utf-8")
        if before is not None and header_fields(before).get("Status") in FROZEN:
            old_lines, new_lines = before.splitlines(), after.splitlines()
            allowed = tuple(f"| **{field}**" for field in MUTABLE_FIELDS)
            differing = [line for line in set(old_lines) ^ set(new_lines) if not line.startswith(allowed)]
            if differing:
                report.error("an accepted ADR is immutable: only Status and Superseded by may change", name)
        elif header_fields(after).get("Status") == "Proposed":
            report.warn("the ADR is still Proposed: set it to Accepted or Rejected before merging", name)


def run(root: Path, base: str | None, today: dt.date) -> Report:
    report = Report()
    adr_dir = root / "docs" / "adr"
    if not adr_dir.is_dir():
        print("No docs/adr/ directory: nothing to check")
        return report
    files = adr_files(adr_dir)
    numbers = check_names(adr_dir, files, report)
    fields = {number: check_adr(path, today, report) for number, path in numbers.items()}
    check_links(numbers, fields, report)
    check_index(adr_dir, files, report)
    if base:
        check_history(root, base, report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--base", help="git revision to compare against (enables the history checks)")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today())
    args = parser.parse_args(argv)
    return run(args.root.resolve(), args.base, args.today).emit()


if __name__ == "__main__":
    sys.exit(main())
