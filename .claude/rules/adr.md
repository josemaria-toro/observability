---
paths:
  - "docs/adr/**"
---

# ADRs

Before drafting an ADR, read `.harness/guides/adr.md`. Highlights:

- Use `docs/adr/0000-template.md`; name the file `NNNN-title-in-kebab-case.md` with the next correlative number (adr §4-5).
- Types: `decision` or `exception` (an exception to a guide needs a review date) (adr §2).
- You may draft an ADR as *Proposed*; never mark it *Accepted* or merge it, and never decide yourself that a deviation from a guide is acceptable (adr §8).
- Accepted ADRs are immutable: supersede them with a new ADR instead of editing (adr §6).
- The PR contains only the ADR and the update of `docs/adr/README.md` (adr §7).
