---
name: regulars-feature-pipeline
description: Use for any new Regulars feature, screen, flow or change to an existing one, from Eli's idea to Figma to shipped code. Covers grounding in decisions, user workflows, designing in Figma from the component library, updating affected screens, and building to match.
---

# Regulars feature pipeline

Eli describes what he wants. You turn it into a spec, a Figma design built from the existing library, and code that matches it. **You don't add your own design ideas.** Every choice traces to a source; anything without one becomes a question for Eli.

Sources, in order: Eli's request › `docs/decisions.md` › Figma Regulars 2.0 (`X1hA7Tpq3qoRN9fKMPEw3R`) › `AGENTS.md` and skills › existing components and code.

## 1. Intake

Copy `docs/features/_template.md` to `docs/features/<slug>.md`. Fill in Eli's request in his words, then the goal, roles and scope. Don't start designing yet.

## 2. Ground it

Before proposing anything, look for what's already decided or designed:

- `docs/decisions.md`, Figma › 00 Read me (Decided), `docs/regulars-2.0-flows.md`
- Figma: the relevant area page (03–11), 12–14 Workflows, 15 Map, and 20–22 LATER (it may already be designed). Use `get_metadata` to find frames and `search_design_system` / page 02 for components.
- Code: `docs/components.md`, `components.py`, and the routes that touch this area.

In the spec, write each requirement with its source (`D-004`, `Figma 05 · 2003:…`, `AGENTS.md`, `components.row`).

## 3. Gaps: stop and ask

List every visual or behavior question the sources don't answer. Add each to `docs/decisions.md` under **Open** with options and your recommendation, then tell Eli `NEEDS DECISION` and wait. Small gaps that don't change what a user sees or can do may use the closest existing pattern; say which.

## 4. Workflow and impact

- Write the journey for each role it touches (Member, Coach, Admin): steps, screens, what each control saves, empty, error and permission states.
- Find where it fits on 12–14 Workflows and 15 Map.
- **Impact list:** every existing screen and component this changes. Search Figma and code for the components involved. Those screens get updated too, not just the new one.

## 5. Design in Figma

Follow `.cursor/skills/regulars-figma/SKILL.md`. In short: build only from 02 Components instances and 01 Foundations variables, in all four sizes (476 fold cover, 390 phone, 1112 tablet/foldable, 1280 desktop), dark and light, with a spec card and a status label. Update the workflow page and every screen on the impact list. If a component is missing, propose it on 02 Components as a `NEEDS DECISION` item; don't draw one-off UI.

Then stop: **Eli reviews the Figma.** Record his approval (and any decisions) in `docs/decisions.md`.

## 6. Build

Follow `AGENTS.md`: components first (`components.py`, `rg_*`), tokens only, real data and actions (no fakes), additive schema only, never touch live data. Change a shared component and every screen using it updates; check those screens.

Responsive: build for all four Figma sizes, not just 390. Use the existing breakpoints in `regulars/foundation.css` and `ui.py` (`max-width:767px`, `min-width:768px`, `min-width:1280px`, rail via `--rail-w`). Content-driven, no device-specific hacks.

## 7. Verify

- `python3 scripts/check_design.py --changed`: no new findings
- Add tests for the behavior; run the affected test files
- Playwright: measure against the Figma frames at 390×844 and at 476, 1112, 1280 widths (AGENTS.md › Matching Figma)
- Accessibility basics: every control has a name and role, targets ≥ 44px, focus visible, contrast from tokens, reduced motion respected, nothing conveyed by color alone

## 8. Hand off

Update `docs/components.md` (new or changed components), the spec's status, and `docs/regulars-2.0-flows.md` if a flow step changed. Work on a branch and open a pull request. In your summary, include the **Sources** list and any open `NEEDS DECISION` items.
