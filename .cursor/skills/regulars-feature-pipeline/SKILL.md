---
name: regulars-feature-pipeline
description: Use for any new Regulars feature, screen, flow or change to an existing one, from Eli's idea to Figma to shipped code. Covers grounding in decisions, user workflows, designing in Figma from the component library, updating affected screens, and building to match.
---

# Regulars feature pipeline

Eli describes what he wants. You turn it into a spec, a Figma design built from the existing library, and code that matches it. **You don't add your own design ideas.** Every choice traces to a source; anything without one becomes a question for Eli.

Sources, in order: Eli's request › `docs/decisions.md` › Figma Regulars · Main (`1EEHL6aiLXSrCofvBryMqm`, built from the library; Regulars 2.0 and the merged source files are reference only) › `AGENTS.md` and skills › existing components and code.

## 1. Intake

Copy `docs/features/_template.md` to `docs/features/<slug>.md`. Fill in Eli's request in his words, then the goal, roles and scope. Don't start designing yet.

## 2. Ground it

Before proposing anything, look for what's already decided or designed:

- `docs/decisions.md`, Figma Regulars · Main › 00 Product map and 00 Read me · Merge map, `docs/regulars-2.0-flows.md`
- Figma Regulars · Main (`.cursor/skills/regulars-figma-files`): the relevant area page (20–29 App, A12–A13, 30–39 Groups, 40–58 Competitions, 60 Website) and 10–14 Foundations (roles, flows, model); it may already be designed. Use `get_metadata` to find frames and `search_design_system` for library components.
- Code: `docs/components.md`, `components.py`, and the routes that touch this area.
- **The live screen first:** before building from a Figma proposal, find the screen that renders it today (follow the row's `href` from the page it lives on) and search the code for the concept's existing tables and helpers. Build on those; never wire into an older screen the proposal replaces (Dec 13: sport roles went into the old Participants drawer instead of the person sheet).

In the spec, write each requirement with its source (`D-004`, `Figma 05 · 2003:…`, `AGENTS.md`, `components.row`).

## 3. Gaps: stop and ask

List every visual or behavior question the sources don't answer. Add each to `docs/decisions.md` under **Open** with options and your recommendation, then tell Eli `NEEDS DECISION` and wait. Small gaps that don't change what a user sees or can do may use the closest existing pattern; say which.

## 4. Workflow and impact

- Write the journey for each role it touches (Member, Coach, Admin): steps, screens, what each control saves, empty, error and permission states.
- Find where it fits on Regulars · Main › 00 Product map and the 10–14 Foundations pages (roles, group flows).
- **Impact list:** every existing screen and component this changes. Search Figma and code for the components involved. Those screens get updated too, not just the new one.

## 5. Design in Figma

Follow `.cursor/skills/regulars-figma/SKILL.md`. In short: build in Regulars · Main only from library instances and variables, in all four sizes (476 fold cover, 390 phone, 1112 tablet/foldable, 1280 desktop), dark and light, with a spec card and a status label. Update the workflow page and every screen on the impact list. If a component is missing, propose it on Main › 70 Components · Proposed for library as a `NEEDS DECISION` item; don't draw one-off UI.

Then stop: **Eli reviews the Figma.** Record his approval (and any decisions) in `docs/decisions.md`.

## 6. Build

Follow `AGENTS.md`: components first (`components.py`, `rg_*`), tokens only, real data and actions (no fakes), additive schema only, never touch live data. Change a shared component and every screen using it updates; check those screens.

Responsive: build for all four Figma sizes, not just 390. Use the window size classes (D-090: Compact < 600 · Medium 600–839 · Expanded 840–1199 · Large ≥ 1200; rail via `--rail-w`), not the old 768 / 1280 breakpoints. Content-driven, no device-specific hacks.

## 7. Verify

- `python3 scripts/check_design.py --changed`: no new findings
- Add tests for the behavior; run the affected test files
- Playwright: measure against the Figma frames at 390×844 and at 476, 1112, 1280 widths (AGENTS.md › Matching Figma)
- `python3 scripts/check_layout.py <routes>`: your change adds no sideways overflow and no axe accessibility violation at the four sizes (add `--admin` or `--guest` for those roles; list violations that were already there)
- Accessibility basics the scan can't see: targets ≥ 44px, focus visible, reduced motion respected, nothing conveyed by color alone. Review the changed templates and CSS with `.cursor/skills/web-design-guidelines` (review only: anything visual goes to Eli as `NEEDS DECISION`)

## 8. Hand off

Update `docs/components.md` (new or changed components), the spec's status, and `docs/regulars-2.0-flows.md` if a flow step changed. Work on a branch and open a pull request. In your summary, include the **Sources** list and any open `NEEDS DECISION` items.
