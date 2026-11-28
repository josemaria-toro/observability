---
paths:
  - "**/*.py"
  - "pyproject.toml"
  - ".python-version"
  - "alembic.ini"
---

# Python

Before writing or changing Python code, read `.harness/guides/python.md` (the sections for the area you touch). Highlights:

- Hexagonal architecture, SOLID, and use cases modeled as commands and queries (python §2).
- PEP 8/257, full type hints, one type per file, role suffixes, ordered class members (python §3).
- Code, docstrings, comments, exception and log messages, and tests in English (python §3, "Language").
- JSON is always camelCase; errors follow RFC 9457 (python §3, §9).
- Configuration only through the injected `Settings`; never read `.env` files (python §5).
- Tests are mandatory, coverage at least 80 % (python §6).
