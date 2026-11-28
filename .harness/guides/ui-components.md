# UI component development guide

| | |
|---|---|
| **Status** | Final |
| **Version** | 1.0.0 |
| **Finalization date** | 2026-11-27 |
| **Owners** | Architecture team |
| **Changes after finalization** | The guide cannot be modified; changes require a new version of the guide (section 10) |

Guide that defines how the user interface components of a project are designed, built, tested and documented, so that all of them share the same visual language and the same behavior.

**Purpose:** a single design system: palette, themes, foundations and the specification of each component.

**Audience:** frontend developers of the project. After reading it, you can build a new component or change an existing one without breaking the design system.

**Scope:** web components built with React, TypeScript and Tailwind CSS, following the [React guide](react.md). If this guide and the React guide differ, **the React guide prevails**.

**Colors and themes:** the interface is based on **6 colors** (section 2) and offers a **light theme and a dark theme** (section 2.5). No component defines its own colors.

Rules marked **MUST** are mandatory; **SHOULD** are recommendations with justified exceptions.

---

## 1. Principles

- **One visual language:** all components use the same *tokens* (color, spacing, radius, typography). No component defines its own values.
- **Semantics over decoration:** color conveys meaning (action, success, warning, error); it is not used as ornament.
- **Color is never the only signal:** it always comes with text, an icon or a shape (WCAG 2.2 AA).
- **Complete states:** every interactive component defines *default*, *hover*, *focus*, *active*, *disabled* and, where applicable, *readonly*, *loading* and *error*.
- **Presentation without logic:** components receive data through *props* and know nothing about the network (React guide §2).
- **Composition:** small, combinable components (`Card` + `CardHeader` + `CardBody`) instead of one component with dozens of *props*.
- **All visible text comes from the i18n catalog** (Spanish by default, English supported). No component ships with text written in the code.

---

## 2. Color palette (6 colors)

There are **six base colors**. They are the only hues allowed in the interface; every other value is **derived** from them (tints) and no new colors are introduced.

| # | Token | Hex | Role | Contrast on white |
|---|---|---|---|---|
| 1 | `primary` | `#1D4ED8` | Main action, links, focus, selection, active element | 6.70:1 |
| 2 | `accent` | `#0E7490` | Information, secondary data and charts, tags, data emphasis | 5.36:1 |
| 3 | `success` | `#15803D` | Success, completed, positive state | 5.02:1 |
| 4 | `warning` | `#B45309` | Warning, attention, upcoming deadlines | 5.02:1 |
| 5 | `danger` | `#B91C1C` | Error, destructive action, critical values | 6.47:1 |
| 6 | `neutral` | `#334155` | Text, borders, backgrounds, surfaces, disabled states | 10.35:1 |

### 2.1 Derived colors

Each base color has two fixed derivatives, computed as a mix with white:

| Derivative | Mix | Use |
|---|---|---|
| `*-soft` | 8 % color + 92 % white | Background of alerts, highlighted rows, soft *badges* |
| `*-muted` | 20 % color + 80 % white | Bar *tracks*, soft dividers, selection backgrounds |

| Color | `soft` | `muted` |
|---|---|---|
| `primary` | `#EDF1FC` | `#D2DCF7` |
| `accent` | `#ECF4F6` | `#CFE3E9` |
| `success` | `#ECF5EF` | `#D0E6D8` |
| `warning` | `#F9F1EB` | `#F0DDCE` |
| `danger` | `#F9EDED` | `#F1D2D2` |

The text in the base color on its `soft` background keeps a contrast of at least 4.5:1 (checked: 5.93 / 4.81 / 4.51 / 4.50 / 5.66). A tint stronger than `soft` **MUST NOT** be used as a text background (at 12 %, `success` and `warning` fall below 4.5:1).

### 2.2 Neutral scale

`neutral` is a scale of bluish grays (the *slate* family) with `#334155` as the base value:

| Token | Hex | Use |
|---|---|---|
| `neutral-0` | `#FFFFFF` | Surface of cards, modals, inputs |
| `neutral-50` | `#F8FAFC` | Page background, secondary areas (tabs, popover) |
| `neutral-100` | `#F1F5F9` | Table zebra, group headers, row *hover* |
| `neutral-200` | `#E2E8F0` | Dividers, background of disabled and read-only fields |
| `neutral-300` | `#CBD5E1` | Decorative borders (cards, tables, separators) |
| `neutral-500` | `#64748B` | Secondary text (4.76:1), **border of form controls** |
| `neutral-700` | `#334155` | Main text (base color) |
| `neutral-900` | `#0F172A` | Sidebar, tooltips, dark surfaces, heavy titles |

### 2.3 Usage rules

- **MUST:** normal text has a contrast of at least 4.5:1; large text (at least 24 px, or 19 px bold) and interface components at least 3:1.
- **MUST:** the border of a form control (input, select, checkbox) uses `neutral-500` (at least 3:1). `neutral-300` is for decorative borders only.
- **MUST:** `success`, `warning` and `danger` are reserved for **state meaning**. They are not used as categorical chart colors unless the data is semantically of that kind.
- **MUST:** text on a color fill uses the `on-color` token (white in light, `#0F172A` in dark); it is placed only on the 6 base colors of its theme and on `neutral-700` / `neutral-900` (all at least 4.5:1).
- **MUST NOT:** arbitrary values (`bg-[#ff0000]`) or colors outside this palette (React guide §3).
- **SHOULD:** at most two accent colors per screen, besides `neutral`.

### 2.4 Tailwind definition (*tokens*)

Colors are declared once in the theme configuration, and components use only semantic classes (`bg-primary`, `text-danger`, `bg-success-soft`):

```css
@theme {
  --color-primary: #1d4ed8;
  --color-primary-soft: #edf1fc;
  --color-primary-muted: #d2dcf7;

  --color-accent: #0e7490;
  --color-accent-soft: #ecf4f6;
  --color-accent-muted: #cfe3e9;

  --color-success: #15803d;
  --color-success-soft: #ecf5ef;
  --color-success-muted: #d0e6d8;

  --color-warning: #b45309;
  --color-warning-soft: #f9f1eb;
  --color-warning-muted: #f0ddce;

  --color-danger: #b91c1c;
  --color-danger-soft: #f9eded;
  --color-danger-muted: #f1d2d2;

  --color-neutral-0: #ffffff;
  --color-neutral-50: #f8fafc;
  --color-neutral-100: #f1f5f9;
  --color-neutral-200: #e2e8f0;
  --color-neutral-300: #cbd5e1;
  --color-neutral-500: #64748b;
  --color-neutral-700: #334155;
  --color-neutral-900: #0f172a;
}
```

> This is Tailwind v4 syntax (`@theme`). If the project uses v3, the same values go in `theme.extend.colors` of `tailwind.config`.

### 2.5 Dark theme

The dark theme **uses no new colors**: it uses the same 6 colors, with lighter variants to keep contrast on dark surfaces, and the neutral scale reassigned by **roles**.

**Principle:** components do not use the `neutral-*` scale or `#fff` directly for surfaces and text. They use **role tokens** (`surface`, `fg`, `border`, and so on) that change with the theme.

#### Surface, text and border roles

| Role | Use | Light | Dark |
|---|---|---|---|
| `page` | Page background | `#F8FAFC` | `#0F172A` |
| `surface` | Cards, tables, inputs | `#FFFFFF` | `#1E293B` |
| `surface-raised` | Modal, popover, menus (elevation) | `#FFFFFF` | `#273449` |
| `surface-alt` | Table zebra, row *hover*, group headers | `#F1F5F9` | `#273449` |
| `surface-disabled` | Disabled and read-only fields | `#E2E8F0` | `#334155` |
| `border` | Decorative borders and dividers | `#CBD5E1` | `#334155` |
| `border-control` | Border of form controls (at least 3:1) | `#64748B` | `#64748B` |
| `fg` | Main text | `#334155` | `#F1F5F9` |
| `fg-muted` | Secondary text | `#64748B` | `#94A3B8` |
| `inverse-surface` / `on-inverse` | Tooltip | `#0F172A` / `#FFFFFF` | `#F1F5F9` / `#0F172A` |
| `sidebar` | Sidebar background | `#0F172A` | `#020617` |

Contrasts checked in dark: `fg` on `surface` 13.35:1; `fg-muted` on `surface` 5.71:1 (and on `surface-alt` 4.89:1); `border-control` on `surface` 3.07:1 and on `page` 3.75:1.

#### Palette colors in dark

| Token | Light | Dark | Contrast of the dark color on `surface` |
|---|---|---|---|
| `primary` | `#1D4ED8` | `#60A5FA` | 5.75:1 |
| `accent` | `#0E7490` | `#22D3EE` | 8.09:1 |
| `success` | `#15803D` | `#4ADE80` | 8.40:1 |
| `warning` | `#B45309` | `#FBBF24` | 8.76:1 |
| `danger` | `#B91C1C` | `#F87171` | 5.29:1 |

- `*-soft` in dark is **10 %** of the dark color mixed with `surface` (`primary` `#25354E`, `accent` `#1E3A4D`, `success` `#223B42`, `warning` `#343839`, `danger` `#343040`). The text in the color on its `soft` background keeps at least 4.5:1 (4.86 / 6.57 / 6.80 / 7.10 / 4.62). Stronger tints are not used as text backgrounds.
- `*-muted` in dark is **24 %** (`primary` `#2E4769`, `accent` `#1F5266`, `success` `#29544C`, `warning` `#534D35`, `danger` `#523A48`), for bar tracks and selection backgrounds.
- **Text on a color fill:** use the `on-color` token, not `text-white`. It is `#FFFFFF` in light and `#0F172A` in dark (7.02:1 on `primary`; at least 6.45:1 on the rest).

#### Dark theme rules

- **Elevation without shadows:** shadows are barely visible in dark. Elevation is expressed with **lighter surfaces** (`surface` to `surface-raised`) and a `border`; the modal uses a more opaque *backdrop* (70 %).
- **Focus:** the focus ring uses the `primary` of the active theme (`#60A5FA`), with a 2 px *offset* in the `page` color.
- **Alerts, badges and *chips*:** `*-soft` background of the dark theme and text in the matching dark color, always with an icon or text.
- **Charts:** series use the dark colors in the same order (`primary`, `accent`, `success`, `warning`); grid in `border`, labels in `fg-muted`; the gap between donut segments and the border of markers use the `surface` color, not a fixed white.
- **Images:** they are not inverted; text over an image uses the `inverse-surface` gradient already defined for the image card. Charts and logos with a fixed white background are avoided (use transparency).
- **Sidebar and tooltip** keep their "dark/inverse" character in both themes through the `sidebar` and `inverse-surface` roles.
- **ColorPicker, DatePicker and similar:** they use the theme roles (not fixed colors), except for the color swatches chosen by the user.

#### Theme selection and application

- **Priority order** (as for language, React guide §7): explicit user choice (persisted), system preference (`prefers-color-scheme`) and, lastly, the light theme.
- The theme is applied with the `data-theme="light|dark"` attribute on `html`, and `color-scheme` is declared so that native controls (scrollbars, `select`, autofill) also change. It is applied **before the first paint** (a minimal script in `index.html`) to avoid a *flash* of the wrong theme.
- The choice is an **interface preference** that may be persisted in `localStorage`; session tokens are never stored there (React guide §10).
- The theme switch is a `Toggle` (or a group of three options: "Light", "Dark", "System") with texts from the i18n catalog and an accessible state.
- All components are verified **in both themes**: visual and contrast tests (Storybook with a theme selector) and `axe` in e2e in both themes.

#### Tailwind definition (role *tokens*)

```css
@custom-variant dark (&:where([data-theme="dark"], [data-theme="dark"] *));

:root {
  color-scheme: light;
  --page: #f8fafc;
  --surface: #ffffff;
  --surface-raised: #ffffff;
  --surface-alt: #f1f5f9;
  --surface-disabled: #e2e8f0;
  --border: #cbd5e1;
  --border-control: #64748b;
  --fg: #334155;
  --fg-muted: #64748b;
  --on-color: #ffffff;
  --primary: #1d4ed8;
  --primary-soft: #edf1fc;
  --primary-muted: #d2dcf7;
  /* ... accent, success, warning and danger follow the same pattern ... */
}

[data-theme="dark"] {
  color-scheme: dark;
  --page: #0f172a;
  --surface: #1e293b;
  --surface-raised: #273449;
  --surface-alt: #273449;
  --surface-disabled: #334155;
  --border: #334155;
  --border-control: #64748b;
  --fg: #f1f5f9;
  --fg-muted: #94a3b8;
  --on-color: #0f172a;
  --primary: #60a5fa;
  --primary-soft: #25354e;
  --primary-muted: #2e4769;
  /* ... */
}

@theme inline {
  --color-page: var(--page);
  --color-surface: var(--surface);
  --color-fg: var(--fg);
  --color-primary: var(--primary);
  --color-primary-soft: var(--primary-soft);
  /* ... one token per role and per color ... */
}
```

> The values in section 2.4 are the light theme ones; here they appear as CSS variables so they can change per theme. In the implementation they are declared **only once** (the two definitions are not duplicated).

---

## 3. Design foundations

### 3.1 Typography

- **Family:** a single sans-serif, either a system font or a self-hosted web font (a neutral grotesque such as Roboto or Inter is recommended). It is defined as the `font-sans` *token*.
- **Scale** (16 px base):

| Use | Size | Weight |
|---|---|---|
| Page / modal title | 24 px | 600 |
| Card title | 18 px | 600 |
| Body | 14–16 px | 400 |
| Label / secondary text | 13–14 px | 400–500 |
| Table header, uppercase section title | 12 px | 600, `uppercase`, `tracking-wide` |
| Highlighted figure (KPI) | 32 px | 700 |

- Figures in tables, KPIs and charts use `tabular-nums`.
- Uppercase text is obtained with CSS (`uppercase`), not by writing it in capitals in the i18n catalog.

### 3.2 Spacing, radii, borders and shadows

- **Spacing:** multiples of 4 px (Tailwind scale). Usual inner padding: cards 24 px, table cells 12 × 16 px, controls 8 × 12 px.
- **Radii:** `radius-sm` 4 px (controls, *badges*, tags), `radius-md` 8 px (cards, modals, popovers), `radius-full` (avatars, switches, status dots).
- **Borders:** 1 px. Decorative ones use `neutral-300`; control ones use `neutral-500`.
- **Shadows:** three levels: none (flat cards with a border), `shadow-sm` (raised cards, popover), `shadow-lg` (modal).
- **Control height:** 40 px by default (touch target at least 24 × 24 px, WCAG 2.2 criterion 2.5.8; 40 px is recommended).

### 3.3 Iconography

- **A single icon source:** **Material Symbols** (Google's *icon font*), `Outlined` style, in its variable font version. Other icon families are not mixed in.
- **Self-hosted:** the font file is served from the project itself (not from Google's CDN), to comply with the CSP and avoid sending user data to third parties. Only the necessary axes subset (weight and fill) is loaded, with a controlled `font-display: block` so that the icon name is not shown as text.
- **A single `Icon` component:** it receives the icon name as a value of an `IconName` type (a union of the allowed icon literals) and renders the *ligature* inside a `span`. No component writes an icon name as loose text (so `react/jsx-no-literals` does not detect it as visible text either).
- **Sizes:** 16 / 20 / 24 px (matching `opsz` axis); color with `currentColor`; weight 400 by default and fill (`FILL`) 1 only for the active or selected state.
- **Accessibility (MUST):** the name of a *ligature* ("search", "close") is real text for a screen reader, so the icon's `span` always carries `aria-hidden="true"`. An icon that is the only content of a button gets its accessible name from the button's localized `aria-label`, never from the icon.
- **Decision of this guide:** Material Symbols is the official icon family of the project (section 7).

### 3.4 States and focus

- **Visible focus** on every interactive element: a 2 px `primary` ring with a 2 px *offset* (`focus-visible:`). Never `outline: none` without a replacement.
- **Hover:** darken the base color or use `neutral-100`. **Active:** one step darker. **Disabled:** `neutral-200` background, `neutral-500` text, `cursor-not-allowed`, and the `disabled` or `aria-disabled` attribute.
- **Error:** `danger` border + icon + message (never the border alone).

### 3.5 Motion and layers

- Transitions of 150–200 ms (`ease-out`); `prefers-reduced-motion` is respected (React guide §8).
- Layer scale (*z-index*) as *tokens*: content < sidebar < popover/tooltip < modal < notifications.

---

## 4. Component catalog

The components in the catalog are grouped into 7 families:

| Family | Component |
|---|---|
| **Navigation** | `Sidebar` |
| | `Tabs` |
| **Containers** | `Card` (basic) |
| | `Card` with image/overlay |
| | `Card` for monitoring |
| | `Modal` |
| | `Popover` |
| | `Tooltip` |
| **Feedback** | `Alert` |
| | `ProgressBar` |
| **Indicators** | `KpiCard` |
| **Tables and lists** | `DataTable` |
| | `TaskTable` |
| | `ContactList` |
| | `ActivityList` |
| | `Timeline` |
| **Charts** | `AreaChart` |
| | `BarChart` (grouped and stacked) |
| | `LineChart` (linear and smooth) |
| | `DonutChart` |
| **Forms** | `TextInput` / `Textarea` |
| | Validation states |
| | `InputGroup` |
| | `MaskedInput` |
| | `TagInput` |
| | `Select` (simple, search, groups, multiple) |
| | `Checkbox` and `Radio` |
| | `Toggle` |
| | `RangeSlider` (single and dual) |
| | `FileInput` |
| | `DatePicker` and `Calendar` |
| | `ColorPicker` |

**Auxiliary components** that appear inside the previous ones and are extracted as components of their own: `Avatar`, `StatusDot`, `Badge`, `IconButton`, `Button`, `Pagination`, `FieldLabel`, `FieldMessage`.

---

## 5. Component specification

Conventions: all *props* are declared as `<Component>Props`; components use named exports; they live in `shared/components/` unless they carry business knowledge (React guide §2-3).

### 5.1 Auxiliary components

#### Button

- Variants: `primary` (`primary` background, white text), `secondary` (`neutral-200` background, `neutral-700` text; for example the "Close" button of a modal), `danger`, `ghost` (text only, for card links).
- Uppercase text with `uppercase` and weight 600 in modal buttons and card headers.
- With `loading`, double submission is blocked and announced with `aria-busy`.

#### Badge

- Compact label with `sm` radius and 12 px text. Semantic variants: `danger` (high priority), `success` (normal), `accent` (low), `neutral`.
- It always carries text (not only color).

#### Avatar

- Square image with `sm` radius (lists) or circular (`radius-full`); sizes 32 / 40 / 48 px. The `alt` holds the person's name, or is empty if the name appears next to it.
- Without an image: initials on `neutral-200`.

#### StatusDot

- An 8 px dot next to a name: `success` (online), `neutral-500` (offline), `warning` (away). It **MUST** come with accessible text (`sr-only`: "Online").

#### Pagination

- "Previous" button, numbers, "Next" button (and optionally "First/Last"). The active page uses `primary` with white text; the rest use `neutral-100`; "Previous" is disabled on the first page.
- It is a `nav` with `aria-label` and `aria-current="page"` on the active item. The text "Showing 1 to 10 of 57 entries" is built with `Intl` and i18n plurals, not by concatenation.

### 5.2 Navigation

#### Sidebar

- Dark vertical panel (`sidebar` role) of fixed width (about 240 px), with: a user header (avatar, name, role and chevron), a list of items and collapsible submenus.
- Item: icon on the left or right (one is chosen and kept), 14 px label, `neutral-700` separator.
- Active or expanded item: `primary` background, white text. Children are indented 8–16 px and use a darker `neutral-700` background.
- Semantics: `nav` with `aria-label` containing a list of links; the collapsible group is a `button` with `aria-expanded` and `aria-controls`; the current page carries `aria-current="page"`.
- Keyboard: Tab moves through items; Enter/Space opens groups. Responsive: on narrow screens it becomes a *drawer* (it shares focus logic with `Modal`).

#### Tabs

- Tabs in a bar with a `neutral-50` background; the active one is white, with a `neutral-300` border and no bottom border (it "merges" with the panel). Inactive ones use `primary` text.
- It **MUST** follow the WAI-ARIA pattern: `role="tablist"`, `role="tab"` (`aria-selected`, `aria-controls`) and `role="tabpanel"`. Left/right arrows move the selection; Home/End jump to the ends.
- The active tab **SHOULD** be reflected in the URL when it must be shareable (React guide §4).

### 5.3 Containers

#### Card

- `neutral-0` background, 1 px `neutral-300` border, `md` radius, 24 px padding.
- Structure by composition: `CardHeader` (18 px/600 title and subtitle in `neutral-500`), `CardBody` (text in `neutral-500`), `CardFooter` (actions; links in `primary`).

#### Card with image / overlay

- Dark background `neutral-900` (or a background image) with a white title, summarized text (with `line-clamp`) and a "Read more" action at the bottom.
- It **MUST** place a `neutral-900` gradient (*scrim*) between the image and the text to guarantee a contrast of at least 4.5:1 over any image.
- The image has an `alt` (empty if decorative) and fixed dimensions to avoid layout shifts.
- The whole card is clickable **only** through one main link (*stretched link* pattern); links are not nested.

#### Card for monitoring

- Header with an uppercase title on the left and a date or period in `neutral-500` on the right, separated from the body by a divider.
- Body with a title, a link, several labeled `ProgressBar` (for example "Men 55 %", "Women 45 %") and a footnote in `neutral-500`.

#### Modal

- Structure: header (uppercase title and a "×" close button), body (highlighted title and text) and a footer with right-aligned actions; the primary action (`primary`) goes to the left of the secondary one.
- *Backdrop* in `neutral-900` at 60 % opacity; `md` radius, `shadow-lg`; maximum width 560 px and inner scrolling if the content is long.
- **MUST:** `role="dialog"`, `aria-modal="true"`, `aria-labelledby` (title); it **traps focus**, returns it to the element that opened it, and closes with `Esc`. Initial focus goes to the safest element (usually the secondary action when the primary one is destructive).
- It blocks background scrolling while open.

#### Popover

- Panel with a header (uppercase title), a body and an 8 px arrow pointing to the element that triggers it. Positions: `top`, `bottom`, `left`, `right`, with automatic flipping if it does not fit.
- `neutral-0` background, `neutral-300` border, `shadow-sm`; interactive content is allowed.
- **MUST:** it opens from a `button` (`aria-expanded`, `aria-controls`), `Esc` closes it and returns focus; it closes on an outside click.

#### Tooltip

- Short label in `neutral-900` with 13 px white text and an arrow; positions `top/bottom/left/right`.
- **MUST:** it appears on *hover* **and** on keyboard focus, uses `role="tooltip"` linked with `aria-describedby`, is dismissed with `Esc`, and never contains interactive content or essential information (it does not exist on touch devices).

### 5.4 Feedback

#### Alert

- Four variants: `success`, `info` (uses `accent`), `warning`, `danger`. `*-soft` background, text in the base color, **an icon specific to each variant** (color is not the only signal) and a bold title followed by the message.
- Dismissible with an "×" button that has a localized accessible name. `sm` radius, 12 × 16 px padding.
- Semantics: `role="status"` for `success`/`info`; `role="alert"` for `warning`/`danger` that appear dynamically.

#### ProgressBar

- `neutral-200` track, a fill in a semantic color, 16 px height (compact 4 px without text), `full` radius, percentage centered in white inside the fill.
- The fill changes color by threshold when the meaning requires it: `primary` (neutral), `success` (completed), `danger` (critical, for example 90 % or more). The consumer decides the threshold, not the component.
- **MUST:** `role="progressbar"` with `aria-valuenow`, `aria-valuemin`, `aria-valuemax` and an accessible name. White text over a short fill is placed outside the fill.

### 5.5 Indicators

#### KpiCard

- Card with a solid semantic color background (`accent` by default), a large semi-transparent icon on the left, a small uppercase label, a 32 px/700 figure and a variation line below ("24 % higher than yesterday").
- Figure and variation are formatted with `Intl`. The variation includes an **arrow and text** (up/down), not only color.
- Text on the background uses `on-color`, only over base colors (contrast at least 4.5:1).

### 5.6 Tables and lists

#### DataTable

- Top bar: "items per page" selector (left) and search box (right). Header in uppercase 12 px/600 with sort icons. Rows with `neutral-50`/`neutral-0` zebra and a `neutral-300` border. Footer: "Showing X to Y of Z" and `Pagination`.
- The sorted column is marked with the active icon in `accent` and `aria-sort="ascending|descending"` on its `th`.
- **MUST:** a semantic `table` with a `caption` (it can be `sr-only`), `th` with `scope`, and sortable headers as a `button` inside the `th`.
- The state (sort, page, search, size) lives in the URL when it must be shareable. Remote data is fetched with TanStack Query (React guide §4); the component is presentational.
- With more than about 100 visible rows it is virtualized (React guide §9). Mandatory states: `loading` (skeleton), `empty` (text + action) and `error`.
- On narrow screens: contained horizontal scrolling (`overflow-x-auto`) with a pinned first column; columns are never hidden without an alternative.
- The search box has a `label` (it can be `sr-only`) and a 300 ms *debounce*.

#### TaskTable

- A specialized `DataTable` with rich columns: description (`primary` link + category in `neutral-500`), priority (`Badge`), date, progress (thin `ProgressBar`), deadline (clock icon + text) and actions (`IconButton`).
- A critical deadline is highlighted with the `danger` color **and** text ("2 days left"); a completed one with `success` and "Complete".
- Priority: high = `danger`, normal = `success`, low = `accent`; the label text is always present.
- Row actions are a button with an icon and an `aria-label` that includes the task name.

#### ContactList

- Rows with a separator, a 40 px `Avatar`, a bold name, a `StatusDot`, the role in `neutral-500` and, on the right, quick actions (message, call, video call) as `IconButton`.
- Each action has an accessible name that includes the person ("Call Lucy Smith").

#### ActivityList

- Rows with an `Avatar`, a bold name, the activity text and a right-aligned date and time in `neutral-500`.
- Date with a `time` element carrying `datetime`, formatted with `Intl`. Long text is clipped with `line-clamp` or wrapped; it does not overflow.
- On narrow screens the date moves below the name.

#### Timeline

- Central vertical axis in `neutral-300` with circular nodes; events alternate left and right, with the time on the opposite side. Each event is a `neutral-50` card with the date as title, a description, links and, optionally, thumbnails or a nested note.
- Nodes use a color by event **type**, limited to the 6 colors (`danger`, `accent`, `primary`, `warning`, `success`, `neutral`). The type is also indicated with an icon or text.
- **MUST:** it is implemented as a semantic ordered list (`ol`) with `time` elements carrying `datetime`; the DOM order is chronological. On narrow screens it becomes a single column with the axis on the left.

### 5.7 Charts

> **Note:** chart components are specified here so that they follow the design system when they are needed, but they are **only built when a feature actually requires them**. Until then, no chart component or charting library is added to the project.

Common rules (apply to the four types):

- **Library:** chosen according to section 7. The interface of the components (`AreaChart`, `BarChart`, `LineChart`, `DonutChart`) is our own and hides the library.
- **Series:** at most **4 categorical series**, in this order: `primary`, `accent`, `success`, `warning`. `danger` only if the data is negative or critical. If there are more categories, they are grouped as "Other" (`neutral-500`).
- **Not only color:** series are also told apart by marker shape, pattern or direct label, and there is a legend. Adjacent colors must also be distinguishable for color-blind users.
- **Axes and grid:** horizontal grid in `border`, labels in 12 px `fg-muted`, no superfluous axis lines.
- **Markers:** 8 px dots with a `surface`-colored border; 2 px lines.
- **Data tooltip** on *hover* and focus; keyboard accessible.
- **Text alternative:** each chart has a title, a summary (`aria-label` or visible description) and, **MUST**, an accessible alternative data table (visible on demand).
- **States:** `loading`, `empty` and `error`. They resize with the container (responsive) and respect `prefers-reduced-motion` in animations.
- Numbers and dates on axes are formatted with `Intl`.

Specifics:

- **AreaChart:** areas filled at 30–40 % opacity with a solid line; it supports 2–4 overlapping series and an optional smoothed curve. The largest series is ordered at the back so that none hides another.
- **BarChart:** `grouped` mode (adjacent bars with a 2 px gap) and `stacked` mode. Bars start at zero, with an optional `sm` top radius.
- **LineChart:** `linear` and `smooth` modes; one marker per data point.
- **DonutChart:** segments separated by 2 px gaps in the `surface` color, a thick ring, and the total value and label in the center ("Women 30"). The active segment has a slight elevation and an inner ring. At most 5 segments; always include the value or percentage in the legend or label.

### 5.8 Forms

Common rules (React guide §6, §7, §8):

- Forms use **React Hook Form** and **Zod** schemas; the schema is the single source of rules.
- Each field is `FieldLabel` + control + `FieldMessage` (help or error). The label is **always visible** and associated (`label`/`htmlFor`); the *placeholder* **never** replaces the label.
- Error messages are linked with `aria-describedby`, with `aria-invalid="true"` on the control; they are announced (`role="alert"` or an `aria-live` region).
- Required fields are indicated with text ("required") and not only with an asterisk or color.
- The submit button is disabled or blocked while submitting (no double submission). Server errors are mapped to the field.
- Height 40 px, `sm` radius, 8 × 12 px padding, 14–16 px text.

#### Visual states of a text control

| State | Background | Border | Notes |
|---|---|---|---|
| Normal | `surface` | `border-control` | Placeholder in `fg-muted` |
| Hover | `surface` | `fg` | |
| Focus | `surface` | `primary` 2 px | Focus ring |
| Read-only (`readonly`) | `surface-disabled` | `border` | Still focusable and announced as read-only |
| Disabled | `surface-disabled` | `border` | Text in `fg-muted`, not focusable |
| Success | `surface` | `success` | Check icon + confirmation text |
| Warning | `surface` | `warning` | Icon + text |
| Error | `surface` | `danger` | Icon + error message in `danger` |

`Textarea` shares the states; it is resizable vertically only.

#### InputGroup

- A field with an *addon* on the left or right (an icon, text such as "@ex.com", "$", ".00", a checkbox, a radio or a search button). The *addon* has a `surface-alt` background and a shared border; the whole looks like a single control and the focus ring surrounds the entire group.
- An *addon* with a checkbox, radio or button is an interactive control with its own accessible name; a text *addon* is decorative (`aria-hidden`) and its meaning must also be in the field label.

#### MaskedInput

- For data with a fixed format (date, phone). A mask is shown as the *placeholder* (`MM/DD/YYYY`, `(999) 999-9999`) and the text is formatted while typing. The visible format depends on the active language.
- **MUST:** the stored or submitted value is the **raw value, validated** by the Zod schema (not the masked text); pasting and deleting must not break the cursor. The leading icon is decorative.

#### TagInput

- A field that contains *chips* (`accent` background, `on-color` text, `sm` radius) with an "×" button to remove them, and an input to add more. Tags are added with Enter or comma.
- **MUST:** each "×" has an accessible name ("Remove Amsterdam"); Backspace in an empty input removes the last chip (with an announcement); the chip list is announced with `aria-live="polite"`.

#### Select

- Variants: simple, with search, with groups (`optgroup`), multiple (`primary` chips) and disabled / success / warning / error states. Chevron on the right.
- If neither search nor multi-selection is needed, the styled native `select` is used. Search and multiple selection are implemented with the WAI-ARIA **combobox** pattern (`role="combobox"`, `aria-expanded`, `aria-activedescendant`, list with `role="listbox"`), operable by keyboard (arrows, Enter, Esc, type-ahead). The implementation is chosen according to section 7.
- A disabled chip uses `fg-muted` and has no "×".

#### Checkbox and Radio

- 20 px control with a `border-control` border; checked: `primary` background with a white check (checkbox) or a `primary` dot (radio). Disabled: `surface-disabled` and `fg-muted` text.
- **MUST:** native `input` elements of type `checkbox` or `radio` (styled), with a clickable label; radio groups in a `fieldset` with a `legend`. The *indeterminate* state is supported on the checkbox. The clickable area includes the label.

#### Toggle

- A switch for settings with an immediate effect. Track in `border-control` (off) / `primary` (on), white knob, with "ON/OFF" text or its localized equivalent inside the track (state is not expressed with color alone). Round shape by default; a square shape is optional.
- **MUST:** `role="switch"` with `aria-checked` (or `input` of type `checkbox` with `role="switch"`), operable with Space, visible label.

#### RangeSlider

- Single (one thumb) and dual (range, two thumbs). `surface-disabled` track, active segment in `primary`, a thumb with a value label above it (a `primary` bubble with `on-color` text), min/max ends in `fg-muted`, optional scale marks. It supports negative values and formats (currency, thousands) with `Intl`.
- **MUST:** `role="slider"` with `aria-valuemin/max/now` and a formatted `aria-valuetext`; arrows move by one step, Page Up/Page Down by a large step, Home/End to the ends; in the dual one, the thumbs do not cross. Thumb size at least 24 px.
- It comes with an alternative numeric input when precision matters.

#### FileInput

- A read-only field with the file name ("Choose file…") and a "Browse" button on the right with a `surface-alt` background.
- **MUST:** based on a real `input` of type `file`; it shows the name(s) and size after choosing; it validates type and size with Zod before submitting; the button does not replace the native control for keyboards or screen readers. "Browse" is localized text.
- *Drag and drop* is optional, always with the button as an alternative.

#### DatePicker and Calendar

- `DatePicker`: an input with a calendar icon as *addon* and a date mask; focusing it or pressing the icon opens the `Calendar` in a *popover*.
- `Calendar`: a header with month and year in `accent`/`primary` and navigation arrows; a day header (Su Mo Tu We Th Fr Sa, according to language and first day of the week); a day grid with days of other months dimmed (`fg-muted` at 60 %); the selected day with a `primary` background; today marked with a ring.
- **MUST:** WAI-ARIA *date picker dialog* pattern: a grid with `role="grid"`, navigation with arrows (±1 day / ±1 week), Page Up/Page Down (month), Esc closes it and returns focus. Month and day names and the date format come from `Intl` according to the language. It supports minimum and maximum dates and disabled days.
- Manual keyboard entry must always be available (the calendar is a shortcut, not the only path).

#### ColorPicker

- It has **two parts**: a **small panel** (the *trigger*) that shows the selected color and, on click, a **larger square panel** with the color selector. It is not a dropdown of options: the large panel is a free-selection surface.
- **Small panel (trigger):**
  - It is a 40 px high `button` with a square swatch of the current color (with a checkerboard background if there is transparency), the HEX value as text and a picker icon. If there is no color yet, it shows an empty swatch and the localized *placeholder* text.
  - It carries `aria-haspopup="dialog"`, `aria-expanded` and an accessible name that includes the current value ("Color: #1D4ED8"). States: *default*, *hover*, *focus*, *disabled* and *error*, like the rest of the controls (section 5.8).
- **Large panel (selector):** it opens anchored to the small panel as a `Popover` (with automatic flipping), typical width 240–280 px, `md` radius, `surface-raised` and a `border`. Structure, from top to bottom:
  1. A square **selection area** (saturation horizontally, brightness vertically) with a 16 px circular indicator with a white border and a shadow so it stands out over any color.
  2. A horizontal **hue slider**, 0–360°.
  3. A horizontal **opacity slider** (*alpha*), 0–100 %, with a checkerboard background under the gradient. It can be hidden with `showAlpha={false}` when the use case does not allow transparency.
  4. A **preview** of the current color next to the initial color (for comparison) and the text fields.
  5. Optional: a row of predefined **swatches**; by default the 6 palette colors.
- **Text fields:** a format selector (`HEX` / `RGBA`) and the matching fields:
  - `HEX`: one field with `#RRGGBB` and, if the opacity is not 100 %, `#RRGGBBAA`. It also accepts the short forms `#RGB`/`#RGBA`, with or without `#`.
  - `RGBA`: four numeric fields `R`, `G`, `B` (0–255) and `A` (0–1, with a decimal point; it does not depend on the language). Values typed in `RGBA` are converted to HEX.
  - It is validated with Zod while typing; an invalid value shows the field's error state and does **not** change the current color until it is valid. Pasting a complete `rgb(…)` or `rgba(…)` into the field is interpreted and spread over the fields.
  - The chosen format is remembered while the view lasts.
- **Component value:** the component is controlled (`value`/`onChange`) and its value is always a **normalized hexadecimal string** in uppercase: `#RRGGBB` or `#RRGGBBAA` (the latter only when the opacity is below 100 %). The RGBA view is only a way of editing; no other format is ever emitted. The HEX ↔ RGBA ↔ HSV conversions are pure functions and are tested without rendering. The internal state is kept in HSV so that the hue is not lost when reaching gray or black.
- **Opening and closing:** it opens with a click, Enter or Space on the small panel; it closes with `Esc`, on an outside click, or with a localized "Accept" button, and returns focus to the small panel. The value is applied while editing (with a *debounce* for `onChange`), and `Esc` keeps the last applied value (there is no implicit "cancel").
- **Accessibility (MUST):**
  - The large panel is a non-modal dialog (`role="dialog"`, localized `aria-label`) that manages focus like the `Popover`.
  - The selection area is a two-dimensional control operable by keyboard, exposed as **two sliders** (`role="slider"`: saturation and brightness) with `aria-valuetext` ("Saturation 40 %, brightness 80 %") and arrows ±1 %, Shift+arrows ±10 %.
  - The hue and opacity sliders follow the `RangeSlider` pattern (arrows, Page Up/Page Down, Home/End) with a localized `aria-valuetext`.
  - The text fields are the **complete accessible alternative**: any color can be entered without the mouse or the graphic area.
  - Visible, localized labels on every field; color changes are announced moderately (`aria-live="polite"`, with *debounce*).
  - Color is not the only information: the HEX value is always shown as text, also in the small panel.
  - Each predefined swatch has a localized accessible name (not only the HEX).
- **Interaction:** pointer and touch with `pointer events` (pointer capture to drag outside the area); touch targets of the sliders at least 24 px.
- **Dark theme:** the large panel uses `surface-raised` and the theme borders; swatches and the checkerboard keep their look in both themes.
- It is a component for **user content** (for example, labeling items); it is not used to change the application's theme.

---

## 6. Cross-cutting accessibility (WCAG 2.2 AA)

Summary of what every component **MUST** meet (React guide §8):

- Semantic HTML first; ARIA only if the native element is not enough. A `div` with `onClick` is not a button.
- 100 % keyboard operable, with visible focus and a logical order; dialogs trap and return focus.
- Contrast according to section 2.3; information never depends on color alone.
- Localized accessible names on icons and icon-only buttons.
- Font icons carry `aria-hidden="true"`: the *ligature* name must never be read.
- Contrast verified in **both** themes.
- Dynamic announcements with the right `aria-live` or `role` (alerts, validation, search results, page changes).
- Respect for `prefers-reduced-motion`, and zoom up to 200 % / reflow at 320 px without loss of content.
- `eslint-plugin-jsx-a11y` and `axe` (`@axe-core/playwright`) on the critical flows: violations block the PR.

---

## 7. Complementary technologies

The project guides fix: **React, TypeScript, Vite, Tailwind CSS, React Hook Form, Zod, TanStack Query, Zustand, react-i18next, Vitest, Testing Library, Playwright, MSW and Storybook** (Storybook as recommended).

This catalog also needs the capabilities in the following table. **This guide defines them and they do not require a separate ADR**; each specific dependency that is added is justified in the PR (need, maintenance, size and license, React guide §13) and counts toward the *bundle* size budget.

| Need | Affected components | Decision |
|---|---|---|
| Icons | All | **Material Symbols** (Google's *icon font*), `Outlined` style, self-hosted (section 3.3) |
| Unstyled accessible primitives (focus, *popover*, *dialog*, *combobox*, *tabs*, *slider*) | `Modal`, `Popover`, `Tooltip`, `Tabs`, `Select`, `RangeSlider`, `ColorPicker` | A *headless* primitives library or our own implementation, chosen when implementing |
| Charts | `AreaChart`, `BarChart`, `LineChart`, `DonutChart` | A charting library or our own SVG, chosen when implementing |
| Tables | `DataTable`, `TaskTable` | A *headless* table engine or our own implementation, chosen when implementing |
| Dates | `DatePicker`, `Calendar` | A date library or native `Intl` + `Date`, chosen when implementing |

Whenever possible, native HTML, Tailwind and the platform are preferred (`Intl`, `dialog`, the native Popover API if browser support allows it). Libraries stay **encapsulated** behind the own interface of each component, so that they can be replaced without changing consumers.

---

## 8. Code structure, tests and documentation

**Structure** (React guide §2-3):

```text
src/shared/components/
  button/
    Button.tsx          # one component per file
    Button.test.tsx
    Button.stories.tsx  # Storybook catalog (recommended)
    index.ts            # public API (named exports)
```

- Components in `shared` **MUST NOT** import from `features` or `app`.
- *Props* are documented with TSDoc (in English), named `<Component>Props`; variants are expressed with literal unions (`variant: "primary" | "secondary"`), not with multiple booleans.
- Components accept `className` only when necessary and forward `ref` and the relevant native attributes.
- Styles use only Tailwind classes and the *tokens* of section 2; repeated patterns are extracted into components, not into `@apply`.

**Tests** (React guide §12): each component has Testing Library tests that query by role and accessible name (`getByRole`), covering its states (*default*, *disabled*, *error*, *loading*) and its keyboard operation. Critical flows have e2e tests with `axe`.

**Documentation:** each component has a story or sheet with all its variants and states, says **when to use it and when not to**, and describes its keyboard behavior. Project documentation is written in English (documentation guide §14).

**i18n:** components **MUST NOT** contain visible text. Texts such as "Close", "Browse", "Showing X of Y" or the accessible names of icons arrive through *props* or from the catalog (`src/i18n/<language>/<namespace>.json`), with stable keys in English (`components.pagination.showing`). Dates, numbers and plurals use `Intl`.

---

## 9. Checklist for a new component

- [ ] It uses only colors, spacing and radii defined as *tokens* (sections 2-3); no arbitrary values
- [ ] It uses role tokens (`surface`, `fg`, `border`, `on-color`, and so on) and looks right and has enough contrast in the light **and** dark themes
- [ ] Icons use the `Icon` component (Material Symbols) with `aria-hidden="true"`
- [ ] It defines all its states (*default*, *hover*, *focus*, *active*, *disabled*, and those that apply)
- [ ] Color is not the only signal; contrast is verified
- [ ] Correct semantics and ARIA attributes; keyboard operable; visible focus
- [ ] No visible text in the code; plurals and formats with `Intl`
- [ ] Typed *props*, documented with TSDoc and no *default exports*
- [ ] Tests with Testing Library (roles) and, if critical, e2e + `axe`
- [ ] Storybook story or sheet with variants and states
- [ ] If it adds a new dependency: justified in the PR (need, maintenance, size and license) and encapsulated behind the component interface
- [ ] Documentation updated in the same PR

---

## 10. Guide governance: versions

- **Owners:** the architecture team.
- **Lifecycle:** *Draft* (editable) → *Final*. This guide is **Final at version `1.0.0`**, finalized on 2026-11-27: **it cannot be modified**, not even to correct typos.
- **File protection:** its SHA-256 hash is recorded in `.harness/guides/ui-components.md.sha256` and a CI check fails if the content changes while its status is **Final**.
- **Changes after finalization:** any modification, extension, change of criterion, objective or scope must go in a **new version of the guide**, with its own status, version number, date and hash, approved by the architecture team.
- **Technologies:** the complementary technologies of section 7 are defined by this guide, so using them does not need an ADR; each concrete dependency is still justified in the PR (React guide §13).
- An **exception in a specific project** (another icon family, another charting approach, etc.) requires a **project ADR** in `docs/adr/`, written in English. An ADR does not modify the guide.
- Accepted ADRs are immutable: they are superseded by another ADR, not edited.
