# Tasks

## 1. Contract

- [x] 1.1 Add `common.proto` with `Sender`, change `log_ingestion.proto` to carry it as `sender`, make the generation script and the API specification script handle every `.proto` file, and regenerate the classes and the copies under `docs/api`. Verify with the test that the generated classes are in sync and with `scripts/generate-api-spec.sh`, which must leave no difference.
- [x] 1.2 Make the gRPC servicer read the data of the sender from `sender`. Verify with unit tests named after the scenarios "Send a batch of valid logs", "The sender travels in its own message" and "Batch without sender".
- [x] 1.3 Make `create_server` register the bindings of a list, with a deserializer for the class of each one. Verify with a unit test that registers the real logs binding and a second one, which are both served, and with the integration tests through a real gRPC channel.

## 2. Topology by entity

- [x] 2.1 Add `EntityTopology`, `LOGS` and `ENTITIES`. Verify with unit tests that the names for logs are the current ones (`persist-logs`, `logs.received`, `persist-logs-dlq`, `logs.dead`, `persist-logs-retry-10s`, `logs.retry.10s`) and that another entity, `http-requests`, gets its own names.
- [x] 2.2 Make `declare_topology`, `declare_retry_queues` and the publisher take the topology. Verify with the integration tests against a real RabbitMQ, including the one that checks that the declarations are compatible with `deploy/rabbitmq/definitions.json`, and with a test that two entities get their own queues in the same exchange.
- [x] 2.3 Make `FailedMessageHandler` take the topology, for its retry and dead-letter keys. Verify with unit tests of the handler for two entities.

## 3. Worker

- [x] 3.1 Make `worker_bootstrap` build, start and stop the consumers of the entities of its list, and write the entities that it consumes in its log. Verify with a unit test of several consumers with fakes, a test that every entity of `ENTITIES` has a binding in the server and a consumer in the worker, and the end-to-end tests of the worker.

## 4. Documentation

- [x] 4.1 Update `docs/api/log-ingestion.md` for the message `Sender`, and the architecture overview with the contract files, the topology of an entity and the list of what a new entity needs. Verify with the documentation checks.
- [x] 4.2 Verify the whole change: `ruff` (code and Markdown), `mypy`, `lint-imports`, the class layout check, the unit tests with coverage, the integration and end-to-end tests with Docker, and `openspec validate --all --strict`.
