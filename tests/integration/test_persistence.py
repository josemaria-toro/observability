"""Integration tests of the storage on a real PostgreSQL, with the roles of the platform."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import UUID

import pytest
from conftest import DATABASE_NAME, MIGRATOR, UNGRANTED, WORKER, Database, run_alembic
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from support import BILLING, SPAN_ID, TRACE_ID, make_log

from observability.adapters.outbound.persistence.database_engine import (
    create_database_engine,
    create_session_factory,
)
from observability.adapters.outbound.persistence.sql_alchemy_unit_of_work import (
    SqlAlchemyUnitOfWork,
)
from observability.application.commands.persist_logs.persist_logs_command import (
    PersistLogsCommand,
)
from observability.application.commands.persist_logs.persist_logs_use_case import (
    PersistLogsUseCase,
)
from observability.application.errors.storage_rejected_error import StorageRejectedError
from observability.domain.enums.log_level import LogLevel
from observability.domain.value_objects.log_entry_value_object import LogEntryValueObject
from observability.domain.value_objects.trace_context_value_object import TraceContextValueObject

pytestmark = pytest.mark.integration

BATCH_ID = UUID("3f2b8c1e-9d4a-4e6b-8a57-1c2d3e4f5a6b")


@pytest.fixture
async def migrator(database: Database) -> AsyncIterator[AsyncEngine]:
    """An engine of the migration account, which owns the tables: it reads and cleans them."""
    engine = create_database_engine(database.url(MIGRATOR), pool_size=2)
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE logs, log_batches"))
    yield engine
    await engine.dispose()


@pytest.fixture
async def worker(database: Database) -> AsyncIterator[AsyncEngine]:
    """An engine of the execution account, the one that the worker uses."""
    engine = create_database_engine(database.url(WORKER), pool_size=2)
    yield engine
    await engine.dispose()


def use_case(engine: AsyncEngine) -> PersistLogsUseCase:
    return PersistLogsUseCase(lambda: SqlAlchemyUnitOfWork(create_session_factory(engine)))


def command(
    logs: list[LogEntryValueObject], origin_ip: str | None = "198.51.100.20"
) -> PersistLogsCommand:
    return PersistLogsCommand(batch_id=BATCH_ID, context=BILLING, origin_ip=origin_ip, logs=logs)


async def scalar(engine: AsyncEngine, sql: str) -> object:
    async with engine.connect() as connection:
        return (await connection.execute(text(sql))).scalar_one()


async def test_migrations_with_their_own_account(migrator: AsyncEngine, database: Database) -> None:
    owners = await scalar(
        migrator,
        "SELECT string_agg(DISTINCT tableowner, ',') FROM pg_tables "
        "WHERE tablename IN ('logs', 'log_batches')",
    )
    ungranted = create_database_engine(database.url(UNGRANTED), pool_size=1)
    try:
        with pytest.raises(DBAPIError, match="permission denied"):
            async with ungranted.begin() as connection:
                await connection.execute(text("SELECT count(*) FROM logs"))
    finally:
        await ungranted.dispose()

    assert owners == MIGRATOR.user


async def test_grants_applied(migrator: AsyncEngine, worker: AsyncEngine) -> None:
    await use_case(worker).handle(command([make_log()]))

    assert await scalar(migrator, "SELECT count(*) FROM logs") == 1
    for statement in (
        "SELECT count(*) FROM logs",
        "UPDATE logs SET message = 'changed'",
        "DELETE FROM logs",
        "SELECT count(*) FROM log_batches",
        "DELETE FROM log_batches",
    ):
        with pytest.raises(DBAPIError, match="permission denied"):
            async with worker.begin() as connection:
                await connection.execute(text(statement))


async def test_log_stored_with_its_context(migrator: AsyncEngine, worker: AsyncEngine) -> None:
    await use_case(worker).handle(command([make_log()]))

    async with migrator.connect() as connection:
        row = (await connection.execute(text("SELECT * FROM logs"))).mappings().one()
    assert (row["application"], row["environment"], row["version"], row["host"]) == (
        "billing",
        "prod",
        "1.4.0",
        "node-1",
    )
    assert (row["level"], row["message"]) == ("WARN", "payment delayed")
    assert (row["trace_id"], row["span_id"], row["parent_span_id"]) == (TRACE_ID, SPAN_ID, None)
    assert row["attributes"] == {"orderId": "1234"}
    assert str(row["origin_ip"]) == "198.51.100.20"
    assert row["batch_id"] == BATCH_ID


async def test_log_without_trace_identifiers_or_origin_ip(
    migrator: AsyncEngine, worker: AsyncEngine
) -> None:
    log = LogEntryValueObject.create(
        timestamp=datetime(2026, 11, 28, 10, 0, tzinfo=UTC),
        level="INFO",
        message="plain",
        trace_id=None,
        span_id=None,
        parent_span_id=None,
        attributes={},
    )

    await use_case(worker).handle(command([log], origin_ip=None))

    async with migrator.connect() as connection:
        row = (await connection.execute(text("SELECT * FROM logs"))).mappings().one()
    assert row["origin_ip"] is None
    assert (row["trace_id"], row["span_id"], row["parent_span_id"]) == (None, None, None)


async def test_batch_record_of_a_message(migrator: AsyncEngine, worker: AsyncEngine) -> None:
    await use_case(worker).handle(command([make_log(), make_log(), make_log()]))

    async with migrator.connect() as connection:
        row = (await connection.execute(text("SELECT * FROM log_batches"))).mappings().one()
    assert (row["id"], row["total_logs"]) == (BATCH_ID, 3)
    assert await scalar(migrator, "SELECT count(*) FROM logs") == 3


async def test_instant_stored_in_utc(
    migrator: AsyncEngine, worker: AsyncEngine, database: Database
) -> None:
    # The server is set to another time zone. The worker overrides it in its session, so the
    # dates are written as instants, and any reader gets the same one whatever the server uses.
    async with migrator.begin() as connection:
        await connection.execute(
            text(f"ALTER DATABASE {DATABASE_NAME} SET timezone TO 'Europe/Madrid'")
        )
    plain_reader = create_async_engine(database.url(MIGRATOR))
    try:
        await use_case(worker).handle(command([make_log()]))

        async with plain_reader.connect() as connection:
            server_zone = (await connection.execute(text("SHOW timezone"))).scalar_one()
            stored = (await connection.execute(text("SELECT timestamp FROM logs"))).scalar_one()
            in_utc = (
                await connection.execute(
                    text(
                        "SELECT to_char(timestamp AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS') "
                        "FROM logs"
                    )
                )
            ).scalar_one()
    finally:
        await plain_reader.dispose()
        async with migrator.begin() as connection:
            await connection.execute(text(f"ALTER DATABASE {DATABASE_NAME} RESET timezone"))
    assert server_zone == "Europe/Madrid"
    assert stored == datetime(2026, 11, 28, 10, 0, tzinfo=UTC)
    assert in_utc == "2026-11-28 10:00:00"
    assert await scalar(worker, "SHOW timezone") == "UTC"


async def test_audit_data_of_a_stored_log(migrator: AsyncEngine, worker: AsyncEngine) -> None:
    before = datetime.now(UTC)
    await use_case(worker).handle(command([make_log(), make_log()]))

    async with migrator.connect() as connection:
        rows = (await connection.execute(text("SELECT id, created_at, updated_at FROM logs"))).all()
        batch = (await connection.execute(text("SELECT created_at FROM log_batches"))).scalar_one()
    assert len({row.id for row in rows}) == 2
    assert all(row.id.version == 7 for row in rows)
    assert all(row.created_at >= before and row.updated_at == row.created_at for row in rows)
    assert batch >= before


async def test_a_message_is_delivered_twice(migrator: AsyncEngine, worker: AsyncEngine) -> None:
    first = await use_case(worker).handle(command([make_log(), make_log()]))
    second = await use_case(worker).handle(command([make_log(), make_log()]))

    assert (first.stored, second.stored) == (True, False)
    assert await scalar(migrator, "SELECT count(*) FROM log_batches") == 1
    assert await scalar(migrator, "SELECT count(*) FROM logs") == 2


async def test_a_log_cannot_be_stored(migrator: AsyncEngine, worker: AsyncEngine) -> None:
    # PostgreSQL does not accept the character NUL in a text. `create` removes it, so the log is
    # built with the constructor, which is how data that the domain did not check would arrive.
    rejected = LogEntryValueObject(
        timestamp=datetime(2026, 11, 28, 10, 0, tzinfo=UTC),
        level=LogLevel.INFO,
        message="has a \x00 inside",
        trace_context=TraceContextValueObject.create(None, None, None),
        attributes={},
    )

    with pytest.raises(StorageRejectedError):
        await use_case(worker).handle(command([make_log(), rejected, make_log()]))

    assert await scalar(migrator, "SELECT count(*) FROM log_batches") == 0
    assert await scalar(migrator, "SELECT count(*) FROM logs") == 0


async def test_the_indexes_of_the_first_migration(migrator: AsyncEngine) -> None:
    async with migrator.connect() as connection:
        names = (
            (
                await connection.execute(
                    text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")
                )
            )
            .scalars()
            .all()
        )

    assert {
        "pk_log_batches",
        "pk_logs",
        "ix_logs_application_environment_timestamp",
        "ix_logs_trace_id_timestamp",
    } <= set(names)


def test_alembic_check_finds_no_pending_change(database: Database) -> None:
    run_alembic(database.url(MIGRATOR), "check")
