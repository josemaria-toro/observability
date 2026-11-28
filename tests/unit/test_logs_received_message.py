"""Unit tests of the message that is published to the broker (content of the published message)."""

import json

from support import BILLING, SPAN_ID, TRACE_ID, make_log

from observability.adapters.outbound.messaging.logs_received_message import LogsReceivedMessage


def test_valid_log_published_with_its_context() -> None:
    message = LogsReceivedMessage.from_batch(BILLING, "198.51.100.20", [make_log()])

    body = json.loads(message.model_dump_json(by_alias=True))

    assert body["application"] == "billing"
    assert body["environment"] == "prod"
    assert body["version"] == "1.4.0"
    assert body["host"] == "node-1"
    assert body["originIp"] == "198.51.100.20"
    assert body["logs"][0]["message"] == "payment delayed"


def test_the_message_uses_camel_case_and_carries_its_schema_version() -> None:
    message = LogsReceivedMessage.from_batch(BILLING, None, [make_log()])

    body = json.loads(message.model_dump_json(by_alias=True))

    assert body["schemaVersion"] == 1
    assert body["originIp"] is None
    assert set(body["logs"][0]) == {
        "timestamp",
        "level",
        "message",
        "traceId",
        "spanId",
        "parentSpanId",
        "attributes",
    }


def test_the_attributes_and_the_trace_identifiers_are_published_unchanged() -> None:
    message = LogsReceivedMessage.from_batch(BILLING, None, [make_log()])

    log = json.loads(message.model_dump_json(by_alias=True))["logs"][0]

    assert log["attributes"] == {"orderId": "1234"}
    assert (log["traceId"], log["spanId"], log["parentSpanId"]) == (
        TRACE_ID,
        SPAN_ID,
        None,
    )
    assert log["timestamp"] == "2026-11-28T10:00:00Z"
