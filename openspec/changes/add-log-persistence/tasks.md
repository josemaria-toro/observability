# Tasks

Every scenario of `specs/log-persistence/spec.md` and `specs/log-ingestion/spec.md` is covered by a test named after it in snake case (the scenario "A message is delivered twice" is covered by `test_a_message_is_delivered_twice`), so that each one can be located. The integration and end-to-end tests need Docker, which the development machine does not have: the CI runs them. What can be checked without Docker is checked locally, such as the SQL that a migration generates.

## 1. Dependencies and settings

- [x] 1.1 Add SQLAlchemy 2.x, `asyncpg` and Alembic to the dependencies, with upper bounds, and refresh `uv.lock`. Verify with `python3 .harness/scripts/check_python_project.py` and `uv sync --frozen`.
- [x] 1.2 Add `rabbitmq_provisioning_url` to `Settings`, create `WorkerSettings` (database URL, prefetch, retry delays) and `MigrationSettings` (migration URL), and add every variable to `.env.example`. Cover "Default retry delays" and "Invalid retry delays" with unit tests, plus the prefetch limits and the parsing of the list of delays.
- [x] 1.3 Make the unit test that checks `.env.example` cover every settings class. Verify that it fails when a field of any class is missing from the file.

## 2. Shared messaging code

- [x] 2.1 Move `LogsReceivedMessage`, `LogEntryMessage`, the names of the topology and its declaration from `adapters/outbound/messaging/` to `adapters/common/messaging/`, and update the imports. Verify that the existing unit and integration tests pass unchanged, and that `lint-imports` and the class layout checker pass.
- [x] 2.2 Add the dead-letter queue `persist-logs-dlq`, bound to `ingestion` with the routing key `logs.dead`, to `deploy/rabbitmq/definitions.json` and to the declaration in code. Verify that the unit test that compares the code with the definitions file covers it.

## 3. Broker accounts of the ingestion API

- [x] 3.1 Extend the integration fixture of RabbitMQ so that it creates a provisioning user and an execution user with the permissions of the design. Verify that the existing integration tests use the execution user and pass.
- [x] 3.2 Make the ingestion API declare the topology with `APP_RABBITMQ_PROVISIONING_URL`, close that connection, and publish with `APP_RABBITMQ_URL`. Cover "Execution account without permission to create" and "The provisioning account cannot be used" of the ingestion API with integration tests.

## 4. Use case

- [x] 4.1 Create `PersistLogsCommand`, `PersistLogsResult`, the ports `LogBatchesRepository` and `UnitOfWork`, and the errors `StorageUnavailableError` and `StorageRejectedError`, with in-memory fakes. Verify with `uv run mypy observability`.
- [x] 4.2 Implement `PersistLogsUseCase`: store the batch and its logs in one unit of work, and treat a batch that already exists as a duplicate. Cover "Store the logs of a message", "Batch record of a message" and "A message is delivered twice" with unit tests.
- [x] 4.3 Cover with a unit test that the unit of work is not committed when the storage fails, as in "A log cannot be stored".

## 5. Persistence

- [x] 5.1 Create `DatabaseModel` with the naming convention, `LogBatchModel` and `LogModel` with the columns, the keys and the indexes of the design, and the UUIDv7 identifiers and the dates in UTC. Verify with a unit test of the metadata that lists the four indexes and the key `(id, created_at)`.
- [x] 5.2 Set up Alembic from the asynchronous template, with `env.py` reading `APP_DATABASE_MIGRATION_URL` and falling back to `alembic.ini`, and write the first migration, reviewed by hand, with its `downgrade`. Verify locally that `uv run alembic heads` shows one head and that `alembic upgrade head --sql` generates the expected statements.
- [x] 5.3 Write `deploy/postgres/grants.sql`, with the role as a `psql` variable and only `INSERT` on the two tables. Verify that it holds no other privilege.
- [x] 5.4 Implement `SqlAlchemyUnitOfWork` and `SqlAlchemyLogBatchesRepository` with the idempotent insert, the session time zone in UTC and the translation of the database errors. Cover the classification of the errors with unit tests.
- [x] 5.5 Add the PostgreSQL fixture of the integration tests: a generic container, the roles, the migrations with the migration account and `grants.sql` for the execution role. Cover "Migrations with their own account" and "Grants applied" with integration tests.
- [x] 5.6 Cover with integration tests "Log stored with its context", "Log without trace identifiers or origin IP", "Instant stored in UTC", "Audit data of a stored log" and "A log cannot be stored", and that the `alembic check` of the CI finds no pending change.

## 6. Messages of the worker

- [x] 6.1 Implement `ReceivedMessageReader`. Cover "Message that is not JSON", "Message with an unsupported schema version" and "Message with an invalid log" with unit tests, and a message without a `messageId` that is a UUID.
- [x] 6.2 Implement `FailedMessageHandler`: a retry queue by attempt, then the dead-letter queue, the header `attempt`, the confirmation of the republication and `failureReason`. Cover "The database is unavailable at the first attempt", "The last attempt fails", "The database rejects the data" and "The broker refuses the republication" with unit tests that use a fake exchange.
- [x] 6.3 Implement the declaration of the retry queues from the configured delays. Cover "A delay is changed" with an integration test that starts with other delays and checks that no error occurs and that the old queue stays.
- [x] 6.4 Implement `PersistLogsConsumer`: prefetch, the processing of each message with the use case, the acknowledgment after the storage and the orderly shutdown. Cover "The worker stops before the storage is committed" and "Termination signal while processing" with unit tests.

## 7. The worker process

- [x] 7.1 Implement the composition root of the worker and its entry point `observability-worker` in `[project.scripts]`: provisioning connection that declares and closes, execution connection, a pool of the size of the prefetch, and the handling of `SIGTERM` and `SIGINT`. Verify with `uv run observability-worker` that it fails with a clear message when the configuration is missing.
- [x] 7.2 Cover the worker accounts of RabbitMQ with integration tests of "Execution account without permission to create" and "The provisioning account cannot be used", and "The database is back when the message returns" with a delay of one second.
- [x] 7.3 Add the end-to-end test that starts the API and the worker as processes, sends a batch through gRPC, and reads the batch and its logs from the database, and that covers "Store the logs of a message" and "Termination signal while processing" with a real `SIGTERM`.

## 8. Documentation

- [x] 8.1 Update the architecture overview: the worker and the database in the containers and components diagrams, and the data model with its indexes. Verify with `python3 .harness/scripts/check_docs_structure.py` that the diagrams have a title and an explanation.
- [x] 8.2 Write the use case `docs/use-cases/persist-logs.md`, with its error flows, and link it from `docs/README.md`.
- [x] 8.3 Update `docs/api/log-ingestion.md` with the consumption of the message: the retry and dead-letter queues, the header `attempt` and the accounts. Verify that `scripts/generate-api-spec.sh` leaves no difference.
- [x] 8.4 Register the retention of the origin IP as functional debt in `docs/debt/`, with its entry in the table of `docs/debt/README.md`.
- [x] 8.5 Document in the `README.md` the worker, the new settings, the migrations, the roles that the operator creates and `grants.sql`. Verify that every command it lists exists in the repository.

## Workflow follow-up

- Archive the change in the same PR, after the review requirements are satisfied and the user agrees.
- Verify the archived result with `openspec validate --all --strict`.
