"""Unit tests of the rules of a valid log (requirements: required fields and attributes)."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from observability.domain.enums.discard_reason import DiscardReason
from observability.domain.enums.log_level import LogLevel
from observability.domain.errors.invalid_log_error import InvalidLogError
from observability.domain.value_objects.log_entry_value_object import LogEntryValueObject

NOW = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)


def make_log(
    timestamp: datetime | None = NOW,
    level: str = "INFO",
    message: str = "payment accepted",
    attributes: dict[str, str] | None = None,
) -> LogEntryValueObject:
    return LogEntryValueObject.create(
        timestamp=timestamp,
        level=level,
        message=message,
        trace_id=None,
        span_id=None,
        parent_span_id=None,
        attributes=attributes or {},
    )


def test_log_with_an_unknown_level() -> None:
    with pytest.raises(InvalidLogError) as error:
        make_log(level="VERBOSE")

    assert error.value.reason is DiscardReason.INVALID_LEVEL


def test_log_without_message() -> None:
    with pytest.raises(InvalidLogError) as error:
        make_log(message="")

    assert error.value.reason is DiscardReason.MISSING_MESSAGE


def test_log_with_a_timestamp_in_the_future() -> None:
    future = datetime.now(UTC) + timedelta(days=365)

    log = make_log(timestamp=future)

    assert log.timestamp == future


@pytest.mark.parametrize("level", ["DEBUG", "INFO", "WARN", "ERROR", "CRITICAL"])
def test_log_accepts_every_allowed_level(level: str) -> None:
    assert make_log(level=level).level is LogLevel(level)


def test_log_without_timestamp_is_invalid() -> None:
    with pytest.raises(InvalidLogError) as error:
        make_log(timestamp=None)

    assert error.value.reason is DiscardReason.INVALID_TIMESTAMP


def test_log_with_a_timestamp_that_is_not_utc_is_invalid() -> None:
    local = datetime(2026, 11, 28, 10, 0, tzinfo=timezone(timedelta(hours=1)))

    with pytest.raises(InvalidLogError) as error:
        make_log(timestamp=local)

    assert error.value.reason is DiscardReason.INVALID_TIMESTAMP


def test_log_with_a_naive_timestamp_is_invalid() -> None:
    with pytest.raises(InvalidLogError) as error:
        make_log(timestamp=datetime(2026, 11, 28, 10, 0))

    assert error.value.reason is DiscardReason.INVALID_TIMESTAMP


def test_log_with_attributes() -> None:
    log = make_log(attributes={"orderId": "1234"})

    assert log.attributes == {"orderId": "1234"}


def test_message_with_a_nul_character() -> None:
    assert make_log(message="pay\x00ment late").message == "payment late"


def test_attribute_with_a_nul_character_in_its_value() -> None:
    assert make_log(attributes={"orderId": "12\x0034"}).attributes == {"orderId": "1234"}


def test_attribute_with_a_nul_character_in_its_key() -> None:
    assert make_log(attributes={"order\x00Id": "1234"}).attributes == {"orderId": "1234"}


def test_text_without_nul_characters() -> None:
    log = make_log(message="payment late", attributes={"orderId": "1234"})

    assert (log.message, log.attributes) == ("payment late", {"orderId": "1234"})


def test_log_whose_message_is_only_nul_characters() -> None:
    with pytest.raises(InvalidLogError) as error:
        make_log(message="\x00\x00")

    assert error.value.reason is DiscardReason.MISSING_MESSAGE


def test_two_keys_that_differ_only_by_a_nul_character() -> None:
    with pytest.raises(InvalidLogError) as error:
        make_log(attributes={"order": "1", "order\x00": "2"})

    assert error.value.reason is DiscardReason.CONFLICTING_ATTRIBUTES
