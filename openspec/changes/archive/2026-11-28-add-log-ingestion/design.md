# Design

## Context

The repository has no Python project yet: there is no `pyproject.toml`, no package and no tests. The Python
project baseline (the tooling, the hexagonal skeleton and the hooks of the Python guide) is delivered before
this change, in its own `chore` PR, because it changes no observable behavior. This change starts from that
baseline. The Python guide fixes the tooling, the hexagonal architecture and RabbitMQ with `aio-pika` as the
messaging broker. The gRPC protocol is the exception recorded in
[ADR-0001](../../../docs/adr/0001-use-grpc-for-log-ingestion.md), which is Accepted. See `proposal.md` for the
motivation and the scope, and `specs/log-ingestion/spec.md` for the requirements.

## Goals / Non-Goals

**Goals:**

- Keep the protocol (gRPC) and the broker (RabbitMQ) at the edges, so that the rules of a valid log live in
  the core and are tested without network.
- Make a call all-or-nothing towards the broker: the valid logs of a batch are published in one message, so a
  failed publication never leaves a half-published batch.

**Non-Goals:**

- The consumer of the queue, the persistence and the retries of the consumer.
- A client library for the sending applications.

## Decisions

### Layers and names

Following the Python guide, in a flat package `observability` at the root of the project:

| Layer | Piece | Role |
|---|---|---|
| `adapters/inbound/grpc/` | `LogIngestionServicer` | Translates the request into `IngestLogsCommand`, calls its handler and maps errors to gRPC statuses |
| `application/commands/ingest_logs/` | `IngestLogsCommand`, `IngestLogEntryCommand`, `IngestLogsUseCase` | Checks the batch limit, validates each log, publishes the valid ones and counts |
| `application/results/` | `IngestLogsResult` | The two counters. It has its own directory because a result fits no role directory of the guide |
| `application/ports/` | `LogsPublisher`, `DiscardedLogsService` | What the use case needs from the outside, in the language of the business |
| `domain/value_objects/` | `LogEntryValueObject`, `TraceContextValueObject`, `ApplicationContextValueObject` | The rules of a valid log (fields, level, W3C identifiers) with the standard library only |
| `domain/enums/` | `LogLevel`, `DiscardReason` | The allowed levels and the reasons for which a log is discarded |
| `adapters/outbound/messaging/` | `RabbitMqLogsPublisher` | Publishes with `aio-pika` |
| `adapters/outbound/` | `LoggingDiscardedLogsService`, `NullDiscardedLogsService` | Record the discards, or do nothing |

`bootstrap.py` picks the discarded logs service from the configuration, so the use case never reads a flag. The domain does
not import gRPC, Protocol Buffers or `aio-pika`. Alternative: validating in the adapter. It was rejected
because the rules would then be tested only through gRPC and the next ingestion channel would copy them.

### Contract

The `.proto` file lives in `proto/observability/ingestion/v1/log_ingestion.proto`. Only the message classes are
generated from it with `grpcio-tools`, into `observability/ingestion/v1/log_ingestion_pb2.py` and its `.pyi`
file, the path that the generated code expects. The service is registered by hand with a generic gRPC handler,
which is also where the custom request deserializer goes, so the generated service code, which defines several
types in one file, is not needed. The generated files are committed, because the CI installs and type checks
the project without generating anything, and a unit test regenerates them in a temporary folder and fails if
they differ from the committed ones. They are excluded from ruff and from coverage. The API documentation under
`docs/api/` links the `.proto` file instead of repeating it.

- `timestamp` uses `google.protobuf.Timestamp`, which is always UTC. A missing value or a value out of the
  valid range makes the log invalid.
- `level` is a string checked against the five allowed values. An enum was rejected because a value that the
  server does not know would arrive as an unnamed number, and the contract would hide the reason.
- `attributes` is `map<string, string>`, so a value that is not text cannot reach the server.
- The size of a log is its encoded size in bytes (`ByteSize()`).
- The response holds two counters: `processedCount` and `failedCount`. Nothing else.

### Limits

All limits are read once at startup from `Settings` (`pydantic-settings`, prefix `APP_`) and a bad value stops
the start:

| Setting | Default | Rule |
|---|---|---|
| `APP_INGESTION_MAX_LOGS_PER_BATCH` | 100 | integer from 1 to 100 |
| `APP_INGESTION_MAX_LOG_BYTES` | 16384 | integer, at least 1 |
| `APP_INGESTION_MAX_REQUEST_BYTES` | 2097152 | integer, at least 1 |

The request size is enforced by the gRPC server option for the maximum receive message length, which answers
`RESOURCE_EXHAUSTED` on its own. The batch limit is checked in the use case, which raises an application
error that the adapter maps to the same status. A request that cannot be decoded is mapped to
`INVALID_ARGUMENT` with a custom request deserializer: by default gRPC answers `INTERNAL`.

### Origin IP

The origin IP is transport data, so the inbound adapter resolves it and passes it to the command as a plain
value, and the core never sees a header. The settings are `APP_INGESTION_BEHIND_PROXY` (default `false`),
`APP_INGESTION_CLIENT_IP_HEADER` (default `x-forwarded-for`, which gRPC exposes in lowercase) and
`APP_INGESTION_TRUSTED_PROXIES` (integer of at least 1, required only when behind a proxy).

- Without a proxy, the IP is taken from the peer address of the call.
- Behind a proxy, the header is split by commas and the entry at the position of the configured number of
  trusted proxies, counted from the right, is used: with one trusted proxy it is the last entry, and with two
  it is the one before the last. Only the proxies that the platform trusts can add those entries. A missing
  header, one with fewer entries than trusted proxies, or a value
  that is not an IP address, falls back to the peer address.

### Message to the broker

One message is published per request, with the valid logs of the batch, and the use case does not publish if
there are none. It follows the messaging rules of the Python guide: JSON in camelCase from a model that
inherits from `JsonModel` (`LogsReceivedMessage`, with `schemaVersion`), persistent delivery, the headers
`messageId`, `correlationId`, `timestamp`, `type` and `schemaVersion`, and the routing key `logs.received`.
The body holds the application data, the origin IP and the logs.

- Publisher confirms are enabled and the publication has an explicit timeout
  (`APP_INGESTION_PUBLISH_TIMEOUT_SECONDS`, default 5). Failing to get the confirmation maps to `UNAVAILABLE`.
- One message per request makes the publication all-or-nothing. A message per log was rejected because a
  failure halfway would leave a half-published batch, and a retry of the client would duplicate the first part.
- The message is published with the `mandatory` flag, and a message returned as unroutable counts as not
  confirmed, so the call finishes with `UNAVAILABLE`.
- The topology is the virtual host `observability`, a durable direct exchange `ingestion` and a durable queue
  `persist-logs` bound to the exchange with the routing key `logs.received`. The queue is created by this
  change, and not left to the future worker, so the logs wait in it until the worker exists. The worker change
  takes over the queue.
- The connection URL comes from `APP_RABBITMQ_URL`, a secret, and names the virtual host `observability`.

### Broker installation file

A RabbitMQ definitions file, `deploy/rabbitmq/definitions.json`, creates the virtual host, the exchange, the
queue and the binding of the topology above, and the broker imports it when it is installed or started. It
holds no users, passwords or permissions, because credentials are never committed.

The adapter also declares the same topology, in one module, when it connects. Declaring is idempotent when the
attributes match, so the file and the code do not fight, and the Python guide, which asks for the topology in
code, is followed. An integration test checks that both describe the same virtual host, exchange, queue and
binding. Alternative: the file as the only source. It was rejected because it is a deviation from the Python
guide that would need its own `exception` ADR.

### Registration of discarded logs

`APP_INGESTION_RECORD_DISCARDED_LOGS` (default `false`) chooses the service. The enabled service writes one
structured entry in the platform's own logs per batch, with the number of discarded logs by reason (missing
message, unknown level, malformed identifier, oversized log). It never writes the content of a log or the
origin IP, because the Python guide forbids personal data in logs.

### Dependencies

Runtime: `grpcio`, `protobuf`, `aio-pika` and `pydantic-settings`. Development: `grpcio-tools`, and the tooling
of the Python guide. `grpcio`, `protobuf` and `grpcio-tools` are the exception of ADR-0001, and `aio-pika` is
the broker library that the Python guide fixes.

## Risks / Trade-offs

- **A batch can be larger than the broker likes** (100 logs of 16 KiB are 1.6 MiB) → the limits are
  configurable and the defaults keep the message well below the 128 MiB default limit of RabbitMQ.
- **A retry after an `UNAVAILABLE` can duplicate logs** if the broker confirmed the message but the answer was
  lost → accepted for now, because deduplication needs an identifier per log, which is a later change.
- **A misconfigured client can lose all its logs without a signal** → the response counters show it, and the
  registration shows it when it is enabled.
- **Trusting the proxy header** lets a client forge its IP if the trusted proxies are misconfigured → the
  default is no proxy, and the number of trusted proxies is mandatory when the proxy mode is on.
- **The gRPC server has no TLS** and the applications are not authenticated → it is meant to run behind a
  proxy or a load balancer that terminates TLS, and the authentication is registered as technical debt.
- **Browsers cannot call gRPC directly** (ADR-0001) → out of scope here.
