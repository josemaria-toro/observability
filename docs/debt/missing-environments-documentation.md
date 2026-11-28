# Missing documentation of the environments

| | |
|---|---|
| **Type** | Technical |
| **Date** | 2026-11-28 |

## Description

No environment is documented. The documentation guide asks for one document per environment in `docs/environments/`, with its purpose, access, configuration, deployment and owners, and a summary table in `docs/environments/README.md`.

It was postponed because no environment exists yet: the platform has not been deployed, so there is no address, access or owner to write down.

## Impact

- The documentation structure check of the CI fails on every pull request until `docs/environments/` exists.
- When the first environment appears, its configuration (broker URL, proxy mode, limits) can be set up without a reference of what must differ between environments, and without saying where the secrets come from.

## Proposed solution

Create `docs/environments/` with its summary table and one document per environment, starting with the first one that is deployed. Each one lists the variables of `.env.example` that differ, without secret values, and states where each secret is obtained.

## Links

- [Documentation guide, section 8](../../.harness/guides/documentation.md)
- [Technical debt: missing operations runbook](missing-runbook.md)
