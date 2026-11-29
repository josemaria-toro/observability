# Proposal

## Why

The `environment` of a batch is free text: the ingestion stores whatever the application sends, even an empty value. The same environment can end up written in several ways, such as `prod`, `Prod` and `production`, and a search by environment would miss part of its logs. The environments of the platform are a closed set, `dev`, `int`, `uat` and `pro`, and the query of logs that comes next needs every stored log to carry one of them.

## What Changes

- Normalize the `environment` of every batch when it is ingested. The text is cleaned of NUL characters, its spaces at both ends are removed, and it is compared without distinguishing upper and lower case. If it is `dev`, `int`, `uat` or `pro`, that value is used, in lower case.
- Replace by `pro` an environment that is empty or is not one of the four, without telling the client and without leaving any trace, as it was decided for the NUL character.
- The worker reads the messages with the same rule, so a message that is already in the queue is normalized too.
- Change the examples and the tests that use `prod` to `pro`, and document the rule.

Out of scope:

- The query of logs, which will use the same set of environments.
- Changing the logs that are already stored: the rule applies from now on, and no data of the platform has been published yet.
- Validating the `application`, the `version` and the `host`, which stay free text.
- Telling the client that its environment was replaced: it was decided not to.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `log-ingestion`: the environment of a batch is one of four values, and the requirements that said that the application data is not validated or that used `prod` as an example are adjusted. It does not change `log-persistence`, whose messages carry the environment that the ingestion publishes.

## Impact

- **Code:** a new enumeration of environments in the domain and the normalization in the creation of the application data, which the gRPC servicer and the reader of the worker already use.
- **Contract:** the gRPC contract, the published message and the database do not change. A batch whose environment was not one of the four is published with `pro`.
- **Documentation:** the API document and the architecture overview.
- **Tests:** every test that used `prod` uses `pro`, with new tests for the rule.
