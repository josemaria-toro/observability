"""Unit tests of the names that an entity derives for its queues and its routing keys."""

import pytest

from observability.adapters.common.messaging.entities import ENTITIES, LOGS
from observability.adapters.common.messaging.entity_topology import EntityTopology


def test_the_names_of_the_logs_are_the_ones_that_were_always_used() -> None:
    assert LOGS.queue_name == "persist-logs"
    assert LOGS.routing_key == "logs.received"
    assert LOGS.message_type == "logs.received"
    assert LOGS.dead_letter_queue_name == "persist-logs-dlq"
    assert LOGS.dead_letter_routing_key == "logs.dead"
    assert LOGS.retry_queue_name(10) == "persist-logs-retry-10s"
    assert LOGS.retry_routing_key(10) == "logs.retry.10s"


def test_another_entity_gets_its_own_names() -> None:
    topology = EntityTopology("http-requests")

    assert topology.queue_name == "persist-http-requests"
    assert topology.routing_key == "http-requests.received"
    assert topology.dead_letter_queue_name == "persist-http-requests-dlq"
    assert topology.dead_letter_routing_key == "http-requests.dead"
    assert topology.retry_queue_name(60) == "persist-http-requests-retry-60s"
    assert topology.retry_routing_key(60) == "http-requests.retry.60s"


def test_two_entities_never_share_a_name() -> None:
    first, second = LOGS, EntityTopology("errors")

    names = lambda topology: {  # noqa: E731 - a short helper of the test
        topology.queue_name,
        topology.routing_key,
        topology.dead_letter_queue_name,
        topology.dead_letter_routing_key,
        topology.retry_queue_name(10),
        topology.retry_routing_key(10),
    }

    assert names(first).isdisjoint(names(second))


@pytest.mark.parametrize(
    "name", ["", "Logs", "http_requests", "-logs", "logs-", "two--dashes", "1logs"]
)
def test_a_name_that_is_not_in_kebab_case_is_refused(name: str) -> None:
    with pytest.raises(ValueError, match="kebab-case"):
        EntityTopology(name)


def test_the_entities_of_the_platform_have_different_names() -> None:
    names = [topology.name for topology in ENTITIES]

    assert len(names) == len(set(names))
