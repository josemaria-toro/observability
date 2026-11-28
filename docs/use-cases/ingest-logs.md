# Ingest logs

An application sends a batch of logs to the platform, and the platform validates them and hands the valid ones over to the broker. This document is for the people who design and test the ingestion, and it follows the requirements of the specification `log-ingestion`.

| Section | Content |
|---|---|
| **Name** | Ingest logs |
| **Actor(s)** | An application that sends logs |
| **Preconditions** | The ingestion API is running and can reach the broker. The application can reach the API through gRPC. |
| **Result** | The valid logs of the batch are in the queue `persist-logs`, and the application knows how many logs were processed correctly and how many were not. |

## Main flow

1. The application calls `IngestLogs` with a batch: its own data and between 1 and the maximum number of logs.
2. The platform resolves the origin IP of the request.
3. The platform checks each log and ignores the invalid ones.
4. The platform publishes the valid logs in one message and waits for the broker to confirm it.
5. The platform answers `OK` with the number of logs processed correctly and the number that were not.

## Alternative and error flows

- **A log is invalid** (unknown level, empty message, malformed trace identifier, missing timestamp or too large): the log is ignored, the rest of the batch is processed and the response counts it as not processed.
- **All the logs are invalid:** nothing is published and the platform answers `OK` with zero logs processed.
- **The batch is empty or cannot be read:** the platform answers `INVALID_ARGUMENT`.
- **The batch has too many logs, or the request is too large:** the platform answers `RESOURCE_EXHAUSTED` and publishes nothing.
- **The broker does not confirm the publication:** the platform answers `UNAVAILABLE`. The application can send the batch again.

```mermaid
---
title: Flow of the ingestion of logs
---
flowchart TD
    start["IngestLogs(batch)"] --> size{"Readable, with logs<br/>and within the limits?"}
    size -- no --> rejected["INVALID_ARGUMENT or<br/>RESOURCE_EXHAUSTED"]
    size -- yes --> check["Check each log<br/>and ignore the invalid ones"]
    check --> any{"Any valid log?"}
    any -- no --> ok["OK with zero processed"]
    any -- yes --> publish["Publish and wait for confirmation"]
    publish -- confirmed --> done["OK with the counters"]
    publish -- not confirmed --> unavailable["UNAVAILABLE"]
```

The diagram shows the decisions of the platform for one batch, from the call to the answer.

## Implementation

The contract is in [the log ingestion API](../api/log-ingestion.md), and the components that implement it are in the [architecture overview](../architecture/overview.md).
