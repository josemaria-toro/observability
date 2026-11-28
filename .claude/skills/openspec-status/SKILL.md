---
name: openspec-status
description: Check the health of the harness in this repository and fix it with the user's confirmation. It verifies that the local git identity (the GitHub name and no-reply email used for commits) is set, that CodeGraph and OpenSpec are installed and on the latest stable version, that the OpenSpec configuration is customized for the project and not the default one, which phase of the OpenSpec flow the work is in (and whether to continue it or move on), and that README.md is real and up to date. Use when the user runs /openspec-status, or asks whether the git identity, the harness tooling, the OpenSpec configuration or the README are in order.
disable-model-invocation: true
allowed-tools: Bash(git rev-parse *), Bash(git config --local --get *), Bash(git config --get *), Bash(gh auth status*), Bash(gh api user *), Bash(gh api users/*), Bash(gh api --hostname *), Bash(curl -fsS https://api.github.com/users/*), Bash(npm view *), Bash(npm ls *), Bash(codegraph --version), Bash(codegraph status *), Bash(openspec --version), Bash(openspec validate *), Bash(openspec list *), Bash(openspec status *), Bash(git branch --show-current)
---

# OpenSpec status (harness health check)

Run the six checks below **in order**, collect the findings, and finish with the report of section 8. Never change anything that needs a confirmation before the user confirms it. Everything you write (README, OpenSpec configuration, messages saved in files) is in **English**, and nothing is attributed to Claude or to any AI tool (see `CLAUDE.md`).

About "LTS": neither CodeGraph nor OpenSpec publishes an LTS channel. In this skill the reference version is the **latest stable release**, i.e. the `latest` dist-tag on npm. Say so in the report the first time it matters.

## 1. Git identity of the repository

The **local** identity (the one stored in this repository's `.git/config`) is the one used for the commits made here. It is built from the person's **GitHub account**: their GitHub name and their GitHub **no-reply email**, so that no personal email address ends up in the history. On github.com the no-reply email is `<id>+<username>@users.noreply.github.com`; on GitHub Enterprise Cloud with data residency (`<subdomain>.ghe.com`) it is `<id>+<username>@users.noreply.<host>`.

1. Confirm that this is a git repository: `git rev-parse --is-inside-work-tree`. If it is not, report "not a git repository" and skip this check.
2. Detect the **GitHub host**: the host of `git remote get-url origin` when there is an `origin`; otherwise the host `gh auth status` reports (when it lists several, ask the user which one to use); otherwise `github.com`.
3. Read the local values: `git config --local --get user.name` and `git config --local --get user.email`.
   - Both set and the email ends with `@users.noreply.<host>` (or `@users.noreply.github.com`) → **OK**: show them in the report and ask nothing.
   - Both set but the email is **not** a GitHub no-reply address → report it as "set, not a GitHub no-reply address" and ask whether to keep it or replace it (continue with step 4 only if the user chooses to replace it).
   - Either one missing → continue with step 4.
4. Ask for the **GitHub username** with a single `AskUserQuestion` call:
   - if `gh` is installed and logged in (`gh auth status`; the login comes from `gh api --hostname <host> user --jq .login`), offer "Use the GitHub account logged in with gh: `<login>`" as the first option;
   - always offer "Skip for now", and let the user type the username through "Other";
   - validate the username before using it: 1 to 39 characters, only letters, digits and hyphens, no leading or trailing hyphen. If it is invalid, ask again.
5. Look the account up in the GitHub API of that host: `gh api --hostname <host> users/<username>` when `gh` is available; without `gh`, only for github.com, `curl -fsS https://api.github.com/users/<username>`. Read exactly three fields from the JSON answer: `login` (use it as the canonical spelling of the username), `id` (a number) and `name` (it may be `null` or empty). Send nothing else to GitHub. If the lookup fails (unknown user, no network, rate limit), say so and stop this check without configuring anything.
6. Build the identity:
   - **name:** the `name` field. When it is `null` or empty, ask the user for their full name (offer "Use the GitHub username as the name" as an option, and let them type the name through "Other");
   - **email:** `<id>+<login>@users.noreply.github.com` on github.com, `<id>+<login>@users.noreply.<host>` on any other host. For a self-hosted GitHub Enterprise Server the no-reply domain can be configured differently: tell the user which address you built and let them correct it through "Other" before writing it.
7. Validate before writing:
   - neither value contains a newline, a quote, a backtick, `$` or any control character;
   - the identity belongs to a **person**: reject a login or name that contains `claude`, `anthropic`, `copilot`, `openai` or `chatgpt`, or that ends with `[bot]` or `-bot` (commits are never attributed to an AI tool).
8. Configure it for **this repository only**: `git config --local user.name "<name>"` and `git config --local user.email "<email>"`. Never use `--global` or `--system`, and do not touch signing, hooks or any other git setting.
9. Verify by reading both values back with `git config --local --get ...`.

Never take the identity from the operating system, from other files or from your own context: it comes from the GitHub account the user named, from the GitHub API of the host you detected, and from their answers.

## 2. CodeGraph: installed and up to date

1. Installed version: `codegraph --version`. If the command is not found, it is **not installed**.
2. Latest stable version: `npm view @colbymchenry/codegraph version`. If npm cannot reach the registry, report the version as **unknown** and do not propose an update.
3. Compare (semantic versioning). Equal or newer than the latest → **OK**. Older, or not installed → ask in section 7 for confirmation.

## 3. OpenSpec: installed and up to date

1. Installed version: `openspec --version`. If the command is not found, it is **not installed**.
2. Latest stable version: `npm view @fission-ai/openspec version`. Same rules for an unreachable registry.
3. Compare as in section 2. Older, or not installed → ask in section 7 for confirmation.

## 4. OpenSpec configuration: customized or default

Read `openspec/config.yaml`. If `openspec/` does not exist, report "OpenSpec is not initialized in this repository" and stop this check (offer `openspec init --tools claude --language English --scope project` as a next step, but do not run it without confirmation).

The configuration is **still the default** when its `context:` lacks a `Project:` line (the project's own description). A `context:` that only holds the language rules, or the harness rules without a `Project:` block, counts as default. The `rules:` and `operations:` sections that come from the OpenSpec guide are **kept as they are**.

When it is the default:

1. Ask the user for the project information with a single `AskUserQuestion` call (up to 4 questions; the user types free text through "Other"):
   - **Project name and purpose:** what the project is and what it is for, in one or two sentences.
   - **Project type:** backend in Python (API, CLI, worker, module), frontend in React, both, or other.
   - **Stack and integrations:** main technologies, databases, brokers, external systems. Remind them that a technology not listed in the guides needs an accepted ADR (ADR guide).
   - **Domain and constraints:** key domain terms and any regulatory or operational constraint (optional).
2. Add a `Project:` block at the **top** of `context:` in `openspec/config.yaml`, keeping the existing text and the other keys untouched, for example:

   ```yaml
   context: |
     Project: <name>. <purpose>
     Type: <type>. Stack: <technologies and integrations>.
     Domain terms: <terms and meanings>.   # only if the user gave any
     Constraints: <constraints>.           # only if the user gave any
     Language: English. ...
   ```

   Write only what the user told you; never invent project facts. Keep it short: the context is injected into every OpenSpec artifact.
3. Validate: `openspec validate --all --strict` must still succeed, and the file must remain valid YAML.

If a `Project:` line already exists, the configuration is customized: report **OK** and do not ask anything.

## 5. OpenSpec phase: where the work stands

Skip this check when `openspec/` does not exist. The flow of the OpenSpec guide is **explore → propose → apply → archive**, and **every move to the next phase needs the explicit agreement of the user** (guide, 4.2). The repository shows how far the work has got, but it can never show whether the user agreed, so this check ends with a suggestion, never with an automatic advance.

1. List the changes in progress: `openspec list --json` (field `changes`, each with `name`, `completedTasks`, `totalTasks` and `status`: `no-tasks`, `in-progress` or `complete`).
2. Decide the situation:
   - **No change in progress** → phase **explore** (exploration leaves no artifacts, so nothing in the repository shows it). Suggest starting or continuing the exploration with `/openspec-explore`, and mention that, when it starts, `docs/debt/` must be reviewed and offered to the user (guide, 4.1).
   - **More than one change in progress** → report that the guide allows only one (4.3), list them, and ask the user which one to continue or which to abandon. Do not suggest advancing any of them.
   - **One change in progress** → continue with step 3.
3. For that change run `openspec status --change <name> --json` (fields `isPlanningComplete`, `isComplete` and `artifacts`, each with `id` and `status`: `done`, `ready` or `blocked`) and place it:

   | Situation | Phase | Is the phase finished? |
   |---|---|---|
   | `isPlanningComplete` is false: some of proposal, specs, design, tasks are not `done` | **propose** | No: name the artifacts that are `ready` or `blocked` |
   | planning complete and `completedTasks` is 0 | **end of propose** | Yes, awaiting agreement to apply |
   | `completedTasks` between 1 and `totalTasks - 1` | **apply** | No: name how many tasks are left and the next one |
   | `completedTasks` equals `totalTasks` (`status` is `complete`) and the change is still active | **end of apply** | Yes, awaiting agreement to archive |

4. Also check the three things that block moving on: **open questions** (search the artifacts of the change for an "Open Questions" section with content: they must be resolved or, with the user's agreement, moved to `docs/debt/`, guide 4.5), **validation** (`openspec validate <name> --strict` must pass) and the **branch** (`git branch --show-current` must be a temporary branch, not `main` or `release/*`, guide 4.4; report it otherwise).
5. Suggest what to do, following this rule:
   - **The phase is not finished** → suggest **continuing in the current phase** and say exactly what is left: complete the missing artifacts with `/openspec-propose` (or revise them with `/openspec-update-change`), or keep implementing the tasks with `/openspec-apply-change`.
   - **The phase is finished** → show the user what the phase produced (artifacts and task progress, open questions, validation result) and ask with `AskUserQuestion` whether they **agree to move to the next phase** (apply after propose, archive after apply). Options: "Yes, move on", "Not yet, stay in the current phase" and "Go back to the previous phase".
     - **Yes** and nothing blocks (no open question, validation passes) → suggest the next step: `/openspec-apply-change` or `/openspec-archive-change`. If something blocks, say what and suggest resolving it first.
     - **Not yet** → suggest staying in the current phase to review or change the artifacts (`/openspec-update-change`) and ask for their agreement again later.
     - **Back** → suggest the skill of the previous phase.
   - The agreement is **per phase**: never reuse an earlier agreement, and silence is not agreement.
6. Only suggest the next step; do **not** start it. The user decides whether to run the suggested skill.

## 6. README.md: real and up to date

`README.md` is **not up to date** when any of these holds:

- it does not exist, or it is the template default (a title and fewer than 6 non-empty lines, for example only `# harness-template`);
- it lacks any of the sections required by the documentation guide (section 3): **purpose**, **requirements**, **getting started**, **configuration**, **commands**, and a **link to the documentation index** (`docs/README.md`, only required when that file exists);
- it contains placeholders (`TODO`, `TBD`, `<project-name>`, "your project", lorem ipsum);
- a command it documents does not exist in the repository (a `pnpm` script missing from `package.json`, a tool missing from `pyproject.toml`, a script that is not in the repository), or the repository has commands that it does not mention.

When it is not up to date, **update it**:

1. Reuse the project information from section 4 if you asked for it; otherwise read what the repository already says (`openspec/config.yaml`, `pyproject.toml`, `package.json`, `.env.example`, `.pre-commit-config.yaml`, `.github/workflows/`) and ask the user only for what is missing (purpose, audience).
2. Write or fix `README.md` in English with, at least: **Purpose**, **Requirements** (tools and versions: Python, Node, `uv`, `pnpm`, CodeGraph, OpenSpec, as applicable), **Getting started** (install, configure, run, with commands that work), **Configuration** (environment variables by reference to `.env.example`, without values), **Commands** (checks, tests, build), and links to `docs/README.md` when it exists and to `.harness/guides/`.
3. Take every command from the repository itself (`package.json` scripts, `pyproject.toml`, workflows). Never invent a command, a version or a feature. Never read, quote or copy environment files; `.env.example` is the only one you may use.
4. Respect the documentation guide: Markdown, a title, a purpose right after it, short sentences, commands in code blocks.
5. If the README was already in good shape and only a few parts are stale, change only those parts.

## 7. Updates that need confirmation

After the checks, if CodeGraph or OpenSpec need to be installed or updated, ask with **one** `AskUserQuestion` call (one question per tool, options: update / skip) before running anything. Show the installed and the latest version in the question. Only run what the user accepted:

- **CodeGraph:** `codegraph upgrade` (or `npm install --global @colbymchenry/codegraph@latest` when it is not installed). Afterwards, open `.claude/settings.json`: the `UserPromptSubmit` hook must be `codegraph prompt-hook`; if the upgrade rewrote it as `codegraph.cmd prompt-hook`, restore the portable form. Then run `codegraph sync`.
- **OpenSpec:** `npm install --global @fission-ai/openspec@latest`, then `openspec update` in the repository (it regenerates the project skills), then `openspec validate --all --strict`. Tell the user that the regenerated files under `.claude/skills/` and `.agents/skills/` need to be committed, and that `openspec/config.yaml` is not touched by the update.

If an update fails, show the error and stop; do not try other installation methods.

## 8. Report

Finish with a short table and the actions taken. Be factual: if something was skipped or could not be checked, say so.

| Check | Found | Latest / expected | Status | Action |
|---|---|---|---|---|
| Git identity (local) | name and email, or "not set" | GitHub name and no-reply email of the detected host, belonging to a person | OK / configured / skipped | what was configured |
| CodeGraph | installed version or "not installed" | latest stable | OK / outdated / unknown | updated, skipped by the user, or none |
| OpenSpec | installed version or "not installed" | latest stable | OK / outdated / unknown | updated, skipped by the user, or none |
| OpenSpec configuration | default or customized | `Project:` block present | OK / updated | what was added |
| OpenSpec phase | explore, propose, apply or archive, with the change name and progress | one change at a time, no open questions, validation passes, temporary branch | continue / awaiting agreement / blocked | suggested next step (not started) |
| README.md | missing, default, stale or fine | required sections, no placeholders, real commands | OK / updated | what changed |

List the files you modified, remind the user that nothing has been committed, and mention any follow-up (for example "commit the regenerated OpenSpec skills"). The git identity lives in `.git/config`, so it is not part of any commit; the no-reply email is public by design, as it is the one GitHub shows for the account.
