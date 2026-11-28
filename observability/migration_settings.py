"""Configuration of the database migrations."""

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class MigrationSettings(BaseSettings):
    """The only setting of the migrations: the account that owns the tables."""

    model_config = SettingsConfigDict(
        env_prefix="APP_", env_file=".env", frozen=True, extra="ignore"
    )

    database_migration_url: SecretStr | None = Field(
        default=None,
        description="Database URL of the migration account; if unset, alembic.ini is used.",
    )
