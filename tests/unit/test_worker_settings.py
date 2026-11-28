"""Unit tests of the configuration of the worker (requirement: configurable retry delays)."""

import pytest
from pydantic import ValidationError

from observability.migration_settings import MigrationSettings
from observability.worker_settings import WorkerSettings

DELAY_NAMES = (
    "RABBITMQ_URL",
    "RABBITMQ_PROVISIONING_URL",
    "DATABASE_URL",
    "PERSISTENCE_PREFETCH_COUNT",
    "PERSISTENCE_RETRY_DELAYS_SECONDS",
    "DATABASE_MIGRATION_URL",
)


@pytest.fixture(autouse=True)
def _environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in DELAY_NAMES:
        monkeypatch.delenv(f"APP_{name}", raising=False)
    monkeypatch.setenv("APP_RABBITMQ_URL", "amqp://localhost:5672/observability")
    monkeypatch.setenv("APP_RABBITMQ_PROVISIONING_URL", "amqp://localhost:5672/observability")
    monkeypatch.setenv("APP_DATABASE_URL", "postgresql+asyncpg://localhost:5432/observability")


def load() -> WorkerSettings:
    return WorkerSettings(_env_file=None)


def test_default_retry_delays() -> None:
    assert load().persistence_retry_delays_seconds == [10, 60, 600]


def test_retry_delays_are_read_from_a_list_separated_by_commas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_PERSISTENCE_RETRY_DELAYS_SECONDS", "5, 30")

    assert load().persistence_retry_delays_seconds == [5, 30]


@pytest.mark.parametrize("value", ["10,0", "10,-5", "ten", "", "10,,60"])
def test_invalid_retry_delays(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("APP_PERSISTENCE_RETRY_DELAYS_SECONDS", value)

    with pytest.raises(ValidationError, match="retry_delays"):
        load()


def test_the_prefetch_has_a_default_and_a_minimum(monkeypatch: pytest.MonkeyPatch) -> None:
    assert load().persistence_prefetch_count == 10

    monkeypatch.setenv("APP_PERSISTENCE_PREFETCH_COUNT", "0")
    with pytest.raises(ValidationError, match="persistence_prefetch_count"):
        load()


def test_the_database_url_is_required_and_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    assert "localhost" not in repr(load())

    monkeypatch.delenv("APP_DATABASE_URL")
    with pytest.raises(ValidationError, match="database_url"):
        load()


def test_the_migration_url_is_optional() -> None:
    assert MigrationSettings(_env_file=None).database_migration_url is None
