# Design

## Context

The ingestion of logs is the only one that exists, and it was written for logs alone. The data of the sender is the first four fields of `IngestLogsRequest`. The names of the queue, of the routing keys, of the dead-letter queue and of the retry queues are constants in `rabbit_mq_topology.py` and `retry_queues.py`. `FailedMessageHandler` and the publisher read those constants, `create_server` registers one service, and `worker_bootstrap` builds one consumer for one queue.

The decisions that this change follows were taken in the exploration: one gRPC server and one worker process for every entity, one exchange `ingestion`, and for each entity its own message, queues, dead-letter queue and tables. See proposal.md for the motivation. gRPC for every entity is the decision of `docs/adr/0002-use-grpc-for-the-ingestion-of-every-entity.md` (ADR-0002), which supersedes ADR-0001 and is accepted.

## Goals / Non-Goals

**Goals:**

- Make each part that depends on the entity take the entity as a value, so that adding one is adding a file and a line in a list, and not changing what exists.
- Leave the behavior of the logs as it is, except for where the sender travels in the request.

**Non-Goals:**

- The tables, the retention and the grants of several entities, which are the second change.
- A registry that discovers entities by itself. A list that the composition roots write is enough and is easier to read.

## Decisions

### The contract

`common.proto` defines the message `Sender` with the fields `application`, `environment`, `version` and `host`. `log_ingestion.proto` imports it, and `IngestLogsRequest` becomes `Sender sender = 1` and `repeated LogEntry logs = 2`. The numbers of the fields change because the shape of the message changes and no client exists; nothing is kept for compatibility.

Every entity will have its own `.proto` file and its own service in the same package, and will reuse `Sender`. A message that is absent, as proto3 allows, reads as an empty `Sender`, so a batch without sender is processed like one with empty fields, and the rule of the environment gives it `pro`.

`scripts/generate-grpc-messages.sh` generates every file of the folder, and `scripts/generate-api-spec.sh` copies every file to `docs/api`. The test that the generated classes are in sync with the `.proto` files covers all of them.

Alternatives considered:

- **Repeat the four fields in each request.** It would leave `IngestLogsRequest` as it is, and every entity would repeat them, so a change of the sender would touch every contract. Rejected: it was decided that the sender is shared.
- **One service with a call for each entity.** A single file that grows with every entity and mixes contracts that are independent. Rejected.

### The topology of an entity is a value

`EntityTopology` is a frozen dataclass in `adapters/common/messaging/` with the name of the entity, in kebab-case, such as `logs` or `http-requests`. It derives:

| Name | Value for `logs` |
|---|---|
| main queue | `persist-logs` |
| routing key and message type | `logs.received` |
| dead-letter queue | `persist-logs-dlq` |
| dead-letter routing key | `logs.dead` |
| retry queue of a delay | `persist-logs-retry-10s` |
| retry routing key of a delay | `logs.retry.10s` |

The values for logs are the ones of today, so the operator sees no change and `deploy/rabbitmq/definitions.json` stays as it is. `LOGS = EntityTopology("logs")` and the tuple `ENTITIES = (LOGS,)` live in one module, which both the ingestion API and the worker read. Adding an entity is adding its value to that tuple.

`declare_topology` takes the channel and the topologies, declares the exchange once, and declares for each entity the main queue and the dead-letter queue with their bindings. `declare_retry_queues` takes the delays and the topologies. The retry queues are still created by the worker with the provisioning account, because they depend on the configuration, and the delays are the same for every entity.

Alternatives considered:

- **A retry queue shared by every entity.** The retry queue returns the message with a routing key that is part of its arguments, so it can serve one main queue only. A plugin of delayed messages would avoid it, and it is not a technology of the guides. Rejected.
- **Names written in a table by hand.** Easy to read and easy to get wrong in a name. A derivation has one test and no typos.

### The server and the worker take lists

`create_server` receives a list of bindings, each with the name of its service, the name of the call, the handler, the class of its request and the class of its response, and registers all of them. The deserializer that answers `INVALID_ARGUMENT` for a request that cannot be read is built for the class of each binding. Logs provide their binding from the module of their servicer.

`FailedMessageHandler` and the publisher receive the topology of their entity. `worker_bootstrap` builds the consumers of the entities of its list, starts all of them, and on a termination signal stops all of them before it closes the connections. The prefetch, the retry delays and the pool of the database stay common settings.

### What a new entity needs

This is the list that the architecture overview will keep, and the second change adds the part of the database:

1. A `.proto` file with its service, its request, which carries a `Sender`, and its response, and its binding in the server.
2. Its value in `ENTITIES`.
3. Its domain value object with its rules, and its use cases to ingest and to persist.
4. Its message, its publisher, its reader and its consumer.
5. Its tables, its migration, its grants and its deletion of the expired data.
6. Its capabilities in the specifications, and its documentation.

## Risks / Trade-offs

- **[A shared message makes a change of the sender touch every entity]** → The package is one version, so a change to `Sender` that is not compatible is a new package for every entity. It was chosen knowing it, because the sender is the same concept for all of them.
- **[The consumers of every entity run in one process]** → A crash stops all of them. Each one has its own queues and its own handling of failures, so a message that cannot be stored in one entity does not hold the others.
- **[The list of entities is written in two composition roots]** → Both read the same tuple of topologies, and a test checks that every entity of it has a binding in the server and a consumer in the worker.

## Migration Plan

No data and no client exist. It is deployed as a new version of the two processes. The broker is not changed, and the generated classes are committed with the change.
