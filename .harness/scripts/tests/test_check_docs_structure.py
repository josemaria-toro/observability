"""Tests for check_docs_structure.py. Run: python -m unittest discover -s .harness/scripts/tests"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_docs_structure as cds  # noqa: E402

DIAGRAM = "```mermaid\n---\ntitle: {title}\n---\n{body}\n```"
FILES = {
    "README.md": "# My project\n\nOrder management service for the sales team.\n\n## Purpose\nManage orders.\n\n## Requirements\nPython.\n\n"
    "## Getting started\nRun it.\n\n## Configuration\nSee the example.\n\n## Commands\nRun the tests.\n\nSee the [documentation](docs/README.md).\n",
    "docs/README.md": "# Documentation index\n\nEntry point of the documentation, for developers.\n\n"
    "- [Overview](architecture/overview.md)\n- [Context](architecture/context.md)\n- [Containers](architecture/containers.md)\n"
    "- [Components](architecture/components.md)\n- [Domain](architecture/domain-classes.md)\n- [Place order](use-cases/place-order.md)\n"
    "- [Environments](environments/README.md)\n- [Production](environments/production.md)\n- [Runbook](operations/runbook.md)\n"
    "- [ADRs](adr/README.md)\n- [Debt](debt/README.md)\n- [API](api/README.md)\n",
    "docs/architecture/overview.md": "# Overview\n\nGoal, scope and constraints of the system, for new developers.\n",
    "docs/architecture/context.md": "# Context\n\nThe system and its users, for everyone.\n\n" + DIAGRAM.format(title="Context", body="flowchart LR\n  a --> b")
    + "\n\nThe diagram shows the users that interact with the system.\n",
    "docs/architecture/containers.md": "# Containers\n\nApplications and databases, for developers.\n",
    "docs/architecture/components.md": "# Components\n\nInternal structure of the API, for developers.\n",
    "docs/architecture/domain-classes.md": "# Domain classes\n\nThe domain core, for developers.\n\n" + DIAGRAM.format(title="Domain", body="classDiagram\n  class OrderEntity")
    + "\n\nThe order aggregate is the center of the domain model.\n",
    "docs/api/README.md": "# API\n\nSpecification of the HTTP API, for integrators.\n",
    "docs/use-cases/place-order.md": "# Place order\n\nLets a customer place an order.\n\n## Actors\nCustomer.\n\n## Preconditions\nLogged in.\n\n"
    "## Main flow\n1. Submit.\n\n## Alternative and error flows\nEmpty cart.\n\n## Result\nThe order exists.\n",
    "docs/environments/README.md": "# Environments\n\nSummary, for operators.\n\n| Name | URL |\n|---|---|\n| production | https://example.com |\n",
    "docs/environments/production.md": "# Production\n\nProduction, for operators.\n\n## Purpose\nServes customers.\n\n## Access\nVPN.\n\n"
    "## Configuration\nSecrets manager.\n\n## Deployment\nFrom main.\n\n## Owners\nPlatform team.\n",
    "docs/operations/runbook.md": "# Runbook\n\nOperate the service, for on-call engineers.\n\n## Deployment and rollback\nx\n\n## Monitoring and alerts\nx\n\n"
    "## Routine procedures\nx\n\n## Incidents\nx\n\n## Backup and recovery\nx\n",
    "docs/adr/README.md": "# ADRs\n\nArchitecture decisions, for the team.\n",
    "docs/debt/README.md": "# Debt\n\nOpen debt items, for the team.\n\n| Title | Type | Impact |\n|---|---|---|\n",
}


class DocsFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for name, content in FILES.items():
            self.write(name, content)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self, name: str, content: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def errors(self) -> str:
        return "\n".join(cds.run(self.root).errors)


class StructureTests(DocsFixture):
    def test_valid_tree(self) -> None:
        self.assertEqual(self.errors(), "")

    def test_missing_folder(self) -> None:
        (self.root / "docs/debt/README.md").unlink()
        (self.root / "docs/debt").rmdir()
        self.assertIn("docs/debt/", self.errors())

    def test_kebab_case_and_index(self) -> None:
        self.write("docs/use-cases/PlaceOrder.md", FILES["docs/use-cases/place-order.md"])
        self.write("docs/architecture/extra.md", "# Extra\n\nSome text, for developers.\n")
        text = self.errors()
        self.assertIn("kebab-case", text)
        self.assertIn("not linked", text)

    def test_document_linked_through_subfolder_readme(self) -> None:
        self.write("docs/adr/0001-use-postgres.md", "# ADR 1\n\nDecision, for the team.\n")
        self.write("docs/adr/README.md", "# ADRs\n\nDecisions, for the team.\n\n- [0001](0001-use-postgres.md)\n")
        self.assertEqual(self.errors(), "")

    def test_root_readme(self) -> None:
        self.write("README.md", "# My project\n\nIntro text here.\n\n## Purpose\nx\n")
        text = self.errors()
        self.assertIn("'requirements'", text)
        self.assertIn("link to the documentation index", text)

    def test_architecture_rules(self) -> None:
        self.write("docs/architecture/context.md", "# Context\n\n" + DIAGRAM.format(title="Context", body="flowchart LR\n  a --> b") + "\n")
        self.assertIn("accompanied by a text", self.errors())
        (self.root / "docs/architecture/components.md").unlink()
        self.assertIn("components level", self.errors())
        self.write("docs/architecture/overview.md", "# Overview\n\nGoal of the system, for developers.\n\n![C4](c4.png)\n")
        self.assertIn("exported image", self.errors())

    def test_templates(self) -> None:
        self.write("docs/use-cases/place-order.md", "# Place order\n\nIntro.\n\n## Actors\nx\n")
        self.write("docs/environments/production.md", "# Production\n\nIntro.\n")
        self.write("docs/debt/slow-report.md", "# Slow report\n\nIntro.\n")
        self.write("docs/debt/README.md", "# Debt\n\nOpen items.\n\n- [Slow report](slow-report.md)\n")
        text = self.errors()
        for expected in ("use case template", "environment template", "technical debt template", "summary table of open items"):
            self.assertIn(expected, text)

    def test_runbook_topics(self) -> None:
        self.write("docs/operations/runbook.md", "# Runbook\n\nIntro.\n\n## Deployment and rollback\nx\n")
        self.assertIn("incidents", self.errors())

    def test_language_and_secrets(self) -> None:
        self.write(
            "docs/architecture/overview.md",
            "# Visión\n\nEste documento describe el sistema para los desarrolladores que deben conocer la arquitectura cuando entre "
            "en el equipo y también sobre todo desde el principio con los datos.\n\npassword = Zk39dj2Lq81xPw0A\n",
        )
        text = self.errors()
        self.assertIn("written in Spanish", text)
        self.assertIn("possible secret", text)
        self.write("docs/architecture/overview.md", "# Overview\n\nGoal, for developers.\n\npassword = your-password-here-123\n")
        self.assertEqual(self.errors(), "")


class MermaidTests(DocsFixture):
    def test_diagram_title_is_required(self) -> None:
        self.write("docs/architecture/overview.md", "# Overview\n\nGoal, for developers.\n\n```mermaid\nflowchart LR\n  a --> b\n```\n")
        self.assertIn("has no title", self.errors())
        self.write("docs/architecture/overview.md", "# Overview\n\nGoal, for developers.\n\n```mermaid\nC4Context\n  title System context\n```\n")
        self.assertNotIn("has no title", self.errors())


class MarkdownTests(unittest.TestCase):
    def test_code_is_ignored(self) -> None:
        text = "# Title\n\n```md\n# not a heading\n[x](nowhere.md)\n```\n\nInline `[y](no.md)` and [z](yes.md).\n"
        self.assertEqual([title for _, title in cds.headings(text)], ["Title"])
        self.assertEqual(cds.links(text), [("yes.md", False)])
        self.assertEqual(cds.fenced_blocks(text)[0].line, 3)

    def test_has_label(self) -> None:
        self.assertTrue(cds.has_label("| **Impact** | high |", "impact"))
        self.assertTrue(cds.has_label("## Preconditions\n", "preconditions?"))
        self.assertFalse(cds.has_label("```\n## Impact\n```", "impact"))


if __name__ == "__main__":
    unittest.main()
