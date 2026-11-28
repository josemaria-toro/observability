# Missing operations runbook

| | |
|---|---|
| **Type** | Technical |
| **Date** | 2026-11-28 |

## Description

The platform has no operations runbook. The documentation guide asks for one in `docs/operations/`, with deployment and rollback, monitoring and alerts, routine procedures, incidents, and backup and recovery.

It was postponed because the only part that exists is the ingestion API, which has not been deployed anywhere yet. A runbook written now would describe procedures that nobody has run, so it would have to be invented.

## Impact

- The documentation structure check of the CI fails on every pull request until the runbook exists.
- A person who did not write the code cannot operate the ingestion API: nothing says how to install the broker topology in production, how to roll back, or what to do when the broker is down.

## Proposed solution

Write the runbook when the ingestion API is first deployed, from the real steps of that deployment. It should cover at least the installation of `deploy/rabbitmq/definitions.json`, the service user of the broker and its permissions, the monitoring of the queue `persist-logs`, and the answers `UNAVAILABLE` and `RESOURCE_EXHAUSTED` of the API.

## Links

- [Documentation guide, section 9](../../.harness/guides/documentation.md)
- [Log ingestion API](../api/log-ingestion.md)
