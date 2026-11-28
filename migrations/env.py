"""Alembic environment: the migrations run with the migration account, which owns the tables."""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

# Importing the models registers their tables in the metadata that autogenerate compares.
from observability.adapters.outbound.persistence.models import log_batch_model, log_model  # noqa: F401
from observability.adapters.outbound.persistence.models.database_model import DatabaseModel
from observability.migration_settings import MigrationSettings

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# The migration account comes from APP_DATABASE_MIGRATION_URL. Without it, the local database of
# alembic.ini is used, which is meant for development and for the CI.
migration_url = MigrationSettings().database_migration_url
if migration_url is not None:
    config.set_main_option("sqlalchemy.url", migration_url.get_secret_value().replace("%", "%%"))

target_metadata = DatabaseModel.metadata


def run_migrations_offline() -> None:
    """Run the migrations without a connection, writing the SQL instead of running it."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run the migrations with an asynchronous connection, with the session time zone in UTC."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args={"server_settings": {"timezone": "UTC"}},
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    """Run the migrations against the database."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
