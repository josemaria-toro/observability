---
paths:
  - "src/shared/components/**"
  - "**/*.stories.tsx"
  - "**/*.css"
  - "tailwind.config.*"
---

# UI components

Before building or changing a UI component or the theme, read `.harness/guides/ui-components.md` (the sections for the component you touch). Highlights:

- Six base colors only (`primary`, `accent`, `success`, `warning`, `danger`, `neutral`) with a light and a dark theme; components use role tokens (`surface`, `fg`, `border`, `on-color`), never arbitrary values or fixed white (ui-components §2).
- Color is never the only signal; every component defines all its states and keeps contrast in both themes (ui-components §1, §2.3, §2.5).
- Icons only through the `Icon` component (Material Symbols, self-hosted), always `aria-hidden="true"` (ui-components §3.3).
- Follow the specification of each component: structure, states, keyboard behavior and ARIA roles (ui-components §5).
- Chart components are built only when a feature requires them (ui-components §5.7).
- Components hold no visible text: it comes from the i18n catalogs; accessible names are localized (ui-components §6, §8).
- A new dependency is justified in the PR and encapsulated behind the component interface (ui-components §7, §9).
- It complements the React guide, which prevails if they differ.
