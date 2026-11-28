# Proposal

## Why

The platform has no way yet for applications to send logs. Every later piece (the worker that persists them,
the query API and the portal) needs a stable entry point and a stable message in the broker. Defining the
ingestion contract first lets those pieces be built independently and in any order.

## What Changes

- Add a gRPC API, `LogIngestionService.IngestLogs` in the package `observability.ingestion.v1`, that receives
  a batch of logs from an application.
- Validate each log of the batch and ignore the invalid ones without failing the batch.
- Publish the valid logs to the messaging broker, together with the origin IP of the sender, and answer only
  after the broker has confirmed the publication.
- Answer with two counters: the logs processed correctly and the logs that were not.
- Resolve the origin IP from the connection, or from a request header when the platform is configured to run
  behind a proxy.
- Let the maximum sizes of a batch and of a log, and the registration of discarded logs, be configured.

Out of scope:

- Persisting the logs, and the worker that consumes them from the broker.
- Querying the logs and the portal.
- Authenticating the applications that send logs, registered as technical debt in
  `docs/debt/authentication-of-log-ingestion.md`.
- Other kinds of events (errors, metrics, requests, dependencies, page views).
- Deduplication of logs that a client sends twice after a retry.

## Capabilities

### New Capabilities

- `log-ingestion`: reception of batches of logs through gRPC, their validation and their publication to the
  broker, with the contract of the request and of the response.

### Modified Capabilities

None. There are no specs in the project yet.

## Impact

- **New API:** a gRPC service, which becomes the first public contract of the platform.
- **New dependencies:** the messaging broker (RabbitMQ) and the gRPC libraries, allowed by the Python guide and
  by [ADR-0001](../../../docs/adr/0001-use-grpc-for-log-ingestion.md), which is Accepted.
- **Configuration:** limits of the batch and of the log, proxy mode of the origin IP, and the registration of
  discarded logs, with their defaults.
- **Installation:** a RabbitMQ definitions file that creates the virtual host `observability`, the exchange
  `ingestion` and the queue `persist-logs`.
- **Prerequisite:** the Python project baseline, which is delivered in its own PR before this change is applied.
- **Documentation:** the API contract under `docs/api/`, and the architecture documentation that the
  documentation guide requires.
