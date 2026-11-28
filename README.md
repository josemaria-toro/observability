# Observability Platform

Entry point of the project, for developers and reviewers of the platform.

## Purpose

An observability platform for applications. Applications register logs, errors, metrics, requests,
dependencies on other systems, page views and similar events. A portal lets users monitor everything that
happens in those applications.

The platform is asynchronous. Messaging brokers avoid bottlenecks, and a database persists and serves the
information.

## Requirements

- Git.
- [uv](https://docs.astral.sh/uv/), which installs Python 3.14 and the dependencies of the project.
- Node.js and npm, to install the development tools.
- [CodeGraph](https://github.com/colbymchenry/codegraph) (`npm install --global @colbymchenry/codegraph`).
- [OpenSpec](https://github.com/Fission-AI/OpenSpec) (`npm install --global @fission-ai/openspec`).
- [pre-commit](https://pre-commit.com/), to run the commit hooks.

## Getting started

The application code is not implemented yet. To prepare the repository for development:

```bash
git clone https://github.com/josemaria-toro/observability.git
cd observability
uv python install 3.14
uv sync
codegraph init
pre-commit install
```

## Configuration

The platform has no environment variables yet. When they are added, they will be documented by reference to
`.env.example`.

## Commands

```bash
uv run ruff check . && uv run ruff format --check .   # lint and format
uv run mypy observability                              # static typing
uv run lint-imports                                    # hexagonal architecture contracts
uv run pytest tests/unit --cov                         # unit tests and coverage
uv run pytest tests/integration -m integration         # integration tests
uv run pytest tests/e2e -m e2e                         # end-to-end tests
openspec list                                          # changes in progress
openspec validate --all --strict                       # validate specs and changes
codegraph sync                                         # refresh the code index
pre-commit run --all-files                             # run the local checks
```

## Development process

Features and behavior changes follow the OpenSpec flow (explore, propose, apply, archive). The rules for
branching, documentation, ADRs, Python and React live in [.harness/guides/](.harness/guides/).

The documentation index is [docs/README.md](docs/README.md).
