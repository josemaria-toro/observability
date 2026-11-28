---
paths:
  - "openspec/**"
---

# OpenSpec

Before working on a specification or a change, read `.harness/guides/openspec.md`. Highlights:

- Explore → propose → apply → archive; ask for the user's explicit agreement at every phase change (openspec §4.1-4.2).
- Exploration is mandatory, even when the user already provides a specification; review `docs/debt/` when it starts (openspec §4.1).
- One change in progress, on its own branch, archived in the same PR (openspec §4.3-4.4, §7).
- Never complete the flow with open questions: resolve them or, with the user's agreement, move them to `docs/debt/` (openspec §4.5).
- Specs describe observable behavior with `SHALL`/`MUST` requirements and Given–When–Then scenarios, in English (openspec §5, §10).
- Never edit `openspec/specs/` by hand; they change only through archiving a change (openspec §2).
- Use the `openspec` CLI; generated instruction files are updated only with `openspec update` (openspec §8).
- The project skills drive each phase: `/openspec-explore`, `/openspec-propose`, `/openspec-apply-change`, `/openspec-archive-change`, plus `/openspec-sync-specs` and `/openspec-update-change`. Never skip exploration.
