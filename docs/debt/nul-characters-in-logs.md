# NUL characters in the logs are accepted by the ingestion

| | |
|---|---|
| **Type** | Technical |
| **Date** | 2026-11-28 |

## Description

The ingestion API accepts a log whose `message`, or whose `attributes`, hold the NUL character (`\u0000`). PostgreSQL cannot store it in a text, so the database rejects the insert of the batch. Trying again cannot change that, so the message goes to the dead-letter queue with the reason `storage_rejected`.

The API validates the logs before publishing, and this rule is not one of them. That is why a client is told that the batch was processed correctly and the log is lost later.

## Impact

- A single log with a NUL character sends its whole batch, up to 100 logs, to the dead-letter queue, and nobody is told: the response of the API said `OK`.
- The batch waits there for a person, and the other logs of the batch are not stored until someone fixes it.
- A client can use it to make the worker discard batches on purpose, as the applications are not authenticated yet.

## Proposed solution

Decide in a change of `log-ingestion` what the API does with the character: ignore the log, as it does with any invalid one and counting it in `failed_count`, or remove the character and keep the log. Ignoring it is the more consistent option. The rule must cover every text of the log, including the keys and the values of the attributes, and its scenarios go in the specification.

## Links

- [Log ingestion API](../api/log-ingestion.md)
- [Use case: persist logs](../use-cases/persist-logs.md)
