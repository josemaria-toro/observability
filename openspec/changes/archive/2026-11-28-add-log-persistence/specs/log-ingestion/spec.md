# Spec Delta

## ADDED Requirements

### Requirement: Broker accounts of the ingestion API
The system SHALL declare the topology of the broker at startup with the provisioning account, and SHALL publish the logs with the execution account, which needs no permission to create queues or exchanges.

#### Scenario: Execution account without permission to create
- **GIVEN** an execution account that can only publish to the exchange and a provisioning account that can create queues
- **WHEN** the ingestion API starts and receives a batch of valid logs
- **THEN** the call finishes with the status `OK` and the message reaches the queue

#### Scenario: The provisioning account cannot be used
- **GIVEN** a provisioning account whose credentials are wrong
- **WHEN** the ingestion API starts
- **THEN** it does not start and reports that it could not declare the topology
