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
- [RabbitMQ](https://www.rabbitmq.com/) 4, the messaging broker of the ingestion API.
- Docker, to run the integration and end-to-end tests, which start a real RabbitMQ.
- Node.js and npm, to install the development tools.
- [CodeGraph](https://github.com/colbymchenry/codegraph) (`npm install --global @colbymchenry/codegraph`).
- [OpenSpec](https://github.com/Fission-AI/OpenSpec) (`npm install --global @fission-ai/openspec`).
- [pre-commit](https://pre-commit.com/), to run the commit hooks.

## Getting started

Only the ingestion of logs is implemented: a gRPC API that validates batches of logs and publishes them to RabbitMQ. To prepare the repository for development:

```bash
git clone https://github.com/josemaria-toro/observability.git
cd observability
uv python install 3.14
uv sync
codegraph init
pre-commit install
```

To run the ingestion API, install the topology in RabbitMQ, give the service user access to the virtual host `observability`, set `APP_RABBITMQ_URL` and start it:

```bash
rabbitmqctl import_definitions deploy/rabbitmq/definitions.json
uv run observability
```

The definitions file creates the virtual host `observability`, the exchange `ingestion` and the queue `persist-logs`. It has no users or permissions: the operator creates the service user and grants it configure, write and read access to that virtual host. The contract of the API is in [docs/api/log-ingestion.md](docs/api/log-ingestion.md).

## Configuration

Every environment variable, with its meaning and a fictitious value, is documented in `.env.example`. They all start with `APP_`. `APP_RABBITMQ_URL` is required and holds the AMQP URL of the broker, including the virtual host, so keep it secret. The rest have safe defaults: the limits of a batch and of a log, the listen address, the proxy mode and the registration of discarded logs.

## Commands

```bash
uv run observability                                   # run the ingestion API
uv run ruff check . && uv run ruff format --check .   # lint and format
uv run mypy observability                              # static typing
uv run lint-imports                                    # hexagonal architecture contracts
uv run pytest tests/unit --cov                         # unit tests and coverage
uv run pytest tests/integration -m integration         # integration tests (need Docker)
uv run pytest tests/e2e -m e2e                         # end-to-end tests (need Docker)
bash scripts/generate-grpc-messages.sh                 # regenerate the message classes of the .proto file
bash scripts/generate-api-spec.sh                      # regenerate the API specification in docs/api
openspec list                                          # changes in progress
openspec validate --all --strict                       # validate specs and changes
codegraph sync                                         # refresh the code index
pre-commit run --all-files                             # run the local checks
```

## Development process

Features and behavior changes follow the OpenSpec flow (explore, propose, apply, archive). The rules for
branching, documentation, ADRs, Python and React live in [.harness/guides/](.harness/guides/).

The documentation index is [docs/README.md](docs/README.md).
