# Design

## Context

The logs table has the primary key `(id, created_at)` and two indexes, by application and moment, and by trace. The batches table has the primary key `id`. No index serves a search by `created_at`, so a deletion by age would read the whole table in every batch. A batch and its logs get the same `created_at`, because the repository takes one moment and uses it for the batch and for all its logs; the deletion relies on that.

The platform has two database accounts, the migration account, which owns the tables, and the execution account of the worker, which can only insert. The grants live in `deploy/postgres/grants.sql` and are applied by the operator. See proposal.md for the motivation and the scope.

## Goals / Non-Goals

**Goals:**

- Delete by age with little impact on the database that serves the writes of the worker.
- Keep the same way of working as the rest of the platform: a composition root per process, a different account per duty, settings that stop the start with a message that names the variable.

**Non-Goals:**

- Partitioning, a scheduler inside the platform, and the retention of entities that do not exist.

## Decisions

### A command that ends, not a resident process

`observability-retention` runs once and exits, so the scheduling is not the platform's: cron, a systemd timer or a Kubernetes CronJob starts it every day, with its own record of runs and failures. No scheduling library is needed, so no ADR is. The README documents the two common ways to start it and says that the scheduler must not start a run while another one is in progress.

Alternative: a resident process that sleeps until its hour. It needs a scheduling library, which is not in the guides and would need an ADR of type `exception`, or a hand-made wait that does not survive a restart well, and two copies would delete at the same time. Rejected.

### Layers and names

| Layer | Piece | Role |
|---|---|---|
| `application/commands/delete_expired_data/` | `DeleteExpiredDataCommand`, `DeleteExpiredDataUseCase` | The cutoff and the size of a batch go in the command. The use case deletes the logs in batches until none is due, and then the batches the same way |
| `application/results/` | `DeleteExpiredDataResult` | Logs and batches deleted, for the report |
| `application/ports/` | `ExpiredDataRepository` | `delete_logs_before(cutoff, limit)` and `delete_batches_before(cutoff, limit)`, each one in its own transaction, returning how many rows it deleted |
| `adapters/outbound/persistence/` | `SqlAlchemyExpiredDataRepository` | SQLAlchemy, with a session for each batch, and the same translation of the database errors as the worker |
| `adapters/inbound/workers/` | `ExpiredDataTask` | Takes the clock and the retention days, builds the command, runs the use case and writes the report. It is the scheduled task of the guide |
| `observability/` | `retention_bootstrap.py`, `retention_settings.py` | Composition root, with `main` and the script `observability-retention`, and the settings |

The names are checked by the class layout verifier when the code is written.

### The deletion

A batch of logs is one statement:

```sql
DELETE FROM logs
WHERE (id, created_at) IN (
    SELECT id, created_at FROM logs WHERE created_at < :cutoff ORDER BY created_at LIMIT :limit
)
```

The oldest rows go first, the number of deleted rows comes from the driver, and a batch smaller than the limit means that nothing else is due. The batches table is deleted the same way, after the logs. A batch and its logs have the same `created_at`, so when the logs of the cutoff are gone their batches are due and have no logs. If a log remained, the foreign key would fail the run with a visible error, which is better than a guard that hides it.

The cutoff is the moment the run starts, minus the retention days, in UTC, and it is taken once. Rows are compared with `<`, so a row exactly at the cutoff is kept.

Alternative: `DELETE ... LIMIT`, which PostgreSQL does not have, or a cursor over the whole set, which would keep one long transaction. Rejected.

### An index on `created_at`

A migration creates `ix_logs_created_at` and `ix_log_batches_created_at`, B-tree indexes. The deletion goes from the oldest row, so it reads the first pages of the index.

Alternative: BRIN, which is tiny and cheap to write. Rows that the deletion frees are reused by new rows, so the physical order would stop following `created_at`, and a BRIN index would lose its precision. Rejected. The B-tree costs one more index write for each insert, which is accepted.

### The retention account

A third database account, which the operator creates, with the file `deploy/postgres/retention_grants.sql` and the variable `retention_role`:

```sql
GRANT USAGE ON SCHEMA public TO :"retention_role";
GRANT SELECT (id, created_at), DELETE ON TABLE logs, log_batches TO :"retention_role";
```

`DELETE` with a condition needs to read the columns of the condition, and the subquery reads `id`. It cannot insert, update, or read the message, the attributes or the origin IP. The file is separate from `grants.sql` so that each duty is granted on its own. The configuration is `RetentionSettings`, a settings class with only what the command needs: `APP_DATABASE_RETENTION_URL`, `APP_RETENTION_DAYS` (default 90, at least 1) and `APP_RETENTION_BATCH_SIZE` (default 5000, at least 1). It does not extend `Settings`, so it does not ask for the broker, in the same way as `MigrationSettings`.

### Failures and exit codes

A configuration error stops with a message that names the variable and not its value, as the other processes. Any failure of the database ends the run with exit code 1 and a message that holds no data. What the batches that were committed deleted is not undone. The report, one entry of the log with the rows deleted for each table and the duration, is written when the run ends well, and the failure is the entry of the error.

## Risks / Trade-offs

- **[The first run after a long time has a lot to delete]** → The batches bound each transaction, and the size is configurable. The run may take long; the scheduler must allow it and not overlap.
- **[Deleted rows leave dead rows that PostgreSQL must clean]** → Autovacuum does it; the size of the batch and the daily frequency keep the work small. If the volume grows, partitioning is the answer and the primary key already allows it.
- **[A low retention deletes data that cannot be recovered]** → The minimum is one day, and the cutoff is written in the report. There is no undo, and it is intentional.
- **[The index slows the writes of the worker a little]** → Accepted: it is one B-tree on a column that grows in order.
- **[A message that the broker delivers again after its batch was deleted would be stored again]** → Only possible for a message that waited longer than the retention in a queue, which the platform does not allow in practice. Out of scope.

## Migration Plan

Deploy the version, apply the migration with the migration account, create the retention account, run `retention_grants.sql`, and schedule the command. Until then nothing is deleted. To roll back, stop scheduling the command; the index can stay, and the migration has a `downgrade`.
