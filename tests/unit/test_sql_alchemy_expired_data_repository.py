"""Unit tests of the repository of the retention, with a fake session instead of a database."""

from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError, OperationalError

from observability.adapters.outbound.persistence.sql_alchemy_expired_data_repository import (
    SqlAlchemyExpiredDataRepository,
)
from observability.application.errors.storage_rejected_error import StorageRejectedError
from observability.application.errors.storage_unavailable_error import StorageUnavailableError

CUTOFF = datetime(2026, 8, 30, 3, 0, tzinfo=UTC)


class FakeResult:
    def __init__(self, rowcount: int) -> None:
        self.rowcount = rowcount


class FakeSession:
    def __init__(self, rowcount: int = 7, error: BaseException | None = None) -> None:
        self.rowcount = rowcount
        self.error = error
        self.statements: list[Any] = []
        self.committed = False
        self.closed = False

    async def execute(self, statement: Any) -> FakeResult:
        self.statements.append(statement)
        if self.error is not None:
            raise self.error
        return FakeResult(self.rowcount)

    async def commit(self) -> None:
        self.committed = True

    async def close(self) -> None:
        self.closed = True


def make_repository(session: FakeSession) -> SqlAlchemyExpiredDataRepository:
    return SqlAlchemyExpiredDataRepository(lambda: session)  # type: ignore[arg-type, return-value]


def sql(session: FakeSession) -> str:
    return str(session.statements[0].compile(dialect=postgresql.dialect()))


async def test_the_oldest_logs_before_the_cutoff_are_deleted() -> None:
    session = FakeSession(rowcount=7)

    deleted = await make_repository(session).delete_logs_before(CUTOFF, 100)

    assert deleted == 7
    text = sql(session)
    assert text.startswith("DELETE FROM logs WHERE (logs.id, logs.created_at) IN (SELECT")
    assert "logs.created_at < %(created_at_1)s" in text
    assert "ORDER BY logs.created_at" in text
    assert "LIMIT %(param_1)s" in text


async def test_the_oldest_batches_before_the_cutoff_are_deleted() -> None:
    session = FakeSession(rowcount=3)

    deleted = await make_repository(session).delete_batches_before(CUTOFF, 100)

    assert deleted == 3
    text = sql(session)
    assert text.startswith("DELETE FROM log_batches WHERE log_batches.id IN (SELECT")
    assert "log_batches.created_at < %(created_at_1)s" in text
    assert "ORDER BY log_batches.created_at" in text


async def test_each_call_is_a_transaction_of_its_own() -> None:
    session = FakeSession()

    await make_repository(session).delete_logs_before(CUTOFF, 100)

    assert (session.committed, session.closed) == (True, True)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (OperationalError("delete", {}, Exception("down")), StorageUnavailableError),
        (IntegrityError("delete", {}, Exception("foreign key")), StorageRejectedError),
    ],
)
async def test_the_errors_of_the_database_are_translated(
    error: BaseException, expected: type
) -> None:
    session = FakeSession(error=error)

    with pytest.raises(expected):
        await make_repository(session).delete_batches_before(CUTOFF, 100)

    assert (session.committed, session.closed) == (False, True)
