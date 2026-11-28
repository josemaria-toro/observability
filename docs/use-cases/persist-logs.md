# Persist logs

The worker takes the messages that the ingestion API published and stores their logs in the database, once and without loss. This document is for the people who design, test and operate the worker, and it follows the requirements of the specification `log-persistence`.

| Section | Content |
|---|---|
| **Name** | Persist logs |
| **Actor(s)** | The worker, which consumes the queue `persist-logs` |
| **Preconditions** | The topology of the broker and the tables exist, and the accounts of the worker have their permissions: the execution account of RabbitMQ and the execution account of the database, which can only insert. |
| **Result** | The batch of the message and its logs are stored in one transaction, and the message is acknowledged. A message that cannot be stored is in a retry queue or in the dead-letter queue, and is never lost. |

## Main flow

1. The worker takes a message of `persist-logs`.
2. It reads the message: the `messageId` header, the schema version and the logs, with the same rules as the ingestion.
3. It inserts the batch, whose identifier is the `messageId`, and, only if the batch is new, all its logs, in one transaction.
4. It commits and acknowledges the message.

## Alternative and error flows

- **The batch already exists** (the broker delivered the message twice): nothing is stored and the message is acknowledged.
- **The message cannot be read** (it is not JSON, it has no `messageId` that is a UUID, its `schemaVersion` is not supported, it has no logs, or a log is invalid): the message goes to the dead-letter queue without retrying, and is acknowledged.
- **The database rejects the data**: the message goes to the dead-letter queue without retrying, because trying again cannot change that.
- **The database fails for a reason that can pass**, such as a lost connection or a timeout: the message goes to the retry queue of its attempt, `persist-logs-retry-<seconds>s`, and returns to `persist-logs` when the delay ends. By default there are three attempts, after 10, 60 and 600 seconds.
- **The last attempt fails**: the message goes to the dead-letter queue, with the header `failureReason` set to `retries_exhausted`.
- **An unexpected error**: it is treated as one that can pass, so the message is retried and, if it does not pass, it ends in the dead-letter queue.
- **The broker does not confirm the republication** of a failed message: the worker does not acknowledge it, waits a moment, and puts it back in the queue.
- **The worker receives a termination signal**: it stops taking messages, finishes and acknowledges the ones it is processing, and ends with a success exit code. A message that it had not finished stays in the queue.

```mermaid
---
title: Flow of the persistence of a message
---
flowchart TD
    start["Message of persist-logs"] --> read{"Can it be read?"}
    read -- no --> dead["Dead-letter queue"]
    read -- yes --> store{"Store it"}
    store -- "stored or duplicate" --> ack["Acknowledge"]
    store -- "data rejected" --> dead
    store -- "failure that can pass" --> attempts{"Attempts left?"}
    attempts -- yes --> retry["Retry queue of the attempt,<br/>then back to persist-logs"]
    attempts -- no --> dead
```

The diagram shows what the worker decides for each message. A republished message is acknowledged only after the broker confirms the republication, so it is always in one queue or in the other.

## Operation

- **Dead-letter queue.** A message in `persist-logs-dlq` needs a person: the header `failureReason` says why it is there. There is no tool yet to move it back to `persist-logs`; an operator does it with the broker tools once the cause is fixed.
- **Retry queues.** The delay is in the name of the queue. When a delay is changed, the worker creates the new queue and the old one stays, empty, until an operator removes it.
- **Grants.** After a migration that adds a table that the worker writes to, `deploy/postgres/grants.sql` must be run again. If it is forgotten, the worker fails with a permission error and its messages end in the dead-letter queue.

## Implementation

The components are in the [architecture overview](../architecture/overview.md), the contract of the message is in [the log ingestion API](../api/log-ingestion.md), and the first part of the flow is [the ingestion of logs](ingest-logs.md).
