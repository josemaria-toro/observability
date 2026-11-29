# Tasks

## 1. Settings

- [ ] 1.1 Add `RetentionSettings` in `observability/retention_settings.py` with `database_retention_url` (required), `retention_days` (default 90, at least 1) and `retention_batch_size` (default 5000, at least 1), without the settings of the broker. Verify with unit tests named after the scenarios "Retention not configured", "Retention configured", "Retention that is not valid" and "Missing connection string", which check that the message names the variable and shows no value.

## 2. Use case

- [ ] 2.1 Add `DeleteExpiredDataCommand`, `DeleteExpiredDataResult`, the port `ExpiredDataRepository` and `DeleteExpiredDataUseCase`, which deletes the logs in batches until none is due and then the batches. Verify with unit tests, with an in-memory repository, named after the scenarios "More data than one batch", "Failure in the middle of a run", "Nothing to delete", "Two runs in a row" and "Batch older than the retention".

## 3. Persistence

- [ ] 3.1 Add `SqlAlchemyExpiredDataRepository`, with one transaction for each batch and the translation of the database errors. Verify with unit tests of the statements and of the errors.
- [ ] 3.2 Add the migration with the indexes `ix_logs_created_at` and `ix_log_batches_created_at`, and declare them in the models. Verify that `alembic check` finds no difference, that the unit test of the migration against the models passes, and with an integration test named after the scenario "Search of the oldest data" that the plan uses the index.
- [ ] 3.3 Verify with integration tests on a real PostgreSQL, named after the scenarios "Log older than the retention", "Log within the retention", "Log stored exactly at the end of the retention", "The moment of the log does not count", "Batch older than the retention" and "Batch within the retention", that the repository deletes what it must and keeps the rest.

## 4. Account of the retention

- [ ] 4.1 Add `deploy/postgres/retention_grants.sql` with the variable `retention_role`. Verify with an integration test named after the scenario "Permissions of the account": the account deletes the logs and the batches that are due, and inserting, updating and reading the message fail with a permission error.

## 5. Process

- [ ] 5.1 Add `ExpiredDataTask`, `retention_bootstrap.py` with `main`, and the script `observability-retention` in `pyproject.toml`. The task takes the cutoff once from the clock and the retention days, and writes one entry of the log with the rows deleted for each table and the duration, and no content of a log. Verify with unit tests named after the scenarios "Data that expires during the run", "Run that deletes data" and "Retention that is not valid", and with a test that the exit code is 1 when the database fails.
- [ ] 5.2 Verify with an end-to-end test that starts the command as a process against a real PostgreSQL, with logs older and newer than the retention, without any setting of the broker: the old ones are deleted, the others are kept, the exit code is 0, and a second run deletes nothing ("Broker that is not available", "Two runs in a row"). Verify with another that the exit code is 1 when the database cannot be reached ("Database that is not available").

## 6. Documentation

- [ ] 6.1 Document the three variables in `.env.example`, and in the README how to create the account, apply `retention_grants.sql` and schedule the command with cron and with a Kubernetes CronJob, saying that runs must not overlap. Verify with the documentation checks.
- [ ] 6.2 Write `docs/use-cases/delete-expired-data.md` with the template of the use cases, update the architecture overview with the new process and its account, and link the document from `docs/README.md`. Verify with the documentation checks, including the Mermaid diagrams.
- [ ] 6.3 Delete `docs/debt/log-origin-ip-retention.md` and its row in `docs/debt/README.md`, because this change pays it. Verify with the links check.
- [ ] 6.4 Verify the whole change: `ruff`, `mypy`, `lint-imports`, the class layout check, the unit tests with coverage, the integration and end-to-end tests with Docker, and `openspec validate --all --strict`.
