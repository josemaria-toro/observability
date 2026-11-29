# Technical and functional debt

This folder records the work that was postponed on purpose, so that it stays visible. It is for the people who
plan and review the work of the platform. A paid debt is removed from the table and its document is deleted in
the same PR that resolves it.

| Title | Type | Impact |
|---|---|---|
| [Authentication of log ingestion](authentication-of-log-ingestion.md) | Technical | Any client can send logs on behalf of any application |
| [Missing operations runbook](missing-runbook.md) | Technical | The ingestion API cannot be operated by someone who did not write it |
| [Missing documentation of the environments](missing-environments-documentation.md) | Technical | No reference of what differs between environments or where the secrets come from |
| [Retention of the origin IP of the logs](log-origin-ip-retention.md) | Functional | The address of every client is kept indefinitely |
| [NUL characters in the logs](nul-characters-in-logs.md) | Technical | A log with a NUL character sends its whole batch to the dead-letter queue |
