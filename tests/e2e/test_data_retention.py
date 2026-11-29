"""End-to-end test: the command of the retention, started as a process against a real database."""

import asyncio
import os
import sys
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from conftest import MIGRATOR, RETENTION, ROOT, Database
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from support import seed

from observability.adapters.outbound.persistence.database_engine import create_database_engine

pytestmark = pytest.mark.e2e


@pytest.fixture
async def migrator(database: Database) -> AsyncIterator[AsyncEngine]:
    """An engine of the migration account, which seeds, reads and empties the tables first."""
    engine = create_database_engine(database.url(MIGRATOR), pool_size=2)
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE logs, log_batches"))
    yield engine
    await engine.dispose()


async def retention_command(url: str) -> tuple[int, str]:
    """Run `observability-retention` as a process with only its own settings, and no broker."""
    environment = {key: value for key, value in os.environ.items() if not key.startswith("APP_")}
    environment["APP_DATABASE_RETENTION_URL"] = url
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "observability.retention_bootstrap",
        cwd=ROOT,
        env=environment,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    output, _ = await asyncio.wait_for(process.communicate(), timeout=60)
    assert process.returncode is not None
    return process.returncode, output.decode()


async def count(engine: AsyncEngine, table: str) -> int:
    async with engine.connect() as connection:
        sql = text(f"SELECT count(*) FROM {table}")  # noqa: S608 - the table is a literal of the test
        return int((await connection.execute(sql)).scalar_one())


async def test_the_command_deletes_what_exceeded_the_retention_and_can_be_repeated(
    migrator: AsyncEngine, database: Database
) -> None:
    now = datetime.now(UTC)
    await seed(migrator, now - timedelta(days=100), logs=3, moment=now)
    await seed(migrator, now - timedelta(days=91), logs=2, moment=now)
    await seed(migrator, now - timedelta(days=10), logs=4, moment=now)

    first, report = await retention_command(database.url(RETENTION))

    assert first == 0, report
    assert "Retention run finished" in report
    assert (await count(migrator, "logs"), await count(migrator, "log_batches")) == (4, 1)
    second, _ = await retention_command(database.url(RETENTION))
    assert second == 0
    assert (await count(migrator, "logs"), await count(migrator, "log_batches")) == (4, 1)


async def test_the_command_fails_when_the_database_cannot_be_reached() -> None:
    returncode, output = await retention_command(
        "postgresql+asyncpg://retention:retention-test-only@127.0.0.1:1/observability"
    )

    assert returncode == 1
    assert "The retention failed: The storage is not available" in output
    assert "retention-test-only" not in output
