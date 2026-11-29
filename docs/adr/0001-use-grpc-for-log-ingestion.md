# ADR-0001: Use gRPC for the log ingestion API

| | |
|---|---|
| **Status** | Superseded |
| **Type** | exception |
| **Date** | 2026-11-28 |
| **Deciders** | Platform architect |
| **Supersedes** | — |
| **Superseded by** | [ADR-0002](0002-use-grpc-for-the-ingestion-of-every-entity.md) |
| **Related** | [Debt: authentication of log ingestion](../debt/authentication-of-log-ingestion.md) |

## Context

The platform receives logs, and later other events, from many applications. Ingestion is asynchronous: the
API validates a batch, publishes it to the messaging broker and answers, so that the persistence of the data
never blocks the sender.

The ingestion API has these needs:

- A **strict, versioned contract** shared with every sending application, with generated clients.
- **Batches** of up to 100 logs per request, so that the size and the number of requests stay low.
- A typed, compact encoding, because the volume of events is expected to be high.
- Access to the **connection metadata** (the peer address and the request headers), because the API deduces
  the origin IP of the sender.

The Python guide fixes FastAPI for APIs. gRPC is not listed in the guides, and an ADR of type `exception`
must be *Accepted* before a technology that is not listed is added (ADR guide, section 3).

## Decision

We will expose the **log ingestion API only through gRPC**, with the contract written in Protocol Buffers.

- The portal and every other API of the platform keep using FastAPI, as the Python guide requires.
- The gRPC server is an **inbound adapter** of the hexagonal architecture (`adapters/inbound/`). It builds a
  command and calls its handler, like any other adapter, and contains no business logic.
- The Python libraries are `grpcio` (asynchronous server, `grpc.aio`), `protobuf` and, to generate code from
  the contract, `grpcio-tools`.
- The `.proto` contract is versioned by package (`v1`, `v2`, ...) and documented under `docs/api/`.

## Alternatives considered

- **Do nothing: a REST endpoint with FastAPI.** It follows the guides and needs no exception, and it is
  reachable from browsers. It was rejected for ingestion because it gives no contract shared with generated
  clients, JSON is bulkier for a high volume of events, and the contract would be validated only at the
  application level.
- **A batch endpoint with FastAPI and a compact format (for example newline-delimited JSON).** It avoids a
  new technology, but it means designing and maintaining a custom format and its clients. It was rejected
  because gRPC and Protocol Buffers already solve that.
- **gRPC for the ingestion API only (chosen).** It gives a typed contract, generated clients and efficient
  batches, and limits the new technology to one boundary of the platform.

## Consequences

### Positive

- The contract is explicit, versioned and checked at compile time by the clients.
- Batches are compact, which lowers the cost of the network and of the serialization.
- Replacing gRPC with another protocol means writing another inbound adapter, because the domain and the
  application layers do not know the protocol.

### Negative

- **Browsers cannot call gRPC directly.** An application that reports page views from the browser needs
  gRPC-Web with a compatible proxy, or an intermediary that is not part of this decision.
- Debugging by hand is harder than with REST, and the team needs gRPC and Protocol Buffers tooling.
- The platform exposes two protocols, REST for the portal and gRPC for ingestion, with two kinds of
  documentation of the contracts.
- The origin IP must be read from the gRPC peer address or its metadata, which requires the configuration of
  trusted proxies.

## Compliance

- **Guide and rule:** Python guide, section 1 (tooling table, "API: FastAPI"), and ADR guide, section 3
  (a technology not listed in the guides requires an *Accepted* `exception` ADR).
- **Scope:** only the log ingestion API of this project. It does not apply to the portal or to any other API.
- **Mitigations:** the protocol is confined to an inbound adapter, so it can be replaced without touching the
  domain or the application layers. Code that exists because of this exception references ADR-0001 in a
  comment.
- **Review date:** 2027-05-28. On that date the exception is renewed with a new ADR or removed.
