# log-persistence Specification

## Purpose

Store in the database the logs that the ingestion API publishes to the broker, once and without loss, so that they can be queried later, and keep the accounts that migrate, provision and run the platform separate.

## Requirements

### Requirement: Storage of the received logs
The system SHALL consume the messages that the ingestion API publishes to the queue `persist-logs` and store every log of each message.

#### Scenario: Store the logs of a message
- **GIVEN** a message with three logs in the queue `persist-logs`
- **WHEN** the worker processes the message
- **THEN** the three logs are stored

### Requirement: Data stored for each log
The system SHALL store, for each log, its moment, level, message, trace identifiers and attributes, the application, environment, version and host of its message, and the origin IP of its message.

#### Scenario: Log stored with its context
- **GIVEN** a message from the application `billing` in the environment `prod` with one log that has a trace identifier and the attribute `orderId`
- **WHEN** the worker processes the message
- **THEN** the stored log has its level, message, trace identifier, attribute, application, environment, version, host and origin IP

#### Scenario: Log without trace identifiers or origin IP
- **GIVEN** a message with one log that has no trace identifiers and a message with no origin IP
- **WHEN** the worker processes the message
- **THEN** the stored log has no trace identifiers and no origin IP

### Requirement: Batch record of a message
The system SHALL store one batch record for each message, identified by the `messageId` of the message and holding the number of logs of the message.

#### Scenario: Batch record of a message
- **GIVEN** a message with the `messageId` `3f2b8c1e-9d4a-4e6b-8a57-1c2d3e4f5a6b` and three logs
- **WHEN** the worker processes the message
- **THEN** a batch record with that identifier and a total of three logs is stored, and each stored log refers to it

### Requirement: Dates in UTC
The system SHALL store every date in UTC, whatever the time zone of the database server or of the connection that reads it.

#### Scenario: Instant stored in UTC
- **GIVEN** a log at `10:00:00Z` and a database server whose time zone is `Europe/Madrid`
- **WHEN** the worker stores the log and the log is read back
- **THEN** the instant read is `10:00:00` UTC

### Requirement: Audit data of every record
The system SHALL give every stored record its own unique identifier, a creation moment and an update moment.

#### Scenario: Audit data of a stored log
- **GIVEN** a stored log
- **WHEN** the log is read
- **THEN** it has an identifier that no other record has, and a creation moment and an update moment in UTC

### Requirement: Atomic storage of a message
The system SHALL store the batch record and all the logs of a message together, or none of them.

#### Scenario: A log cannot be stored
- **GIVEN** a message with three logs, one of which the database rejects
- **WHEN** the worker processes the message
- **THEN** neither the batch record nor any of the three logs is stored

### Requirement: Acknowledgment after the storage
The system SHALL NOT acknowledge a message to the broker until its storage is committed, or until the message has been handed over to a retry queue or to the dead-letter queue.

#### Scenario: The worker stops before the storage is committed
- **GIVEN** a message that the worker has received and not yet committed
- **WHEN** the worker stops
- **THEN** the message stays in the queue and is delivered again

### Requirement: Duplicate messages are ignored
The system SHALL ignore a message whose `messageId` is already stored: it stores nothing for it and acknowledges it.

#### Scenario: A message is delivered twice
- **GIVEN** a message that was already stored
- **WHEN** the broker delivers it again
- **THEN** the batch record and the logs are stored only once, and the second delivery is acknowledged

### Requirement: Unreadable messages go to the dead-letter queue
The system SHALL send to the dead-letter queue, without retrying, a message that cannot be read: it is not valid JSON, it lacks a `messageId` that is a UUID, it has an unsupported `schemaVersion`, or it carries an invalid log.

#### Scenario: Message that is not JSON
- **GIVEN** a message in the queue whose body is not JSON
- **WHEN** the worker processes it
- **THEN** the message is sent to the dead-letter queue and nothing is stored

#### Scenario: Message with an unsupported schema version
- **GIVEN** a message whose `schemaVersion` is `99`
- **WHEN** the worker processes it
- **THEN** the message is sent to the dead-letter queue and nothing is stored

#### Scenario: Message with an invalid log
- **GIVEN** a message with one log whose level is `VERBOSE`
- **WHEN** the worker processes it
- **THEN** the message is sent to the dead-letter queue and nothing is stored

### Requirement: Retry of transient failures
The system SHALL send a message that failed for a reason that can pass, such as an unavailable database, to the retry queue of the delay configured for that attempt, and the message SHALL return to `persist-logs` when the delay ends.

#### Scenario: The database is unavailable at the first attempt
- **GIVEN** a message and a database that is not available, with the delays 10, 60 and 600 seconds
- **WHEN** the worker processes the message
- **THEN** the message goes to the retry queue of 10 seconds and returns to `persist-logs` after that time

#### Scenario: The database is back when the message returns
- **GIVEN** a message that waited in a retry queue
- **WHEN** it returns to `persist-logs` and the database is available
- **THEN** its logs are stored

### Requirement: Dead-letter queue after the last attempt
The system SHALL send a message to the dead-letter queue when it fails again after the last configured delay.

#### Scenario: The last attempt fails
- **GIVEN** a message that has already used the three configured delays
- **WHEN** it fails again
- **THEN** the message is sent to the dead-letter queue

### Requirement: Permanent database errors are not retried
The system SHALL send to the dead-letter queue, without retrying, a message that the database rejects because of its data.

#### Scenario: The database rejects the data
- **GIVEN** a message with a log that the database rejects because of its data
- **WHEN** the worker processes it
- **THEN** the message is sent to the dead-letter queue at the first attempt

### Requirement: Configurable retry delays
The system SHALL read the retry delays, in seconds, from the configuration: the number of attempts is the number of delays, and the default is 10, 60 and 600. A list with no delays, or with a delay that is not a positive integer, SHALL prevent the start.

#### Scenario: Default retry delays
- **GIVEN** no configuration of the retry delays
- **WHEN** the worker starts
- **THEN** a message is retried three times, after 10, 60 and 600 seconds

#### Scenario: Invalid retry delays
- **GIVEN** the retry delays `10,0`
- **WHEN** the worker starts
- **THEN** it does not start and reports that the delays are invalid

### Requirement: Retry queues created at startup
The system SHALL create, when the worker starts, one retry queue for each configured delay, named `persist-logs-retry-<seconds>s`, and SHALL NOT remove the retry queues of delays that are no longer configured.

#### Scenario: A delay is changed
- **GIVEN** a platform that ran with the delays 10, 60 and 600 and now has 10, 30 and 600
- **WHEN** the worker starts
- **THEN** it starts without error, creates the retry queue of 30 seconds and keeps the queue of 60 seconds

### Requirement: Failure to hand a message over
The system SHALL NOT acknowledge a message that it could not hand over to a retry queue or to the dead-letter queue.

#### Scenario: The broker refuses the republication
- **GIVEN** a message that failed and a broker that does not confirm its republication to the retry queue
- **WHEN** the worker handles the failure
- **THEN** the message is not acknowledged and stays in the queue

### Requirement: Orderly shutdown
The system SHALL finish the message that it is processing before it stops when it receives a termination signal, and SHALL NOT take new messages after it.

#### Scenario: Termination signal while processing
- **GIVEN** a worker that is storing a message
- **WHEN** it receives a termination signal
- **THEN** it finishes and acknowledges that message, takes no other, and ends with a success exit code

### Requirement: Broker accounts of the worker
The system SHALL declare the retry queues at startup with the provisioning account, and after that SHALL consume and publish with the execution account only. The execution account needs no permission to create queues or exchanges.

#### Scenario: Execution account without permission to create
- **GIVEN** an execution account that cannot create queues and a provisioning account that can
- **WHEN** the worker starts and processes a message
- **THEN** it consumes, stores and acknowledges the message with no permission error

#### Scenario: The provisioning account cannot be used
- **GIVEN** a provisioning account whose credentials are wrong
- **WHEN** the worker starts
- **THEN** it does not start and reports that it could not declare the retry queues

### Requirement: Database accounts
The system SHALL apply the schema migrations with a migration account that is different from the account that the worker uses.

#### Scenario: Migrations with their own account
- **GIVEN** a migration account and an execution account
- **WHEN** the migrations are applied
- **THEN** they run with the migration account, which owns the tables, and the execution account has no access until the grants are applied

### Requirement: Grants of the execution account
The system SHALL provide a grants file that gives the execution account permission only to insert into the batch and log tables, and not to read, update or delete them.

#### Scenario: Grants applied
- **GIVEN** the tables created by the migrations and the grants file applied for an execution account
- **WHEN** that account inserts a batch and its logs, and then tries to read, update and delete them
- **THEN** the inserts succeed and the read, the update and the delete are denied
