# Delete the expired data

A command deletes the logs and the batches that have been stored for longer than the retention period, so that the database does not grow forever. This document is for the people who design, test and operate the platform, and it follows the requirements of the specification `data-retention`.

| Section | Content |
|---|---|
| **Name** | Delete the expired data |
| **Actor(s)** | The scheduler of the operator, which starts the command `observability-retention` every day |
| **Preconditions** | The tables and the index on `created_at` exist, the retention account of the database exists with the permissions of `deploy/postgres/retention_grants.sql`, and the command has its connection string. It needs no broker. |
| **Result** | Every log and every batch stored before the cutoff is deleted, with the origin IP of the logs, and the command ends with the exit code 0. What was stored after the cutoff is not touched. |

## Main flow

1. The scheduler starts the command.
2. The command reads its settings: the connection string of the retention account, the retention period (90 days by default) and the size of a batch (5000 rows by default).
3. It calculates the cutoff once: the moment it starts, minus the retention period, in UTC.
4. It deletes the oldest logs stored before the cutoff, a batch at a time and each one in its own transaction, until a batch deletes fewer rows than its size.
5. It does the same with the batches.
6. It writes one entry of its log with the cutoff, the number of logs and batches deleted and the duration, and ends with the exit code 0.

## Alternative and error flows

- **Nothing is due**: it deletes nothing and ends with the exit code 0.
- **The command runs twice**: the second run finds nothing to delete. It is safe to repeat.
- **The configuration is wrong**: it stops before it deletes anything, with the exit code 1 and a message that names the variable, such as `APP_RETENTION_DAYS`, and never shows a value. A retention of less than one day is wrong.
- **The database cannot be reached or fails in the middle**: the command ends with the exit code 1 and a message that holds no data of the database. What the batches that were committed deleted stays deleted, and the next run continues from there.
- **A run takes longer than a day**: the cutoff of the next run is later than the one of this run, and both delete data that is due. They do not conflict, but they do load the database at the same time, so the scheduler must not start a run while another one is in progress.

```mermaid
---
title: Flow of a run of the retention
---
flowchart TD
    start["Scheduler starts the command"] --> config{"Is the configuration valid?"}
    config -- no --> failure["Exit code 1, naming the variable"]
    config -- yes --> cutoff["Cutoff = now minus the retention days"]
    cutoff --> logs["Delete the oldest logs before the cutoff, one batch"]
    logs --> more{"Did the batch delete as many rows as its size?"}
    more -- yes --> logs
    more -- no --> batches["Delete the batches the same way"]
    batches --> report["One entry of the log with the rows deleted"]
    report --> done["Exit code 0"]
    logs -- "the database fails" --> failure
    batches -- "the database fails" --> failure
```

The diagram shows what the command decides in a run. A batch that is committed is never undone, so a failure leaves the database consistent: the logs are deleted before their batch, so no log is left without it.

## Operation

- **The period counts from the storage.** The retention is counted from `created_at`, the moment the platform stored the log, and not from the `timestamp` that the client says. A log that arrives late lives the whole period from its arrival. The origin IP is stored with the log, so it is deleted with it and has no period of its own: its use is to detect bots and attacks, and an attack older than the retention has no value.
- **The account.** The command uses an account of its own, with `APP_DATABASE_RETENTION_URL`. The operator creates the role, and runs the grants after the migrations, with the owner of the tables:

  ```bash
  psql --dbname observability -v retention_role=<retention role> -f deploy/postgres/retention_grants.sql
  ```

  The role can delete from `logs` and `log_batches`, and read their `id` and `created_at`, which the deletion filters by. It cannot insert, update or read the message, the attributes or the origin IP of a log.
- **Scheduling.** The platform does not start the command: the scheduler of the operator does, once a day and at a quiet hour. For example, with cron:

  ```cron
  0 3 * * * cd /opt/observability && flock --nonblock /tmp/observability-retention.lock uv run observability-retention
  ```

  With Kubernetes, a `CronJob` that runs the same command, with `concurrencyPolicy: Forbid` so that two runs do not overlap. The connection string comes from a secret.
- **The first run.** The first run after deploying may have a lot of data to delete. The batches keep each transaction small, but the run can take long: let it finish, and do not start another one meanwhile.
- **Dead rows.** Deleting leaves dead rows that PostgreSQL cleans with its autovacuum. If the volume grows until that is a problem, partitioning the logs by time is the next step, and the primary key of `logs` already allows it.
- **There is no undo.** A deleted log cannot be recovered. Lower the retention with care.

## Implementation

The components are in the [architecture overview](../architecture/overview.md): the data model, the index and the sequence of a run. The data that the command deletes is the one that [the persistence of logs](persist-logs.md) stores.
