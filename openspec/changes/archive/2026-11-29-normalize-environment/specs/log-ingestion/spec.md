## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Application data is not validated
The system SHALL accept a batch whose `application`, `environment`, `version` or `host` is empty, and SHALL NOT check that the application exists. The `application`, the `version` and the `host` are published as they are received, without their NUL characters. The environment follows its own rule.

#### Scenario: Batch without application data
- **GIVEN** a batch with empty `application`, `environment`, `version` and `host` and one valid log
- **WHEN** the application calls `IngestLogs`
- **THEN** the log is processed correctly and is published with an empty `application`, `version` and `host`, and with the environment `pro`

### Requirement: Content of the published message
The system SHALL publish each valid log with its fields, with the `application`, `environment`, `version` and `host` of its batch, and with the origin IP of the sender.

#### Scenario: Valid log published with its context
- **GIVEN** a batch from the application `billing` in the environment `pro` with one valid log
- **WHEN** the application calls `IngestLogs`
- **THEN** the published message contains the log, the application data of the batch and the origin IP
