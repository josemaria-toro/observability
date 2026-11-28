---
paths:
  - "**/*.ts"
  - "**/*.tsx"
  - "package.json"
  - "vite.config.*"
---

# React

Before writing or changing frontend code, read `.harness/guides/react.md` (the sections for the area you touch). Highlights:

- TypeScript in strict mode, function components and hooks only, organization by feature (react §1-3).
- Code, comments, TSDoc, error and log messages, and tests in English; user-visible text only through i18n catalogs (react §3, §7).
- Server state with TanStack Query, API responses validated with Zod at the edge (react §4-5).
- Accessibility to WCAG 2.2 AA and the security rules (react §8, §10).
- Tests are mandatory, coverage at least 80 %, commit hooks run lint, types and tests (react §1, §12).
