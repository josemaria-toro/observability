"""Unit tests of the trace identifiers of a log (requirement: trace identifiers)."""

import pytest

from observability.domain.enums.discard_reason import DiscardReason
from observability.domain.errors.invalid_log_error import InvalidLogError
from observability.domain.value_objects.trace_context_value_object import TraceContextValueObject

TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"
SPAN_ID = "00f067aa0ba902b7"
PARENT_SPAN_ID = "b9c7c989f97918e1"


def test_log_with_a_malformed_trace_identifier() -> None:
    with pytest.raises(InvalidLogError) as error:
        TraceContextValueObject.create(TRACE_ID[:-1], None, None)

    assert error.value.reason is DiscardReason.INVALID_TRACE_ID


def test_log_with_a_parent_span_and_no_span() -> None:
    with pytest.raises(InvalidLogError) as error:
        TraceContextValueObject.create(TRACE_ID, None, PARENT_SPAN_ID)

    assert error.value.reason is DiscardReason.PARENT_SPAN_WITHOUT_SPAN


def test_log_without_trace_identifiers() -> None:
    context = TraceContextValueObject.create(None, None, None)

    assert (context.trace_id, context.span_id, context.parent_span_id) == (None, None, None)


def test_log_with_every_trace_identifier() -> None:
    context = TraceContextValueObject.create(TRACE_ID, SPAN_ID, PARENT_SPAN_ID)

    assert (context.trace_id, context.span_id, context.parent_span_id) == (
        TRACE_ID,
        SPAN_ID,
        PARENT_SPAN_ID,
    )


@pytest.mark.parametrize(
    ("trace_id", "span_id", "parent_span_id", "reason"),
    [
        ("0" * 32, None, None, DiscardReason.INVALID_TRACE_ID),
        (TRACE_ID.upper(), None, None, DiscardReason.INVALID_TRACE_ID),
        (None, "0" * 16, None, DiscardReason.INVALID_SPAN_ID),
        (None, SPAN_ID[:-1], None, DiscardReason.INVALID_SPAN_ID),
        (TRACE_ID, SPAN_ID, "xyz", DiscardReason.INVALID_PARENT_SPAN_ID),
    ],
)
def test_log_with_invalid_identifier_formats(
    trace_id: str | None,
    span_id: str | None,
    parent_span_id: str | None,
    reason: DiscardReason,
) -> None:
    with pytest.raises(InvalidLogError) as error:
        TraceContextValueObject.create(trace_id, span_id, parent_span_id)

    assert error.value.reason is reason
