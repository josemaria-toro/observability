"""Translation of the database errors into the errors of the application."""

from sqlalchemy.exc import DataError, DBAPIError, IntegrityError

from observability.application.errors.application_error import ApplicationError
from observability.application.errors.storage_rejected_error import StorageRejectedError
from observability.application.errors.storage_unavailable_error import StorageUnavailableError

# The classes of SQLSTATE for data that the database refuses: 22 is a data exception, such as a
# character that the encoding does not allow, and 23 is the violation of a constraint.
_REJECTED_SQLSTATE_CLASSES = ("22", "23")


def _is_rejected(error: BaseException) -> bool:
    if isinstance(error, (DataError, IntegrityError)):
        return True
    # The driver of PostgreSQL raises some data errors that SQLAlchemy does not map to `DataError`,
    # so the code of the database decides.
    sqlstate = getattr(getattr(error, "orig", None), "sqlstate", None)
    return (
        isinstance(error, DBAPIError)
        and isinstance(sqlstate, str)
        and sqlstate.startswith(_REJECTED_SQLSTATE_CLASSES)
    )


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
    if _is_rejected(error):
        return StorageRejectedError(type(error).__name__)
    return StorageUnavailableError(type(error).__name__)
