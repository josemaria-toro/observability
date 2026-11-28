# Authentication of log ingestion

| | |
|---|---|
| **Type** | Technical |
| **Date** | 2026-11-28 |

## Description

The log ingestion API does not authenticate the applications that send data. The fields `application`,
`environment`, `version` and `host` come in the body of each batch and are not validated, so the API cannot
tell who is sending the logs.

It was postponed to keep the first change of the log ingestion small and focused on the contract and on
publishing to the broker.

## Impact

- Any client that reaches the API can send logs on behalf of any application or environment.
- The data stored later cannot be trusted to come from the application it claims.
- The platform has no way to limit or block a single sender except by its origin IP.

## Proposed solution

Authenticate each application with a credential presented in the gRPC metadata, and deduce `application` and
`environment` from that credential instead of from the body. The credential model and its storage need their
own architecture decision (ADR) and their own OpenSpec change.

## Links

- [ADR-0001: Use gRPC for the log ingestion API](../adr/0001-use-grpc-for-log-ingestion.md)
