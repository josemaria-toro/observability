# Branching guide

| | |
|---|---|
| **Status** | Final |
| **Version** | 1.0.0 |
| **Finalization date** | 2026-11-26 |
| **Owners** | Architecture team |
| **Changes after finalization** | Once finalized, the guide cannot be modified; changes require a new version |

Guide for organizing the branches, commits, PRs and releases of the repositories. It is language-independent.

Rules marked **MUST** are mandatory; **SHOULD** are recommendations with justified exceptions.
Commits and PR titles **MUST** follow [Conventional Commits](https://www.conventionalcommits.org/) (section 3).
Git on GitHub is assumed (protected branches, *rulesets*, PRs and *Actions*); on another platform, use the equivalent mechanism.

## 1. Branch model

One main, persistent branch (`main`), **one permanent release branch per version** (`release/<major>.<minor>.<revision>`) and temporary working branches that originate from them.

```
                  feature/add-orders       bug/fix-total
                 ┌──●──●──●──┐            ┌──●──┐
 main    ──●──●──●┴───────────●──●──●──●───┴─────●──●──●──▶    (always deployable)
                        \
 release/1.4.0           ●──●──●  ← tag v1.4.0 · frozen on publication
                                 \
 release/1.4.1                    ●──●  ← tag v1.4.1 · frozen
                                       \
 release/1.4.2                          ●──●──  ← open: receives fixes and hotfixes
                                      (cut from release/1.4.1 · tag v1.4.2 on publication)
```

| Branch | Persistent | Created from | Merged into | Purpose |
|---|---|---|---|---|
| `main` | Yes | — | — | Continuous development. Always in a deployable state. |
| `release/<major>.<minor>.0` | Yes | `main` | — | Prepares and publishes a **new** version (`MINOR` or `MAJOR`). |
| `release/<major>.<minor>.<revision>` (`revision` > 0) | Yes | the previous release of the same line (`release/<major>.<minor>.<revision-1>`) | — | Prepares and publishes a **revision** (patch) of an already published version. |
| `feature/*` | No | `main` | `main` | New functionality. |
| `bug/*` | No | `main` | `main` (and *backport* to the open release) | Fix for a non-urgent defect. |
| `chore/*` | No | `main` | `main` | Maintenance with no functional change: refactor, dependencies, CI, tests, documentation, build. |
| `hotfix/*` | No | the **open** `release/*` of the affected line | that `release/*` (and then `main`) | **Urgent** fix for a defect in production. |

- An **open release** is a `release/*` branch that has been created and whose version has not yet been published (it has no final tag). It is the only one that accepts PRs. In each `<major>.<minor>` line there is **at most one open release** at a time.
- Once **published** (tag `v<major>.<minor>.<revision>`), the branch is **frozen**: it accepts no more commits or PRs, but it is **not deleted**. It is the immutable reference of what was published.

### Model diagram

Complete example walkthrough: a *feature* and a *bug* on `main`, the cut of `release/1.4.0` and the *backport* of the fix, the `release/1.4.1` revision with a *hotfix* that is merged back into `main`, and the cut of a new version `release/1.5.0`.

```mermaid
gitGraph
    commit id: "feat(orders): add orders"
    commit id: "chore(ci): add pipeline"
    branch "feature/abc-123-add-invoices"
    commit id: "feat(invoices): add model"
    commit id: "test(invoices): add cases"
    checkout main
    merge "feature/abc-123-add-invoices" id: "feat(invoices): add invoices"
    branch "release/1.4.0"
    checkout main
    branch "bug/null-order-total"
    commit id: "fix(orders): handle null total"
    checkout main
    merge "bug/null-order-total" id: "fix(orders): null total (main)"
    checkout "release/1.4.0"
    branch "bug/null-order-total-rel-1.4.0"
    cherry-pick id: "fix(orders): handle null total"
    checkout "release/1.4.0"
    merge "bug/null-order-total-rel-1.4.0" id: "fix(orders): null total (1.4.0)" tag: "v1.4.0"
    checkout main
    commit id: "feat(payments): add payments"
    checkout "release/1.4.0"
    branch "release/1.4.1"
    branch "hotfix/payment-timeout"
    commit id: "fix(payments): timeout"
    checkout "release/1.4.1"
    merge "hotfix/payment-timeout" id: "fix(payments): timeout (1.4.1)" tag: "v1.4.1"
    checkout main
    branch "hotfix/payment-timeout-main"
    cherry-pick id: "fix(payments): timeout"
    checkout main
    merge "hotfix/payment-timeout-main" id: "fix(payments): timeout (main)"
    branch "release/1.5.0"
    commit id: "release 1.5.0" tag: "v1.5.0"
    checkout main
    commit id: "feat(orders): next work"
```

How to read it:

- `main` is the main horizontal line; everything originates from it except revisions, *backport* branches and *hotfixes*, which originate from a release.
- **`release/1.4.0` is created from `main`** (new version). The fix was made first on `main` and carried to the release with `cherry-pick` from a `-rel-1.4.0` branch (*main first*). The `v1.4.0` tag is created on the release and freezes it.
- **`release/1.4.1` is created from `release/1.4.0`** (revision). The *hotfix* originates from the open release and is merged into it; the `v1.4.1` tag freezes it. It is then merged back into `main` with a `-main` branch.
- **`release/1.5.0` is created from `main`**, not from the previous release, because it is a new version.
- The `feature/*`, `bug/*`, `chore/*` and `hotfix/*` branches are short-lived and deleted when merged; the `release/*` branches are permanent.
- Simplification of the drawing: integrations are drawn as *merges* to show where each change comes from, but in the real repository they are done with ***squash*** (a single commit on the target branch). For the same reason, the *cherry-pick* is drawn from the commit of the temporary branch; in practice the resulting *squash* commit on the target is picked (`git cherry-pick -x <sha>`).

General rules:

- There **MUST** be a single `main` branch; `develop`, `master` and parallel integration branches do not exist.
- There **MUST NOT** be direct commits on `main` or `release/*`: every change enters through a PR from a temporary branch.
- Temporary branches **MUST** be **short-lived**: they are merged and deleted. They **SHOULD** be merged in fewer than 5 working days; if the work is larger, it is split into small PRs and anything incomplete is hidden behind a *feature flag* so that `main` remains deployable.
- One branch = one purpose. A feature, a fix and a refactor are not mixed in the same branch.

## 2. Branch naming

Format: `<type>/<description-in-kebab-case>`

- `<type>` is one of `feature`, `bug`, `chore`, `hotfix`.
- `<description>` in English and lowercase, with letters (ASCII, no accents or `ñ`), digits and hyphens, brief and descriptive. It **SHOULD** start with the issue identifier if there is one (`feature/abc-123-add-orders-endpoint`).
- Maximum 60 characters in total. No spaces, uppercase letters, underscores or additional slashes.
- *Backport* and re-integration branches: the branch keeps its type and adds a suffix (see section 5): `-rel-<major>.<minor>.<revision>` (version of the target release) or `-main`.

| Correct | Incorrect |
|---|---|
| `feature/abc-123-add-orders-endpoint` | `Feature/AddOrders` (uppercase) |
| `bug/null-order-total` | `fix_null_total` (no type, underscore) |
| `chore/bump-http-client` | `josema/tests` (person's name) |
| `hotfix/payment-timeout` | `hotfix` (no description) |
| `bug/null-order-total-rel-1.4.2` (backport to release 1.4.2) | `backport-1.4` |

Persistent branches: `main` and `release/<major>.<minor>.<revision>` (for example `release/1.4.2`). **Release branches always follow the `<major>.<minor>.<revision>` pattern**: three integers without leading zeros, with no `v` prefix or suffixes (`release/1.4` and `release/v1.4.2` are incorrect).

Reference regular expressions (for the *ruleset* and the CI check):

```
temporary  : ^(feature|bug|chore|hotfix)/[a-z0-9]+(-[a-z0-9]+)*(-rel-(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)|-main)?$   (length ≤ 60)
release    : ^release/(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$
tags       : ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-rc\.[1-9][0-9]*)?$
```

The tag of a release is `v` + the version of its branch: `release/1.4.2` → `v1.4.2` (candidates: `v1.4.2-rc.1`).

## 3. Commits and Pull Requests

### Commits on the temporary branch
- Small, atomic commits that explain the *why*. The repository hooks (format, lint, types and unit tests) run on every commit and must pass.
- **Every commit MUST follow Conventional Commits** (see below), not only the one that ends up on `main`. A commit with another format is rejected by the local hook and by CI.
- You **MUST NOT** skip the hooks (`--no-verify`) or commit signing if the repository requires it.
- The intermediate commits of the branch **disappear** when merged with *squash*, but their messages still follow Conventional Commits: this eases review, the branch `git log` and *cherry-picks*.
- Rewriting the history of **your own** temporary branch is allowed (`git push --force-with-lease`) as long as nobody else shares it.

### Message: Conventional Commits (mandatory)
**Using [Conventional Commits 1.0.0](https://www.conventionalcommits.org/) is mandatory in all commits** of any branch and in the **PR title**. Since integration is by *squash*, the PR title is the message of the commit that ends up on `main` (and from which the version is calculated).

```
<type>(<optional scope>)<!>: <summary>

<optional body: what changes and why>

<optional footers: Refs: ABC-123 · BREAKING CHANGE: description>
```

**Header rules**
- Allowed types: `feat`, `fix`, `perf`, `refactor`, `docs`, `test`, `ci`, `build`, `style`, `chore`, `revert`. No others are accepted.
- Optional scope, lowercase, in parentheses (`feat(orders): ...`): module, use case or affected area.
- Summary in the imperative and lowercase, with no trailing period. The whole line has **at most 72 characters**.
- Body separated by a blank line, with lines of up to 100 characters, explaining the why.
- Footers in `Token: value` format (`Refs: ABC-123`, `Co-authored-by: ...`).
- **Language:** the whole message (summary, body and footers), the **PR title** and the **PR description** **MUST** be written in English, like the branch description (section 2). The Conventional Commits types are already English.
- A breaking change is marked with `!` after the type/scope (`feat(api)!: ...`) and/or with the `BREAKING CHANGE:` footer. It requires MAJOR and can only enter `main`, never an already published release.
- Reverts use `revert: <summary of the reverted commit>` with the hash in the body; the default `git revert` message is rewritten.

Reference regular expression for the header (it does not check lowercase; the commit CI check does, e.g. with the `subject-case` rule of `commitlint`):

```
^(?=.{1,72}$)(feat|fix|perf|refactor|docs|test|ci|build|style|chore|revert)(\([a-z0-9._/-]+\))?!?: [^\s](.*[^.\s])?$
```

Examples:

| Correct | Incorrect |
|---|---|
| `feat(orders): add orders endpoint` | `Add orders endpoint` (no type) |
| `fix(payments): retry on gateway timeout` | `fix: Fixed the bug.` (past tense, uppercase, period) |
| `refactor(domain): extract order total calculation` | `feature: new stuff` (type not allowed) |
| `feat(api)!: rename customerId to clientId` | `WIP` / `changes` / `update` |
| `chore(deps): bump http-client to 2.3` | `fix(Orders): ...` (uppercase scope) |

**Commit type and effect on the version**

| Type | SemVer effect | Appears in release notes |
|---|---|---|
| `feat` | MINOR | Yes (*Features*) |
| `fix`, `perf` | PATCH | Yes (*Fixes*, *Performance*) |
| `!` / `BREAKING CHANGE` | MAJOR | Yes (*Breaking changes*) |
| `refactor`, `docs`, `test`, `ci`, `build`, `style`, `chore`, `revert` | none | No (except `revert` of a `feat`/`fix`) |

**Consistency with the branch type.** The **PR title** (the `main` commit) **MUST** match the branch type; intermediate commits may use any valid type (e.g. `test:` or `refactor:` inside a `feature/*`).

| Branch type | Allowed types in the PR title |
|---|---|
| `feature/*` | `feat` |
| `bug/*`, `hotfix/*` | `fix` (or `perf` if it is a performance improvement) |
| `chore/*` | `chore`, `refactor`, `docs`, `test`, `ci`, `build`, `style`, `perf` |

### Pull Requests
- A PR to `main` (or to `release/*`, see section 5) **MUST** be opened to integrate any change. It can be opened as *draft* from the start.
- One PR = one small, coherent change (it **SHOULD** fit in a review of fewer than 400 modified lines, not counting generated files).
- The description includes: what and why, how it was tested, a link to the issue, impact on configuration/migrations, and the repository's PR checklist.
- Requirements to merge (enforced by branch protection, section 4):
  - at least **1 approval** from someone other than the author (2 on `release/*`), and review by the affected *code owners*;
  - all CI checks green, with the branch up to date with the target;
  - all conversations resolved.
- **Merge strategy: *Squash and merge*.** It is the only one allowed. The commit message is the PR title plus its summarized description. *Merge commits* and *rebase merge* are disabled.
- The temporary branch **MUST** be deleted when merged (automatic deletion enabled).
- Nobody merges their own PR without approval. AI agents **MUST NOT** merge PRs.

### Keeping the branch up to date
- Before opening the PR, and if `main` has moved forward, the branch is updated with `git rebase origin/main` (or `main` is merged into the branch if there are complex conflicts; *squash* absorbs both cases).
- Conflicts are resolved on the temporary branch, never on the target.

## 4. Branch and tag protection

They are configured with repository *rulesets* and managed by the architecture team.

| Rule | `main` | `release/*` | Temporary |
|---|---|---|---|
| Changes only via PR | ✔ | ✔ | — |
| Minimum approvals | 1 | 2 | — |
| *Code owners* review | ✔ | ✔ | — |
| Mandatory CI checks and up-to-date branch | ✔ | ✔ | — |
| Conversations resolved | ✔ | ✔ | — |
| *Squash merge* only | ✔ | ✔ | — |
| Linear history | ✔ | ✔ | — |
| *Force push* forbidden | ✔ | ✔ | allowed only to the author (`--force-with-lease`) |
| Branch deletion forbidden | ✔ | ✔ | deleted when merged |
| Restrict creation by name pattern | — | only `release/<major>.<minor>.<revision>` | only `<type>/<description>` |
| Lock (no commits or PRs) after publishing the version | — | ✔ (when the final tag is created) | — |

- The mandatory checks are those defined by the repository: quality (format, lint, types and unit tests with the required minimum coverage), integration and e2e. They apply to PRs to `main` **and also to PRs to `release/*`**.
- **`v*` tags:** only the release process creates them (section 6); they are **immutable** (not moved or deleted) and **SHOULD** be annotated and signed.

## 5. Workflows

### 5.1 Feature, bug and chore (normal flow)

```bash
git switch main && git pull --ff-only
git switch -c feature/abc-123-add-orders-endpoint
# ... small commits (hooks on every commit) ...
git fetch origin && git rebase origin/main
git push -u origin feature/abc-123-add-orders-endpoint
# open PR → main, title "feat(orders): add orders endpoint"; squash merge after approval and CI
```

### 5.2 Fix affecting published versions: *main first* + backport

Rule: **every fix enters `main` first** and is then carried to the **open release** of each affected line, so that no fix is lost in later versions.

1. The fix is made with `bug/<description>` → PR to `main` (squash). Note which maintained `<major>.<minor>` lines are affected.
2. For each affected **and maintained** line, locate its open release. If there is none, **one is opened** by cutting it from the last published release of that line (see 6, step 4).
3. The *backport* is done with a branch that originates from the open release and picks the commit from `main`:

```bash
git switch release/1.4.2 && git pull --ff-only          # open release of the 1.4 line
git switch -c bug/null-order-total-rel-1.4.2
git cherry-pick -x <sha-of-the-squash-on-main>
git push -u origin bug/null-order-total-rel-1.4.2
# PR → release/1.4.2, same title as the original; 2 approvals, full CI
```

- `-x` records the original commit. The *backport* **must not** contain anything other than the fix.
- **OpenSpec in a *backport*:** a *backport* **does not** open a new OpenSpec change. A bug fix that does not alter the specified contract carries only code and tests. A fix that corrected a spec that was incorrect or incomplete (OpenSpec guide, section 3) may also carry, as part of the fix, the corrective effect on `openspec/specs/` for the affected capabilities: only `MODIFIED` requirements, never `ADDED` or `REMOVED` ones, since those are new behavior. Conflicts with the specs of the release (which are older than those of `main`) are resolved in the *backport* branch. The artifacts of the original change (`openspec/changes/`, including its archive) are **never** backported.
- Only `fix`, targeted `perf` and the `ci`/`build`/`docs` changes that are necessary are *backported*. **Never `feat`** or breaking changes. A revision (patch) contains only fixes.

### 5.3 Hotfix: urgent defect in production

Exception to *main first*: when production runs a published version and cannot wait, the *hotfix* originates from **the open release of the affected line**, not from `main`.

```bash
# If there is no open release in the 1.4 line, cut it from the last published one (1.4.1):
git switch release/1.4.1 && git pull --ff-only
git switch -c release/1.4.2 && git push -u origin release/1.4.2

# The hotfix originates from the open release:
git switch -c hotfix/payment-timeout
# fix + regression test
# PR → release/1.4.2 (title "fix(payments): ..."), priority review; after merging, v1.4.2 is published
```

It **MUST** then be merged back into `main` (and into the other affected maintained lines) so that it does not reappear:

```bash
git switch main && git pull --ff-only
git switch -c hotfix/payment-timeout-main
git cherry-pick -x <sha-of-the-hotfix-on-release>
# PR → main
```

- The *hotfix* **MUST** include a regression test and be documented in the PR (cause, impact, mitigation).
- The issue is not closed until the fix is published in the release, in `main` and in the affected maintained lines.
- If the defect is only in `main` and in no published version, it is not a *hotfix*: it is a normal `bug/*`.

## 6. Releases and versioning

**SemVer** `MAJOR.MINOR.PATCH`, derived from Conventional Commits: `feat` → MINOR, `fix`/`perf` → PATCH, breaking change → MAJOR. On the release branch the third number is called **revision** (`<major>.<minor>.<revision>`) and matches `PATCH`.

- **One permanent release branch per version**, with the pattern `release/<major>.<minor>.<revision>` (`release/1.4.2`). The version tag is `v` + the version of the branch (`v1.4.2`) and is created **on that branch**, never on `main`.
- Origin rules:
  - `release/<major>.<minor>.0` (new version, `MINOR` or `MAJOR`) **is created from `main`**.
  - `release/<major>.<minor>.<revision>` with `revision` > 0 **is created from the previous release of its line** (`release/1.4.2` is created from `release/1.4.1`), so that it contains everything previously published in that line.
- The version **SHOULD** be derived from the git tag (for example with a VCS-based versioning plugin of the ecosystem) and not edited by hand in the project manifest.
- An API version change (`/api/v2`) is independent of the package's SemVer: adding `/api/v2` alongside `/api/v1` is compatible (MINOR); removing `/api/v1` is MAJOR.

### Release lifecycle

1. **Cutting a new version.** When `main` contains what is to be published, `release/<major>.<minor>.0` is created from the chosen `main` commit (the *ruleset* protects it on creation). `main` moves on with the next version.
   ```bash
   git switch main && git pull --ff-only
   git switch -c release/1.4.0 && git push -u origin release/1.4.0
   ```
2. **Stabilization.** Until it is published, only fixes enter the release, by *backport* (5.2). **No new functionality enters.** Candidates can be tagged: `v1.4.0-rc.1`.
3. **Publication.** The release owner creates the annotated, signed tag on the branch and publishes the notes (generated from the commits). The final tag **freezes** the branch.
   ```bash
   git switch release/1.4.0 && git pull --ff-only
   git tag -a -s v1.4.0 -m "Release 1.4.0" && git push origin v1.4.0
   ```
4. **Cutting a revision.** To publish a patch, the next branch of the line is created **from the previous published release** (only one can be open per line):
   ```bash
   git switch release/1.4.0 && git pull --ff-only
   git switch -c release/1.4.1 && git push -u origin release/1.4.1
   ```
   Fixes and hotfixes are merged into `release/1.4.1` (5.2 and 5.3), and on publication `v1.4.1` is tagged and the branch is frozen. And so on: `release/1.4.2` from `release/1.4.1`, etc.
5. **End of life (EOL).** When a line stops being maintained, this is documented and no more revisions of it are cut. Its branches remain frozen and its tags are kept. **Release branches are never deleted.**

### Maintained lines
Each project documents in its `README` or `SUPPORT.md` which `<major>.<minor>` lines it maintains. The latest `MINOR` and the previous one **SHOULD** be maintained; maintaining more lines in parallel multiplies the *backports* and must be justified.

## 7. AI agents

Agents (Claude Code and others) work under the same rules as people, plus these restrictions:

- Always on a **temporary branch** named as in section 2; never direct commits on `main` or `release/*`.
- They **MUST NOT:** *force push* (except `--force-with-lease` on their own temporary branch), delete protected branches, move or delete tags, skip hooks (`--no-verify`), create release tags or **merge PRs**.
- **All their commits and PR titles follow Conventional Commits**, like those of people.
- They may open PRs (ideally as *draft*) with a Conventional Commits title and a complete description; a person decides on the merge.
- In the face of an urgent defect, the agent **prepares** the `hotfix/*` branch and the PR, but does not decide by itself that something is a *hotfix*: a person confirms it.
- Actions that affect a shared repository (push, PR, tags) require that the person has requested them.

## 8. Automated verification

So that the rules are enforced by tooling and not only by convention, the repository **MUST** include these controls:

- **Branch and tag ruleset** with the rules of section 4 and the regular expressions of section 2.
- **Local `commit-msg` hook** (with `pre-commit`, installed with `default_install_hook_types: [pre-commit, commit-msg]`): rejects the commit if the header does not comply with Conventional Commits. It is the first barrier; CI does not rely on it.
- **Commits CI check:** validates the message of **all commits** of the PR (`git log origin/main..HEAD`) with the regular expression of section 3 (e.g. with `commitlint` or `conventional-pre-commit`).
- **Branch name and PR title CI check:** the branch matches the regular expression; the title is Conventional Commits and its type is consistent with the branch type.
- **Backport CI check:** a PR to `release/*` contains only `fix`, `perf`, `ci`, `build` or `docs` commits, and references (`cherry-pick -x`) a commit already present on `main`, except for *hotfixes*; under `openspec/` it only touches `openspec/specs/`. Only PRs to an **open** release (without a final tag) are accepted.
- **Release branch and tag CI check:**
  - the branch name matches `release/<major>.<minor>.<revision>`;
  - `release/X.Y.0` descends from `main`, and `release/X.Y.Z` with `Z` > 0 contains the tag `vX.Y.(Z-1)`;
  - there is only one open release per `X.Y` line;
  - the `vX.Y.Z` tag is created on the `release/X.Y.Z` branch and its version matches that of the branch.
- Agent hooks that prevent `git push --force`, `git push` to `main`/`release/*`, `--no-verify` and the deletion of protected branches or tags.

## 9. Quick summary

| I want to… | Branch | Created from | PR to | Title |
|---|---|---|---|---|
| Add functionality | `feature/…` | `main` | `main` | `feat(...)` |
| Fix a defect | `bug/…` | `main` | `main` + *backport* to the open release | `fix(...)` |
| Maintenance, refactor, CI, docs | `chore/…` | `main` | `main` | `chore\|refactor\|docs\|ci\|…` |
| Carry a fix to the open release 1.4.2 | `bug/…-rel-1.4.2` | `release/1.4.2` | `release/1.4.2` | same as the original |
| Urgently fix a defect in production (1.4 line) | `hotfix/…` | `release/1.4.2` (open) | `release/1.4.2`, then `main` (`hotfix/…-main`) | `fix(...)` |
| Publish a new version | `release/1.5.0` + tag `v1.5.0` | `main` | — | — |
| Publish a revision (patch) | `release/1.4.3` + tag `v1.4.3` | `release/1.4.2` | — | — |

## 10. Guide governance

- **Owners:** the architecture team.
- **Lifecycle:** *Draft* (editable) → *Final*. This guide is **Final at version `1.0.0`**, finalized on 2026-11-26: **it cannot be modified**.
- **File protection:** its SHA-256 hash is recorded in `.harness/guides/branching.md.sha256` and a CI check fails if the content changes.
- **Changes after finalization:** any modification, extension, **change of criterion**, objective or scope must go in a new version.
