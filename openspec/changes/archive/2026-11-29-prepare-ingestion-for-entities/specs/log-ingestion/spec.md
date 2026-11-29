## MODIFIED Requirements

### Requirement: Batch ingestion through gRPC
The system SHALL expose the method `IngestLogs` of the service `LogIngestionService`, in the gRPC package `observability.ingestion.v1`. A request carries one batch: the data of the sender in a message `Sender`, with the fields `application`, `environment`, `version` and `host`, shared by the whole batch, and a list of logs. The message `Sender` is the same for every entity that the platform ingests.

#### Scenario: Send a batch of valid logs
- **GIVEN** a batch with the sender and three valid logs
- **WHEN** the application calls `IngestLogs`
- **THEN** the call finishes with the status `OK`

#### Scenario: The sender travels in its own message
- **GIVEN** a batch whose `sender` has the application `billing`, the environment `uat`, the version `1.4.0` and the host `node-1`, and one valid log
- **WHEN** the application calls `IngestLogs`
- **THEN** the log is published with those four values

#### Scenario: Batch without sender
- **GIVEN** a batch that has no `sender` and one valid log
- **WHEN** the application calls `IngestLogs`
- **THEN** the log is processed correctly and is published with an empty application, version and host, and with the environment `pro`
