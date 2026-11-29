"""The entities that the platform ingests, with their topology in the broker."""

from observability.adapters.common.messaging.entity_topology import EntityTopology

LOGS = EntityTopology("logs")

# The ingestion API and the worker declare the topology of every entity of this tuple. Adding an
# entity is adding its value here, with its call in the server and its consumer in the worker.
ENTITIES = (LOGS,)
