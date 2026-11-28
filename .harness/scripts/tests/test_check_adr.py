"""Tests for check_adr.py. Run: python -m unittest discover -s .harness/scripts/tests"""

from __future__ import annotations

import datetime as dt
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_adr as adr  # noqa: E402

TODAY = dt.date(2026, 11, 26)


def document(number: str, status="Accepted", kind="decision", supersedes="—", superseded_by="—", extra="") -> str:
    return f"""# ADR-{number}: Something

| | |
|---|---|
| **Status** | {status} |
| **Type** | {kind} |
| **Date** | 2026-11-01 |
| **Deciders** | Team |
| **Supersedes** | {supersedes} |
| **Superseded by** | {superseded_by} |
| **Related** | — |

## Context
Why.
{extra}"""


INDEX = "# ADRs\n\n- [0001](0001-use-postgres.md)\n- [0002](0002-use-rabbitmq.md)\n"


class AdrFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.write("docs/adr/README.md", INDEX)
        self.write("docs/adr/0001-use-postgres.md", document("0001"))
        self.write("docs/adr/0002-use-rabbitmq.md", document("0002"))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self, name: str, content: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def errors(self, base: str | None = None) -> str:
        return "\n".join(adr.run(self.root, base, TODAY).errors)


class StructureTests(AdrFixture):
    def test_valid(self) -> None:
        self.assertEqual(self.errors(), "")

    def test_names_numbers_and_index(self) -> None:
        self.write("docs/adr/3-bad-name.md", document("0003"))
        self.assertIn("NNNN-title", self.errors())
        (self.root / "docs/adr/3-bad-name.md").unlink()
        self.write("docs/adr/0004-gap.md", document("0004"))
        text = self.errors()
        self.assertIn("gaps", text)
        self.assertIn("not listed in the index", text)

    def test_header_values(self) -> None:
        self.write("docs/adr/0002-use-rabbitmq.md", document("0002", status="Maybe", kind="idea"))
        text = self.errors()
        self.assertIn("Status 'Maybe'", text)
        self.assertIn("Type 'idea'", text)
        self.write("docs/adr/0002-use-rabbitmq.md", "# ADR-0002\n\n| | |\n|---|---|\n| **Status** | Accepted |\n")
        self.assertIn("lacks the 'Type' field", self.errors())

    def test_supersession_links(self) -> None:
        self.write("docs/adr/0002-use-rabbitmq.md", document("0002", supersedes="ADR-0001"))
        self.assertIn("does not list ADR-0002", self.errors())
        self.write("docs/adr/0001-use-postgres.md", document("0001", status="Superseded", superseded_by="ADR-0002"))
        self.assertEqual(self.errors(), "")
        self.write("docs/adr/0001-use-postgres.md", document("0001", status="Superseded"))
        self.assertIn("must name its successor", self.errors())

    def test_exception_needs_compliance_and_valid_review_date(self) -> None:
        self.write("docs/adr/0002-use-rabbitmq.md", document("0002", kind="exception"))
        self.assertIn("Compliance section", self.errors())
        self.write("docs/adr/0002-use-rabbitmq.md", document("0002", kind="exception", extra="\n## Compliance\nNo date.\n"))
        self.assertIn("review date", self.errors())
        self.write("docs/adr/0002-use-rabbitmq.md", document("0002", kind="exception", extra="\n## Compliance\nReview on 2026-01-01.\n"))
        self.assertIn("has passed", self.errors())
        self.write("docs/adr/0002-use-rabbitmq.md", document("0002", kind="exception", extra="\n## Compliance\nReview on 2027-05-01.\n"))
        self.assertEqual(self.errors(), "")


class HistoryTests(AdrFixture):
    def git(self, *args: str) -> None:
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True)

    def setUp(self) -> None:
        super().setUp()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "T")
        self.git("config", "commit.gpgsign", "false")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "docs(adr): add adrs")
        self.git("switch", "-q", "-c", "feature/change")

    def commit_all(self) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "docs(adr): change")

    def test_accepted_adr_only_changes_status_and_superseded_by(self) -> None:
        self.write("docs/adr/0001-use-postgres.md", document("0001", status="Deprecated"))
        self.commit_all()
        self.assertEqual(self.errors("main"), "")
        self.write("docs/adr/0001-use-postgres.md", document("0001", status="Deprecated", extra="\nEdited later.\n"))
        self.commit_all()
        self.assertIn("immutable", self.errors("main"))

    def test_adr_pr_contains_only_adrs(self) -> None:
        self.write("docs/adr/0003-new.md", document("0003", status="Proposed"))
        self.write("docs/adr/README.md", INDEX + "- [0003](0003-new.md)\n")
        self.write("src/app.py", "x = 1\n")
        self.commit_all()
        self.assertIn("only ADRs and the index", self.errors("main"))
        result = adr.run(self.root, "main", TODAY)
        self.assertTrue(any("still Proposed" in w for w in result.warnings))

    def test_deleting_an_adr_is_rejected(self) -> None:
        (self.root / "docs/adr/0002-use-rabbitmq.md").unlink()
        self.write("docs/adr/README.md", "# ADRs\n\n- [0001](0001-use-postgres.md)\n")
        self.commit_all()
        self.assertIn("must not be deleted", self.errors("main"))


if __name__ == "__main__":
    unittest.main()
