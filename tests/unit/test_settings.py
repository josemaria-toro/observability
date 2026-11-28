"""Unit tests of the configuration (requirement: valid configuration of the limits)."""

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from observability.migration_settings import MigrationSettings
from observability.settings import Settings
from observability.worker_settings import WorkerSettings

EXAMPLE_FILE = Path(__file__).parents[2] / ".env.example"
SETTINGS_CLASSES = (Settings, WorkerSettings, MigrationSettings)


@pytest.fixture(autouse=True)
def _clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for settings_class in SETTINGS_CLASSES:
        for name in settings_class.model_fields:
            monkeypatch.delenv(f"APP_{name.upper()}", raising=False)
    monkeypatch.setenv("APP_RABBITMQ_URL", "amqp://localhost:5672/observability")
    monkeypatch.setenv("APP_RABBITMQ_PROVISIONING_URL", "amqp://localhost:5672/observability")


def load() -> Settings:
    return Settings(_env_file=None)


def test_maximum_of_logs_above_the_range(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_INGESTION_MAX_LOGS_PER_BATCH", "101")

    with pytest.raises(ValidationError, match="ingestion_max_logs_per_batch"):
        load()


def test_maximum_of_logs_below_the_range(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_INGESTION_MAX_LOGS_PER_BATCH", "0")

    with pytest.raises(ValidationError, match="ingestion_max_logs_per_batch"):
        load()


def test_defaults_of_the_ingestion_limits() -> None:
    settings = load()

    assert settings.ingestion_listen_address == "[::]:50051"
    assert settings.ingestion_max_logs_per_batch == 100
    assert settings.ingestion_max_log_bytes == 16384
    assert settings.ingestion_max_request_bytes == 2097152
    assert settings.ingestion_behind_proxy is False
    assert settings.ingestion_client_ip_header == "x-forwarded-for"
    assert settings.ingestion_publish_timeout_seconds == 5
    assert settings.ingestion_record_discarded_logs is False


def test_proxy_mode_without_trusted_proxies_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_INGESTION_BEHIND_PROXY", "true")

    with pytest.raises(ValidationError, match="TRUSTED_PROXIES"):
        load()


def test_proxy_mode_with_trusted_proxies_is_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_INGESTION_BEHIND_PROXY", "true")
    monkeypatch.setenv("APP_INGESTION_TRUSTED_PROXIES", "1")

    assert load().ingestion_trusted_proxies == 1


def test_the_url_of_the_broker_is_not_shown_in_the_representation() -> None:
    assert "localhost" not in repr(load())


def test_every_field_of_every_settings_class_is_documented_in_the_example_file() -> None:
    documented = set(
        re.findall(r"(?m)^\s*#?\s*([A-Z][A-Z0-9_]*)\s*=", EXAMPLE_FILE.read_text(encoding="utf-8"))
    )

    expected = {
        f"APP_{name.upper()}"
        for settings_class in SETTINGS_CLASSES
        for name in settings_class.model_fields
    }

    assert expected <= documented
