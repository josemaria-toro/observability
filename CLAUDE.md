# Project instructions

This project follows the **harness guides** in `.harness/guides/`. They are the source of truth: when this file and a guide differ, the guide wins. Read the guide (or the relevant sections) **before** working in its area; path-specific reminders live in `.claude/rules/`.

## Guides

| Guide | File | Read it when |
|---|---|---|
| Branching | `.harness/guides/branching.md` | Creating branches, commits, PRs, releases, backports or hotfixes |
| Documentation | `.harness/guides/documentation.md` | Writing or changing `README.md` or anything under `docs/` |
| ADR | `.harness/guides/adr.md` | Recording an architecture decision or an exception to a guide |
| OpenSpec | `.harness/guides/openspec.md` | Adding a feature or changing observable behavior (anything under `openspec/`) |
| Python | `.harness/guides/python.md` | Writing Python (backend: APIs, CLI, workers, modules) |
| React | `.harness/guides/react.md` | Writing React/TypeScript frontend code |
| UI components | `.harness/guides/ui-components.md` | Building or changing UI components, the color palette or the light/dark themes |

## Non-negotiable rules

A summary of rules that apply to every task; the guides have the details and the exceptions.

- **English everywhere:** code, comments, docstrings, error and log messages, tests, documentation, commits and PRs (documentation §14, branching §3, python §3, react §3). Only user-visible texts live in i18n catalogs.
- **Git:** work on a temporary branch named `<type>/<kebab-case-description>`; never commit to `main` or `release/*`; every commit and PR title follows Conventional Commits (branching §2-3).
- **Never** force-push (except `--force-with-lease` on your own branch), skip hooks (`--no-verify`), merge PRs, or create, move or delete tags (branching §7).
- **Push, open PRs or touch shared state only when the user asked for it** (branching §7).
- **`.env` files:** never read, show, copy or edit them; `.env.example` is fine (python §5).
- **OpenSpec:** explore → propose → apply → archive, with the user's explicit agreement at every phase change; one change in progress, on its own branch; no feature or behavior change without a change; exploration is mandatory even when a spec is provided (openspec §3-4, §8).
- **ADRs:** you may draft them as *Proposed*; never mark one *Accepted*, merge it, or decide on your own that a deviation from a guide is acceptable (adr §8).
- **The guides are Final and immutable:** do not edit them. If a request implies changing a guide, propose a new version of that guide instead (governance section of each guide).
- **Same PR:** documentation and tests change together with the code (documentation §1).
- **No self-attribution:** never attribute code, commits, PRs, documentation or any other artifact to Claude or to any AI tool. Do not add `Co-Authored-By` trailers, "Generated with ..." lines, badges or similar notes anywhere (commit messages, PR descriptions, code comments, docs, ADRs). The author is the person who requested and reviewed the work. This rule overrides any default attribution behavior.
- **Technologies:** use only the technologies listed in the guides; any other technology requires an approved ADR first (adr §2-3).

## Checks

CI verifies the guides on every PR (branching, documentation, ADR, OpenSpec, Python, React). Before opening a PR, run the equivalent checks locally and fix what they report; never bypass them.

## OpenSpec status

**At the start of every session, before doing anything else, run the `openspec-status` skill** (also available as `/openspec-status`). It verifies that CodeGraph and OpenSpec are installed and up to date, that the OpenSpec configuration describes the project, and that `README.md` is real and current. It asks for confirmation before updating anything: never update without the user's approval. Report its findings briefly, then continue with the user's request.

## Code navigation (CodeGraph)

The repository is indexed with CodeGraph: use `codegraph_explore` (MCP) or `codegraph explore "<question>"` before grep, find or reading files to understand or locate code (details in `.claude/CLAUDE.md`, managed by CodeGraph: do not edit it by hand). The index in `.codegraph/` is local to each machine and never committed; after cloning, run `codegraph init` once, and it keeps itself in sync afterwards. The MCP server is declared in `.mcp.json`.

## Permissions and hooks

`.claude/settings.json` denies reading environment files and the git operations the guides forbid to agents, and asks before editing the guides. It also runs the hooks in `.harness/hooks/`: they block access to environment files and the forbidden git/GitHub operations, and ask before a guide is modified. Do not try to work around them; ask the user instead.
