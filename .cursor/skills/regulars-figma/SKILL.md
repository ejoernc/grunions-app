---
name: regulars-figma
description: Use when designing or updating screens in the Regulars 2.0 Figma file (X1hA7Tpq3qoRN9fKMPEw3R), adding a feature's frames, updating screens a change affects, or checking that Figma uses only the library's components and variables.
---

# Designing in the Regulars Figma files

**Which file first:** `.cursor/skills/regulars-figma-files/SKILL.md`. Screens and flows go in Regulars · Main (`1EEHL6aiLXSrCofvBryMqm`); reusable parts go in the library (`UawfbpdpVhsGuLY9yUlVsg`). The Regulars 2.0 file below is reference only now.

The file is the design source of truth. Designs here are assembled from the library, not drawn fresh.

## Before you touch it

1. `create_session` with the file key, then load the `figma-use` skill before any `use_figma` call.
2. Read 00 Read me (how the file works, status labels, roles, nav, Decided) and 01 Foundations (variables, type, devices, rules).
3. Find the components you need on 02 Components. If the design needs one that isn't there, stop: propose it as a new component on 02 Components and raise it in `docs/decisions.md` (Open). Never draw a one-off.

## File structure (don't change it)

- 00 Read me · 01 Foundations · 02 Components · 03 Navigation
- 04–11 area pages: Home & Schedule, Practice & sign-up, Chat & notifications, Lineup & events, Manage & people, Me, Join/onboarding/public, Emails
- 12–14 Workflows (Member, Coach, Admin) · 15 Map
- 17 and Audit pages: audits · 20–22 LATER (Leagues, Tournaments)
- `zz Source` pages are archive. Read them for history; never build from or edit them.

## How a screen row is laid out (match the existing rows)

Existing screen (if any) → 2.0 in four sizes: Galaxy Z Fold cover 476, phone 390, tablet/foldable 1112, desktop 1280, each dark and light → a spec card. Spec text layers are named `spec/<page>/<row>/<field>`: behavior, nav state, states and edge cases, components, color tokens, responsive rules, source node IDs. Every spec card has a status label: `EXISTING → UPDATE`, `NEW · NOW`, `SUPERSEDED → BUILD xx.xx INSTEAD`, or `LATER`.

## Rules for every frame

- Everything visible is an instance of a 02 Components component, or text/layout using 01 styles and variables.
- Fills, strokes and text colors are bound to 01 variables; type uses 01 text styles. No raw hex, no detached instances, no local styles.
- Auto layout with spacing from the spacing scale. Real-looking content from the domain (practices, teams, people), never lorem ipsum.
- Show the states the spec lists (empty, loading, error, no permission), not only the happy path.

## Changing something that exists

- Change the main component on 02 Components so every instance updates. Don't override instances screen by screen.
- Then go through the impact list: every frame using that component or flow. Check each still reads right at all four sizes.
- Old screens are marked `SUPERSEDED → BUILD xx.xx INSTEAD`, not deleted.
- Update the 12–14 Workflow page and 15 Map when a journey changes.

## File layout (every page, every file)

Follow `layout.md` in this folder: black canvas, one `Page · <name>` auto-layout frame per page, page header, titled sections, every component inside a section's Content row, no hand positioning, no duplicates. In Claude Code the hook `.claude/hooks/figma_layout_reminder.py` re-injects these rules after every Figma write. Run the layout audit in `layout.md` before handing off.

## Building library components (Design System file `UawfbpdpVhsGuLY9yUlVsg`)

The v3 library lives in its own file: Primitives → Color (Dark/Light) → Layout/Typography (size classes), components on 04 Controls, 05 Building blocks, 06 · Regulars. Approved patterns are summarized in `.cursor/skills/regulars-design-system/v3-patterns.md`. Plugin API lessons learned the hard way:

- **Text properties on variant sets:** a TEXT property shared by every variant overwrites all variants' text with one value. Give per-variant labels their own text (no shared property), or set the text after binding and accept one default.
- **Cloning a variant drops `componentPropertyReferences`.** After `clone()`, relink every text/visibility reference, then check with an instance.
- **Setting `letterSpacing` (or other type props) after `textStyleId` detaches the style.** Use the style as-is, or reattach with `setTextStyleIdAsync`.
- **Bound paints need a real fallback color.** `setBoundVariableForPaint` on a black placeholder can render black in screenshots; pass the resolved value as the paint's color.
- **Instances go stale.** After restructuring a main component (moving children, changing sizing), existing instances can keep old overrides and overlap. Recreate them from the main component (keep their TEXT/BOOLEAN props and nested swaps) and compare child geometry with the main.
- **Hug, don't fix.** Swappable components hug both axes with padding + a `minHeight` token; `strokesIncludedInLayout = false` everywhere. Empty spacer frames default to 100px tall: use `SPACE_BETWEEN` or `layoutGrow` instead.
- **Space-between with auto height gives zero gaps.** Use `MIN` alignment + `itemSpacing` from the spacing tokens, and `layoutGrow = 1` on the group that should absorb extra height.
- **`maxWidth` can't be overridden in instances or bound on text;** boolean variables take no `scopes`.
- **Contrast is measured, not eyeballed.** For text over photos/glass, compute worst case (white and black photo, both modes) before choosing tokens.
- **Swapping a property-bound instance changes the property default for every variant.** Set per-variant content after, or keep one default and vary it in recipes.
- **Component props can't drive nested instance props.** Expose the nested instance (`isExposedInstance`) so its props surface on the parent (how Option row wraps `_Row`).
- **Bones first:** structure in private `_` components, presets and shells built from their instances, recipes as components wrapping a configured shell. Never draw a sheet from scratch.
- **Anchor bottom sheets in screen mockups** with a bottom-aligned auto-layout screen (page content and backdrop absolute), so the sheet stays on the bottom edge when its content changes height.
- **Icons are 16, 20 or 24, never larger.** Use the size the library component uses: List row leading icon 20 in its 32 Slot/Icon, Button 20, Callout 20, Chip 16; 24 only in top bars and the nav. Never scale an icon up to fill space, and never swap a bare Icon into a List row's Leading: that slot is Avatar-sized (48), so the icon renders 48. Put Slot/Icon (32, icon 20; key ef90ea35…) in Leading, then swap its Icon#171:0 (Eli, Dec 13: "don't make the icons this large"). Run ICON_SIZE_AUDIT before handing off.
- **Icons are single-color and single-vector.** Every Icon/* main is ONE vector (flatten multi-path icons), so a color override always covers the whole glyph. When recoloring an instance, set every vector. An icon takes its label's color variable. Audit: no icon instance with more than one stroke variable, and icon stroke = sibling label fill.
- **A failed `use_figma` call rolls back completely.** Nothing is half-made; fix and rerun the whole script.
- **Find frames by type when names repeat** (a section heading TEXT and its FRAME can share a name): `findOne(n => n.type === 'FRAME' && n.name === ...)`.
- **Append before sizing:** set `layoutSizingHorizontal = 'FILL'` only after the node is inside an auto-layout parent.
- **Slots = INSTANCE_SWAP.** For shells (Overlay), put one instance named Content in each variant and bind it to an INSTANCE_SWAP property with preferredValues listing the allowed contents.
- **Surface ladder:** bg → default (containers) → raised (items inside). Check every new container against what sits in it.
- **Stress-test content:** longest real names, 10:30 PM, 4-digit counts. Fix overflow with a content rule before shrinking type.
- **Scope text edits to the bone.** Recipe headers and rows both have a TEXT named `Title`. Edit header text with `header.findAll(...)` on the `Header` instance, never `sheet.findAll(...)`, or every row title in the body changes too. If it happens, `content.resetOverrides()` restores the body.
- **Spacing variables are named in 4-pt steps:** `space/6` = 24 and `space/24` = 96. Check the resolved value before binding padding.
- **New recipe = clone a recipe, swap `Content` to a new `Body / *` variant**, set the header text inside `Header`, and set the footer through `_Footer` properties (`Show secondary`), not by hiding children.
- **A feature page in the library** (e.g. 09 · Pricing & payments) holds Model doc cards and recipe instances by role, until the app file is rebuilt. Recipes themselves stay on 07.

## Audit before handing to Eli

Run a `use_figma` read-only check on the frames you made or changed and report: multicolored icons or icons that don't match their label, fills/strokes/text not bound to a variable, text not using a 01 style, detached or non-library instances, and frames missing a size or theme. Fix what's yours; list the rest.

- Plugin API: set `figma.skipInvisibleInstanceChildren = false` before reading or overriding layers inside instances. Otherwise layers hidden in the main component (role slots like Finish setup or Empty) are missing from `instance.children`, and node ids go stale mid-script (Dec 6, 2026).
- Icons are the color of their label, always. After changing a Button/Chip/Menu item variant (e.g. Secondary → Primary), re-check the icon: an old icon color override survives the switch. Run the ICON_AUDIT snippet (`regulars-definition-of-done`) before handing off.
- Crests are always round (team, Me, Explore, Visiting, Competition). Don't invent a shape to tell places apart; tone and initials do that.
- A flow has one primary action. A Task top bar with Save plus a Next button at the bottom is two; keep Next and hide the header Save.
