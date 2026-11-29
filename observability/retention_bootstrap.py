"""Composition root of the retention: wires the adapters to the use case and runs it once."""

import asyncio
import logging

from pydantic import ValidationError

from observability.adapters.inbound.workers.expired_data_task import ExpiredDataTask
from observability.adapters.outbound.persistence.database_engine import (
    create_database_engine,
    create_session_factory,
)
from observability.adapters.outbound.persistence.sql_alchemy_expired_data_repository import (
    SqlAlchemyExpiredDataRepository,
)
from observability.application.commands.delete_expired_data.delete_expired_data_use_case import (
    DeleteExpiredDataUseCase,
)
from observability.application.errors.application_error import ApplicationError
from observability.retention_settings import RetentionSettings
from observability.settings_error_message import describe_settings_error


async def run(settings: RetentionSettings) -> None:
    """Delete the data that exceeded the retention, once.

    Args:
        settings: The configuration of the retention.

    Raises:
        StorageUnavailableError: The database failed for a reason that can pass.
        StorageRejectedError: The database rejected the operation.
    """
    # One connection is enough: the batches are deleted one after the other.
    engine = create_database_engine(settings.database_retention_url.get_secret_value(), pool_size=1)
    try:
        repository = SqlAlchemyExpiredDataRepository(create_session_factory(engine))
        task = ExpiredDataTask(
            DeleteExpiredDataUseCase(repository),
            settings.retention_days,
            settings.retention_batch_size,
        )
        await task.run()
    finally:
        await engine.dispose()


def main() -> None:
    """Start the retention with the configuration of the environment, and exit when it ends."""
    logging.basicConfig(level=logging.INFO)
    try:
        settings = RetentionSettings()
    except ValidationError as error:
        raise SystemExit(describe_settings_error(error)) from None
    try:
        asyncio.run(run(settings))
    except ApplicationError as error:
        # The message of the error holds no data of the database, only the kind of failure.
        raise SystemExit(f"The retention failed: {error}") from error


if __name__ == "__main__":
    main()
