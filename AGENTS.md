# Grunions

## Guidance first

**Every task:** find the concept in `docs/system-map.md` (`.cursor/skills/regulars-system-map`), spread the change to every place (`regulars-change-propagation`), prove it and end with a Spread to block (`regulars-definition-of-done`), use only words in `docs/glossary.json` (`regulars-glossary`), and log any correction from Eli in `docs/lessons.md`. Claude Code hooks in `.claude/settings.json` enforce this.

You build from Eli's guidance, not your own design taste. Sources, in order: Eli's request › `docs/decisions.md` › Figma Regulars 2.0 › this file and `.cursor/skills/` › existing components and code. If none covers a visual or behavior choice, use the closest existing pattern, add the question to `docs/decisions.md` under Open, and tell Eli `NEEDS DECISION`. Don't ship invented design.

- New feature, screen or flow: follow `.cursor/skills/regulars-feature-pipeline/SKILL.md` (spec → Figma → build → verify).
- Which Figma file: `.cursor/skills/regulars-figma-files/SKILL.md`. Library `UawfbpdpVhsGuLY9yUlVsg` = components only; Regulars · Main `1EEHL6aiLXSrCofvBryMqm` = screens and flows. Regulars 2.0 and the old Regulars · App (`0SoNyF1LIJdCmYOVA58T2N`) are reference only.
- Designing in Figma: `.cursor/skills/regulars-figma/SKILL.md`.
- Event answers (Going · Interested · Pass): `.cursor/skills/regulars-signups/SKILL.md`. Memberships, club fees and charges: `.cursor/skills/regulars-pricing/SKILL.md`. Never use In / Maybe / Out wording.
- Role rows in Regulars · Main: `.cursor/skills/regulars-role-rows/SKILL.md`. A copied screen is wrong until that role's differences are applied and checked on a screenshot.
- Guardrails: hooks in `.cursor/hooks.json` block raw colors, protected and deploy files, and data-destroying commands; `scripts/check_design.py` runs on every pull request. Don't try to work around them. See `docs/guardrails.md`.
- Work on a branch and open a pull request. Never push to `main`.

## Building

Before building anything, read `docs/regulars-2.0-flows.md`. Build from the Figma workflow pages (12 Member, 13 Coach, 14 Admin), not one frame at a time. A screen whose action is fake (hardcoded data, "Preview only", a sheet that sends nothing) is not done. Never delete or rewrite rows on boot: live data is on the Render disk.

UI is built from components. Every repeated piece (event card, event row, event line, list row, chip, callout, metric, info block, section header, segmented control, filters, empty state, checklist, manage tile) is a function in `components.py`, named after its Figma component (page 02 · Components). Templates call them as `rg_*` Jinja globals; Python that builds HTML calls `components.*`. Change a component there and every screen updates. If a screen needs something that isn't there, add a component first. Don't hand-write card or row markup on a page.

Colors: only the Figma 01 Foundations palette in `regulars/foundation.css` (`--ink --carbon --graphite --smoke --paper --lime --tide --team-*`, plus `--fixed-ink/--fixed-paper` for text on colored fills). No other hex anywhere. Event color comes from `components.event_tone(kind)`.

Icons: the 20×20 stroke set in `ui._NAV3_GLYPHS` (Figma 02 G), shown at 16 / 20 / 24 via `rg_icon`.

The app is Flask and Jinja. Read `.cursor/skills/regulars-design-system/SKILL.md` too, but where it disagrees with this file, this file wins.

## Matching Figma

Never approximate. A screen is done only when it measures the same as its Figma frame.

1. For every frame, call `get_design_context` (with the figma-design-to-code skill) and read the exact values: sizes, padding, gaps, radius, font size / weight / line height / tracking, colors. Use `get_metadata` for positions and `get_variable_defs` for colors inside images (toggles, icons). A screenshot is for checking, not for reading values.
2. The frame is the spec for logic too. List every group, count, status line and row action in each frame and ship each one where the frame puts it. When a frame disagrees with a rule (from Eli, the code or a brief), or no frame covers a role, ask Eli before building; never drop or move something on your own (lessons 2026-12-18).
2a. Read how the frame works, not only how it looks: is it a page, a pushed screen with its own top bar, or a bottom sheet? What does each row open? Which field does each control save? If a control has no data behind it, add the column (additive only) instead of faking it.
3. Build with components and palette tokens. If the Figma component changed (e.g. 2.0 / Toggle is 60×34), change the component in `components.py` / `foundation.css` so every screen updates.
4. Measure the rendered page with Playwright at 390×844: computed styles and bounding boxes for each element, compared with the Figma numbers. Restart the local server after CSS changes.
5. Before calling it done, list every remaining difference and its reason (font metrics ±1px, preview data, a deliberate product decision the user asked for). Nothing is left unexplained.
6. Styles ship as one cached file, `/app.css?v=<build>` (D-100); only the first-frame colors and theme stay inline. A test that checks a style rule reads `A.ui.APP_CSS`, not the page. Still never put user-visible words (e.g. "Practice plan") in CSS comments.
7. Every time, before asking Eli to merge a screen change, show him the built screen at phone size beside its frame (Eli, Dec 18: "every time please render what things look like"). Where a browser runs, send screenshots (390×844) of each state he'll use: as it opens, after scrolling, with the keyboard row or sheet open. Where none can run (cloud sessions with browser downloads turned off), make a private preview page from the branch's rendered HTML with `app.css` and fonts inlined and sample data, scripts removed after the page has drawn, and say it is a preview, not a screenshot. With either, add a short checklist of what to try on his phone once it is live. Never say a screen matches without one of these.
