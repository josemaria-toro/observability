"""Unit tests of the configuration of the retention (requirements: period and account)."""

import pytest
from pydantic import ValidationError

from observability.retention_settings import RetentionSettings

NAMES = ("DATABASE_RETENTION_URL", "RETENTION_DAYS", "RETENTION_BATCH_SIZE")


@pytest.fixture(autouse=True)
def _environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in NAMES:
        monkeypatch.delenv(f"APP_{name}", raising=False)
    monkeypatch.setenv("APP_DATABASE_RETENTION_URL", "postgresql+asyncpg://localhost/observability")


def load() -> RetentionSettings:
    return RetentionSettings(_env_file=None)


def test_retention_not_configured() -> None:
    settings = load()

    assert (settings.retention_days, settings.retention_batch_size) == (90, 5000)


def test_retention_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_RETENTION_DAYS", "30")
    monkeypatch.setenv("APP_RETENTION_BATCH_SIZE", "100")

    settings = load()

    assert (settings.retention_days, settings.retention_batch_size) == (30, 100)


@pytest.mark.parametrize("name", ["RETENTION_DAYS", "RETENTION_BATCH_SIZE"])
@pytest.mark.parametrize("value", ["0", "-1", "many"])
def test_retention_that_is_not_valid(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(f"APP_{name}", value)

    with pytest.raises(ValidationError, match=name.lower()):
        load()


def test_missing_connection_string(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_DATABASE_RETENTION_URL")

    with pytest.raises(ValidationError, match="database_retention_url"):
        load()


def test_the_connection_string_is_not_shown() -> None:
    assert "localhost" not in repr(load())
