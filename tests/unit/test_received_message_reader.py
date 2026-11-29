"""Unit tests of the reading of the messages of the queue (requirement: unreadable messages)."""

import json
from typing import Any
from uuid import UUID

import pytest
from support import BILLING, SPAN_ID, TRACE_ID, make_message_body

from observability.adapters.inbound.workers.received_message_reader import ReceivedMessageReader
from observability.adapters.inbound.workers.unreadable_message_error import UnreadableMessageError

MESSAGE_ID = "3f2b8c1e-9d4a-4e6b-8a57-1c2d3e4f5a6b"
HEADERS = {"messageId": MESSAGE_ID}


def body(**changes: Any) -> bytes:
    return make_message_body(**changes)


def read(raw: bytes, headers: dict[str, Any] | None = None) -> Any:
    return ReceivedMessageReader().read(raw, HEADERS if headers is None else headers)


def test_a_valid_message_becomes_a_command() -> None:
    command = read(body())

    assert command.batch_id == UUID(MESSAGE_ID)
    assert command.context == BILLING
    assert command.origin_ip == "198.51.100.20"
    (log,) = command.logs
    assert (log.message, log.trace_context.trace_id, log.trace_context.span_id) == (
        "payment delayed",
        TRACE_ID,
        SPAN_ID,
    )
    assert log.attributes == {"orderId": "1234"}


def test_the_nul_characters_of_a_message_do_not_reach_the_command() -> None:
    content = json.loads(body())
    content["application"] = "bill\x00ing"
    content["logs"][0]["message"] = "pay\x00ment delayed"
    content["logs"][0]["attributes"] = {"order\x00Id": "12\x0034"}

    command = read(json.dumps(content).encode())

    assert command.context.application == "billing"
    assert command.logs[0].message == "payment delayed"
    assert command.logs[0].attributes == {"orderId": "1234"}


@pytest.mark.parametrize(
    ("sent", "expected"), [(" UAT", "uat"), ("Staging", "pro"), ("", "pro"), ("prod", "pro")]
)
def test_the_environment_of_a_message_is_normalized(sent: str, expected: str) -> None:
    command = read(body(environment=sent))

    assert command.context.environment == expected


def test_a_message_without_origin_ip_is_readable() -> None:
    assert read(body(originIp=None)).origin_ip is None


def test_message_that_is_not_json() -> None:
    with pytest.raises(UnreadableMessageError, match="not JSON"):
        read(b"this is not json")


def test_message_with_an_unsupported_schema_version() -> None:
    with pytest.raises(UnreadableMessageError, match="schemaVersion"):
        read(body(schemaVersion=99))


def test_message_with_an_invalid_log() -> None:
    content = json.loads(body())
    content["logs"][0]["level"] = "VERBOSE"

    with pytest.raises(UnreadableMessageError, match="invalid_level"):
        read(json.dumps(content).encode())


@pytest.mark.parametrize("headers", [{}, {"messageId": "not-a-uuid"}, {"messageId": None}])
def test_a_message_without_a_message_id_that_is_a_uuid(headers: dict[str, Any]) -> None:
    with pytest.raises(UnreadableMessageError, match="messageId"):
        read(body(), headers)


@pytest.mark.parametrize("raw", [b"[]", b'"text"', b"42", b"null"])
def test_a_body_that_is_not_an_object(raw: bytes) -> None:
    with pytest.raises(UnreadableMessageError):
        read(raw)


def test_a_body_that_does_not_match_the_contract() -> None:
    with pytest.raises(UnreadableMessageError, match="contract"):
        read(body(logs="not a list"))


def test_a_message_without_logs() -> None:
    with pytest.raises(UnreadableMessageError, match="no logs"):
        read(body(logs=[]))


def test_an_origin_ip_that_is_not_an_address() -> None:
    with pytest.raises(UnreadableMessageError, match="origin IP"):
        read(body(originIp="not-an-ip"))


def test_a_timestamp_that_is_not_in_utc_makes_the_log_invalid() -> None:
    content = json.loads(body())
    content["logs"][0]["timestamp"] = "2026-11-28T10:00:00+01:00"

    with pytest.raises(UnreadableMessageError, match="invalid_timestamp"):
        read(json.dumps(content).encode())
