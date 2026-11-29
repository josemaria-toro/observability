"""Integration tests of the retention on a real PostgreSQL, with the account that only deletes."""

from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Literal

import pytest
from conftest import MIGRATOR, RETENTION, Database
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine
from support import NOW, seed

from observability.adapters.outbound.persistence.database_engine import (
    create_database_engine,
    create_session_factory,
)
from observability.adapters.outbound.persistence.sql_alchemy_expired_data_repository import (
    SqlAlchemyExpiredDataRepository,
)
from observability.application.commands.delete_expired_data.delete_expired_data_command import (
    DeleteExpiredDataCommand,
)
from observability.application.commands.delete_expired_data.delete_expired_data_use_case import (
    DeleteExpiredDataUseCase,
)
from observability.application.results.delete_expired_data_result import DeleteExpiredDataResult

pytestmark = pytest.mark.integration

CUTOFF = NOW - timedelta(days=90)


@pytest.fixture
async def migrator(database: Database) -> AsyncIterator[AsyncEngine]:
    """An engine of the migration account, which owns the tables: it seeds, reads and cleans."""
    engine = create_database_engine(database.url(MIGRATOR), pool_size=2)
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE logs, log_batches"))
    yield engine
    await engine.dispose()


@pytest.fixture
async def retention(database: Database) -> AsyncIterator[AsyncEngine]:
    """An engine of the retention account, the one that the command uses."""
    engine = create_database_engine(database.url(RETENTION), pool_size=2)
    yield engine
    await engine.dispose()


async def count(engine: AsyncEngine, table: Literal["logs", "log_batches"]) -> int:
    async with engine.connect() as connection:
        sql = text(f"SELECT count(*) FROM {table}")  # noqa: S608 - the table is one of two literals
        return int((await connection.execute(sql)).scalar_one())


async def run(retention: AsyncEngine, batch_size: int = 100) -> DeleteExpiredDataResult:
    repository = SqlAlchemyExpiredDataRepository(create_session_factory(retention))
    return await DeleteExpiredDataUseCase(repository).handle(
        DeleteExpiredDataCommand(cutoff=CUTOFF, batch_size=batch_size)
    )


async def test_log_older_than_the_retention(migrator: AsyncEngine, retention: AsyncEngine) -> None:
    await seed(migrator, NOW - timedelta(days=91))

    await run(retention)

    assert await count(migrator, "logs") == 0


async def test_log_within_the_retention(migrator: AsyncEngine, retention: AsyncEngine) -> None:
    await seed(migrator, NOW - timedelta(days=89))

    await run(retention)

    assert await count(migrator, "logs") == 1


async def test_log_stored_exactly_at_the_end_of_the_retention(
    migrator: AsyncEngine, retention: AsyncEngine
) -> None:
    await seed(migrator, CUTOFF)

    await run(retention)

    assert (await count(migrator, "logs"), await count(migrator, "log_batches")) == (1, 1)


async def test_the_moment_of_the_log_does_not_count(
    migrator: AsyncEngine, retention: AsyncEngine
) -> None:
    await seed(migrator, NOW, moment=NOW - timedelta(days=200))

    await run(retention)

    assert await count(migrator, "logs") == 1


async def test_batch_older_than_the_retention(
    migrator: AsyncEngine, retention: AsyncEngine
) -> None:
    await seed(migrator, NOW - timedelta(days=91), logs=2)

    result = await run(retention)

    assert (result.deleted_logs, result.deleted_batches) == (2, 1)
    assert (await count(migrator, "logs"), await count(migrator, "log_batches")) == (0, 0)


async def test_batch_within_the_retention(migrator: AsyncEngine, retention: AsyncEngine) -> None:
    await seed(migrator, NOW - timedelta(days=10), logs=2)
    await seed(migrator, NOW - timedelta(days=120), logs=1)

    await run(retention)

    assert (await count(migrator, "logs"), await count(migrator, "log_batches")) == (2, 1)


async def test_more_data_than_one_batch(migrator: AsyncEngine, retention: AsyncEngine) -> None:
    for _ in range(3):
        await seed(migrator, NOW - timedelta(days=100), logs=4)

    result = await run(retention, batch_size=5)

    assert (result.deleted_logs, result.deleted_batches) == (12, 3)


async def test_permissions_of_the_account(migrator: AsyncEngine, retention: AsyncEngine) -> None:
    await seed(migrator, NOW - timedelta(days=100))

    result = await run(retention)

    assert (result.deleted_logs, result.deleted_batches) == (1, 1)
    await seed(migrator, NOW - timedelta(days=100))
    for statement in (
        "INSERT INTO log_batches (id, total_logs, created_at, updated_at) "
        "VALUES (gen_random_uuid(), 1, now(), now())",
        "UPDATE logs SET created_at = now()",
        "SELECT message FROM logs",
        "SELECT attributes FROM logs",
        "SELECT origin_ip FROM logs",
        "SELECT total_logs FROM log_batches",
    ):
        with pytest.raises(DBAPIError, match="permission denied"):
            async with retention.begin() as connection:
                await connection.execute(text(statement))


async def test_search_of_the_oldest_data(migrator: AsyncEngine) -> None:
    searches = {
        "ix_logs_created_at": "SELECT id, created_at FROM logs WHERE created_at < :cutoff "
        "ORDER BY created_at LIMIT 10",
        "ix_log_batches_created_at": "SELECT id FROM log_batches WHERE created_at < :cutoff "
        "ORDER BY created_at LIMIT 10",
    }
    for index, search in searches.items():
        async with migrator.begin() as connection:
            # With a few rows the planner prefers reading the table: this checks that it can use
            # the index, which is what matters when the table is big.
            await connection.execute(text("SET LOCAL enable_seqscan = off"))
            plan = (
                (await connection.execute(text(f"EXPLAIN {search}"), {"cutoff": CUTOFF}))
                .scalars()
                .all()
            )
        assert index in "\n".join(plan)
