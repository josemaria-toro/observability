"""Unit tests of the start of the two processes when the configuration is wrong."""

import pytest

from observability import bootstrap, worker_bootstrap

NAMES = (
    "RABBITMQ_URL",
    "RABBITMQ_PROVISIONING_URL",
    "DATABASE_URL",
    "PERSISTENCE_RETRY_DELAYS_SECONDS",
)


@pytest.fixture(autouse=True)
def _environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in NAMES:
        monkeypatch.delenv(f"APP_{name}", raising=False)
    monkeypatch.chdir("/")


def test_the_worker_names_the_missing_variables_and_stops() -> None:
    with pytest.raises(SystemExit) as stop:
        worker_bootstrap.main()

    message = str(stop.value)
    assert "APP_DATABASE_URL" in message
    assert "APP_RABBITMQ_URL" in message
    assert "APP_RABBITMQ_PROVISIONING_URL" in message


def test_the_api_names_the_missing_variables_and_stops() -> None:
    with pytest.raises(SystemExit) as stop:
        bootstrap.main()

    assert "APP_RABBITMQ_URL" in str(stop.value)
    assert "APP_DATABASE_URL" not in str(stop.value)


def test_the_message_never_shows_a_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_RABBITMQ_URL", "amqp://user:very-secret@broker/observability")
    monkeypatch.setenv("APP_PERSISTENCE_RETRY_DELAYS_SECONDS", "10,0")

    with pytest.raises(SystemExit) as stop:
        worker_bootstrap.main()

    assert "very-secret" not in str(stop.value)
    assert "APP_PERSISTENCE_RETRY_DELAYS_SECONDS" in str(stop.value)
