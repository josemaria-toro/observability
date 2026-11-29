# Proposal

## Why

The platform stores every log and keeps it forever, so the database only grows. Nothing removes the logs that nobody needs any more, and the origin IP of every batch, which is stored with each log, is kept as long as the log. A retention period and a process that enforces it are needed before the volume makes the tables hard to operate.

## What Changes

- Add a command, `observability-retention`, that runs once, deletes the data that has exceeded the retention period and ends. It does not stay running: an external scheduler, such as cron or a Kubernetes CronJob, starts it every day.
- Delete the logs whose `created_at` is older than the retention period, and then the batches that are older too. The origin IP is stored with the log, so it is deleted with it and needs no period of its own.
- Make the retention period configurable, with 90 days by default.
- Delete in batches of a configurable size, each one in its own transaction, so that a long run does not hold the tables and a failure keeps what was already deleted.
- Use a database account of its own for the deletion, with its own connection string. It can delete and read only the columns that it filters by, and it cannot insert, update or read the content of a log.
- Add a migration with an index on `created_at` in the logs and in the batches, because no existing index serves a search by that column, and add the grants file of the new account.
- Remove the functional debt `log-origin-ip-retention`, which this change pays: the address is no longer kept forever, and it is kept as long as its log because its use is to detect bots and attacks, and an attack older than the retention has no value.
- Document how to schedule the command, and the use case.

Out of scope:

- Partitioning the logs table by time. The deletion is by batches, and partitioning can be a later change if the volume asks for it.
- A period of its own for the origin IP, its anonymization, and the deletion of the data of one client on request.
- The retention of entities that do not exist yet, such as errors and metrics. Each one will add its own deletion.
- A lock between runs: the deletion is safe to repeat, and the scheduler is the one that avoids overlapping runs.
- The runbook of operations, which is registered as technical debt.

## Capabilities

### New Capabilities

- `data-retention`: deletion of the logs and the batches that exceed the retention period, with a period and a batch size that can be configured, a database account of its own, and a command that runs once.

### Modified Capabilities

None. The existing requirements of `log-persistence` still hold: its execution account still cannot delete.

## Impact

- **New process:** `observability-retention`, a third entry point next to the ingestion API and the worker, which needs the database but not the broker.
- **Configuration:** `APP_DATABASE_RETENTION_URL`, `APP_RETENTION_DAYS` and `APP_RETENTION_BATCH_SIZE`, documented in `.env.example`.
- **Database:** an index on `created_at` in each table, through a migration, and a new grants file for the retention account. The operator must create the account and apply the grants.
- **Documentation:** the use case, the README with how to schedule the command, the architecture overview, and the register of debt without the paid item.
