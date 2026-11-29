# Log ingestion API

This document describes the gRPC API that applications use to send logs, and the message that the platform publishes to the broker. It is for the developers of the applications that send logs and of the services that consume them.

The specification is the [.proto file of the logs](log-ingestion-v1.proto) and the [common messages](common-v1.proto) that it uses, such as `Sender`. They are copied from the files in `proto/` by `scripts/generate-api-spec.sh`, and they are the source of truth of the contract. This page adds what the specification does not say: limits, errors and examples.

## Method

`observability.ingestion.v1.LogIngestionService/IngestLogs` receives one batch of logs from one application and answers with two counters.

The platform will ingest other entities too. Each one will have its own service and its own `.proto` file in the same package, `observability.ingestion.v1`, served by the same server, and all of them will carry the same `Sender`. This document describes the logs.

The server listens at the address in `APP_INGESTION_LISTEN_ADDRESS` and has no TLS: it is meant to be terminated by a proxy or a load balancer in front. The applications are not authenticated yet; see the [technical debt](../debt/authentication-of-log-ingestion.md).

## Request

| Field | Meaning |
|---|---|
| `sender` | The message `Sender`, with the data of the application that sends the batch, shared by the whole batch. A request without it is read as a `Sender` with every field empty. |
| `logs` | The logs of the batch. At least one, and at most the configured maximum. |

The message `Sender` has these fields, which every entity of the platform uses:

| Field | Meaning |
|---|---|
| `application`, `version`, `host` | They are not validated and can be empty. Their NUL characters are removed. |
| `environment` | Where the application runs: `dev`, `int`, `uat` or `pro`. See [Environment](#environment). |

Each log has these fields:

| Field | Required | Rule |
|---|---|---|
| `timestamp` | yes | A moment in UTC. A moment in the future is valid. |
| `level` | yes | One of `DEBUG`, `INFO`, `WARN`, `ERROR` and `CRITICAL`. |
| `message` | yes | Not empty once its NUL characters are removed. |
| `trace_id` | no | 32 lowercase hexadecimal characters, not all zeros (W3C Trace Context). |
| `span_id` | no | 16 lowercase hexadecimal characters, not all zeros. |
| `parent_span_id` | no | Same format as `span_id`. It needs a `span_id`. |
| `attributes` | no | Text keys with text values. They are published unchanged, except for the NUL characters. Two keys that are the same once those are removed make the log invalid. |

A log that breaks a rule is ignored; it does not make the batch fail.

The character NUL (`\u0000`) is removed from the `message`, from the keys and values of the `attributes` and from the data of the sender, because the database cannot store it. A log that is cleaned this way counts as processed, and nothing in the response says that it was changed. The size limit of a log is checked on the log as it was received, before the removal. The `trace_id`, `span_id` and `parent_span_id` of the logs of a trace allow building its tree of dependencies.

## Limits

| Limit | Default | Setting | What happens when it is exceeded |
|---|---|---|---|
| Logs in a batch | 100 (from 1 to 100) | `APP_INGESTION_MAX_LOGS_PER_BATCH` | The batch is rejected with `RESOURCE_EXHAUSTED` |
| Size of a log | 16 KiB | `APP_INGESTION_MAX_LOG_BYTES` | The log is ignored |
| Size of a request | 2 MiB | `APP_INGESTION_MAX_REQUEST_BYTES` | The request is rejected with `RESOURCE_EXHAUSTED` |

## Response and errors

A processed batch answers `OK` with `processed_count`, the logs processed correctly, and `failed_count`, the logs that were not. Nothing else is said about the logs that were not processed.

| Status | When | What to do |
|---|---|---|
| `OK` | The batch was processed. | Check `failed_count`: a value above zero means that some logs were invalid. |
| `INVALID_ARGUMENT` | The request has no logs, or cannot be read as a batch of logs. | Fix the request. |
| `RESOURCE_EXHAUSTED` | The batch has too many logs, or the request is too large. | Send smaller batches. |
| `UNAVAILABLE` | The broker did not confirm the publication. | Send the batch again, with a delay between attempts. A retry can duplicate logs if the broker had stored the first attempt. |

## Environment

The `environment` of a batch is always one of `dev`, `int`, `uat` and `pro`. The platform reads the value that the application sends after removing its NUL characters and the spaces at both ends, and ignoring the case, so ` Dev ` is `dev`. If the value is empty, or is none of the four, such as `staging` or `production`, the platform uses `pro`.

The replacement is silent: the response does not say that it happened, and the original value is not kept. An application that is not in production must send one of the other three values, or its logs are stored as the ones of production.

## Origin IP

The platform adds the address the request came from to the published message. It never takes it from the request body.

By default it is the address of the connection. When the platform runs behind a proxy (`APP_INGESTION_BEHIND_PROXY=true`), it is taken from the header in `APP_INGESTION_CLIENT_IP_HEADER` (`x-forwarded-for` by default), at the position of `APP_INGESTION_TRUSTED_PROXIES` counted from the right of the header. If the header is missing, has fewer entries or holds no valid address, the address of the connection is used.

## Message published to the broker

The valid logs of a batch travel in one persistent message, published with the routing key `logs.received` to the exchange `ingestion` of the virtual host `observability`. The platform creates the queue `persist-logs`, bound to that exchange, so the logs wait there until a consumer reads them.

The headers of the message are `messageId`, `correlationId`, `timestamp`, `type` (always `logs.received`) and `schemaVersion`. The body is JSON in camelCase:

```json
{
  "schemaVersion": 1,
  "application": "billing",
  "environment": "pro",
  "version": "1.4.0",
  "host": "node-1",
  "originIp": "198.51.100.20",
  "logs": [
    {
      "timestamp": "2026-11-28T10:00:00Z",
      "level": "WARN",
      "message": "payment delayed",
      "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
      "spanId": "00f067aa0ba902b7",
      "parentSpanId": null,
      "attributes": { "orderId": "1234" }
    }
  ]
}
```

Consumers must ignore the fields they do not know, so that fields can be added without breaking them.

### Consuming the message

The worker of the platform is the consumer of `persist-logs`. A consumer must follow these rules, which the worker follows:

- **Acknowledge after the work.** Acknowledge a message only when its logs are stored, or when it has been handed over to a retry queue or to the dead-letter queue. The broker delivers a message again if the consumer stops before that.
- **Be idempotent.** A message can be delivered twice. The `messageId` header is the identifier of the batch, and a batch that is already stored must be ignored.
- **Reject what cannot be read.** A message that is not valid JSON, has no `messageId` that is a UUID, has an unsupported `schemaVersion`, has no logs, or carries an invalid log goes to the dead-letter queue without retrying.

When the worker cannot store a message, it republishes it, with the same body and headers, to the exchange `ingestion`, and acknowledges the original only after the broker confirms the republication. It adds these headers:

| Header | Meaning |
|---|---|
| `attempt` | How many retries the message has used. It is absent the first time. |
| `failureReason` | Why the last failure happened: `unreadable`, `storage_rejected`, `storage_unavailable`, `unexpected` or `retries_exhausted`. |

| Queue | Routing key | What it holds |
|---|---|---|
| `persist-logs` | `logs.received` | The messages to store. |
| `persist-logs-retry-<seconds>s` | `logs.retry.<seconds>s` | Messages that failed for a reason that can pass. They wait the delay in the name and then return to `persist-logs`. There is one for each configured delay, and the worker creates them at startup. |
| `persist-logs-dlq` | `logs.dead` | Messages that cannot be stored, or that used every attempt. They wait for a person. |

The queues are created by two kinds of account. A provisioning account declares the topology at startup, and an execution account publishes and consumes and has no permission to create anything.

## Example

A Python client, with the message classes generated from the `.proto` file:

```python
import asyncio
from datetime import UTC, datetime

import grpc

from observability.ingestion.v1.common_pb2 import Sender
from observability.ingestion.v1.log_ingestion_pb2 import (
    IngestLogsRequest,
    IngestLogsResponse,
    LogEntry,
)


async def send(address: str) -> IngestLogsResponse:
    log = LogEntry(level="INFO", message="payment accepted")
    log.timestamp.FromDatetime(datetime.now(UTC))
    sender = Sender(application="billing", environment="pro")
    request = IngestLogsRequest(sender=sender, logs=[log])
    async with grpc.aio.insecure_channel(address) as channel:
        call = channel.unary_unary(
            "/observability.ingestion.v1.LogIngestionService/IngestLogs",
            request_serializer=IngestLogsRequest.SerializeToString,
            response_deserializer=IngestLogsResponse.FromString,
        )
        return await call(request)


print(asyncio.run(send("localhost:50051")))
```

## Versioning

The contract is versioned by the package of the `.proto` file (`v1`). A change that breaks the clients goes in a new package (`v2`), and the previous one is kept until the clients have moved. Breaking changes are documented here, with their version, before they are published.
