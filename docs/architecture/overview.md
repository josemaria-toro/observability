# Architecture overview

This document explains how the observability platform is built and why. It is for the people who develop and review the platform. Specific decisions are recorded in the [ADRs](../adr/README.md); this document only summarizes them.

## Overview

The platform lets applications register logs, errors, metrics, requests, dependencies on other systems and page views, and lets people monitor what happens in those applications through a portal.

**Scope today.** The ingestion, the storage and the retention of logs exist. An application sends a batch of logs through gRPC, the platform validates it and publishes the valid logs to a messaging broker, and a worker stores them in PostgreSQL. A command that a scheduler runs every day deletes the data that exceeded the retention. The query API and the portal are planned and are drawn with dashed lines.

**Constraints.**

- The platform is asynchronous: the broker keeps the ingestion from waiting for the storage, so a slow database never blocks the sending applications.
- The code follows the hexagonal architecture of the Python guide: the domain and the application layers know nothing about gRPC, RabbitMQ or PostgreSQL.
- Every process runs with the least privilege: the accounts that create things (queues, tables) are not the accounts that run the platform.

**Main decisions.**

- The log ingestion API is exposed only through gRPC, as an exception to the Python guide: [ADR-0001](../adr/0001-use-grpc-for-log-ingestion.md). The portal keeps using FastAPI.
- The broker is RabbitMQ with `aio-pika`, and the database is PostgreSQL with SQLAlchemy, `asyncpg` and Alembic, as the Python guide fixes.
- A message is stored, retried or kept in a dead-letter queue, and it is acknowledged only after one of them, so none is lost. The storage is idempotent: the identifier of the batch is the `messageId` of its message.
- The retention is a command that runs once and ends, started every day by an external scheduler, so the platform has no scheduler of its own. It counts the retention from the moment the platform stored the data, and it deletes by batches.
- The applications are not authenticated yet. It is registered as [technical debt](../debt/authentication-of-log-ingestion.md).

## Context

The diagram shows the platform as one box, with the applications that send data to it and the parts that are not built yet.

```mermaid
---
title: Context of the observability platform
---
flowchart LR
    apps["Applications<br/>(send logs)"]
    platform["Observability platform"]
    people["People<br/>(monitor the applications)"]

    apps -- "gRPC: batches of logs" --> platform
    people -. "portal (planned)" .-> platform
```

Applications are the only users of the platform today. People will use the portal to read what the applications sent.

## Containers

The diagram shows what runs inside the platform and how the containers talk. The portal is the only part that does not exist yet.

```mermaid
---
title: Containers of the observability platform
---
flowchart LR
    apps["Applications"]
    api["Ingestion API<br/>(Python, gRPC server)"]
    broker[("RabbitMQ<br/>vhost observability<br/>exchange ingestion")]
    queue["Queues<br/>persist-logs<br/>persist-logs-retry-Ns<br/>persist-logs-dlq"]
    worker["Worker<br/>(Python)"]
    database[("PostgreSQL<br/>log_batches, logs")]
    scheduler["Scheduler<br/>(cron, CronJob)"]
    retention["Retention<br/>(Python, runs once)"]
    portal["Portal<br/>(planned)"]

    apps -- "gRPC IngestLogs" --> api
    api -- "publishes logs.received<br/>with confirmation" --> broker
    broker --- queue
    queue -- "consumes" --> worker
    worker -- "inserts" --> database
    worker -- "retry or dead letter" --> broker
    scheduler -- "starts every day" --> retention
    retention -- "deletes what exceeded<br/>the retention" --> database
    portal -. "reads" .-> database
```

The ingestion API answers only after the broker has confirmed the message, so an accepted batch is not lost. The worker takes the messages of `persist-logs`, stores each one in one transaction and acknowledges it. A message that fails for a reason that can pass goes to a retry queue and returns to `persist-logs` after its delay, and one that cannot be stored goes to the dead-letter queue.

The retention is a third process. It needs the database and no broker, it runs with a database account of its own that can only delete, and it ends when it has deleted everything that is due. The platform does not start it: the operator schedules it, as [the use case that deletes the expired data](../use-cases/delete-expired-data.md) explains.

The topology has two origins. `deploy/rabbitmq/definitions.json` creates the virtual host, the exchange, `persist-logs` and the dead-letter queue, and the processes declare the same objects again. The retry queues depend on the configuration, so only the worker creates them. Both processes declare at startup with a provisioning account and then run with an execution account that cannot create anything.

The exchange `ingestion` is one for the whole platform, and each entity has its own queues in it. An `EntityTopology` derives them from the name of the entity, so the logs have `persist-logs`, `persist-logs-dlq` and `persist-logs-retry-<seconds>s` with the keys `logs.received`, `logs.dead` and `logs.retry.<seconds>s`, and an entity called `http-requests` would have `persist-http-requests` and the same family of names. A retry queue returns the message to one queue only, so every entity has its own retry queues, with the same delays. A message that cannot be stored in one entity waits in its own dead-letter queue, and does not hold the others.

## Components of the ingestion API

The diagram shows the parts of the ingestion API and the direction of their dependencies. The arrows go from the outer layers to the inner ones.

```mermaid
---
title: Components of the ingestion API
---
flowchart TB
    subgraph inbound["Inbound adapter (gRPC)"]
        servicer["LogIngestionServicer"]
        resolver["OriginIpResolver"]
    end
    subgraph application["Application"]
        usecase["IngestLogsUseCase"]
        publisherport["LogsPublisher (port)"]
        discardport["DiscardedLogsService (port)"]
    end
    subgraph domain["Domain"]
        entry["LogEntryValueObject"]
        trace["TraceContextValueObject"]
    end
    subgraph outbound["Outbound adapters"]
        rabbit["RabbitMqLogsPublisher"]
        logging["LoggingDiscardedLogsService<br/>NullDiscardedLogsService"]
    end

    servicer --> resolver
    servicer --> usecase
    usecase --> entry
    entry --> trace
    usecase --> publisherport
    usecase --> discardport
    rabbit -. implements .-> publisherport
    logging -. implements .-> discardport
```

The rules of a valid log live in the domain, so they are tested without a network and any other entry point reuses them. The `bootstrap.py` module is the only place that creates the adapters and connects them to the use case.

The gRPC server is not tied to logs. It receives a list of `IngestionServiceBinding`, each with the service, the name of the call, its handler and its two messages, and serves all of them. `bootstrap.py` builds that list, one entry for each entity.

## Components of the worker

The diagram shows the parts of the worker. It is a second entry point that shares the domain and the application layers with the ingestion API.

```mermaid
---
title: Components of the worker
---
flowchart TB
    subgraph inbound["Inbound adapter (worker)"]
        consumer["PersistLogsConsumer"]
        reader["ReceivedMessageReader"]
        failures["FailedMessageHandler"]
    end
    subgraph application["Application"]
        usecase["PersistLogsUseCase"]
        uowport["UnitOfWork (port)"]
        repositoryport["LogBatchesRepository (port)"]
    end
    subgraph domain["Domain"]
        entry["LogEntryValueObject"]
    end
    subgraph outbound["Outbound adapter (PostgreSQL)"]
        uow["SqlAlchemyUnitOfWork"]
        repository["SqlAlchemyLogBatchesRepository"]
    end

    consumer --> reader
    consumer --> usecase
    consumer --> failures
    reader --> entry
    usecase --> uowport
    uowport --> repositoryport
    uow -. implements .-> uowport
    repository -. implements .-> repositoryport
```

The reader checks a message with the same rules as the ingestion, because a queue is a boundary: a message that breaks them is unreadable and goes to the dead-letter queue. The use case does not know the broker, and the consumer decides, from the error that the use case raises, whether the message is acknowledged, retried or dead-lettered.

## Data model

The diagram shows the two tables where the logs are stored. All the dates are `timestamptz` and are written in UTC, and every table has its own `id`, `created_at` and `updated_at`.

```mermaid
---
title: Data model of the stored logs
---
erDiagram
    log_batches ||--|{ logs : contains
    log_batches {
        uuid id PK "the messageId of the message"
        int total_logs
        timestamptz created_at
        timestamptz updated_at
    }
    logs {
        uuid id PK "UUIDv7, ordered by time"
        timestamptz created_at PK "allows partitioning by time"
        timestamptz updated_at
        uuid batch_id FK
        text application
        text environment
        text version
        text host
        inet origin_ip
        timestamptz timestamp "the moment that the client says"
        text level
        text message
        text trace_id
        text span_id
        text parent_span_id
        jsonb attributes
    }
```

A batch is the record of a message, and its `id` is the `messageId`, so inserting it with `ON CONFLICT DO NOTHING` is what makes the storage idempotent. The key of `logs` includes `created_at`, which the platform sets, so that the table can be partitioned by time later without rebuilding it: PostgreSQL needs the partition column in the key.

| Index | Table | Purpose |
|---|---|---|
| Primary key `(id)` | `log_batches` | Idempotency and the reference of the logs |
| Primary key `(id, created_at)` | `logs` | Identity and partitioning |
| `(application, environment, timestamp)` | `logs` | The logs of an application and environment in a period |
| `(trace_id, timestamp)`, only for logs with a trace | `logs` | Rebuilding a trace |
| `(created_at)` | `logs` and `log_batches` | The deletion of the data that exceeded the retention, which goes from the oldest row |

Nothing else is indexed because there is no query yet: the next indexes will come with the queries that need them. The `created_at` index is a B-tree and not a block range index, because the rows that the deletion frees are reused by new rows, and the physical order would stop following the date. There are three accounts: the worker has permission only to insert into the two tables, the retention can only delete and read the columns that it filters by, and the migrations run with another account that owns the tables.

## Domain core

The diagram shows the types of the domain and how they relate.

```mermaid
---
title: Domain core of the log ingestion
---
classDiagram
    class LogEntryValueObject {
        timestamp
        message
        attributes
    }
    class TraceContextValueObject {
        trace_id
        span_id
        parent_span_id
    }
    class Environment {
        <<enumeration>>
        DEV
        INT
        UAT
        PRO
    }
    class ApplicationContextValueObject {
        application
        environment
        version
        host
    }
    class LogLevel {
        <<enumeration>>
        DEBUG
        INFO
        WARN
        ERROR
        CRITICAL
    }
    class DiscardReason {
        <<enumeration>>
    }
    class InvalidLogError {
        reason
    }

    LogEntryValueObject --> LogLevel
    ApplicationContextValueObject --> Environment
    LogEntryValueObject --> TraceContextValueObject
    InvalidLogError --> DiscardReason
```

A log is valid only if `LogEntryValueObject.create` accepts it. Otherwise it raises `InvalidLogError` with the `DiscardReason` that says why, and the use case counts that reason. `ApplicationContextValueObject` travels with the batch and only its environment is checked: `Environment.from_text` turns it into one of `dev`, `int`, `uat` and `pro`, and into `pro` when it is empty or is none of them. Both are built with their `create` method, which removes the NUL character from every text, because PostgreSQL cannot store it. The gRPC servicer and the reader of the worker use `create`, so the rule is written once.

## Ingesting a batch

The diagram shows the order of the calls for one batch.

```mermaid
---
title: Ingestion of a batch of logs
---
sequenceDiagram
    participant App as Application
    participant API as Ingestion API
    participant Broker as RabbitMQ

    App->>API: IngestLogs(batch)
    API->>API: validate each log, ignore the invalid ones
    API->>Broker: publish the valid logs (mandatory, persistent)
    Broker-->>API: confirmation
    API-->>App: OK(processed, failed)
```

If the broker does not confirm the message, the API answers `UNAVAILABLE` and the application can send the batch again. The contract is in [the log ingestion API](../api/log-ingestion.md).

## Persisting a batch

The diagram shows what the worker does with one message, including the two ways a message can fail.

```mermaid
---
title: Persistence of a batch of logs
---
sequenceDiagram
    participant Broker as RabbitMQ
    participant Worker as Worker
    participant DB as PostgreSQL

    Broker->>Worker: message from persist-logs
    Worker->>DB: insert the batch, and its logs if it is new
    alt stored or duplicate
        DB-->>Worker: commit
        Worker->>Broker: ack
    else the database fails for a reason that can pass
        Worker->>Broker: publish to the retry queue and wait for the confirmation
        Worker->>Broker: ack
    else unreadable or rejected data, or no attempts left
        Worker->>Broker: publish to the dead-letter queue and wait for the confirmation
        Worker->>Broker: ack
    end
```

The message is acknowledged only after one of the three ends. If the worker stops before that, the broker delivers the message again, and the idempotent storage makes the second delivery harmless. How the worker is used is in [the use case that persists logs](../use-cases/persist-logs.md).

## Deleting the expired data

The diagram shows what the retention does in one run.

```mermaid
---
title: Deletion of the data that exceeded the retention
---
sequenceDiagram
    participant Scheduler as Scheduler
    participant Command as Retention
    participant DB as PostgreSQL

    Scheduler->>Command: starts the command
    Command->>Command: cutoff = now minus the retention days
    loop until a batch deletes fewer rows than its size
        Command->>DB: delete the oldest logs before the cutoff, and commit
    end
    loop until a batch deletes fewer rows than its size
        Command->>DB: delete the oldest batches before the cutoff, and commit
    end
    Command-->>Scheduler: exit code 0 and one entry of the log with the rows deleted
```

The cutoff is taken once, so a long run does not move it. Each batch is a transaction of its own: if the database fails in the middle, what was deleted stays deleted, the command ends with the exit code 1, and the next run continues. The logs go first because they refer to their batch. How to schedule it and what it needs is in [the use case that deletes the expired data](../use-cases/delete-expired-data.md).

## Adding an entity

The platform ingests logs and will ingest errors, metrics, HTTP requests, dependencies, page views and events. Each entity is independent in the flow of its data, and they share one gRPC server and one worker process. [ADR-0002](../adr/0002-use-grpc-for-the-ingestion-of-every-entity.md) records why gRPC is used for all of them. A new entity needs:

1. A `.proto` file in `proto/observability/ingestion/v1/`, with its service, its request, which carries a `Sender`, and its response. Its call is added to the list of `build_bindings` in `bootstrap.py`.
2. Its `EntityTopology` in `ENTITIES`, which the API and the worker read to declare its queues.
3. Its value object in the domain, with its rules, and its use cases to ingest it and to persist it.
4. Its message, its publisher, its reader and its consumer, which `build_consumers` in `worker_bootstrap.py` starts.
5. Its tables, its migration, its grants and its deletion of the expired data.
6. Its capabilities in the specifications and its documentation.

The common part, that every entity reuses, is the `Sender`, the cleaning of the NUL character, the environment, the trace context, the origin IP, the retry and dead-letter handling and the connection to the database.
