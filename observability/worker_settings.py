"""Configuration of the worker that stores the logs."""

from typing import Annotated

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import NoDecode

from observability.settings import Settings


class WorkerSettings(Settings):
    """The settings of the platform plus the database and the retries of the worker."""

    database_url: SecretStr = Field(
        description="Database URL of the execution account, which can only insert."
    )
    persistence_prefetch_count: int = Field(
        default=10, ge=1, description="Messages processed at the same time."
    )
    persistence_retry_delays_seconds: Annotated[list[int], NoDecode] = Field(
        default=[10, 60, 600],
        min_length=1,
        description="Delay of each retry, in seconds. There are as many attempts as delays.",
    )

    @field_validator("persistence_retry_delays_seconds", mode="before")
    @classmethod
    def read_the_list_of_delays(cls, value: object) -> object:
        """Read a comma-separated text such as `10,60,600` as a list of numbers.

        Args:
            value: The value of the variable, or a list when it is set in code.

        Returns:
            A list of integers, or the value as it came when it is not a text.

        Raises:
            ValueError: A delay is not a positive integer.
        """
        if not isinstance(value, str):
            return value
        try:
            delays = [int(part) for part in value.split(",")]
        except ValueError:
            raise ValueError("the retry delays must be integers separated by commas") from None
        if any(delay < 1 for delay in delays):
            raise ValueError("every retry delay must be a positive number of seconds")
        return delays
