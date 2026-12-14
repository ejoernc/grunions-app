# Regulars App

## Guidance first

**Every task:** find the concept in `docs/system-map.md` (`.cursor/skills/regulars-system-map`), spread the change to every place (`regulars-change-propagation`), prove it and end with a Spread to block (`regulars-definition-of-done`), use only words in `docs/glossary.json` (`regulars-glossary`), and log any correction from Eli in `docs/lessons.md`. Claude Code hooks in `.claude/settings.json` enforce this.

You build from Eli's guidance, not your own design taste. Sources, in order: Eli's request › `docs/decisions.md` › Figma (Regulars · Main, built from the Regulars Design System library) › this file and `.cursor/skills/` › existing components and code. If none covers a visual or behavior choice, use the closest existing pattern, add the question to `docs/decisions.md` under Open, and tell Eli `NEEDS DECISION`. Don't ship invented design.

- New feature, screen or flow: follow `.cursor/skills/regulars-feature-pipeline/SKILL.md` (spec → Figma → build → verify).
- Which Figma file: `.cursor/skills/regulars-figma-files/SKILL.md`. Library `UawfbpdpVhsGuLY9yUlVsg` = components only; Regulars · Main `1EEHL6aiLXSrCofvBryMqm` = every screen and flow (app, groups, competitions, website). The files merged into Main (Regulars · App and the others) and Regulars 2.0 are reference only.
- Designing in Figma: `.cursor/skills/regulars-figma/SKILL.md`.
- Event answers (Going · Interested · Pass): `.cursor/skills/regulars-signups/SKILL.md`. Memberships, club fees and charges: `.cursor/skills/regulars-pricing/SKILL.md`. Never use In / Maybe / Out wording.
- Role rows in Regulars · Main: `.cursor/skills/regulars-role-rows/SKILL.md`. A copied screen is wrong until that role's differences are applied and checked on a screenshot.
- Guardrails: the same rules run as Cursor hooks (`.cursor/hooks.json`) and Claude Code hooks (`.claude/settings.json`), from `scripts/guardrails.py`: they block raw colors and off-scale sizes, protected and deploy files, and data-destroying commands. `scripts/check_design.py`, `scripts/check_lessons.py` and ruff run on every pull request. Don't try to work around them. See `docs/guardrails.md`.
- Learning: every correction becomes a rule in a skill plus a line at the top of `docs/lessons.md` (`regulars-definition-of-done` › Learning loop); `.cursor/skills/regulars-reflect` turns repeated lessons into checks.
- Work on a branch and open a pull request. Never push to `main`.

## Building

Before building anything, read `docs/regulars-2.0-flows.md`. Build from the flows in Figma (Regulars · Main: the area page's role rows and 10–14 Foundations; the 2.0 workflow pages 12 Member, 13 Coach, 14 Admin are reference), not one frame at a time. A screen whose action is fake (hardcoded data, "Preview only", a sheet that sends nothing) is not done. Never delete or rewrite rows on boot: live data is on the Render disk.

UI is built from components. Every repeated piece (event card, event row, event line, list row, chip, callout, metric, info block, section header, segmented control, filters, empty state, checklist, manage tile) is a function in `components.py`, named after its Figma component (page 02 · Components). Templates call them as `rg_*` Jinja globals; Python that builds HTML calls `components.*`. Change a component there and every screen updates. If a screen needs something that isn't there, add a component first. Don't hand-write card or row markup on a page.

Colors: only the Figma 01 Foundations palette in `regulars/foundation.css` (`--ink --carbon --graphite --smoke --paper --lime --tide --team-*`, plus `--fixed-ink/--fixed-paper` for text on colored fills). No other hex anywhere. Event color comes from `components.event_tone(kind)`.

Icons: the 20×20 stroke set in `ui._NAV3_GLYPHS` (Figma 02 G), shown at 16 / 20 / 24 via `rg_icon`.

The app is Flask and Jinja. Read `.cursor/skills/regulars-design-system/SKILL.md` too, but where it disagrees with this file, this file wins.

## Matching Figma

Never approximate. A screen is done only when it measures the same as its Figma frame.

1. For every frame, call `get_design_context` (with the figma-design-to-code skill) and read the exact values: sizes, padding, gaps, radius, font size / weight / line height / tracking, colors. Use `get_metadata` for positions and `get_variable_defs` for colors inside images (toggles, icons). A screenshot is for checking, not for reading values.
2. Read how the frame works, not only how it looks: is it a page, a pushed screen with its own top bar, or a bottom sheet? What does each row open? Which field does each control save? If a control has no data behind it, add the column (additive only) instead of faking it.
3. Build with components and palette tokens. If the Figma component changed (e.g. 2.0 / Toggle is 60×34), change the component in `components.py` / `foundation.css` so every screen updates.
4. Measure the rendered page with Playwright at 390×844: computed styles and bounding boxes for each element, compared with the Figma numbers. Restart the local server after CSS changes.
5. Before calling it done, list every remaining difference and its reason (font metrics ±1px, preview data, a deliberate product decision the user asked for). Nothing is left unexplained.
6. Styles ship as one cached file, `/app.css?v=<build>` (D-100); only the first-frame colors and theme stay inline. A test that checks a style rule reads `A.ui.APP_CSS`, not the page. Still never put user-visible words (e.g. "Practice plan") in CSS comments.
