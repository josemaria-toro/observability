# ADR-0002: Use gRPC for the ingestion of every entity

| | |
|---|---|
| **Status** | Accepted |
| **Type** | exception |
| **Date** | 2026-11-29 |
| **Deciders** | Platform architect |
| **Supersedes** | [ADR-0001](0001-use-grpc-for-log-ingestion.md) |
| **Superseded by** | — |
| **Related** | [Debt: authentication of log ingestion](../debt/authentication-of-log-ingestion.md) |

## Context

[ADR-0001](0001-use-grpc-for-log-ingestion.md) chose gRPC for the log ingestion API, because logs were the
first entity that the platform ingests. Its decision and its scope speak only about logs.

The platform has to ingest more entities: errors, metrics, HTTP requests, dependencies on other systems,
page views and events. They are different data, but they reach the platform in the same way and have the same
needs as logs:

- A **strict, versioned contract** shared with every sending application, with generated clients.
- **Batches** of elements in one request, so that the number of requests stays low.
- A typed, compact encoding, because the volume of events is expected to be high.
- Access to the **connection metadata**, because the platform deduces the origin IP of the sender.
- A **data of the sender** (the application, its environment, its version and its host) that is the same
  concept for every entity.

The Python guide fixes FastAPI for APIs. gRPC is not listed in the guides, and an ADR of type `exception`
must be *Accepted* before a technology that is not listed is used (ADR guide, section 3). An accepted ADR is
not rewritten (ADR guide, section 6), so extending a decision that names only logs needs another ADR that
supersedes it.

## Decision

We will expose the **ingestion of every entity of the platform only through gRPC**, with the contracts written
in Protocol Buffers.

- The entities are logs, errors, metrics, HTTP requests, dependencies, page views and events, and the ones
  that the platform adds later.
- Every entity has its own service and its own `.proto` file, and all of them are in one package, versioned by
  its name (`v1`, `v2`, ...), and served by one gRPC server. A file `common.proto` holds the messages that
  every entity shares, such as the data of the sender.
- The portal and every other API of the platform keep using FastAPI, as the Python guide requires.
- The gRPC server is an **inbound adapter** of the hexagonal architecture (`adapters/inbound/`). It builds a
  command and calls its handler, like any other adapter, and contains no business logic.
- The Python libraries are the ones of [ADR-0001](0001-use-grpc-for-log-ingestion.md): `grpcio`
  (asynchronous server, `grpc.aio`), `protobuf` and, to generate code from the contracts, `grpcio-tools`.
- The contracts are documented under `docs/api/`.

## Alternatives considered

- **Do nothing: keep ADR-0001 and ingest the other entities with FastAPI.** It follows the guides and needs
  no extension of the exception, and the browsers can reach it. It was rejected because the platform would
  have two protocols for the same kind of work, the logs through gRPC and the rest through REST, with two
  kinds of contract, two sets of limits and two ways to read the origin IP, and the reasons of ADR-0001
  (a shared contract with generated clients, compact batches, a typed boundary) apply to every entity.
- **A new ADR for each entity, and ADR-0001 stays as it is.** It respects the scope of each decision, and it
  repeats the same decision seven times, with an exception that is open for some entities and not for others.
  It was rejected because the decision is one: the protocol of the ingestion of the platform.
- **gRPC for the entities that send from servers, and REST for the ones that send from browsers.** Browsers
  cannot call gRPC directly, so page views might need REST. It was rejected as a general rule, because
  it decides before the exploration of that entity. How page views reach the platform stays open, and its
  own change will decide it, with this ADR as the default.
- **gRPC for the ingestion of every entity (chosen).** One protocol, one tooling, one shared message for the
  sender, and a new entity is a new file and a new service.

## Consequences

### Positive

- One protocol, one way to document the contracts and one set of tooling for everything that enters the
  platform.
- The data of the sender is defined once, in `common.proto`, and every entity reuses it.
- A new entity is a new `.proto` file, a new service and its own adapters, without changing what exists.
- When the authentication of the ingestion is decided, it applies to every entity at once, as one interceptor
  of the server.
- Replacing gRPC with another protocol means writing another inbound adapter, because the domain and the
  application layers do not know the protocol.

### Negative

- **Browsers cannot call gRPC directly.** An entity that comes from the browser, such as page views, needs
  gRPC-Web with a compatible proxy, or an intermediary, and that is decided when the entity is explored. If
  the browsers send directly, the origin IP is the one of a person, which changes the reasoning of its
  retention.
- **One package has one version.** An incompatible change of a message that every entity shares, such as the
  sender, is a new package for all of them.
- **One server hosts every service.** A defect in the handling of one entity can affect the others while they
  share the process.
- Debugging by hand is harder than with REST, and the team needs gRPC and Protocol Buffers tooling.
- The platform exposes two protocols, REST for the portal and gRPC for the ingestion, with two kinds of
  documentation of the contracts.
- The origin IP must be read from the gRPC peer address or its metadata, which requires the configuration of
  trusted proxies.

## Compliance

- **Guide and rule:** Python guide, section 1 (tooling table, "API: FastAPI"), and ADR guide, section 3
  (a technology not listed in the guides requires an *Accepted* `exception` ADR).
- **Scope:** the ingestion of every entity of this project. It does not apply to the portal or to any other
  API.
- **Mitigations:** the protocol is confined to an inbound adapter, so it can be replaced without touching the
  domain or the application layers. Code that exists because of this exception references ADR-0002 in a
  comment.
- **Review date:** 2027-05-28, the same date of the exception that this ADR replaces. On that date the
  exception is renewed with a new ADR or removed.
