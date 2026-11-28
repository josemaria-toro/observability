"""The application that sends a batch of logs."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ApplicationContextValueObject:
    """Data of the sender that is shared by every log of a batch. It is not validated."""

    application: str
    environment: str
    version: str
    host: str
