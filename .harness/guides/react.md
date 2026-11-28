# Frontend development guide with React

| | |
|---|---|
| **Status** | Final |
| **Version** | 1.0.0 |
| **Finalization date** | 2026-11-26 |
| **Owners** | Architecture team |
| **Changes after finalization** | The guide cannot be modified; changes require a new version of the guide (section 16) |

Guide to steer the development of frontend applications with React and TypeScript.

**Scope:** React **may be used for frontend projects**: single-page web applications (SPA) built with React. It does not cover server-side rendering (SSR/SSG), native mobile applications or backend.

Rules marked **MUST** are mandatory; **SHOULD** are recommendations with justified exceptions. Exceptions in a specific project are documented with a project ADR (see the ADR guide; section 16).

## 1. Environment and tooling

| Tool | Decision |
|---|---|
| Language | **TypeScript** in strict mode (`"strict": true`, `noUncheckedIndexedAccess`); JavaScript is **not** written |
| Framework | **React** (current stable version), function components and *hooks* only |
| Bundling | **Vite** |
| Package manager | **pnpm**, with a versioned `pnpm-lock.yaml`; Node on the current LTS version pinned in `.nvmrc` |
| Lint and format | **ESLint** (with `typescript-eslint`, `react-hooks`, `jsx-a11y`) and **Prettier** |
| Tests | **Vitest**, **Testing Library** and **Playwright** (e2e) |

- There **MUST** be a single `package.json` per project and a single command per task: `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test`, `pnpm e2e`, `pnpm build`, `pnpm size` (bundle budget, section 9) and `pnpm i18n:check` (catalog parity, section 7).
- It **MUST** compile with no type errors or lint warnings. Implicit `any` is forbidden; explicit `any` and `@ts-ignore` require a comment that justifies them (`@ts-expect-error` is preferred).
- The commit *hooks* (`pre-commit` or equivalent, e.g. Husky with lint-staged) **MUST** run on every commit: lint, format check, type check and the unit and component tests with the coverage threshold (section 12), plus the `commit-msg` hook that validates Conventional Commits (branching guide).

## 2. Architecture and project structure

- **Organization by feature** (*feature-based*), not by technical type:

```text
src/
  app/            # composition: router, providers, global configuration
  features/
    orders/
      api/        # data access functions and schemas of the feature
      components/ # components specific to the feature
      hooks/
      pages/
      index.ts    # public API of the feature
  shared/         # components, hooks and utilities with no business knowledge
  i18n/           # <language>/<namespace>.json
```

- **Allowed dependencies:** `app` → `features` → `shared`. A feature **MUST NOT** import from another feature except through its `index.ts`; `shared` **MUST NOT** import from `features` or `app`. It is verified with **`eslint-plugin-boundaries`**, within `pnpm lint`.
- **Routing:** **React Router** (library mode). Pages are lazy-loaded per route and declared in `app`; each feature exports its routes through its `index.ts`.
- **Separation of responsibilities:** components present and delegate; business logic and data access live in *hooks* and pure functions, testable without rendering.
- **Presentation components** receive data through *props* and know nothing about the network. **Containers** (pages) compose them with the data.
- **Composition over inheritance**, and explicit *props* over implicit configuration. *Prop drilling* of more than two levels is avoided with composition or a bounded context.
- **Runtime errors:** each route has an error boundary that shows a localized text instead of a blank screen; unhandled errors are logged to a monitoring service, without personal data.

## 3. Code style and naming

- **One component per file**, with the same name as the component (`OrderSummary.tsx`).
- **Naming:** components and types in `PascalCase`; functions, variables and *hooks* in `camelCase` (*hooks* start with `use`); constants in `UPPER_SNAKE_CASE`; files that are not components in `kebab-case`.
- **Types:** `interface` for the shapes of public objects and `type` for unions and utilities. The *props* of a component are declared as `<Component>Props`.
- **Styles:** **Tailwind CSS**. Design values (colors, spacing, typography) are defined as *tokens* in the theme configuration and arbitrary values (`[#ff0000]`) are not written in classes except with a justified exception. `prettier-plugin-tailwindcss` is used to sort the classes, and repeated patterns are extracted into components, not into `@apply`.
- **Immutability** is preferred: state and *props* are not mutated; `readonly` and copies are used.
- *Default exports* are **forbidden** except where a tool requires them (e.g. lazy loading of pages); named exports are used.
- *Effects* (`useEffect`) are avoided to derive data: what can be derived is computed during render; *effects* are reserved for synchronizing with external systems.
- No dead code, `console.log` or comments that repeat the code. Comments explain the **why**.

### Language: everything in English

Everything that is part of the code and of the technical artifacts of the project **MUST** be written in **English**:

- **Source code:** identifiers (components, types, functions, variables, *hooks*, files, JSON fields, environment variables), with ASCII characters only, no accents or `ñ`.
- **Comments and TSDoc:** in English; they explain the *why*, they do not repeat the code.
- **Error and logging messages** (`throw new Error("...")`, `console`, monitoring service): in English, clear and aimed at whoever debugs. They are not shown to the user as they are (section 5).
- **Tests:** names, descriptions (`describe`, `it`) and sample data.
- **Keys of the i18n catalogs** (section 7) and namespace names.
- **Project configuration and documentation:** comments in `.env.example`, `README`, `docs/`, Storybook and ADRs.
- **Commits and PRs:** according to the branching guide.
- A single variant of English throughout the project (American by default).
- **Exception:** the **texts visible to the user** live in the i18n catalogs and are written in the languages the project supports (section 7: Spanish by default with English support).
- **Verification:** an ESLint rule (e.g. `id-match`) for ASCII identifiers and, **SHOULD**, an English spell checker (e.g. `cspell`) in CI over code and documentation.

## 4. State and data access

- **Server state** (remote data): with **TanStack Query**. It is not copied to a global store or to `useState`.
- **Local UI state:** `useState` / `useReducer` in the closest component that needs it.
- **Global client state:** only when it is truly shared and is not server state; with **Zustand**, after exhausting local state, URL state and a bounded context. A global store is not used by default.
- **URL state** (filters, pagination, active tab) when it must be shareable or survive a reload.
- Query keys are centralized per feature (key factories), and mutations explicitly invalidate the affected queries.

## 5. API consumption

- **A single HTTP client** (based on `fetch`) in `shared`, which adds the base URL, the common headers and uniform error handling. No component calls `fetch` directly.
- **Contract:** the client assumes **JSON with camelCase keys** and errors in **RFC 9457** format (`application/problem+json`). Unknown fields of a response are ignored.
- **Validation at the edge:** every external response is validated with **Zod** when it enters the application and the TypeScript type is **inferred** from the schema (`z.infer`); types that duplicate the contract are not written by hand. A response that does not match the schema is an error, not data.
- API routes are versioned (`/api/v1/...`) and built in a single place.
- **Errors:** the client turns each error response into a typed error object with the stable identifier of the problem; the interface shows the localized text corresponding to that identifier (section 7). The technical detail of the server is never shown to the user.
- **Cancellation and retries:** requests use `AbortSignal`; automatic retries apply only to idempotent operations and with *backoff*.

## 6. Forms and validation

- Forms with **React Hook Form** and **Zod** schemas (`@hookform/resolvers`); the schema is the single source of the validation rules.
- Client validation improves the experience, it **does not replace** server validation: server validation errors are mapped to the fields.
- Each field has an associated `label`, linked error messages (`aria-describedby`) and a submit state that prevents double submissions.
- Validation messages are user texts and are localized (section 7).

## 7. Internationalization

The application **MUST** be able to be displayed in more than one language without changing the code. The **default language is Spanish** and **English MUST also be offered**; each project may add more languages. This section sets **how** multi-language is managed.

- **react-i18next** is used. The catalogs are **JSON files per language and namespace** (`src/i18n/<language>/<namespace>.json`), lazy-loaded per feature, and **no user-visible text is written in the code**.
- **Default language:** declared in a single place of the configuration (section 11). It is the fallback language and the reference of the catalogs.
- **Keys** are stable and descriptive (`orders.confirmation.title`), never the text as the key.
- **Language selection**, by priority: explicit choice of the user (persisted), browser preference and, lastly, the default language. If the detected language is not supported, the default one is used.
- **Fallback:** if a key is missing in the active language, the one from the default language is shown; never the key or an empty text.
- **Parity:** all catalogs have the same keys as the default language one; a CI check fails if any is missing or extra.
- Dates, numbers, currency and plurals are formatted with `Intl` according to the active language; texts are not built by concatenating fragments.
- The `lang` attribute of the document and the text direction (`dir`) are kept consistent with the active language.
- A lint rule (e.g. `react/jsx-no-literals`) detects visible strings outside the catalogs.
- Identifiers, logs and technical error messages are not localized: they are always in English (section 3, "Language: everything in English").

## 8. Accessibility

- The goal is **WCAG 2.2 level AA**.
- **Semantic HTML** first (`button`, `a`, `nav`, `main`, `label`); ARIA only when the native element is not enough. A `div` with `onClick` is not a button.
- Everything is **keyboard operable**, with visible focus and logical order; dialogs trap and return focus.
- Sufficient contrast; information is not conveyed by color alone. Images with `alt` (empty if decorative).
- `prefers-reduced-motion` is respected.
- `eslint-plugin-jsx-a11y` is mandatory and **`axe`** (`@axe-core/playwright`) **MUST** also be run on the critical flows of the e2e tests; violations block the PR.

## 9. Performance

- Code splitting per route with `React.lazy` and `Suspense`.
- Long lists with virtualization. Sized images, with lazy loading and modern formats.
- No premature optimization: `useMemo`, `useCallback` and `React.memo` are applied only after measuring with the *Profiler*.
- *Effects* and subscriptions are cleaned up; list keys are stable (never the index if the order changes).
- There **MUST** be a **bundle size budget** per project, verified in CI; exceeding it fails the PR.

## 10. Security

- **XSS:** React escapes by default; `dangerouslySetInnerHTML` is **forbidden** except with sanitized content (**DOMPurify**) and justified in the PR; a lint rule (`react/no-danger`) blocks it and the exception is marked with a motivated disabling comment. HTML or `javascript:` URLs are never built with external data.
- **Untrusted external content:** every input (URL, API, local storage) is validated before use.
- **Tokens and session:** access tokens **MUST NOT** be stored in `localStorage` or `sessionStorage`; the session **MUST** travel in `HttpOnly`, `Secure` and `SameSite` cookies managed by the server.
- **Secrets:** everything that goes into the client bundle is public. No private key or secret **MUST** be included in the code or in `VITE_*` variables.
- Security headers (CSP, `X-Content-Type-Options`, etc.) configured on the server that serves the application.
- External links use `rel="noopener noreferrer"`.
- Dependency audit in CI (section 13).

## 11. Configuration and secrets

- Build-time configuration is read from `VITE_*` variables and **validated at startup** with a Zod schema in a single module (`app/config.ts`); the application fails explicitly if anything is missing.
- `import.meta.env` is not accessed outside that module.
- A `.env.example` is versioned with the variables and no real values; real `.env` files are neither versioned nor read by agents.
- The values of each environment are injected as environment variables when building at deployment, not with branches or conditional code.

## 12. Testing

Tests are **mandatory**: code without them is not accepted.

| Level | Tool | What it covers |
|---|---|---|
| Unit | Vitest | Pure functions, *hooks*, schemas, utilities |
| Components | Vitest + Testing Library | Visible behavior: tested **as the user uses it** (roles, texts), not implementation details |
| E2E | Playwright | Critical end-to-end flows |

- Coverage of unit and component tests **≥ 80 %**, on every commit (commit hook) and on every PR (CI).
- Network calls are simulated in tests with **MSW**, without mocking the HTTP client module.
- Elements are queried by role and accessible name (`getByRole`), and only as a last resort by `data-testid`.
- E2E tests run on every PR to `main` or `release/*` and cover at least the critical flows and the language switch.
- A test that fails intermittently is fixed or removed; it is not blindly retried.

## 13. Dependencies

- Each new dependency is justified in the PR (need, maintenance, size and license). The platform and the dependencies already present are preferred.
- Versions are pinned by the *lockfile*; updates are automated (Dependabot or Renovate) and go through CI.
- `pnpm audit` in CI: high or critical vulnerabilities block the PR.
- Installing unmaintained packages or packages without a compatible license is forbidden.

## 14. Minimum CI

CI runs the following on every PR, in this order, and fails if anything fails:

```bash
pnpm install --frozen-lockfile
pnpm lint && pnpm format:check
pnpm typecheck
pnpm test --coverage          # coverage >= 80 %
pnpm build
pnpm size                     # bundle size budget (section 9)
pnpm audit --audit-level=high
pnpm i18n:check               # key parity between catalogs
```

The e2e tests (`pnpm e2e`, including the accessibility check with `axe`) are added on every PR to `main` or `release/*`.

## 15. Documentation

- `README` with: purpose, requirements, how to start, environment variables (reference to `.env.example`) and available scripts.
- The shared components in `shared` are documented with TSDoc comments on their *props*; Storybook **SHOULD** be used for the component catalog.
- Documentation follows the documentation guide and is written in English.
- Relevant architecture decisions are recorded in `docs/adr/` (one short ADR per decision).
- Documentation is maintained with the code, in the same PR.

## 16. Guide governance: versions

- **Owners:** the architecture team.
- **Lifecycle:** *Draft* (editable) → *Final*. This guide is **Final at version `1.0.0`**, finalized on 2026-11-26: **it cannot be modified**, not even to correct typos.
- **File protection:** its SHA-256 hash is recorded in `.harness/guides/react.md.sha256` and a CI check fails if the content changes while its status is **Final**.
- **Changes after finalization:** any modification, extension, change of criterion, objective or scope must go in a **new version of the guide**, with its own status, version number, date and hash, approved by the architecture team.
- An **exception in a specific project** (another testing framework, another forms library, etc.) requires a **project ADR** in `docs/adr/`, written in English. An ADR does not modify the guide.
- Accepted ADRs are immutable: they are superseded by another ADR, not edited.
