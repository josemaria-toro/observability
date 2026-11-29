"""Unit tests of the environment of a batch (the environment is one of a closed set)."""

import pytest

from observability.domain.enums.environment import Environment
from observability.domain.value_objects.application_context_value_object import (
    ApplicationContextValueObject,
)


def make_context(environment: str) -> ApplicationContextValueObject:
    return ApplicationContextValueObject.create("billing", environment, "1.4.0", "node-1")


@pytest.mark.parametrize("name", ["dev", "int", "uat", "pro"])
def test_environment_that_is_one_of_the_four(name: str) -> None:
    assert make_context(name).environment == name
    assert Environment.from_text(name).value == name


@pytest.mark.parametrize(
    ("text", "expected"),
    [(" Dev ", "dev"), ("UAT", "uat"), ("\tInt\n", "int"), ("PRO", "pro"), ("  pro", "pro")],
)
def test_environment_with_other_case_and_spaces(text: str, expected: str) -> None:
    assert make_context(text).environment == expected


def test_environment_with_a_nul_character() -> None:
    assert make_context("u\x00at").environment == "uat"


def test_empty_environment() -> None:
    assert make_context("").environment == "pro"
    assert make_context("   ").environment == "pro"


@pytest.mark.parametrize("text", ["staging", "development", "testing", "d e v", "uat1"])
def test_environment_that_is_not_one_of_the_four(text: str) -> None:
    assert make_context(text).environment == "pro"


@pytest.mark.parametrize("text", ["prod", "production", "Production", "PROD"])
def test_environment_that_only_differs_in_the_name(text: str) -> None:
    assert make_context(text).environment == "pro"


def test_batch_without_application_data() -> None:
    context = ApplicationContextValueObject.create("", "", "", "")

    assert context == ApplicationContextValueObject("", "pro", "", "")


def test_the_other_texts_do_not_change() -> None:
    context = ApplicationContextValueObject.create(" Billing ", "dev", " 1.4.0 ", " Node-1 ")

    assert (context.application, context.version, context.host) == (
        " Billing ",
        " 1.4.0 ",
        " Node-1 ",
    )


def test_the_environment_is_a_text_that_the_other_layers_keep() -> None:
    assert type(make_context("dev").environment) is str
