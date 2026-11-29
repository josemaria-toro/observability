"""Configuration of the command that deletes the data that exceeded the retention."""

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class RetentionSettings(BaseSettings):
    """What the retention needs: its database account and its period, and no broker."""

    model_config = SettingsConfigDict(
        env_prefix="APP_", env_file=".env", frozen=True, extra="ignore"
    )

    database_retention_url: SecretStr = Field(
        description="Database URL of the retention account, which can only delete."
    )
    retention_days: int = Field(
        default=90, ge=1, description="Days that the data is kept, counted from its storage."
    )
    retention_batch_size: int = Field(
        default=5000, ge=1, description="Rows that a transaction deletes at most."
    )
