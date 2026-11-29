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
- [RabbitMQ](https://www.rabbitmq.com/) 4, the messaging broker between the ingestion API and the worker.
- [PostgreSQL](https://www.postgresql.org/) 17, where the worker stores the logs and the retention deletes them.
- Docker, to run the integration and end-to-end tests, which start a real RabbitMQ and PostgreSQL.
- Node.js and npm, to install the development tools.
- [CodeGraph](https://github.com/colbymchenry/codegraph) (`npm install --global @colbymchenry/codegraph`).
- [OpenSpec](https://github.com/Fission-AI/OpenSpec) (`npm install --global @fission-ai/openspec`).
- [pre-commit](https://pre-commit.com/), to run the commit hooks.

## Getting started

The platform stores logs: a gRPC API validates batches of logs and publishes them to RabbitMQ, a worker stores them in PostgreSQL, and a command deletes them when they exceed the retention. To prepare the repository for development:

```bash
git clone https://github.com/josemaria-toro/observability.git
cd observability
uv python install 3.14
uv sync
codegraph init
pre-commit install
```

### The broker

Install the topology in RabbitMQ, and create two accounts for the virtual host `observability`:

```bash
rabbitmqctl import_definitions deploy/rabbitmq/definitions.json
```

The definitions file creates the virtual host, the exchange `ingestion`, the queue `persist-logs` and the dead-letter queue `persist-logs-dlq`. It has no users or permissions, so the operator creates them:

- A **provisioning** account, with configure, write and read permission. The processes use it only at startup, to declare the topology, and the worker also creates its retry queues with it.
- An **execution** account, with no permission to configure, write permission on the exchange `ingestion` and read permission on `persist-logs`. The processes publish and consume with it.

### The database

Create three roles and a database that the migration role owns, and apply the migrations with it:

```bash
APP_DATABASE_MIGRATION_URL=postgresql+asyncpg://<migration role>@<host>/observability uv run alembic upgrade head
psql --dbname observability -v execution_role=<execution role> -f deploy/postgres/grants.sql
```

The **migration** role owns the tables and is used only by Alembic. The **execution** role is the one of the worker: `deploy/postgres/grants.sql` gives it permission only to insert into `log_batches` and `logs`, and it cannot read, update or delete. Run the grants again after a migration that adds a table that the worker writes to. The grants file is not part of the migrations on purpose, so that they hold nothing that depends on the environment.

The **retention** role is the one of the command that deletes the expired data. Give it its permissions with its own grants file, which lets it delete and read only the columns that the deletion filters by:

```bash
psql --dbname observability -v retention_role=<retention role> -f deploy/postgres/retention_grants.sql
```

### The processes

```bash
uv run observability          # the ingestion API
uv run observability-worker   # the worker that stores the logs
```

The retention is not a process that stays running. It deletes the data that exceeded the retention and ends, so it has to be started every day by a scheduler, such as cron or a Kubernetes `CronJob`, without two runs overlapping:

```bash
uv run observability-retention   # deletes the data stored more than 90 days ago, once
```

The API and the worker stop cleanly on `SIGTERM`: the worker finishes the messages it is processing first. The contract of the API is in [docs/api/log-ingestion.md](docs/api/log-ingestion.md), how to schedule the retention is in [docs/use-cases/delete-expired-data.md](docs/use-cases/delete-expired-data.md), and the data model is in the [architecture overview](docs/architecture/overview.md).

## Configuration

Every environment variable, with its meaning and a fictitious value, is documented in `.env.example`. They all start with `APP_`. The URLs hold credentials, so keep them secret:

- `APP_RABBITMQ_URL` and `APP_RABBITMQ_PROVISIONING_URL` are required by both processes: the AMQP URLs of the execution and of the provisioning account, with the virtual host.
- `APP_DATABASE_URL` is required by the worker: the URL of the execution role of the database.
- `APP_DATABASE_RETENTION_URL` is required by the retention command: the URL of the retention role of the database. That command needs no broker.
- `APP_DATABASE_MIGRATION_URL` is used only by Alembic: the URL of the migration role. Without it, Alembic uses the local database of `alembic.ini`, which is meant for development and for the CI.

The rest have safe defaults: the limits of a batch and of a log, the listen address, the proxy mode, the registration of discarded logs, the prefetch of the worker (10) and its retry delays (`10,60,600` seconds, so three attempts), the retention period (`APP_RETENTION_DAYS`, 90 days) and the rows that a transaction of the retention deletes (`APP_RETENTION_BATCH_SIZE`, 5000). A process that is missing a variable stops at startup and names it, without showing any value.

## Commands

```bash
uv run observability                                   # run the ingestion API
uv run observability-worker                            # run the worker that stores the logs
uv run observability-retention                         # delete the data that exceeded the retention, once
uv run alembic upgrade head                            # apply the database migrations
uv run alembic check                                   # check that the models and the migrations agree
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
