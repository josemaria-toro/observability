#!/usr/bin/env python3
"""Structure and content checks for the project documentation (documentation guide). Standard library only.

    layout         README.md, docs/README.md, the required docs/ folders, kebab-case names (section 2)
    index          every document is linked from docs/README.md, directly or through the README.md of a
                   subfolder that the index links (section 2)
    readme         sections of the root README and link to the index (section 3)
    architecture   overview, C4 levels, class diagram, text next to each diagram, no exported images (4, 5)
    templates      use cases, environments, runbook, technical debt (sections 7-10)
    mermaid        every diagram has a title and, with --render-mermaid, compiles (section 5)
    language       documents are written in English, heuristic (section 14)
    secrets        no obvious credentials (section 1)

Usage: check_docs_structure.py [--root DIR] [--render-mermaid]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse

REQUIRED_DIRS = ("architecture", "api", "use-cases", "operations", "environments", "adr", "debt")
KEBAB = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
IMAGE_SOURCES = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".drawio", ".puml"}
MAX_DIAGRAM_LINES = 80

README_SECTIONS = {
    "purpose": ("purpose", "about", "overview", "introduction", "what is"),
    "requirements": ("requirements", "prerequisites"),
    "getting started": ("getting started", "quick start", "quickstart", "installation", "install", "setup"),
    "configuration": ("configuration", "settings", "environment variables"),
    "commands": ("commands", "usage", "development", "testing", "tests", "build"),
}
USE_CASE_LABELS = {
    "Actor(s)": r"actors?|actor\(s\)",
    "Preconditions": r"preconditions?",
    "Main flow": r"main flow",
    "Alternative and error flows": r"alternative(?: and error)? flows?|error flows?",
    "Result": r"results?",
}
ENVIRONMENT_LABELS = {
    "Purpose": r"purpose", "Access": r"access", "Configuration": r"configuration",
    "Deployment": r"deployment", "Owners": r"owners?",
}
DEBT_LABELS = {
    "Type": r"type", "Description": r"description", "Impact": r"impact",
    "Proposed solution": r"proposed solution|solution", "Link": r"links?|related", "Date": r"date|registered",
}
RUNBOOK_TOPICS = {
    "deployment and rollback": ("deployment", "rollback"),
    "monitoring and alerts": ("monitoring", "alerts"),
    "routine procedures": ("procedures", "maintenance"),
    "incidents": ("incident",),
    "backup and recovery": ("backup", "recovery"),
}
SPANISH = frozenset("el la los las del que para con una por como pero sus este esta debe deben cuando también donde entre sobre desde se".split())
ENGLISH = frozenset("the and of to is for with that this are be when from on as by an it or not".split())
PLACEHOLDER = re.compile(r"(?i)example|your|change-?me|dummy|fake|placeholder|<[^>]+>|x{4,}|\*{3,}|\.{3}|todo|secret-value")
SECRET_PATTERNS = (
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"sk-[A-Za-z0-9]{32,}"),
    re.compile(r"(?i)\b(?:password|passwd|secret|token|api[_-]?key)\b\s*[:=]\s*['\"]?[A-Za-z0-9/+_\-]{12,}"),
)
FENCE = re.compile(r"^ {0,3}(?P<fence>`{3,}|~{3,})(?P<info>.*)$")
HEADING = re.compile(r"^(?P<hashes>#{1,6})\s+(?P<title>.*?)\s*#*\s*$")
LINK = re.compile(r"(?P<image>!?)\[[^\]]*\]\((?P<target>[^)\s]+)(?:\s+\"[^\"]*\")?\)")
INLINE_CODE = re.compile(r"`[^`\n]*`")
FRONT_MATTER_TITLE = re.compile(r"\A---\s*\n(?:.*\n)*?\s*title:\s*\S")
TITLE_LINE = re.compile(r"(?m)^\s*title\s+\S")


# --- reporting ---------------------------------------------------------------------------------
class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str, file: str | None = None, line: int | None = None) -> None:
        self.errors.append(self._where(message, file, line))

    def warn(self, message: str, file: str | None = None, line: int | None = None) -> None:
        self.warnings.append(self._where(message, file, line))

    @staticmethod
    def _where(message: str, file: str | None, line: int | None) -> str:
        if not file:
            return message
        return f"{file}:{line}: {message}" if line else f"{file}: {message}"

    def emit(self) -> int:
        github = os.environ.get("GITHUB_ACTIONS") == "true"
        for level, messages in (("warning", self.warnings), ("error", self.errors)):
            for message in messages:
                print(f"::{level}::{message}" if github else f"{level.upper()}: {message}", file=sys.stdout if github else sys.stderr)
        if not self.errors:
            print("OK: documentation structure checks passed")
        return 1 if self.errors else 0


# --- Markdown helpers --------------------------------------------------------------------------
@dataclass(frozen=True)
class Block:
    language: str
    line: int
    body: str


def fenced_blocks(text: str) -> list[Block]:
    blocks: list[Block] = []
    fence = None
    start, language, body = 0, "", []
    for number, line in enumerate(text.splitlines(), start=1):
        match = FENCE.match(line)
        if fence is None:
            if match:
                fence, start, body = match["fence"], number, []
                language = match["info"].strip().split(" ")[0].lower()
        elif match and match["fence"][0] == fence[0] and len(match["fence"]) >= len(fence) and not match["info"].strip():
            blocks.append(Block(language, start, "\n".join(body)))
            fence = None
        else:
            body.append(line)
    return blocks


def outside_fences(text: str) -> list[str]:
    lines, fence = [], None
    for line in text.splitlines():
        match = FENCE.match(line)
        if fence is None:
            if match:
                fence = match["fence"]
            else:
                lines.append(line)
        elif match and match["fence"][0] == fence[0] and len(match["fence"]) >= len(fence) and not match["info"].strip():
            fence = None
    return lines


def prose(text: str) -> str:
    return INLINE_CODE.sub("", "\n".join(outside_fences(text)))


def headings(text: str) -> list[tuple[int, str]]:
    found = []
    for line in outside_fences(text):
        match = HEADING.match(line)
        if match:
            found.append((len(match["hashes"]), match["title"]))
    return found


def links(text: str) -> list[tuple[str, bool]]:
    return [(m["target"], bool(m["image"])) for m in LINK.finditer(prose(text))]


def has_label(text: str, alternatives: str) -> bool:
    pattern = rf"(?im)(?:^#{{1,6}}\s*(?:{alternatives})\b)|(?:\*\*(?:{alternatives})\*\*)|(?:^\|\s*\**(?:{alternatives})\**\s*\|)"
    return re.search(pattern, "\n".join(outside_fences(text))) is not None


def markdown_files(root: Path) -> list[Path]:
    files = [root / "README.md"] if (root / "README.md").is_file() else []
    docs = root / "docs"
    if docs.is_dir():
        files += sorted(p for p in docs.rglob("*.md") if not any(part.startswith(".") for part in p.relative_to(root).parts))
    return files


def rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def link_targets(document: Path) -> set[Path]:
    targets: set[Path] = set()
    for target, is_image in links(document.read_text(encoding="utf-8")):
        parsed = urlparse(target)
        if is_image or parsed.scheme or parsed.netloc or not parsed.path:
            continue
        candidate = (document.parent / unquote(parsed.path)).resolve()
        if candidate.is_dir():
            candidate = candidate / "README.md"
        if candidate.suffix == ".md" and candidate.is_file():
            targets.add(candidate)
    return targets


# --- checks ------------------------------------------------------------------------------------
def check_layout(root: Path, report: Report) -> None:
    docs = root / "docs"
    if not (root / "README.md").is_file():
        report.error("README.md is missing at the root of the repository")
    if not (docs / "README.md").is_file():
        report.error("docs/README.md (the documentation index) is missing")
    for name in REQUIRED_DIRS:
        if not (docs / name).is_dir():
            report.error(f"docs/{name}/ is missing")
    if not docs.is_dir():
        return
    for path in sorted(docs.rglob("*")):
        if any(part.startswith(".") for part in path.relative_to(docs).parts):
            continue
        stem = path.name if path.is_dir() else path.stem
        if stem != "README" and not KEBAB.fullmatch(stem):
            report.error(f"'{rel(root, path)}' is not kebab-case (lowercase letters, digits and hyphens)")


def check_index(root: Path, report: Report) -> None:
    index = root / "docs" / "README.md"
    if not index.is_file():
        return
    direct = link_targets(index)
    indexed = set(direct)
    for target in direct:
        if target.name == "README.md":
            indexed |= link_targets(target)
    for document in sorted((root / "docs").rglob("*.md")):
        if document.resolve() != index.resolve() and document.resolve() not in indexed:
            report.error(f"'{rel(root, document)}' is not linked from the index docs/README.md")


def check_readme(root: Path, report: Report) -> None:
    readme = root / "README.md"
    if not readme.is_file():
        return
    titles = [title.lower() for _, title in headings(readme.read_text(encoding="utf-8"))]
    for section, keywords in README_SECTIONS.items():
        if not any(keyword in title for title in titles for keyword in keywords):
            report.error(f"README.md has no '{section}' section (a heading with: {', '.join(keywords)})", "README.md")
    if (root / "docs" / "README.md").resolve() not in link_targets(readme):
        report.error("README.md must link to the documentation index (docs/README.md)", "README.md")


def has_text_nearby(text: str, start: int, end: int) -> bool:
    lines = text.splitlines()

    def is_text(line: str) -> bool:
        stripped = line.strip()
        return len(stripped) >= 20 and not stripped.startswith(("#", "```", "~~~", "|", "<", "---"))

    before = next((x for x in reversed(lines[: start - 1]) if x.strip() and not x.startswith("#")), "")
    after = next((x for x in lines[end:] if x.strip() and not x.startswith("#")), "")
    return is_text(before) or is_text(after)


def check_architecture(root: Path, report: Report) -> None:
    folder = root / "docs" / "architecture"
    if not folder.is_dir():
        return
    documents = sorted(folder.rglob("*.md"))
    if not documents:
        report.error("docs/architecture/ contains no document")
        return
    titles: list[str] = []
    class_diagram = False
    for document in documents:
        text = document.read_text(encoding="utf-8")
        titles += [t.lower() for _, t in headings(text)] + [document.stem.lower()]
        for block in fenced_blocks(text):
            if block.language != "mermaid":
                continue
            class_diagram |= re.search(r"(?m)^\s*classDiagram", block.body) is not None
            if not has_text_nearby(text, block.line, block.line + block.body.count("\n") + 2):
                report.error("a diagram must be accompanied by a text that explains what it shows and why", rel(root, document), block.line)
        for target, is_image in links(text):
            if is_image and Path(urlparse(target).path).suffix.lower() in IMAGE_SOURCES:
                report.error(f"exported image '{target}' used as a diagram: diagrams are written as Mermaid code", rel(root, document))
    for name, keyword in (("an overview", "overview"), ("the C4 context level", "context"), ("the C4 containers level", "container"), ("the C4 components level", "component")):
        if not any(keyword in title for title in titles):
            report.error(f"docs/architecture/ has no document or heading for {name} (keyword: {keyword})")
    if not class_diagram:
        report.error("docs/architecture/ has no Mermaid class diagram of the domain core (classDiagram)")


def check_templates(root: Path, report: Report) -> None:
    docs = root / "docs"

    def documents(folder: str) -> list[Path]:
        base = docs / folder
        return sorted(p for p in base.rglob("*.md") if p.name != "README.md") if base.is_dir() else []

    def require(document: Path, labels: dict[str, str], template: str) -> None:
        text = document.read_text(encoding="utf-8")
        missing = [name for name, alternatives in labels.items() if not has_label(text, alternatives)]
        if missing:
            report.error(f"does not follow the {template} template; missing: {', '.join(missing)}", rel(root, document))

    for document in documents("use-cases"):
        require(document, USE_CASE_LABELS, "use case")
        if not any(level == 1 for level, _ in headings(document.read_text(encoding="utf-8"))):
            report.error("a use case needs a title (H1) with its name: verb + object", rel(root, document))
    for document in documents("environments"):
        require(document, ENVIRONMENT_LABELS, "environment")
    for folder, what in (("environments", "summary table of environments"), ("debt", "summary table of open items")):
        if (docs / folder).is_dir():
            summary = docs / folder / "README.md"
            if not summary.is_file() or "|" not in summary.read_text(encoding="utf-8"):
                report.error(f"docs/{folder}/README.md with the {what} is missing", f"docs/{folder}/README.md")
    for document in documents("debt"):
        require(document, DEBT_LABELS, "technical debt")
        if not re.search(r"(?i)\b(technical|functional)\b", document.read_text(encoding="utf-8")):
            report.error("a debt item must be of type technical or functional", rel(root, document))
    if not documents("operations"):
        report.error("docs/operations/ must contain a runbook")
    else:
        runbook = " ".join(t.lower() for d in documents("operations") for _, t in headings(d.read_text(encoding="utf-8")))
        for topic, keywords in RUNBOOK_TOPICS.items():
            if not any(keyword in runbook for keyword in keywords):
                report.error(f"the runbook in docs/operations/ has no section on {topic}")


def check_mermaid(root: Path, report: Report, render: bool) -> None:
    pending: list[tuple[Block, str]] = []
    for document in markdown_files(root):
        for block in fenced_blocks(document.read_text(encoding="utf-8")):
            if block.language != "mermaid":
                continue
            where = rel(root, document)
            if not (FRONT_MATTER_TITLE.search(block.body) or TITLE_LINE.search(block.body)):
                report.error("the diagram has no title ('title:' in the front matter or a 'title' line)", where, block.line)
            if block.body.count("\n") + 1 > MAX_DIAGRAM_LINES:
                report.warn(f"the diagram has more than {MAX_DIAGRAM_LINES} lines: split it so it fits on one screen", where, block.line)
            pending.append((block, where))
    if not (render and pending):
        return
    command = ["mmdc"] if shutil.which("mmdc") else (["npx", "--yes", "@mermaid-js/mermaid-cli"] if shutil.which("npx") else None)
    if command is None:
        report.error("Mermaid CLI not found: npm install --global @mermaid-js/mermaid-cli")
        return
    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp)
        (workdir / "puppeteer.json").write_text(json.dumps({"args": ["--no-sandbox", "--disable-setuid-sandbox"]}), encoding="utf-8")
        for index, (block, where) in enumerate(pending):
            source = workdir / f"diagram-{index}.mmd"
            source.write_text(block.body, encoding="utf-8")
            result = subprocess.run(
                [*command, "-q", "-p", str(workdir / "puppeteer.json"), "-i", str(source), "-o", str(workdir / f"diagram-{index}.svg")],
                capture_output=True, text=True, encoding="utf-8", timeout=180, check=False,
            )
            if result.returncode != 0:
                detail = " ".join((result.stderr or result.stdout).strip().splitlines()[:4])
                report.error(f"the diagram does not compile: {detail}", where, block.line)


def check_language(root: Path, report: Report) -> None:
    for document in markdown_files(root):
        words = re.findall(r"[a-záéíóúñü]+", prose(document.read_text(encoding="utf-8")).lower())
        spanish, english = sum(w in SPANISH for w in words), sum(w in ENGLISH for w in words)
        if spanish >= 8 and spanish > english:
            report.error("the document appears to be written in Spanish; all documentation must be in English", rel(root, document))


def check_secrets(root: Path, report: Report) -> None:
    for document in markdown_files(root):
        for number, line in enumerate(document.read_text(encoding="utf-8").splitlines(), start=1):
            for pattern in SECRET_PATTERNS:
                match = pattern.search(line)
                if match and not PLACEHOLDER.search(match.group(0)) and not PLACEHOLDER.search(line):
                    report.error("possible secret in the documentation: remove it and rotate it if it was real", rel(root, document), number)
                    break


def check_intro(root: Path, report: Report) -> None:
    for document in markdown_files(root):
        lines = document.read_text(encoding="utf-8").splitlines()
        title = next((i for i, line in enumerate(lines) if line.startswith("# ")), None)
        if title is None:
            report.warn("the document has no title (H1)", rel(root, document))
            continue
        intro = [line for line in lines[title + 1 :] if line.strip()]
        if not intro or intro[0].startswith("#"):
            report.warn("the document should state its purpose (and audience) right after the title", rel(root, document))


def run(root: Path, render_mermaid: bool = False) -> Report:
    report = Report()
    for check in (check_layout, check_index, check_readme, check_architecture, check_templates, check_language, check_secrets, check_intro):
        check(root, report)
    check_mermaid(root, report, render_mermaid)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--render-mermaid", action="store_true", help="compile every Mermaid diagram with Mermaid CLI")
    args = parser.parse_args(argv)
    return run(args.root.resolve(), args.render_mermaid).emit()


if __name__ == "__main__":
    sys.exit(main())
