## ADDED Requirements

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

## MODIFIED Requirements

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

### Requirement: Attributes of a log
A log MAY carry `attributes`, a set of text keys with text values. The system SHALL publish the `attributes` of a valid log unchanged, except for the removal of the NUL characters.

#### Scenario: Log with attributes
- **GIVEN** a valid log with the attribute `orderId` set to `1234`
- **WHEN** the batch that contains it is ingested
- **THEN** the published log keeps the attribute `orderId` with the value `1234`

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
