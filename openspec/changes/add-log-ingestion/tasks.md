# Tasks

Every scenario of `specs/log-ingestion/spec.md` is covered by a test named after it in snake case (the scenario
"Batch with only invalid logs" is covered by `test_batch_with_only_invalid_logs`), so that each one can be
located.

These tasks start from the Python project baseline (tooling, hexagonal skeleton, hooks and the `tests/` folders),
which is delivered before this change in its own PR.

## 1. Domain rules of a log

- [x] 1.1 Implement `LogEntryValueObject` with the required fields, the five levels and the non-empty message, and cover "Log with an unknown level", "Log without message" and "Log with a timestamp in the future" with unit tests.
- [x] 1.2 Implement `TraceContextValueObject` with the W3C formats and cover "Log with a malformed trace identifier", "Log with a parent span and no span" and "Log without trace identifiers" with unit tests.
- [x] 1.3 Keep the attributes of a valid log unchanged and cover "Log with attributes" with a unit test.

## 2. Settings

- [x] 2.1 Implement `Settings` with the ingestion limits, the proxy mode, the header name, the trusted proxies, the publication timeout, the registration flag and the RabbitMQ URL, all with the defaults of the design. Cover "Maximum of logs above the range" with a unit test that expects the start to fail.
- [x] 2.2 Reject a proxy mode without trusted proxies, and add every new variable to `.env.example`. Verify with the unit test that checks that every field of `Settings` appears in `.env.example`.

## 3. Use case

- [x] 3.1 Create `IngestLogsCommand`, `IngestLogEntryCommand`, `IngestLogsResult` and the ports `LogsPublisher` and `DiscardedLogsService`, with in-memory fakes for the tests. Verify with `uv run mypy observability`.
- [x] 3.2 Implement `IngestLogsUseCase`: validate each log, ignore the invalid ones and publish the valid ones in one message. Cover "Send a batch of valid logs", "Batch without application data", "Batch with valid and invalid logs" and "Batch with only invalid logs" with unit tests.
- [x] 3.3 Return the two counters and cover "Batch with valid and invalid logs" and "Batch with only valid logs" of the counters requirement with unit tests.
- [x] 3.4 Reject a batch over the maximum of logs, an empty batch and a log over the maximum size. Cover "Batch over the maximum", "Batch at the maximum", "Log over the maximum size" and "Batch without logs" with unit tests.
- [x] 3.5 Map a failed publication to an application error and cover "The broker is not available" with a unit test that uses a fake publisher that fails.
- [x] 3.6 Call the discarded logs service only with reasons and counts, never with log content or the origin IP. Cover "Registration enabled" and "Registration disabled" with unit tests.

## 4. Message to the broker

- [x] 4.1 Implement `LogsReceivedMessage` and its mapping from the command, with the application data, the origin IP and the logs. Cover "Valid log published with its context" with a unit test.
- [x] 4.2 Create the RabbitMQ definitions file `deploy/rabbitmq/definitions.json` with the virtual host `observability`, the durable direct exchange `ingestion`, the durable queue `persist-logs` and the binding with the routing key `logs.received`, and no users or passwords. Verify with an integration test that imports the file into RabbitMQ in a container and finds the four elements.
- [x] 4.3 Implement `RabbitMqLogsPublisher` with `aio-pika`: the topology declared in one module, persistent delivery, mandatory flag, publisher confirms and the timeout. Verify with an integration test against RabbitMQ in a container that a published message reaches the queue `persist-logs` of the virtual host `observability`.
- [x] 4.4 Verify with an integration test that the topology declared by the adapter and the one in the definitions file describe the same virtual host, exchange, queue and binding.
- [x] 4.5 Cover with integration tests that an unroutable message and a missing confirmation raise the publication error.

## 5. gRPC adapter

- [x] 5.1 Write the `.proto` contract in `proto/observability/ingestion/v1/` and the script that generates the message classes with `grpcio-tools`. Commit the generated files, exclude them from ruff and coverage, and verify with a unit test that regenerating them gives the committed files.
- [x] 5.2 Implement `LogIngestionServicer`: translate the request into the command and the result into the response. Cover with an integration test that a call returns `OK` with the counters.
- [x] 5.3 Map the application errors to `RESOURCE_EXHAUSTED`, `INVALID_ARGUMENT` and `UNAVAILABLE`, and configure the maximum request size and the custom deserializer. Cover "Request over the maximum size" and the undecodable request with integration tests.
- [x] 5.4 Implement the origin IP resolution and cover "Request that claims another IP", "Request through one trusted proxy", "Request through two trusted proxies", "Header with fewer entries than trusted proxies" and "Missing header behind a proxy" with unit tests of the resolver.
- [x] 5.5 Wire everything in `bootstrap.py` and the server start. Verify with an end-to-end test that sends a batch through a real gRPC channel and reads the message from RabbitMQ.

## 6. Documentation

- [ ] 6.1 Document the gRPC contract in `docs/api/` with a link to the `.proto` file, the statuses and the counters, and link it from `docs/README.md`. Verify with `python3 .harness/scripts/check_docs_structure.py`.
- [ ] 6.2 Add the architecture overview with the C4 context and containers diagrams in Mermaid under `docs/architecture/`, linking ADR-0001, and link it from the index. Verify that the diagrams compile with the documentation check.
- [ ] 6.3 Document the settings and the installation of the RabbitMQ definitions file in the `README.md`, and the new commands in its commands section. Verify that every command it lists exists in `pyproject.toml` or in the repository.

## Workflow follow-up

- Archive the change after the review requirements are satisfied and the user agrees.
- Verify the archived result with `openspec validate --all --strict`.
