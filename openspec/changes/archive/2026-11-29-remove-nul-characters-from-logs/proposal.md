# Proposal

## Why

The ingestion API accepts the character NUL (`\u0000`) in the texts of a log, and PostgreSQL cannot store it in a text or in a JSON value. The worker is rejected by the database, trying again cannot change that, and the whole batch, up to 100 logs, ends in the dead-letter queue. The client was told that the batch was processed, so the logs are lost without anyone knowing. The same happens with the data of the application, which is not validated and is stored with every log. The debt was registered in `docs/debt/nul-characters-in-logs.md`.

## What Changes

- Remove the NUL character from every text of a batch that can hold it: the `message` of a log, the keys and the values of its `attributes`, and the `application`, `environment`, `version` and `host` of the batch.
- A log whose `message` is empty once the NUL characters are removed is invalid and is not published, like any log without a message.
- A log with two attributes whose keys are the same once the NUL characters are removed is invalid and is not published. It is discarded with a new reason, `conflicting_attributes`, because keeping one of them would lose data without saying it.
- The maximum size of a log is still checked on the log as it was received, before the removal.
- A log that is cleaned counts as processed and nothing says that it was changed: the response keeps its two counters, and the registration of discarded logs does not change.
- The worker reads the messages with the same rules, so a message that is already in the queue is cleaned too.
- Remove the technical debt `nul-characters-in-logs`, which this change pays.

Out of scope:

- Any other character that a text could hold, or other rules on the texts, such as a maximum length of the application data.
- Telling the client or the operator that a log was cleaned: it was decided not to.
- Moving the messages that are already in the dead-letter queue back to `persist-logs`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `log-ingestion`: the NUL character is removed from the texts of a batch, a log is invalid when removing it leaves no message or joins two attributes, and the attributes are no longer published unchanged. It does not change the requirements of `log-persistence`: a message that the worker cannot read is still one that carries an invalid log, under the rules of the ingestion.

## Impact

- **Code:** the domain rules of the log and of the data of the application, and the two places that build them: the gRPC servicer and the reader of messages of the worker. One new discard reason.
- **Contract:** the gRPC contract, the published message and the database do not change. The attributes of a log that carried a NUL are published without it.
- **Documentation:** the API document, with the new rule and the new discard reason, and the register of debt, without the paid item.
- **Tests:** the integration test that used a NUL as an example of data that the database refuses needs another way to build it.
