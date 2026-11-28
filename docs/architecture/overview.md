# Architecture overview

This document explains how the observability platform is built and why. It is for the people who develop and review the platform. Specific decisions are recorded in the [ADRs](../adr/README.md); this document only summarizes them.

## Overview

The platform lets applications register logs, errors, metrics, requests, dependencies on other systems and page views, and lets people monitor what happens in those applications through a portal.

**Scope today.** Only the ingestion of logs exists: an application sends a batch of logs through gRPC, the platform validates it and publishes the valid logs to a messaging broker. The worker that stores the logs, the database, the query API and the portal are planned and are drawn with dashed lines.

**Constraints.**

- The platform is asynchronous: messaging brokers keep the ingestion from waiting for the storage, so a slow database never blocks the sending applications.
- The code follows the hexagonal architecture of the Python guide: the domain and the application layers know nothing about gRPC or RabbitMQ.

**Main decisions.**

- The log ingestion API is exposed only through gRPC, as an exception to the Python guide: [ADR-0001](../adr/0001-use-grpc-for-log-ingestion.md). The portal keeps using FastAPI.
- The broker is RabbitMQ, with `aio-pika`, as the Python guide fixes.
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

The diagram shows what runs inside the platform and how the containers talk. The ingestion API is the only container that exists today.

```mermaid
---
title: Containers of the observability platform
---
flowchart LR
    apps["Applications"]
    api["Ingestion API<br/>(Python, gRPC server)"]
    broker[("RabbitMQ<br/>vhost observability<br/>exchange ingestion<br/>queue persist-logs")]
    worker["Worker<br/>(planned)"]
    database[("Database<br/>(planned)")]
    portal["Portal<br/>(planned)"]

    apps -- "gRPC IngestLogs" --> api
    api -- "publishes logs.received<br/>with confirmation" --> broker
    broker -. "consumes" .-> worker
    worker -. "stores" .-> database
    portal -. "reads" .-> database
```

The ingestion API answers only after the broker has confirmed the message, so an accepted batch is not lost. The queue is created by the installation file `deploy/rabbitmq/definitions.json` and is declared again, with the same attributes, by the API.

## Components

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
    LogEntryValueObject --> TraceContextValueObject
    InvalidLogError --> DiscardReason
```

A log is valid only if `LogEntryValueObject.create` accepts it. Otherwise it raises `InvalidLogError` with the `DiscardReason` that says why, and the use case counts that reason. `ApplicationContextValueObject` travels with the batch and is not validated.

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
