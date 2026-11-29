# Tasks

## 1. Domain rule

- [ ] 1.1 Add the enumeration `Environment` with `from_text`. Verify with unit tests named after the scenarios "Environment that is one of the four", "Environment with other case and spaces", "Empty environment", "Environment that is not one of the four" and "Environment that only differs in the name".
- [ ] 1.2 Make `ApplicationContextValueObject.create` set the environment with `Environment.from_text` after the removal of the NUL characters. Verify with unit tests named after the scenarios "Environment with a NUL character" and "Batch without application data", and with one that the other three texts do not change.

## 2. Use of the rule

- [ ] 2.1 Verify with a unit test of the gRPC servicer and one of the reader of the worker that a normalized environment reaches the command, and that a message with an environment that is not one of the four reaches it with `pro`.
- [ ] 2.2 Verify with an integration test through a real gRPC channel that a batch with the environment ` Dev ` is published with `dev`, one with `staging` with `pro`, and that both are counted as processed ("Environment with other case and spaces", "Environment that is not one of the four").
- [ ] 2.3 Verify with an end-to-end test against a real PostgreSQL that a batch with an environment that is not one of the four is stored with `pro` and that nothing reaches the dead-letter queue.

## 3. Tests and documentation that used `prod`

- [ ] 3.1 Change `prod` to `pro` in the tests and in their helpers, and add the assertions that the stored and the published environment is `pro`. Verify by running the unit, integration and end-to-end tests with Docker.
- [ ] 3.2 Update `docs/api/log-ingestion.md`: the rule of the environment in the table of the fields, the four values, that the replacement is silent, and the examples with `pro`. Update the architecture overview where it describes the application data. Verify with the documentation checks.
- [ ] 3.3 Verify the whole change: `ruff`, `mypy`, `lint-imports`, the class layout check, the unit tests with coverage, the integration and end-to-end tests, and `openspec validate --all --strict`.
