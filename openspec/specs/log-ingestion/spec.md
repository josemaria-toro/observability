# log-ingestion Specification

## Purpose

Let applications send batches of logs to the platform through a gRPC API, so that every valid log is validated
and handed over to the messaging broker for its later processing, without making the sender wait for it to be
stored.

## Requirements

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

### Requirement: Application data is not validated
The system SHALL accept a batch whose `application`, `environment`, `version` or `host` is empty, and SHALL NOT check that the application exists. The `application`, the `version` and the `host` are published as they are received, without their NUL characters. The environment follows its own rule.

#### Scenario: Batch without application data
- **GIVEN** a batch with empty `application`, `environment`, `version` and `host` and one valid log
- **WHEN** the application calls `IngestLogs`
- **THEN** the log is processed correctly and is published with an empty `application`, `version` and `host`, and with the environment `pro`

### Requirement: Required fields of a log
A log MUST have a `timestamp`, a `level` and a non-empty `message`. The `timestamp` MUST be a well-formed date and time in UTC, and the `level` MUST be one of `DEBUG`, `INFO`, `WARN`, `ERROR` and `CRITICAL`. The `message` MUST NOT be empty once its NUL characters are removed. A log that does not meet this is invalid.

#### Scenario: Log with an unknown level
- **GIVEN** a log whose `level` is `VERBOSE`
- **WHEN** the batch that contains it is ingested
- **THEN** the log is invalid and is not published

#### Scenario: Log without message
- **GIVEN** a log whose `message` is empty
- **WHEN** the batch that contains it is ingested
- **THEN** the log is invalid and is not published

#### Scenario: Log whose message is only NUL characters
- **GIVEN** a log whose `message` is made only of NUL characters
- **WHEN** the batch that contains it is ingested
- **THEN** the log is invalid and is not published

#### Scenario: Log with a timestamp in the future
- **GIVEN** a log with a well-formed `timestamp` that is later than the current time
- **WHEN** the batch that contains it is ingested
- **THEN** the log is valid and is published

### Requirement: Trace identifiers
A log MAY carry `traceId`, `spanId` and `parentSpanId`, following the W3C Trace Context format. A `traceId` MUST have 32 lowercase hexadecimal characters and a `spanId` or `parentSpanId` 16, and none of them can be made only of zeros. A `parentSpanId` MUST NOT be present without a `spanId`. A log that breaks this is invalid.

#### Scenario: Log with a malformed trace identifier
- **GIVEN** a log whose `traceId` has 31 hexadecimal characters
- **WHEN** the batch that contains it is ingested
- **THEN** the log is invalid and is not published

#### Scenario: Log with a parent span and no span
- **GIVEN** a log with a `parentSpanId` and no `spanId`
- **WHEN** the batch that contains it is ingested
- **THEN** the log is invalid and is not published

#### Scenario: Log without trace identifiers
- **GIVEN** a valid log with no `traceId`, `spanId` or `parentSpanId`
- **WHEN** the batch that contains it is ingested
- **THEN** the log is valid and is published

### Requirement: Attributes of a log
A log MAY carry `attributes`, a set of text keys with text values. The system SHALL publish the `attributes` of a valid log unchanged, except for the removal of the NUL characters.

#### Scenario: Log with attributes
- **GIVEN** a valid log with the attribute `orderId` set to `1234`
- **WHEN** the batch that contains it is ingested
- **THEN** the published log keeps the attribute `orderId` with the value `1234`

### Requirement: Invalid logs are ignored
The system SHALL ignore each invalid log of a batch without rejecting the batch, and SHALL process the valid logs of the same batch.

#### Scenario: Batch with valid and invalid logs
- **GIVEN** a batch of five logs in which two are invalid
- **WHEN** the application calls `IngestLogs`
- **THEN** the three valid logs are published and the call finishes with the status `OK`

#### Scenario: Batch with only invalid logs
- **GIVEN** a batch of two logs that are both invalid
- **WHEN** the application calls `IngestLogs`
- **THEN** nothing is published and the call finishes with the status `OK`

### Requirement: Counters in the response
The response of a successful call SHALL contain two numbers: the logs processed correctly and the logs that were not. It SHALL NOT contain any other detail about the logs that were not processed.

#### Scenario: Batch with valid and invalid logs
- **GIVEN** a batch of five logs in which two are invalid
- **WHEN** the application calls `IngestLogs`
- **THEN** the response reports three logs processed correctly and two logs not processed

#### Scenario: Batch with only valid logs
- **GIVEN** a batch of four valid logs
- **WHEN** the application calls `IngestLogs`
- **THEN** the response reports four logs processed correctly and zero logs not processed

### Requirement: Maximum logs per batch
The system SHALL reject a batch that has more logs than the configured maximum, with the status `RESOURCE_EXHAUSTED`, and SHALL publish none of its logs. The maximum is configurable between 1 and 100 and is 100 by default.

#### Scenario: Batch over the maximum
- **GIVEN** a maximum of 100 logs per batch
- **WHEN** an application sends a batch of 101 logs
- **THEN** the call finishes with the status `RESOURCE_EXHAUSTED` and no log is published

#### Scenario: Batch at the maximum
- **GIVEN** a maximum of 100 logs per batch
- **WHEN** an application sends a batch of 100 valid logs
- **THEN** the call finishes with the status `OK`

### Requirement: Maximum size of a log
The system SHALL treat a log larger than the configured maximum as invalid, measuring the log as it was received, before the NUL characters are removed. The maximum is configurable and is 16 KiB by default.

#### Scenario: Log over the maximum size
- **GIVEN** a maximum log size of 16 KiB
- **WHEN** a batch contains a valid log that takes 20 KiB
- **THEN** the log is invalid and is not published

#### Scenario: Log that is over the maximum only because of its NUL characters
- **GIVEN** a maximum log size of 16 KiB
- **WHEN** a batch contains a log that takes 20 KiB as it was received and less than 16 KiB once its NUL characters are removed
- **THEN** the log is invalid and is not published

### Requirement: Maximum size of a batch
The system SHALL reject a request larger than the configured maximum size, with the status `RESOURCE_EXHAUSTED`, and SHALL publish none of its logs. The maximum is configurable and is 2 MiB by default.

#### Scenario: Request over the maximum size
- **GIVEN** a maximum request size of 2 MiB
- **WHEN** an application sends a request of 3 MiB
- **THEN** the call finishes with the status `RESOURCE_EXHAUSTED` and no log is published

### Requirement: Empty or unreadable batch
The system SHALL reject, with the status `INVALID_ARGUMENT`, a request that has no logs or that cannot be read as a batch of logs.

#### Scenario: Batch without logs
- **GIVEN** a batch with no logs
- **WHEN** the application calls `IngestLogs`
- **THEN** the call finishes with the status `INVALID_ARGUMENT`

### Requirement: Confirmed publication
The system SHALL finish a call with the status `OK` only after the messaging broker has confirmed the publication of every valid log of the batch. If the broker does not confirm it, the system SHALL finish the call with the status `UNAVAILABLE`.

#### Scenario: The broker is not available
- **GIVEN** a messaging broker that does not confirm the publication
- **WHEN** an application sends a batch of valid logs
- **THEN** the call finishes with the status `UNAVAILABLE`

### Requirement: Content of the published message
The system SHALL publish each valid log with its fields, with the `application`, `environment`, `version` and `host` of its batch, and with the origin IP of the sender.

#### Scenario: Valid log published with its context
- **GIVEN** a batch from the application `billing` in the environment `pro` with one valid log
- **WHEN** the application calls `IngestLogs`
- **THEN** the published message contains the log, the application data of the batch and the origin IP

### Requirement: Origin IP without a proxy
The system SHALL take the origin IP from the address of the connection when the platform is configured to run without a proxy, and SHALL ignore any value for the origin IP that the sender provides.

#### Scenario: Request that claims another IP
- **GIVEN** a platform configured without a proxy
- **WHEN** a client at `198.51.100.20` sends a batch with the header `X-Forwarded-For: 203.0.113.7`
- **THEN** the published origin IP is `198.51.100.20`

### Requirement: Origin IP behind a proxy
The system SHALL take the origin IP from the configured request header when the platform is configured to run behind a proxy. The header name defaults to `X-Forwarded-For`. The number of trusted proxies is configurable, and the origin IP is the entry of the header at that position counted from the right.

#### Scenario: Request through one trusted proxy
- **GIVEN** a platform behind a proxy, with one trusted proxy
- **WHEN** a request arrives with the header `X-Forwarded-For: 203.0.113.7`
- **THEN** the published origin IP is `203.0.113.7`

#### Scenario: Request through two trusted proxies
- **GIVEN** a platform behind a proxy, with two trusted proxies
- **WHEN** a request arrives with the header `X-Forwarded-For: 203.0.113.7, 10.0.0.2`
- **THEN** the published origin IP is `203.0.113.7`

### Requirement: Origin IP when the header is unusable
The system SHALL take the origin IP from the address of the connection when the platform is configured to run behind a proxy and the configured header is missing, has fewer entries than trusted proxies, or does not hold a valid address.

#### Scenario: Header with fewer entries than trusted proxies
- **GIVEN** a platform behind a proxy, with two trusted proxies
- **WHEN** a request from `10.0.0.2` arrives with the header `X-Forwarded-For: 203.0.113.7`
- **THEN** the published origin IP is `10.0.0.2`

#### Scenario: Missing header behind a proxy
- **GIVEN** a platform behind a proxy
- **WHEN** a request from `10.0.0.2` arrives without the configured header
- **THEN** the published origin IP is `10.0.0.2`

### Requirement: Registration of discarded logs
The system SHALL, only when the registration is enabled, record how many logs of a batch were discarded and the reason for each one. The registration is configurable, and the counters of the response do not depend on it.

#### Scenario: Registration enabled
- **GIVEN** the registration of discarded logs enabled
- **WHEN** a batch is ingested with one log that has an unknown level
- **THEN** the system records one discarded log with the reason "invalid level"

#### Scenario: Registration disabled
- **GIVEN** the registration of discarded logs disabled
- **WHEN** a batch is ingested with one log that has an unknown level
- **THEN** the system records nothing about the discarded log and the response still reports one log not processed

### Requirement: Valid configuration of the limits
The system SHALL refuse to start when the configured maximum of logs per batch is outside the range from 1 to 100.

#### Scenario: Maximum of logs above the range
- **GIVEN** a configured maximum of 101 logs per batch
- **WHEN** the system starts
- **THEN** it does not start and reports that the value is out of range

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

### Requirement: NUL characters are removed from the texts of a batch
The system SHALL remove the character NUL (`\u0000`) from the `message` of every log, from the keys and the values of its `attributes`, and from the `application`, `environment`, `version` and `host` of the batch, before it publishes them. A log that is cleaned this way SHALL be processed like any other valid log, and the response SHALL NOT tell that it was changed.

#### Scenario: Message with a NUL character
- **GIVEN** a log whose `message` is `pay` followed by a NUL character and `ment late`
- **WHEN** the batch that contains it is ingested
- **THEN** the log is published with the message `payment late` and is counted as processed

#### Scenario: Attribute with a NUL character in its value
- **GIVEN** a valid log with the attribute `orderId` set to `12` followed by a NUL character and `34`
- **WHEN** the batch that contains it is ingested
- **THEN** the published log keeps the attribute `orderId` with the value `1234`

#### Scenario: Attribute with a NUL character in its key
- **GIVEN** a valid log with an attribute whose key is `order` followed by a NUL character and `Id`
- **WHEN** the batch that contains it is ingested
- **THEN** the published log has the attribute `orderId` with the value that the attribute had

#### Scenario: Application data with a NUL character
- **GIVEN** a batch whose `application` is `bill` followed by a NUL character and `ing`, and one valid log
- **WHEN** the application calls `IngestLogs`
- **THEN** the log is published with the application `billing`

#### Scenario: Text without NUL characters
- **GIVEN** a valid log whose texts hold no NUL character
- **WHEN** the batch that contains it is ingested
- **THEN** the published log has exactly the same texts

### Requirement: Attributes that join once cleaned make the log invalid
The system SHALL treat as invalid a log that has two attributes whose keys are the same once the NUL characters are removed. The reason of the discard SHALL be `conflicting_attributes`.

#### Scenario: Two keys that differ only by a NUL character
- **GIVEN** a log with the attributes `order` and `order` followed by a NUL character
- **WHEN** the batch that contains it is ingested
- **THEN** the log is invalid and is not published

#### Scenario: Registration of the discard
- **GIVEN** the registration of discarded logs enabled
- **WHEN** a batch is ingested with one log whose attribute keys join once cleaned
- **THEN** the system records one discarded log with the reason "conflicting attributes"

### Requirement: The environment is one of a closed set
The system SHALL publish every batch with an environment that is one of `dev`, `int`, `uat` and `pro`. It SHALL read the environment that the sender provides after removing its NUL characters and the spaces at both ends, and comparing it without distinguishing upper and lower case, and SHALL use the matching value in lower case. When the environment is empty, or is none of the four, the system SHALL use `pro`. The response SHALL NOT tell that the environment was replaced.

#### Scenario: Environment that is one of the four
- **GIVEN** a batch whose `environment` is `uat` and one valid log
- **WHEN** the application calls `IngestLogs`
- **THEN** the log is published with the environment `uat`

#### Scenario: Environment with other case and spaces
- **GIVEN** a batch whose `environment` is ` Dev ` and one valid log
- **WHEN** the application calls `IngestLogs`
- **THEN** the log is published with the environment `dev`

#### Scenario: Environment with a NUL character
- **GIVEN** a batch whose `environment` is `u` followed by a NUL character and `at`, and one valid log
- **WHEN** the application calls `IngestLogs`
- **THEN** the log is published with the environment `uat`

#### Scenario: Empty environment
- **GIVEN** a batch whose `environment` is empty and one valid log
- **WHEN** the application calls `IngestLogs`
- **THEN** the log is published with the environment `pro` and is counted as processed

#### Scenario: Environment that is not one of the four
- **GIVEN** a batch whose `environment` is `staging` and one valid log
- **WHEN** the application calls `IngestLogs`
- **THEN** the log is published with the environment `pro` and is counted as processed

#### Scenario: Environment that only differs in the name
- **GIVEN** a batch whose `environment` is `production` and one valid log
- **WHEN** the application calls `IngestLogs`
- **THEN** the log is published with the environment `pro`
