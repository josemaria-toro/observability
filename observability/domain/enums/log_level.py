"""The levels that a log can have."""

from enum import StrEnum


class LogLevel(StrEnum):
    """Severity of a log, from the most verbose to the most severe."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARN = "WARN"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"
