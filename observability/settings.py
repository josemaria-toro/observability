"""Configuration of the platform, loaded once at startup from the environment."""

from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Every setting of the platform. A wrong value stops the start."""

    model_config = SettingsConfigDict(
        env_prefix="APP_", env_file=".env", frozen=True, extra="ignore"
    )

    rabbitmq_url: SecretStr = Field(
        description="AMQP URL of the execution account of the broker, with the virtual host."
    )
    rabbitmq_provisioning_url: SecretStr = Field(
        description="AMQP URL of the account that declares the topology at startup."
    )
    ingestion_listen_address: str = Field(
        default="[::]:50051", min_length=1, description="Address where the gRPC server listens."
    )
    ingestion_max_logs_per_batch: int = Field(
        default=100, ge=1, le=100, description="Maximum logs in a batch."
    )
    ingestion_max_log_bytes: int = Field(
        default=16384, ge=1, description="Maximum encoded size of a log, in bytes."
    )
    ingestion_max_request_bytes: int = Field(
        default=2097152, ge=1, description="Maximum size of a request, in bytes."
    )
    ingestion_behind_proxy: bool = Field(
        default=False, description="Whether the API runs behind a proxy."
    )
    ingestion_client_ip_header: str = Field(
        default="x-forwarded-for", min_length=1, description="Header with the client address."
    )
    ingestion_trusted_proxies: int | None = Field(
        default=None, ge=1, description="Trusted proxies, counted from the right of the header."
    )
    ingestion_publish_timeout_seconds: float = Field(
        default=5, gt=0, description="Time to wait for the confirmation of the broker."
    )
    ingestion_record_discarded_logs: bool = Field(
        default=False, description="Whether the discarded logs are recorded."
    )

    @model_validator(mode="after")
    def require_trusted_proxies_behind_a_proxy(self) -> Self:
        """Require the number of trusted proxies when the API runs behind a proxy.

        Returns:
            The settings, when they are consistent.

        Raises:
            ValueError: The proxy mode is on and there are no trusted proxies.
        """
        if self.ingestion_behind_proxy and self.ingestion_trusted_proxies is None:
            raise ValueError("APP_INGESTION_TRUSTED_PROXIES is required behind a proxy")
        return self
