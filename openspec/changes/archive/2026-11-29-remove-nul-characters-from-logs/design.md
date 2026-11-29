# Design

## Context

A log is built in two places with the same domain rules: the gRPC servicer, when a batch arrives, and the reader of messages of the worker, when it takes one from `persist-logs`. Both call `LogEntryValueObject.create`, so the rules of a log are written once. The data of the application, `ApplicationContextValueObject`, has no rules at all and is built directly in both places. See proposal.md for the motivation.

The size of a log is checked by the use case with `size_bytes`, which the servicer measures on the request as it was received, before the log is created.

## Goals / Non-Goals

**Goals:**

- Write the removal of the NUL character once, in the domain, and have the two places that build a log and the data of the application use it.
- Leave the contract, the published message and the database as they are.

**Non-Goals:**

- A general cleaning of texts. Only the NUL character, which is the one that PostgreSQL refuses.
- Changing the order or the size check of the use case.

## Decisions

### The removal is a rule of the domain

A function `remove_nul_characters` in `observability/domain/nul_characters.py` returns the text without the character, and returns the same text when it has none. `LogEntryValueObject.create` and a new `ApplicationContextValueObject.create` call it. The servicer and the reader of the worker use the two `create` methods, so no other code knows about the character.

Alternatives considered:

- **Clean in the servicer.** The worker would not share the rule, and a message that is already in the queue would still fail. Rejected.
- **Clean in the repository.** The log would be stored different from what was published, and the dead-letter queue would still receive nothing to fix. The rule is about what a valid log is, not about the database. Rejected.

### Order of the rules in `LogEntryValueObject.create`

The message is cleaned before the check that it is not empty, so a message of only NUL characters fails with `missing_message`, as decided. The attributes are cleaned last: the keys and the values are cleaned, and when two keys are the same afterwards the log fails with the new reason `conflicting_attributes`. The rules that were already there keep their order, so a log that breaks several rules keeps the reason that it had.

Dropping one of the attributes that collide, the first or the last, was rejected because the result would depend on the order of a mapping and would lose a datum without saying it.

### The size is measured before

Nothing changes in the use case: it compares `size_bytes`, which is measured on the request, with the maximum before it creates the log. A log that is over the maximum only because of its NUL characters is invalid, as the specification says.

### The data of the application

`ApplicationContextValueObject.create(application, environment, version, host)` cleans the four texts. It never fails: the data of the application is still not validated. The constructor stays as it is for the code that already has clean data, such as the tests.

## Risks / Trade-offs

- **[A new place builds a log or the data of the application without `create`]** → the layers contract does not stop it, so the tests of the servicer and of the reader of the worker each check that a NUL character does not reach the command.
- **[The messages that are in the dead-letter queue stay there]** → out of scope; the worker would clean them if an operator moved them back, because it uses the same rules.
- **[A client sends NUL characters for a failure of its own and nobody knows]** → accepted on purpose: the decision was not to tell.

## Migration Plan

No migration, configuration or contract change. It is deployed with the next version of the two processes. A rollback goes back to the old behavior and nothing is stored in a different form.
