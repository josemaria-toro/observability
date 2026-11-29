"""Unit tests of the removal of NUL characters (requirement: NUL characters are removed)."""

from observability.domain.nul_characters import remove_nul_characters
from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)


def test_a_text_with_nul_characters_loses_them() -> None:
    assert remove_nul_characters("pay\x00ment\x00") == "payment"


def test_a_text_without_nul_characters_is_returned_unchanged() -> None:
    text = "payment late"

    assert remove_nul_characters(text) is text


def test_application_data_with_a_nul_character() -> None:
    context = ApplicationContextValueObject.create(
        "bill\x00ing", "pr\x00o", "1.4\x00.0", "no\x00de"
    )

    assert context == ApplicationContextValueObject("billing", "pro", "1.4.0", "node")


def test_application_data_without_nul_characters_is_the_same() -> None:
    context = ApplicationContextValueObject.create("billing", "uat", "1.4.0", "node-1")

    assert context == ApplicationContextValueObject("billing", "uat", "1.4.0", "node-1")
