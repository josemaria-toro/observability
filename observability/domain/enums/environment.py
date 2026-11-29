"""The environments of the platform."""

from __future__ import annotations

from enum import StrEnum


class Environment(StrEnum):
    """Where an application runs. The set is closed, and `PRO` is the default."""

    DEV = "dev"
    INT = "int"
    UAT = "uat"
    PRO = "pro"

    @classmethod
    def from_text(cls, text: str) -> Environment:
        """Return the environment that a text names, or `PRO` when it names none.

        The spaces at both ends are removed and the case is ignored, so ` Dev ` is `DEV`. A text
        that is empty or is not one of the four, such as `staging`, is `PRO`.

        Args:
            text: The environment as the sender wrote it, without NUL characters.

        Returns:
            The environment.
        """
        try:
            return cls(text.strip().lower())
        except ValueError:
            return cls.PRO
