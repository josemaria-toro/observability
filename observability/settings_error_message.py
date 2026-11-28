"""Describes an invalid configuration without showing any value, because values can be secrets."""

from pydantic import ValidationError


def describe_settings_error(error: ValidationError) -> str:
    """Name the variables that are missing or invalid.

    Args:
        error: The error that the settings class raised.

    Returns:
        A message with the names of the variables, never their values.
    """
    names = sorted({f"APP_{str(problem['loc'][0]).upper()}" for problem in error.errors()})
    return f"Missing or invalid configuration: {', '.join(names)}. See the example file."
