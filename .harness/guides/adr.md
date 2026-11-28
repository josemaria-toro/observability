# ADR guide

| | |
|---|---|
| **Status** | Final |
| **Version** | 1.0.0 |
| **Finalization date** | 2026-11-26 |
| **Owners** | Architecture team |
| **Changes after finalization** | The guide cannot be modified; changes require a new version of the guide (section 10) |

Guide that defines how architecture decisions, and exceptions to the guides, are recorded, reviewed and kept in a project with **ADRs** (*Architecture Decision Records*).

**Scope:** it is **language- and technology-agnostic**. It applies to any project, and to people and AI agents alike.

Rules marked **MUST** are mandatory; **SHOULD** are recommendations with justified exceptions.

## 1. Principles

- **Decide in writing:** a decision that shapes the structure of the system, or that is costly to reverse, is recorded before it is implemented.
- **One decision per ADR**, short and to the point: the *why* matters more than the *how*.
- **ADRs and OpenSpec are complementary:** the spec says **what** the system does; the ADR says **why** a decision was made (OpenSpec guide, section 6).
- **Immutable once accepted:** an accepted ADR is superseded by another one, it is not rewritten. The history of decisions is part of the value.
- **Docs-as-code:** ADRs live in the repository, in Markdown, are reviewed through PRs and are written in **English**.

## 2. Types

| Type | Purpose | Scope | Approval |
|---|---|---|---|
| `decision` | Records an architecture decision of the project (technology, pattern, boundary between components, cross-cutting policy) | The project | Technical lead of the project, through the PR review |
| `exception` | Justifies a deviation from a guide in a specific project (a technology not listed in the guides, another database engine, another broker, another testing framework, an exemption from OpenSpec, etc.) | Only that project | Technical lead of the project, with the endorsement of the architecture team |

- The "project ADR" referred to by the other guides is an ADR of type `exception`.
- An ADR **does not modify a guide**: to change a guide for all projects, a new version of that guide must be published.
- An `exception` ADR states the guide and the rule it deviates from, its scope and mitigations, and a **review date** (6 months by default). When that date arrives, the exception is renewed with a new ADR or the project complies with the guide.

## 3. When to write an ADR

An ADR **MUST** be written when:

- a technology, framework, database engine or broker is chosen or replaced;
- **a technology not listed in the guides is used.** The guides list the technologies of each area (for example the tooling tables of the Python and React guides, and the engines and brokers they fix). Using any other language, framework, runtime, database engine, broker, platform, service, or build or test tool, or another library that does the job of a listed technology (another HTTP framework, ORM, state manager, forms library or testing framework), requires an ADR of type `exception` that is *Accepted* **before** the technology is added. An ordinary library that solves a local problem and duplicates no listed technology only follows the dependency rules of its guide;
- a pattern is adopted that shapes the code of several modules, or a boundary between components or services is drawn or moved;
- a cross-cutting policy is defined (authentication, error handling, observability, data retention);
- a decision is hard or costly to reverse;
- an architecture decision arises in an OpenSpec change, or an AI agent identifies one;
- **before** deviating from a guide in a project, including using a technology not listed in the guides (type `exception`).

An ADR is **not** needed for local implementation details, for easily reversible choices inside a module, or for anything a guide already decides. When in doubt, a short ADR is cheaper than a decision nobody remembers.

## 4. Location and naming

- ADRs live in `docs/adr/` (documentation guide, section 2), with:
  - `README.md`: the **index**, with one line per ADR (number, title, type, status, date, link) and the supersession relations;
  - `0000-template.md`: the template of section 5;
  - one file per ADR, named `NNNN-title-in-kebab-case.md`.
- The number has **four digits**, is **correlative** and is **never reused**, not even for rejected ADRs. The title describes the decision (`0007-use-rabbitmq-for-async-processing.md`).
- Reference expression for the file name: `^[0-9]{4}-[a-z0-9]+(-[a-z0-9]+)*\.md$`.
- Every ADR **MUST** be linked from the index of `docs/adr/` and, through it, from the documentation index.

## 5. Content

Every ADR follows this template (`docs/adr/0000-template.md`):

```markdown
# ADR-NNNN: <decision title>

| | |
|---|---|
| **Status** | Proposed |
| **Type** | decision |
| **Date** | YYYY-MM-DD |
| **Deciders** | <people or teams> |
| **Supersedes** | — |
| **Superseded by** | — |
| **Related** | <OpenSpec change, issue, PR, other ADRs> |

## Context
What problem needs a decision and which constraints apply.

## Decision
What is decided, in the active voice ("We will use ...").

## Alternatives considered
Each alternative, including doing nothing, and why it was rejected.

## Consequences
### Positive
### Negative

## Compliance
Only for type `exception`: guide and rule deviated from, scope, mitigations and review date.
```

- **Context:** the problem and its constraints, without anticipating the solution.
- **Decision:** one clear decision; if there are several, there are several ADRs.
- **Alternatives:** at least two, including doing nothing, each with the reason it was rejected.
- **Consequences:** positive **and** negative, honestly; what becomes easier and what becomes harder.
- Diagrams are written in Mermaid. **No secrets** or real personal data are included.

## 6. Lifecycle

| Status | Meaning |
|---|---|
| **Proposed** | Under discussion in an open PR |
| **Accepted** | Approved: it applies. The PR is merged with this status |
| **Rejected** | Not approved; it is kept (merged with this status) so the discussion is not repeated |
| **Deprecated** | It no longer applies and nothing replaces it |
| **Superseded** | It was replaced by another ADR (`Superseded by`) |

- Flow: *Proposed* → *Accepted* or *Rejected*; and later, optionally, *Deprecated* or *Superseded*.
- **Accepted ADRs are immutable.** The only changes allowed are the `Status` and `Superseded by` fields, and the repair of broken links.
- To change a decision, a **new ADR** is created that declares `Supersedes ADR-NNNN`; the old one moves to *Superseded* and points to the new one. Both references **MUST** stay consistent.

## 7. Process

1. **Draft:** a branch is created per the branching guide (e.g. `chore/adr-0007-rabbitmq`), the next number is taken, the template is filled in with status *Proposed* and the index is updated. The PR title follows Conventional Commits (`docs(adr): propose ...`).
2. **Review:** the discussion happens in the PR. At least **one approval** from someone other than the author is required (for type `exception`, also the approval of the architecture team through the code owners).
3. **Acceptance:** when approved, the status is changed to *Accepted* (or *Rejected*) in the same PR, and merging the PR makes it effective. The PR contains **only** the ADR and the update of the index.
4. **Implementation:** the decision is not implemented until its ADR is *Accepted*. An OpenSpec change that depends on an ADR does not move to the apply phase until then.
5. **Traceability:** `design.md` of the OpenSpec change links the ADR; the architecture documentation links the ADRs of the decisions it describes; the places of the code or configuration that exist because of an `exception` **SHOULD** reference the ADR number in a comment.
6. **Review of exceptions:** when the review date of an `exception` arrives, it is renewed with a new ADR or removed by complying with the guide.

## 8. AI agents

- Agents **may** draft ADRs (status *Proposed*), update the index and open the PR (ideally as *draft*), following this guide.
- Agents **MUST NOT** mark an ADR as *Accepted*, merge its PR, or decide on their own that a deviation from a guide is acceptable: they propose it and a person decides.
- When an agent identifies an architecture decision while working, it proposes the ADR instead of taking the decision silently.

## 9. Automated verification

CI **MUST** run, on every PR that touches `docs/adr/`, checks that fail if:

- a file name does not match the expression of section 4, a number is repeated or the sequence has gaps;
- the header lacks any field of the template, or `Status` or `Type` have a value outside the allowed ones;
- an ADR is not listed in the index, or the index lists a file that does not exist;
- an accepted ADR changes anything other than `Status`, `Superseded by` or links;
- `Supersedes` and `Superseded by` do not point at each other, or a *Superseded* ADR has no successor;
- an ADR of type `exception` has no *Compliance* section with a review date, or its review date has passed;
- the PR contains files other than ADRs and the index of `docs/adr/`.

## 10. Guide governance

- **Owners:** the architecture team.
- **Lifecycle:** *Draft* (editable) → *Final*. This guide is **Final at version `1.0.0`**, finalized on 2026-11-26: **it cannot be modified**, not even to correct typos.
- **File protection:** its SHA-256 hash is recorded in `.harness/guides/adr.md.sha256` and a CI check fails if the content changes while its status is **Final**.
- **Changes after finalization:** any modification, extension, change of criterion, objective or scope must go in a new version of the guide, with its own status, version number, date and hash, approved by the architecture team.

### ADR PR checklist

- [ ] The ADR follows the template and has the next correlative number
- [ ] It records one decision, with context, alternatives (including doing nothing) and positive and negative consequences
- [ ] The type is correct; an `exception` states the guide, the rule, the scope, the mitigations and a review date
- [ ] The index of `docs/adr/` is updated, and supersession links are consistent in both directions
- [ ] The PR contains only the ADR and the index
- [ ] The status is *Accepted* or *Rejected* before merging, with the required approvals
- [ ] No secrets or personal data; written in English
