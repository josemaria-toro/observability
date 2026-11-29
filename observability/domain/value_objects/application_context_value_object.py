"""The application that sends a batch of logs."""

from dataclasses import dataclass

from observability.domain.nul_characters import remove_nul_characters


@dataclass(frozen=True, slots=True)
class ApplicationContextValueObject:
    """Data of the sender that is shared by every log of a batch. It is not validated."""

    application: str
    environment: str
    version: str
    host: str

    @classmethod
    def create(
        cls, application: str, environment: str, version: str, host: str
    ) -> ApplicationContextValueObject:
        """Create the data of the sender without the NUL characters of its texts.

        It never fails: the data of the sender is still not validated.

        Args:
            application: Name of the application.
            environment: Environment where it runs.
            version: Version of the application.
            host: Host where it runs.

        Returns:
            The data of the sender.
        """
        return cls(
            application=remove_nul_characters(application),
            environment=remove_nul_characters(environment),
            version=remove_nul_characters(version),
            host=remove_nul_characters(host),
        )
