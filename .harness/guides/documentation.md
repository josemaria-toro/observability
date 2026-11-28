# Documentation guide

| | |
|---|---|
| **Status** | Final |
| **Version** | 1.0.0 |
| **Finalization date** | 2026-11-26 |
| **Owners** | Architecture team |
| **Changes after finalization** | The guide cannot be modified; changes of criterion require a new version |

Guide that defines what is documented in a project, where it lives, how it is written and how it is kept up to date.

**Scope:** documentation of **projects**: `README`, architecture, API and contracts, use cases, environments, operations, technical debt and code. It is **language- and technology-agnostic**.

Rules marked **MUST** are mandatory; **SHOULD** are recommendations with justified exceptions. Exceptions in a specific project are documented with a project ADR (see the ADR guide; section 15).

## 1. Principles

- **Documentation as code (*docs-as-code*):** it lives **in the repository, next to the code**, in **Markdown**, and is versioned and reviewed like code.
- **Same PR:** a change that alters what is documented **MUST** update the documentation in the same PR.
- **Single source of truth:** each piece of information is documented in one place only; everything else links to it. Anything that can be **generated** from the code or from a specification **is not written by hand**.
- **Written for its reader:** each document states who it is for and what it enables them to do.
- **Useful and brief:** document what cannot be deduced from the code; the obvious is not documented.
- **No secrets:** no credential, token, key or real personal data **MUST** be included in the documentation.
- **English:** all documentation **MUST** be written in English (section 14).

## 2. Structure

The documentation of a project **MUST** follow this structure:

```text
README.md                     # entry point of the project
docs/
  README.md                   # documentation index
  glossary.md                 # domain terms without a reasonable English translation (only when there are any)
  architecture/               # overview, C4 and class diagrams
  api/                        # API specification and contracts
  use-cases/                  # one document per use case
  operations/                 # operations runbook
  environments/               # one document per environment
  adr/                        # architecture decisions
  debt/                       # technical and functional debt
```

- Folder and file names in **kebab-case**, descriptive and stable.
- `docs/README.md` is the **index**: it lists every document with a one-line description.
- A new document **MUST** be linked from the index. This includes the `README.md` of a subfolder (for example `docs/environments/README.md`).
- `glossary.md` records the domain terms that have no reasonable English translation (e.g. a local legal or tax term): the original term is kept, transcribed to ASCII, and its meaning is explained. It exists only when there are such terms and is linked from the index.
- `adr/` holds the architecture decisions (one per file, see the ADR guide) and `debt/` the work deliberately postponed, technical and functional (section 10). Neither is usage documentation: they are not duplicated in the other folders, they are linked.

## 3. README

The `README.md` at the root **MUST** contain, at a minimum:

- **Purpose:** what the project is and what it is for, in a few lines.
- **Requirements:** necessary tools and versions.
- **Getting started:** how to install, configure and run the project from scratch, with commands that work.
- **Configuration:** environment variables and settings, referring to the template without real values.
- **Commands:** how to run the checks, the tests and the build.
- **Links** to the documentation index (`docs/README.md`).

A new developer **MUST** be able to start the project by following the `README` alone.

## 4. Architecture

The `docs/architecture/` folder **MUST** contain:

- **Overview:** goal, scope, constraints and main decisions, with links to the ADRs.
- **C4 model:**
  1. **Context:** the system, its users and the external systems.
  2. **Containers:** applications, services, databases and how they communicate.
  3. **Components:** internal structure of each relevant container.
- **Class diagram of the domain core:** entities, value objects and their main relationships. For the rest of the code, **only when it adds clarity**.
- Each diagram is **accompanied by a text** that explains what it shows and why.
- The architecture documentation explains **what** and **why**; specific decisions are recorded in the ADRs.

## 5. Diagrams

- Diagrams are written **as code in Mermaid**, inside the Markdown. Exported images **MUST NOT** be used as the source.
- Usual types: C4 (context, containers, components), class, sequence and state. If Mermaid's C4 syntax is not enough for a level, it is represented with flowcharts following the same conventions.
- Each diagram has a **title** and is kept **small and readable**: it is split if it does not fit on one screen.
- Diagrams **MUST** compile without errors; they are verified in CI (section 13).
- A diagram that is out of date with respect to the code is a defect, just like a bug.

## 6. API and contracts

- The `docs/api/` folder **MUST** contain the **specification** of each exposed interface: **OpenAPI** for HTTP APIs and **AsyncAPI** or equivalent for messaging.
- The specification is **generated from the code** and is the **source of truth** of the contract. It **MUST NOT** be maintained by hand.
- CI **regenerates** the specification and **fails if it differs** from the versioned one (section 13).
- The documentation complements the specification with what it does not cover: authentication, errors, limits, versioning and usage examples.
- **Breaking changes** to the contract are documented, with their version, before being published.

## 7. Use cases

- **One document per use case** in `docs/use-cases/`, with this template:

| Section | Content |
|---|---|
| **Name** | Verb + object, clear and stable |
| **Actor(s)** | Who initiates or takes part in it |
| **Preconditions** | What must hold beforehand |
| **Main flow** | Numbered steps of the normal path |
| **Alternative and error flows** | Deviations and how they are resolved |
| **Result** | Final state and observable effects |

- When the flow involves several components, it **SHOULD** be accompanied by a **sequence diagram** in Mermaid.
- Each use case links to the part of the API or the code that implements it.

## 8. Environments

- **One document per environment** in `docs/environments/` (e.g. development, testing, production), with:

| Section | Content |
|---|---|
| **Purpose** | What the environment is used for |
| **Access** | URL and how access is obtained, without credentials |
| **Configuration** | Variables and settings that differ, **without sensitive values** |
| **Deployment** | How and when it is deployed, and from which branch or artifact |
| **Owners** | Who administers it and whom to notify |

- A secret value is **never** written: it states **where it is obtained** (secrets manager) and who grants it.
- A **summary table** of environments is kept in `docs/environments/README.md`.

## 9. Operations (*runbook*)

The `docs/operations/` folder **MUST** contain a *runbook* that allows a person who did not write the code to operate the service:

- **Deployment and rollback:** steps, checks and how to undo them.
- **Monitoring and alerts:** which metrics and logs to watch, what each alert means and what to do.
- **Routine procedures:** routine and maintenance tasks.
- **Incidents:** diagnosis by symptoms, escalation and whom to notify.
- **Backup and recovery:** what is backed up, how often and how it is restored.
- Procedures are written as **numbered, verifiable steps**, with the expected result of each one.
- It is reviewed after every incident and every operational change.

## 10. Technical and functional debt

The `docs/debt/` folder **MUST** record the work that is deliberately postponed, so that it is visible and not forgotten:

- **One document per debt item**, with: **title**, **type** (technical or functional), **description** (what is missing or compromised and why it was postponed), **impact** (risk or cost of not addressing it), **proposed solution**, **link** to the related issue, PR or ADR, and **date** of registration.
- `docs/debt/README.md` is a **summary table** of the open items (title, type, impact), linked from the index.
- Debt that is paid off is removed from the table; its document is deleted in the same PR that resolves it.
- A debt item is not usage documentation: it is not duplicated in other folders, it is linked.
- It **SHOULD** be reviewed periodically (section 13) to prioritize or discard items.

## 11. Code documentation

- Every **public API** (public modules, types, functions and methods) **MUST** have documentation in the code itself, with its purpose, parameters, return values and the errors it can produce.
- **Comments** explain the **why**, they do not repeat the code. A comment that contradicts the code is corrected or removed.
- The code documentation is maintained with the code, in the same PR.
- Descriptive **identifiers** replace comments whenever possible.
- What is documented in the code and what is documented in `docs/` **is not duplicated**: it is linked.

## 12. Code examples

- Examples **MUST** be **correct, complete and minimal**, and state how to run them and what result to expect.
- Examples **MUST** be **automatically verifiable** (run as a test, compiled, or extracted to files verified in CI) so that they do not go out of date.
- They **MUST NOT** contain secrets or real data; they use fictitious values clearly marked as such.
- Each example goes **where it is used**: in the `README`, in the API documentation or in the use case.

## 13. Maintenance and verification in CI

- **Same PR:** the change and its documentation are reviewed together; a PR that alters what is documented without updating it is rejected.
- CI **MUST** run the following checks, and fails if any of them fails:

| Check | What it verifies |
|---|---|
| **Links** | No broken internal or external link; external ones tolerate transient failures (retries) to avoid false failures |
| **Markdown and spelling** | Uniform style and typos (English dictionary), over the documents |
| **Mermaid diagrams** | All diagrams compile without errors |
| **API specification** | The regenerated specification **does not differ** from the versioned one |
| **Examples** | The code examples run or compile |

- The complete documentation, including the technical debt register, **SHOULD** be reviewed periodically to detect what is obsolete.

## 14. Language and style

- **All documentation MUST be written in English**: `README`, everything under `docs/` (architecture, API, use cases, environments, runbook, technical debt, ADRs), code documentation, diagrams and examples. Languages are not mixed within a document.
- One variant of English **SHOULD** be chosen (American by default) and kept throughout the project.
- Texts that an application shows to its users are not documentation: they are governed by the language rules of the guide of the corresponding technology (Python guide for console applications, React guide for frontends).
- Style: short sentences, active voice, one topic per document and descriptive titles.
- **Commands, file names and identifiers** are written in code blocks, exactly as they are run or used.
- Each document states its **purpose** and, where applicable, its **audience** at the beginning.

## 15. Guide governance

- **Owners:** the architecture team.
- **Lifecycle:** *Draft* (editable) → *Final*. This guide is **Final at version `1.0.0`**, finalized on 2026-11-26: **it cannot be modified**, not even to correct typos.
- **File protection:** its SHA-256 hash is recorded in `.harness/guides/documentation.md.sha256` and a CI check fails if the content changes.
- **Changes after finalization:** any modification, extension, change of criterion, objective or scope must go in a new version of the guide.
- An **exception in a specific project** requires a **project ADR**.
- Accepted ADRs are immutable: they are superseded by another ADR, not edited (ADR guide).

### Documentation PR checklist

- [ ] The documentation affected by the change is updated in the same PR
- [ ] The `README` allows starting the project from scratch
- [ ] Architecture documentation (C4 and domain classes) consistent with the code
- [ ] Diagrams in Mermaid, they compile and are linked from the index
- [ ] API specification generated from the code and without differences
- [ ] Use cases and environments documented with their template, without secrets
- [ ] *Runbook* updated if deployment, operations or monitoring change
- [ ] Technical debt register updated (new, changed or resolved items)
- [ ] Public API documented in the code and examples verified
- [ ] All documentation written in English
- [ ] Documentation CI checks green
