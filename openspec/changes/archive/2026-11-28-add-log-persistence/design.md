# Design

## Context

The ingestion API publishes one persistent message per batch to the exchange `ingestion`, with the routing key `logs.received`, and the queue `persist-logs` collects them. The message carries the header `messageId` (a UUID) and a JSON body with `schemaVersion`, the application data, the origin IP and the logs (see `docs/api/log-ingestion.md`). Nothing consumes the queue yet.

The Python guide already fixes what this change needs: PostgreSQL with `asyncpg`, SQLAlchemy 2.x asynchronous, Alembic, and for workers idempotent handlers, `ack` after the work, retries with backoff and a dead-letter queue. No technology outside the guides is added, so no ADR is needed. See `proposal.md` for the motivation and the scope, and `specs/` for the requirements.

## Goals / Non-Goals

**Goals:**

- Store every log of a message once, even if the broker delivers it twice, and never lose a message: it is stored, retried or kept in the dead-letter queue.
- Run with the least privilege: the worker cannot create queues, and it can only insert into two tables.
- Keep the schema ready for partitioning by time and for the query API, without building them now.

**Non-Goals:**

- Retention, partitioning, the query API and the portal.
- A tool to move the messages of the dead-letter queue back to `persist-logs`: an operator does it with the broker tools until the runbook says otherwise.

## Decisions

### Layers and names

The worker is an inbound adapter, as the Python guide says. The rules of the shared message and of the topology move to `adapters/common/`, because the API (outbound) and the worker (inbound) cannot import each other.

| Layer | Piece | Role |
|---|---|---|
| `adapters/inbound/workers/` | `PersistLogsConsumer` | Consumes `persist-logs`, runs the use case, and acknowledges, retries or dead-letters each message |
| `adapters/inbound/workers/` | `ReceivedMessageReader` | Turns a message into the command; raises `UnreadableMessageError` when it cannot |
| `adapters/inbound/workers/` | `FailedMessageHandler` | Publishes a failed message to a retry queue or to the dead-letter queue and waits for the confirmation |
| `application/commands/persist_logs/` | `PersistLogsCommand`, `PersistLogsUseCase` | Stores one batch in one unit of work; a duplicate is not an error |
| `application/results/` | `PersistLogsResult` | Says whether the batch was stored or was a duplicate |
| `application/ports/` | `LogBatchesRepository`, `UnitOfWork` | What the use case needs from the storage |
| `application/errors/` | `StorageUnavailableError`, `StorageRejectedError` | A transient failure and a permanent one |
| `adapters/outbound/persistence/` | `SqlAlchemyLogBatchesRepository`, `SqlAlchemyUnitOfWork`, `LogBatchModel`, `LogModel`, `DatabaseModel` | SQLAlchemy, with the translation of the database errors |
| `adapters/common/messaging/` | `LogsReceivedMessage`, `LogEntryMessage`, the topology names and the declarations | Moved from `adapters/outbound/messaging/` |

The `Settings` class keeps the common and ingestion fields and gets the provisioning URL. `WorkerSettings` extends it with the database and the retry fields, and `MigrationSettings` has only the migration URL, so that each entry point asks only for what it uses. A message that carries a log is rebuilt with `LogEntryValueObject.create`, so the rules of a valid log are the ones of the ingestion; a log that fails them makes the message unreadable.

### Data model

| Table | Columns |
|---|---|
| `log_batches` | `id` uuid (the `messageId`), `total_logs` integer (at least 1), `created_at`, `updated_at` |
| `logs` | `id` uuid, `batch_id` uuid, `application`, `environment`, `version`, `host`, `origin_ip` inet (null), `timestamp`, `level`, `message`, `trace_id`, `span_id`, `parent_span_id` (null), `attributes` jsonb, `created_at`, `updated_at` |

- The primary key of `logs` is `(id, created_at)`, so that the table can be partitioned by `created_at` later: PostgreSQL requires the partition column in the key. `created_at` is set by the server side of the platform, so it always advances, unlike `timestamp`, which the client can set to any moment. `logs.batch_id` references `log_batches.id`.
- Dates are `timestamptz`, and every connection sets the session time zone to UTC (`server_settings={"timezone": "UTC"}` in `asyncpg`), so reading and `now()` agree whatever the server is set to.
- The identifier of a log is a UUIDv7 from `uuid.uuid7()` of Python 3.14. A random UUID as the key of the table that grows the most would scatter the inserts through the index; a time-ordered one appends to it.
- `created_at` and `updated_at` are filled by the application at the insert, with the same moment: a log never changes, and a trigger would add nothing.
- The origin IP is stored as it arrives. Its retention is registered as functional debt, and it is never written to a log or a metric of the platform.

### Indexes

| Index | Table | Purpose |
|---|---|---|
| Primary key `(id)` | `log_batches` | Idempotency and the reference of the logs |
| Primary key `(id, created_at)` | `logs` | Identity and partitioning |
| `(application, environment, timestamp)` | `logs` | The main query of the portal: the logs of an application and environment in a period; a B-tree is read backwards, so a newest-first order needs no `DESC` in the index |
| `(trace_id, timestamp)` where `trace_id` is not null | `logs` | Rebuilding a trace; partial because many logs have no trace |

Nothing else is indexed: this change has no query, so any further index would be a guess that slows down the worker. The index by level, one on `attributes`, one on `logs.batch_id` and one on the text of the message are left for the change that adds the queries, where `EXPLAIN` on real data can justify them. Alternative: a single `logs` table with the batch data in every row. It was rejected because the idempotency would depend on a unique index that cannot coexist with partitioning by time.

### Idempotent storage

One unit of work per message does two statements: `INSERT INTO log_batches ... ON CONFLICT DO NOTHING`, and, only if that inserted one row, one `INSERT` for all the logs. The number of inserted rows, not a `RETURNING`, tells whether the batch is new: `RETURNING` needs the privilege to read, and the worker must not have it. For the same reason the conflict clause names no column: PostgreSQL requires the privilege to read the columns of a conflict target. The primary key is the only unique constraint of `log_batches`, so it is the only conflict possible. A duplicate commits nothing and is acknowledged. Alternative: an identifier of the batch that the database generates, plus a unique `message_id`. It was rejected because it adds a column and an index to say what `id` already says.

### Failures and retries

```
message --> read it --+-- unreadable ------------------------------> dead-letter queue
                      |
                      +-- store it --+-- stored or duplicate ------> ack
                                     +-- data rejected ------------> dead-letter queue
                                     +-- any other failure --+-- attempt < delays --> retry queue, then ack
                                                             +-- attempts used ----> dead-letter queue
```

- The failure is classified by the adapter that talks to the database: `DataError` and `IntegrityError` become `StorageRejectedError` and never pass with a retry; every other error becomes `StorageUnavailableError`. An unexpected error is treated as transient, so that a message is not sent to the dead-letter queue for a failure that may pass; if it does not, it ends there after the last delay.
- The number of the attempt travels in the header `attempt`, which the worker increments when it republishes the message. The body and the other headers, including `messageId`, are kept.
- The worker republishes with the same exchange `ingestion`: the routing key `logs.retry.<seconds>s` for a retry queue, and `logs.dead` for the dead-letter queue. It waits for the broker to confirm the republication and only then acknowledges the original; if it cannot, it does not acknowledge, and the message stays in `persist-logs`. A header `failureReason` says why a message went to the dead-letter queue.
- Dead-lettering is done by the worker, and not with a `x-dead-letter-exchange` argument on `persist-logs`: adding an argument to a queue that already exists in the brokers would make its redeclaration fail.

### Retry queues

The delay of a queue is an argument of that queue (`x-message-ttl`), and a different argument makes a redeclaration fail. So the delay is in the name: with the delays 10, 60 and 600 the worker declares `persist-logs-retry-10s`, `persist-logs-retry-60s` and `persist-logs-retry-600s`. Each one is bound to `ingestion` with the routing key `logs.retry.<seconds>s`, expires its messages after its delay and dead-letters them to `ingestion` with the key `logs.received`, which brings them back to `persist-logs`. Changing a delay creates a new queue; the old one keeps returning the messages it has and is deleted by an operator when it is empty. Alternatives: a fixed name by level, rejected because changing a delay would stop the start; and the delayed-message plugin, rejected because it is a third-party piece that would need its own ADR.

The dead-letter queue `persist-logs-dlq` is fixed: it is in `deploy/rabbitmq/definitions.json`, bound to `ingestion` with `logs.dead`, and the code declares it too, as it does with `persist-logs`. The retry queues depend on the configuration, so only the code declares them.

### Accounts

| System | Account | Used for | Permissions |
|---|---|---|---|
| RabbitMQ | Provisioning, `APP_RABBITMQ_PROVISIONING_URL` | Declaring the topology at startup, in the API and in the worker; the connection is closed afterwards | Create queues and exchanges and bind them |
| RabbitMQ | Execution, `APP_RABBITMQ_URL` | Publishing (API) and consuming and republishing (worker) | Read `persist-logs`, write to `ingestion`; no permission to create |
| PostgreSQL | Migration, `APP_DATABASE_MIGRATION_URL` | Alembic only | Owner of the tables, with the right to change the schema |
| PostgreSQL | Execution, `APP_DATABASE_URL` | The worker | Only `INSERT` on `log_batches` and `logs` |

`deploy/postgres/grants.sql` gives the execution role its `INSERT`, with the role as a `psql` variable, and the operator runs it after the migrations. It is not a migration, so the migrations hold nothing that depends on the environment. If it is forgotten after a new table, the worker fails with a clear permission error; the messages go through the retries and keep in the dead-letter queue until someone fixes it.

### Migrations and the CI

`alembic.ini` and `migrations/` come from the asynchronous template, with the naming convention of the guide in the metadata. `env.py` reads `APP_DATABASE_MIGRATION_URL`, and if it is not set it uses the `sqlalchemy.url` of `alembic.ini`, which points at a local database (`postgres` on `localhost`). The reason is that the CI runs `alembic heads`, `upgrade head` and `check` against its PostgreSQL service with no `APP_` variable. That fallback has no secret and is meant only for development and for the CI.

### Settings

The new variables are `APP_RABBITMQ_PROVISIONING_URL`, `APP_DATABASE_URL`, `APP_DATABASE_MIGRATION_URL`, `APP_PERSISTENCE_PREFETCH_COUNT` (default 10) and `APP_PERSISTENCE_RETRY_DELAYS_SECONDS` (default `10,60,600`, a comma-separated list parsed by a validator, because the environment holds text). The prefetch is also the number of messages that are processed at the same time, and the size of the connection pool equals it, with no overflow.

### Worker process

`observability-worker` is a second entry point in `[project.scripts]`. It declares the topology with the provisioning account and closes that connection, then connects with the execution account, sets the prefetch and consumes. On `SIGTERM` or `SIGINT` it cancels the consumer, waits for the messages in progress, closes the connections and exits with 0. It writes the `messageId` and the reason of each retry or dead-letter to its own logs, and never the origin IP or the content of a log.

### Tests

The unit tests use in-memory fakes of the ports and of the exchange. The integration and end-to-end tests start PostgreSQL and RabbitMQ with `testcontainers`, using the generic container, because the specific modules of the library bring drivers that the Python guide forbids. They create the roles of each system, apply the migrations with the migration account and `grants.sql` with the execution role, and they cover the permissions, the UTC, the atomicity and the retries. The end-to-end test sends a batch through the API and reads it from the database. Docker is not available on the development machine, so the CI runs them.

## Risks / Trade-offs

- **The dead-letter queue grows and nobody looks** → the platform has no monitoring yet; the runbook debt now has real content to describe (the topology, the roles, `grants.sql`, old retry queues and the dead-letter queue), and an alert on its depth is for that runbook.
- **A client that retries a batch after `UNAVAILABLE` creates a second batch** → accepted; the identifier of the batch is the `messageId`, so deduplicating those needs an identifier per log, which is a later change.
- **A forgotten `grants.sql`** → the worker fails loudly and no message is lost, but all of them end in the dead-letter queue after the retries.
- **The fallback URL of `alembic.ini`** → it could be used by mistake against a local database; it holds no secret, and the migrations of a real environment set `APP_DATABASE_MIGRATION_URL`.
- **Old retry queues stay after a change of delays** → harmless and empty; an operator removes them.
- **Moving the message and the topology to `adapters/common/`** touches the ingestion code → its tests do not change, and they prove that nothing moved in behavior.
