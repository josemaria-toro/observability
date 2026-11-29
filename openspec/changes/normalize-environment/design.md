# Design

## Context

The data of the sender is built in two places, the gRPC servicer when a batch arrives and the reader of messages of the worker when it takes one from `persist-logs`. Both call `ApplicationContextValueObject.create`, which already removes the NUL characters from its four texts. The `environment` goes through the same method as the other three. See proposal.md for the motivation.

## Goals / Non-Goals

**Goals:**

- Write the rule once, in the domain, next to the NUL rule, and make it available to the query that will come next.
- Leave the contract, the published message and the database as they are.

**Non-Goals:**

- Migrating the rows that are already stored, and validating the other three texts of the sender.

## Decisions

### An enumeration of the environments in the domain

`Environment` is a `StrEnum` in `observability/domain/enums/` with the members `DEV`, `INT`, `UAT` and `PRO`, whose values are `dev`, `int`, `uat` and `pro`, like `LogLevel` is for the levels. It has a method `from_text(text)` that returns the member of a text, or `PRO` when the text is none of them.

```python
Environment.from_text(" Dev ")     # Environment.DEV
Environment.from_text("staging")   # Environment.PRO
Environment.from_text("")          # Environment.PRO
```

The method strips the spaces and compares in lower case. It does not remove the NUL characters: `ApplicationContextValueObject.create` does it before, for the four texts, so the order of the specification is kept: NUL, spaces and case, the set, and then the default.

Alternatives considered:

- **A list of names in the settings.** The set is closed and it is part of the contract, not of a deployment, so a setting would let two deployments disagree. Rejected.
- **A function that returns text, in the application layer.** The query needs to validate its own parameter against the same set, and an enumeration serves both, as a Pydantic type in the API and as a rule in the domain.

### The rule is in `create`

`ApplicationContextValueObject.create` sets `environment` to the value of `Environment.from_text` of the text that it already cleaned. The servicer and the reader of the worker use `create`, so a message that is already in the queue is normalized when the worker reads it. The constructor stays as it is, for code that already has clean data, such as the tests.

The field `environment` stays a `str` in `ApplicationContextValueObject`. The enumeration decides the value, but the persistence, the message and the commands keep their types, so nothing else changes.

Alternatives considered:

- **Normalize only in the servicer.** The worker would not share the rule, and a message already in the queue would keep a value that the query cannot find. Rejected.
- **Normalize in the repository.** The log would be stored different from what was published. Rejected.

## Risks / Trade-offs

- **[An environment that is not recognized becomes `pro`]** → It was decided on purpose. Cleaning the spaces and the case before comparing keeps `Dev` or ` uat ` out of production, and only what is not one of the four is replaced. A test environment that sends `staging` still ends in production, and the client is not told: this is a known effect.
- **[A client that sends `prod` or `production` gets `pro`]** → It is the value that it meant, and the rule gives it without a failure.
- **[The rows that are already stored keep their old environment]** → No data of the platform has been published yet, so none exists. A migration would be its own change if it were needed.
- **[A code path builds the data of the sender without `create`]** → The tests of the servicer and of the reader check that the normalized environment reaches the command.

## Migration Plan

No migration, configuration or contract change. It is deployed with the next version of the two processes, and a rollback goes back to the old behavior without losing anything that was stored.
