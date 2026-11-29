# Proposal

## Why

The platform has to ingest more entities than logs: errors, metrics, HTTP requests, dependencies, page views and events. Each one will have its own gRPC call, its own message and its own queues, in the same server, the same worker and the same exchange. Today the ingestion of logs was built as if it were the only one: the data of the sender is written inside `IngestLogsRequest`, the names of the queues and of the routing keys are constants that say `logs`, the retry and the dead-letter handling know them, and the worker starts one consumer for one queue. No client, message or data exists yet, so this is the cheapest moment to prepare it, and each new entity can then be added without changing what already exists.

## What Changes

- Move the data of the sender, `application`, `environment`, `version` and `host`, to a message `Sender` in a file `common.proto` of the package `observability.ingestion.v1`, and make `IngestLogsRequest` carry it as its field `sender`. **BREAKING** for the clients of the contract: no client exists yet.
- Keep one `.proto` file and one service for each entity, all in the same package and the same server. Logs stay in `log_ingestion.proto` with `LogIngestionService`.
- Derive from the name of an entity the names of its main queue, its retry queues, its dead-letter queue and their routing keys, instead of writing them as constants. For logs the names do not change.
- Declare the topology of every entity of a list, in the same exchange `ingestion`, with the same retry delays for all of them.
- Make the server register the service of every entity of a list, and the worker start and stop one consumer for every entity of a list. Only logs are in the lists for now.
- Write down what a new entity needs, so that the next ones are added the same way.

Out of scope:

- The database and the retention, which are prepared in a second change: the tables, the grants, and the deletion of the expired data of several entities.
- The entities themselves: errors, metrics, HTTP requests, dependencies, page views and events.
- The authentication of the ingestion and the encryption of its connection, which stay registered as technical debt.
- A different version of the contract for each entity: the package is one, `v1`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `log-ingestion`: the request of `IngestLogs` carries the data of the sender in a message of its own. Nothing else of what the clients see changes: the limits, the answers, the published message and its queues stay as they are.

## Impact

- **Contract:** a new `common.proto`, and `log_ingestion.proto` changed. The generated classes and the copies under `docs/api` are regenerated.
- **Code:** the gRPC servicer reads the `sender`; the server and the worker take a list of entities; the topology, the publisher and the handler of failed messages take the topology of an entity.
- **Broker:** no change for the operator. The names of the queues, of the keys and of the dead-letter queue are the same, and `deploy/rabbitmq/definitions.json` does not change.
- **Architecture decision:** gRPC is used for the ingestion of every entity, not only for logs. It needs an ADR that supersedes ADR-0001, which is written in its own pull request and must be accepted before this change is applied.
- **Documentation and tests:** the API document, the architecture overview, and the tests of the contract, of the topology and of the worker.
