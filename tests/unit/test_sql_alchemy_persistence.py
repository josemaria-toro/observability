"""Unit tests of the SQLAlchemy adapters, with a fake session instead of a database."""

import ipaddress
from datetime import UTC
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import DataError, DBAPIError, IntegrityError, InterfaceError, OperationalError
from support import BILLING, make_log

from observability.adapters.outbound.persistence.database_error_translation import (
    translate_database_error,
)
from observability.adapters.outbound.persistence.sql_alchemy_log_batches_repository import (
    SqlAlchemyLogBatchesRepository,
)
from observability.adapters.outbound.persistence.sql_alchemy_unit_of_work import (
    SqlAlchemyUnitOfWork,
)
from observability.application.errors.storage_rejected_error import StorageRejectedError
from observability.application.errors.storage_unavailable_error import StorageUnavailableError

BATCH_ID = UUID("3f2b8c1e-9d4a-4e6b-8a57-1c2d3e4f5a6b")


class FakeResult:
    def __init__(self, rowcount: int) -> None:
        self.rowcount = rowcount


class FakeSession:
    def __init__(self, rowcounts: list[int] | None = None, error: BaseException | None = None):
        self.rowcounts = rowcounts or [1]
        self.error = error
        self.calls: list[tuple[Any, Any]] = []
        self.committed = False
        self.closed = False

    async def execute(self, statement: Any, parameters: Any = None) -> FakeResult:
        self.calls.append((statement, parameters))
        if self.error is not None:
            raise self.error
        return FakeResult(self.rowcounts.pop(0) if len(self.calls) == 1 else len(parameters or []))

    async def commit(self) -> None:
        if self.error is not None:
            raise self.error
        self.committed = True

    async def close(self) -> None:
        self.closed = True


def make_repository(session: FakeSession) -> SqlAlchemyLogBatchesRepository:
    return SqlAlchemyLogBatchesRepository(session)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (DataError("insert", {}, Exception("too long")), StorageRejectedError),
        (IntegrityError("insert", {}, Exception("check")), StorageRejectedError),
        (OperationalError("insert", {}, Exception("down")), StorageUnavailableError),
        (InterfaceError("insert", {}, Exception("closed")), StorageUnavailableError),
        (OSError("refused"), StorageUnavailableError),
        (TimeoutError(), StorageUnavailableError),
    ],
)
def test_the_database_errors_are_classified(error: BaseException, expected: type) -> None:
    assert isinstance(translate_database_error(error), expected)


def test_a_data_error_that_only_the_sqlstate_identifies_is_rejected() -> None:
    driver_error = Exception("invalid byte sequence")
    driver_error.sqlstate = "22021"  # type: ignore[attr-defined]
    error = DBAPIError("insert", {}, driver_error)

    assert isinstance(translate_database_error(error), StorageRejectedError)


def test_the_message_of_the_database_is_not_kept() -> None:
    error = DataError("insert", {}, Exception("value too long: card number 4111"))

    assert "4111" not in str(translate_database_error(error))


async def test_a_new_batch_is_stored_with_its_logs() -> None:
    session = FakeSession(rowcounts=[1])

    stored = await make_repository(session).add(
        BATCH_ID, BILLING, "198.51.100.20", [make_log()] * 3
    )

    assert stored is True
    batch_statement, logs_statement = session.calls
    sql = str(batch_statement[0].compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT DO NOTHING" in sql
    assert "RETURNING" not in sql
    assert len(logs_statement[1]) == 3


async def test_a_batch_that_exists_stores_nothing() -> None:
    session = FakeSession(rowcounts=[0])

    stored = await make_repository(session).add(BATCH_ID, BILLING, None, [make_log()])

    assert stored is False
    assert len(session.calls) == 1


async def test_the_rows_of_the_logs() -> None:
    session = FakeSession()

    await make_repository(session).add(BATCH_ID, BILLING, "198.51.100.20", [make_log(), make_log()])

    rows = session.calls[1][1]
    assert len({row["id"] for row in rows}) == 2
    assert all(row["id"].version == 7 for row in rows)
    assert all(row["created_at"] == row["updated_at"] for row in rows)
    assert all(row["created_at"].tzinfo is UTC for row in rows)
    assert all(row["batch_id"] == BATCH_ID for row in rows)
    assert rows[0]["origin_ip"] == ipaddress.ip_address("198.51.100.20")
    assert (rows[0]["application"], rows[0]["environment"]) == ("billing", "prod")
    assert rows[0]["attributes"] == {"orderId": "1234"}


async def test_a_log_without_origin_ip_is_stored_without_it() -> None:
    session = FakeSession()

    await make_repository(session).add(BATCH_ID, BILLING, None, [make_log()])

    assert session.calls[1][1][0]["origin_ip"] is None


async def test_an_origin_ip_that_is_not_an_address_is_rejected() -> None:
    session = FakeSession()

    with pytest.raises(StorageRejectedError):
        await make_repository(session).add(BATCH_ID, BILLING, "not-an-ip", [make_log()])

    assert session.calls == []


async def test_the_errors_of_the_database_are_translated() -> None:
    session = FakeSession(error=OperationalError("insert", {}, Exception("down")))

    with pytest.raises(StorageUnavailableError):
        await make_repository(session).add(BATCH_ID, BILLING, None, [make_log()])


async def test_the_unit_of_work_commits_and_closes_the_session() -> None:
    session = FakeSession()

    async with SqlAlchemyUnitOfWork(lambda: session) as unit_of_work:  # type: ignore[arg-type, return-value]
        await unit_of_work.commit()

    assert session.committed
    assert session.closed


async def test_the_unit_of_work_closes_the_session_without_a_commit() -> None:
    session = FakeSession()

    async with SqlAlchemyUnitOfWork(lambda: session):  # type: ignore[arg-type, return-value]
        pass

    assert not session.committed
    assert session.closed


async def test_a_failure_to_commit_is_translated() -> None:
    session = FakeSession(error=IntegrityError("insert", {}, Exception("duplicate")))

    with pytest.raises(StorageRejectedError):
        async with SqlAlchemyUnitOfWork(lambda: session) as unit_of_work:  # type: ignore[arg-type, return-value]
            await unit_of_work.commit()
