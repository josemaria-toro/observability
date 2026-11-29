# Tasks

## 1. Domain rules

- [ ] 1.1 Add `remove_nul_characters` in `observability/domain/nul_characters.py`. Verify with unit tests: a text with NUL characters loses them, and a text without them is returned unchanged.
- [ ] 1.2 Add the reason `conflicting_attributes` to `DiscardReason`. Verify with the unit test of the scenario "Registration of the discard", which checks that the logging service records it.
- [ ] 1.3 Add `ApplicationContextValueObject.create`, which cleans the four texts. Verify with the unit test of the scenario "Application data with a NUL character".
- [ ] 1.4 In `LogEntryValueObject.create`, clean the message before the check that it is not empty, and clean the keys and the values of the attributes, failing with `conflicting_attributes` when two keys join. Verify with unit tests named after the scenarios "Message with a NUL character", "Attribute with a NUL character in its value", "Attribute with a NUL character in its key", "Text without NUL characters", "Log whose message is only NUL characters" and "Two keys that differ only by a NUL character".

## 2. Use of the rules

- [ ] 2.1 Build the data of the application with `ApplicationContextValueObject.create` in `LogIngestionServicer` and in `ReceivedMessageReader`. Verify with a unit test of each that a NUL character does not reach the command.
- [ ] 2.2 Verify with a unit test of the use case that a log that is over the maximum size only because of its NUL characters is still discarded as oversized ("Log that is over the maximum only because of its NUL characters").
- [ ] 2.3 Verify with an integration test through gRPC and a real broker that a batch with NUL characters in the message, in the attributes and in the data of the application is published without them and is counted as processed.

## 3. Tests that depended on the character

- [ ] 3.1 Rewrite `test_a_log_cannot_be_stored` in `tests/integration/test_persistence.py`: it used a NUL character as the example of data that the database refuses, and `create` now removes it. Build the log with the constructor of `LogEntryValueObject`, which does not clean, so the test keeps checking that nothing is stored when the database rejects a log. Verify by running the integration tests with Docker.
- [ ] 3.2 Verify with an end-to-end test that a batch with NUL characters is stored in PostgreSQL without them and that nothing reaches the dead-letter queue.

## 4. Documentation

- [ ] 4.1 Update `docs/api/log-ingestion.md`: the rule of the NUL character in the table of the fields, the new discard reason, and that a cleaned log counts as processed. Verify with the documentation checks.
- [ ] 4.2 Delete `docs/debt/nul-characters-in-logs.md` and its row in `docs/debt/README.md`, because this change pays it. Verify with the links check.
- [ ] 4.3 Verify the whole change: `ruff`, `mypy`, `lint-imports`, the class layout check, the unit tests with coverage, the integration and end-to-end tests, and `openspec validate --all --strict`.
