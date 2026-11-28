"""Translation of the database errors into the errors of the application."""

from sqlalchemy.exc import DataError, IntegrityError

from observability.application.errors.application_error import ApplicationError
from observability.application.errors.storage_rejected_error import StorageRejectedError
from observability.application.errors.storage_unavailable_error import StorageUnavailableError


def translate_database_error(error: BaseException) -> ApplicationError:
    """Say whether a database failure can pass or not.

    The data is rejected when the database refuses it, and trying again cannot change that.
    Any other failure, such as a connection that is lost or a timeout, is treated as one that can
    pass. The message of the database is not kept, because it can hold the content of a log.

    Args:
        error: The error that the database driver raised.

    Returns:
        `StorageRejectedError` for data that the database refuses, `StorageUnavailableError` for
        the rest.
    """
    if isinstance(error, (DataError, IntegrityError)):
        return StorageRejectedError(type(error).__name__)
    return StorageUnavailableError(type(error).__name__)
