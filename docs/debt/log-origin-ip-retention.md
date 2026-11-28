# Retention of the origin IP of the logs

| | |
|---|---|
| **Type** | Functional |
| **Date** | 2026-11-28 |

## Description

The origin IP of every batch is stored with each of its logs, as it arrives. An IP address can be a personal data, and today it is kept for as long as the log, with no limit.

It was stored whole on purpose: its use is to identify an attacker and block it, and that needs the complete address. Deciding how long to keep it belongs to the retention of the logs, which is a separate change, so it was postponed.

## Impact

- The address of every sending client stays in the database indefinitely, so the platform keeps personal data for longer than it may need to.
- There is no way to remove or anonymize the address of one client without removing the logs.

## Proposed solution

Decide the retention period of the origin IP in the change that adds the retention of the logs, probably shorter than the one of the logs themselves, and apply it by anonymizing or removing the address when the period ends. That change should also decide whether the address is truncated after a time, such as IPv4 to /24, and whether a client can ask for its removal.

## Links

- [Use case: persist logs](../use-cases/persist-logs.md)
- [Architecture overview: data model](../architecture/overview.md)
