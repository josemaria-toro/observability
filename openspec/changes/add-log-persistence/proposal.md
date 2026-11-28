# Proposal

## Why

The ingestion API already publishes the valid logs to the queue `persist-logs`, but nothing reads that queue: the logs pile up and are never stored. Without a worker that stores them, the platform cannot answer any question about what the applications did, and the query API and the portal have nothing to read.

## What Changes

- Add a worker, started with the command `observability-worker`, that consumes `persist-logs` and stores every log in PostgreSQL.
- Store each message as one batch record, identified by the `messageId` of the message and holding the number of logs, plus one record per log with the data of the application and the origin IP.
- Make the storage idempotent: a message that the broker delivers twice does not duplicate anything.
- Store the batch and its logs in one transaction, and acknowledge the message only after it is committed.
- Retry the messages that fail for a transient reason, with a configurable number of attempts and a delay for each one, and send to a dead-letter queue the messages that cannot be stored.
- Keep every date in UTC, and give every record an identifier, a creation moment and an update moment.
- Use different accounts for different duties: RabbitMQ queues are declared at startup with a provisioning account and used with an execution account that cannot create anything, and the database schema is migrated with a migration account while the worker can only insert. This applies also to the ingestion API.
- Add the first database migration and the installation files for the new objects: the dead-letter queue in `deploy/rabbitmq/definitions.json` and the grants in `deploy/postgres/grants.sql`.

Out of scope:

- Querying the logs and the portal.
- Retention and the removal of old logs, and the partitioning of the table by time. The primary key of the logs table leaves that door open.
- The retention of the origin IP, registered as functional debt in `docs/debt/`.
- Deduplication of the batches that a client sends twice after a retry: the batch identifier is the `messageId`, so a new message is a new batch.
- Authentication of the applications that send logs, which is already registered as technical debt.

## Capabilities

### New Capabilities

- `log-persistence`: storage of the logs that the ingestion API publishes, with idempotency, retries, a dead-letter queue and the separation of the accounts used to migrate, provision and run.

### Modified Capabilities

- `log-ingestion`: the ingestion API declares its broker topology at startup with the provisioning account and publishes with the execution account. It only adds a requirement; no existing behavior changes.

## Impact

- **New process:** the worker, a second entry point of the platform next to the ingestion API.
- **New dependencies**, allowed by the Python guide: SQLAlchemy 2.x, `asyncpg` and Alembic.
- **Configuration:** the database URLs of the worker and of the migrations, the provisioning URL of RabbitMQ, the retry delays, the prefetch and the table settings, all documented in `.env.example`.
- **Broker and database:** a dead-letter queue and the retry queues, the first migration, and the roles and grants that the operator must create.
- **Documentation:** the architecture overview, the data model, the use case, the README and the new technical debt.
