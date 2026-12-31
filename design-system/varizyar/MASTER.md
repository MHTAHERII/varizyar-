# VarizYar Design System

Generated with UI/UX Pro Max for the Persian RTL App Router. The product requirements set the dashboard's emerald palette and Vazirmatn typography. The full RTL style and product searches inform the minimal grid and direct demonstration. The landing search informs the hero demo with keyboard controls and a readable result under reduced motion.

## Palette

| Role | Value |
|---|---|
| Primary action and focus | `#047857` |
| Primary hover | `#065F46` |
| Light surfaces | `#F8FAFC`, `#FFFFFF` |
| Soft emerald surface | `#ECFDF5` |
| Primary text | `#0F172A` |
| Secondary text | `#475569` |
| Demo and security panels | `#102E25` |
| Demo panel text | White and slate-200 |
| Error text | Rose-800 on rose-50 |
| Dividers | `#E2E8F0` |

`tokens.json` and `tokens.css` capture the global palette, typography and spacing. The frontend uses its existing Tailwind brand scale and shared component classes.

## Typography and direction

- Vazirmatn for interface text. Use tabular numerals for amounts and counts.
- Isolate card identifiers, order references, endpoints and protocol names in inline LTR spans in Persian paragraphs. Use a left-aligned LTR block for code samples.
- Keep the page in Persian RTL. Mirror directional arrows and use logical alignment.

### Spacing Variables

*Density: 3/10 — Spacious*

| Token | Value | Usage |
|-------|-------|-------|
| `--space-xs` | `4px` / `0.25rem` | Tight gaps |
| `--space-sm` | `8px` / `0.5rem` | Icon gaps, inline spacing |
| `--space-md` | `24px` / `1.5rem` | Standard padding |
| `--space-lg` | `32px` / `2rem` | Section padding |
| `--space-xl` | `48px` / `3rem` | Large gaps |
| `--space-2xl` | `64px` / `4rem` | Section margins |
| `--space-3xl` | `96px` / `6rem` | Hero padding |

## Components and layout

- Place the walkthrough beside the hero copy on desktop and below it on mobile. Show a text result for each simulation. Use emerald for confirmation and amber for manual review.
- Use light surfaces and subtle borders on the comparison, workflow and feature grids. Use 12–16 px radii on smaller surfaces and 24 px on the hero demo. Reserve elevated shadows for the hero demo and dialogs.
- Keep copy, API tabs, FAQ and the mobile menu operable from the keyboard. Give touch controls a minimum 44 px target and use a visible focus ring.
- Keep the page within the viewport at 375, 768 and 1280 px. Stack the payment table as labeled rows below 1280 px.
- Animate only opacity and transform for motion effects. Respect reduced motion in CSS and finish the hero simulation immediately when requested.
- Keep product visuals tied to the actual payment flow. Use Lucide icons and identify demonstration data.
