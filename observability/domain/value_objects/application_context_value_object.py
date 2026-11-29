"""The application that sends a batch of logs."""

from dataclasses import dataclass

from observability.domain.enums.environment import Environment
from observability.domain.nul_characters import remove_nul_characters


@dataclass(frozen=True, slots=True)
class ApplicationContextValueObject:
    """Data of the sender that is shared by every log of a batch.

    Only the environment is checked: it is one of `dev`, `int`, `uat` and `pro`.
    """

    application: str
    environment: str
    version: str
    host: str

    @classmethod
    def create(
        cls, application: str, environment: str, version: str, host: str
    ) -> ApplicationContextValueObject:
        """Create the data of the sender without the NUL characters of its texts.

        The environment is normalized: it becomes one of `dev`, `int`, `uat` and `pro`, and `pro`
        when it is empty or is none of them. It never fails.

        Args:
            application: Name of the application.
            environment: Environment where it runs, as the sender wrote it.
            version: Version of the application.
            host: Host where it runs.

        Returns:
            The data of the sender.
        """
        return cls(
            application=remove_nul_characters(application),
            environment=Environment.from_text(remove_nul_characters(environment)).value,
            version=remove_nul_characters(version),
            host=remove_nul_characters(host),
        )
