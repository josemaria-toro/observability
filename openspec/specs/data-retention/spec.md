# data-retention Specification

## Purpose

Keep the size of the database bounded by deleting, with a command that runs once a day, the logs and the batches that have been stored for longer than the retention period, using a database account that can do nothing else.

## Requirements

### Requirement: Logs that exceed the retention are deleted
The system SHALL delete every log whose `created_at` is older than the retention period, counted from the moment of the run, and SHALL keep the rest. The origin IP is stored with the log, so it SHALL be deleted with it.

#### Scenario: Log older than the retention
- **GIVEN** a retention of 90 days and a log stored 91 days ago
- **WHEN** the command runs
- **THEN** the log is deleted, with its origin IP

#### Scenario: Log within the retention
- **GIVEN** a retention of 90 days and a log stored 89 days ago
- **WHEN** the command runs
- **THEN** the log is kept

#### Scenario: Log stored exactly at the end of the retention
- **GIVEN** a retention of 90 days and a log whose `created_at` is exactly the cutoff of the run, which is the moment of the run minus 90 days
- **WHEN** the command runs
- **THEN** the log is kept

#### Scenario: The moment of the log does not count
- **GIVEN** a retention of 90 days and a log stored today whose `timestamp` is 200 days ago
- **WHEN** the command runs
- **THEN** the log is kept, because the retention is counted from `created_at`

### Requirement: Batches that exceed the retention are deleted
The system SHALL delete every batch whose `created_at` is older than the retention period, after it has deleted the logs of that batch, and SHALL keep the other batches with their logs.

#### Scenario: Batch older than the retention
- **GIVEN** a retention of 90 days and a batch of two logs stored 91 days ago
- **WHEN** the command runs
- **THEN** the two logs and the batch are deleted

#### Scenario: Batch within the retention
- **GIVEN** a retention of 90 days and a batch of two logs stored 10 days ago
- **WHEN** the command runs
- **THEN** the batch and its two logs are kept

### Requirement: Configurable retention period
The system SHALL read the retention period, in days, from its configuration. It MUST be a whole number of at least one, and it SHALL be 90 when it is not configured. A wrong value SHALL stop the command before it deletes anything, naming the variable and not showing its value.

#### Scenario: Retention not configured
- **GIVEN** no retention period in the configuration
- **WHEN** the command runs
- **THEN** it deletes what is older than 90 days

#### Scenario: Retention configured
- **GIVEN** a retention period of 30 days
- **WHEN** the command runs
- **THEN** it deletes what is older than 30 days

#### Scenario: Retention that is not valid
- **GIVEN** a retention period of 0 days
- **WHEN** the command starts
- **THEN** it stops with a failure exit code and a message that names the variable, and nothing is deleted

### Requirement: Fixed cutoff in a run
The system SHALL calculate the cutoff once, at the start of the run, and SHALL use it for the whole run.

#### Scenario: Data that expires during the run
- **GIVEN** a run that is deleting and a log that exceeds the retention only after the run started
- **WHEN** the run ends
- **THEN** that log is kept, and the next run deletes it

### Requirement: Deletion in batches
The system SHALL delete in batches of a configurable size, committing each batch in its own transaction, and SHALL repeat until nothing older than the cutoff is left. A failure SHALL keep what the previous batches deleted.

#### Scenario: More data than one batch
- **GIVEN** a batch size of 100 and 250 logs older than the retention
- **WHEN** the command runs
- **THEN** the 250 logs are deleted in three transactions

#### Scenario: Failure in the middle of a run
- **GIVEN** a batch size of 100, 250 logs older than the retention, and a database that fails after the first batch
- **WHEN** the command runs
- **THEN** the first 100 logs stay deleted, the command ends with a failure exit code, and the next run deletes the rest

### Requirement: Run once and repeatable
The system SHALL run as a command that ends by itself, and a run SHALL be safe to repeat. It SHALL end with a success exit code when it has deleted what was due, even if there was nothing to delete, and with a failure exit code when the database fails or the configuration is wrong. It SHALL NOT need the message broker.

#### Scenario: Nothing to delete
- **GIVEN** a database without data older than the retention
- **WHEN** the command runs
- **THEN** it deletes nothing and ends with a success exit code

#### Scenario: Two runs in a row
- **GIVEN** a database with logs older than the retention
- **WHEN** the command runs twice
- **THEN** the second run deletes nothing and ends with a success exit code

#### Scenario: Database that is not available
- **GIVEN** a database that cannot be reached
- **WHEN** the command runs
- **THEN** it ends with a failure exit code and a message that holds no data of the database

#### Scenario: Broker that is not available
- **GIVEN** no configuration of the broker
- **WHEN** the command runs
- **THEN** it works as usual

### Requirement: Report of a run
The system SHALL write one entry in its log when a run ends, with the number of logs and of batches deleted and the duration, and SHALL NOT write the content of any log.

#### Scenario: Run that deletes data
- **GIVEN** 250 logs of two batches older than the retention
- **WHEN** the command runs
- **THEN** its log reports 250 logs and 2 batches deleted, and holds no message or attribute of a log

### Requirement: Database account of the retention
The system SHALL connect with its own database account, whose URL is a setting that is required, and that account SHALL be allowed only to delete from the log and batch tables and to read the columns that it filters by. It SHALL NOT be allowed to insert, to update, or to read the content of a log.

#### Scenario: Missing connection string
- **GIVEN** no connection string for the retention account
- **WHEN** the command starts
- **THEN** it stops with a failure exit code and a message that names the variable

#### Scenario: Permissions of the account
- **GIVEN** the tables created by the migrations and the grants file of the retention applied for an account
- **WHEN** that account deletes the logs and the batches that are due, and then tries to insert, to update and to read the message of a log
- **THEN** the deletion works and the other operations fail with a permission error

### Requirement: Index to search by the moment of storage
The system SHALL keep an index on the moment of storage of the logs and of the batches, so that the deletion does not read the whole table.

#### Scenario: Search of the oldest data
- **GIVEN** the tables created by the migrations
- **WHEN** the oldest rows by `created_at` are searched
- **THEN** the plan of the database uses the index on `created_at`
