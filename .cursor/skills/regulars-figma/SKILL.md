---
name: regulars-figma
description: Use when designing or updating screens in the Regulars 2.0 Figma file (X1hA7Tpq3qoRN9fKMPEw3R), adding a feature's frames, updating screens a change affects, or checking that Figma uses only the library's components and variables.
---

# Designing in the Regulars 2.0 Figma file

The file is the design source of truth. Designs here are assembled from the library, not drawn fresh.

## Two files: library and app

- **Library** `UawfbpdpVhsGuLY9yUlVsg` (Regulars v3): foundations, icons, controls, building blocks, Regulars components, overlays (bones, bodies, recipes), navigation. No screens.
- **App** `0SoNyF1LIJdCmYOVA58T2N` (Regulars · App): screens only. One page per area (A1–A11, Access, Refusals), one section per role that can reach it (Guest, Pending, Uncleared, Trial, Expired, Cleared member, Practice coach, Coach, Board, Admin lite, Admin, Owner; competitions: Organizer, Org host, Participant, Signed out). Every piece is an instance imported from the published library (`importComponentSetByKeyAsync`). Never draw or detach components in the app file; a missing piece goes into the library first, then publish.
- Every area gets a screen per role, even when it matches another role; a role with no access gets its refusal screen.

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
- **Icons are single-color and single-vector.** Every Icon/* main is ONE vector (flatten multi-path icons), so a color override always covers the whole glyph. When recoloring an instance, set every vector. An icon takes its label's color variable. Audit: no icon instance with more than one stroke variable, and icon stroke = sibling label fill.
- **A failed `use_figma` call rolls back completely.** Nothing is half-made; fix and rerun the whole script.
- **Find frames by type when names repeat** (a section heading TEXT and its FRAME can share a name): `findOne(n => n.type === 'FRAME' && n.name === ...)`.
- **Append before sizing:** set `layoutSizingHorizontal = 'FILL'` only after the node is inside an auto-layout parent.
- **Swapping an icon resets its color.** After every icon swap (instance swap property or swapComponent), recolor all its vectors to the label's color (on-color inside a filled indicator/button).
- **Slots = INSTANCE_SWAP.** For shells (Overlay), put one instance named Content in each variant and bind it to an INSTANCE_SWAP property with preferredValues listing the allowed contents.
- **Surface ladder:** bg → default (containers) → raised (items inside). Check every new container against what sits in it.
- **Stress-test content:** longest real names, 10:30 PM, 4-digit counts. Fix overflow with a content rule before shrinking type.

- **Switching a frame from HORIZONTAL to VERTICAL keeps children's FILL height**, so they collapse onto each other. Set every child to `layoutSizingVertical = 'HUG'` after the switch, then run the overlap check.
- **Text names:** setting `characters` after `name` renames a TEXT node to its content. Set `characters` first, then `name`, or `findOne(n => n.name === 'Text')` returns null later.
- **Instance swap into a fixed slot scales the swapped component** (a 20 icon in a 48 Leading slot renders at 48 with thin strokes). Wrap it in a slot component (Slot/Icon) at the size you want.

## Screens come from the flows

**First run the area audit** (`.cursor/skills/regulars-area-audit/SKILL.md`): inventory the area from the code (routes, templates, dialogs, button handlers, components.py), then the captures, then 2.0. Captures only show resting states — the + sheet, polls and photo messages were missed in chat because nobody read the code.

**The screen list comes from the flows file `za2gIOHLfOZyYCWqp6rc4Z`** (pages 02–13 by role, 17–20 competitions; frames `role/area/NN-state`). `docs/flows-map.md` consolidates its ~1,200 captures into ~190 unique screens by area, says which roles differ and what's built. Read it before starting any screen, and update its table when you finish one.
- Captures show the app as coded today (pre-v3): use them for *which screens, states and roles exist*. Build them with v3 components and decisions, not the captured look.
- **One screen page per area** (A3 · Schedule, A4 · Lineup…), not per role. Roles and member states (pending · uncleared · trial · expired · cleared) are variants of the same screen, drawn beside the default. `*-open` frames are 07 recipes; `*-forbidden` frames are one refusal pattern.
- The Regulars 2.0 workflow pages (`X1hA7Tpq3qoRN9fKMPEw3R`, 12 Member / 13 Coach / 14 Admin) give the **journey order**; A2 · Member flow follows them and points at the area pages.
- Before designing a body, sheet or component, search both files for it (read-only `use_figma`). If neither has it, it's a new feature: NEEDS DECISION.

## Icon color follows its label — check every variant

An icon is always the color of the text it sits with, **in every variant**: on a lime or tone fill that means `text/on-color` (ink); on a dark surface `text/primary`. An icon inside its own filled indicator (round action button, active nav pill) takes whichever of `text/on-color` / `text/primary` contrasts most with that fill. Eli caught a paper icon on the lime Brand Callout because only the default variant had been checked.
- When you recolor icons in a component, scope it to the icon that belongs to the label, not every icon in the variant (recoloring all Callout icons turned the ↗ the same color as its circle).
- After any change to a component with Tone/State variants, run the contrast scan: every `Icon/*` instance in every variant vs the nearest solid fill behind it must be ≥ 3:1; fix to the label color, or to on-color/primary inside a filled indicator. Report anything left.

## Check against the component (every screen, every time)

The same thing looks the same everywhere because it *is* the component. Eli caught avatar stacks that were restyled inside Attendance (outside 2px rings, overlap that clipped initials, dashed rings drawn by hand), so the hero looked different from every other avatar in the app.

- **Never restyle an instance locally.** Fills, strokes, stroke weight/align, dash, radius, effects, text style, font size, padding and gap come from the main component. Allowed overrides: text content, instance swaps, boolean/variant props, the icon recolor to its label color, and FILL/HUG sizing.
- **A new look is a variant, not an override.** Interested avatars are `Avatar · Ring=Interested`, not a dashed stroke painted on an instance. Add the variant (or property) to the component, then pick it.
- **Before handing off, compare every new or changed screen with its components.** Put each element next to the component it comes from (e.g. hero attendance next to 06 Attendance and 04 Avatar) and run the override audit below. Anything that differs is either fixed or listed with a reason.
- **Follow the core component's spec; never make a parallel version.** Before building or fixing a pattern (a stack, a ring, a row, a pill), search 04–06 for where it already exists and copy that spec exactly. If you think the core spec is wrong, change the core and say so — don't fork it in one place. (Eli caught avatar stacks drawn side by side while the coin stack in Credential overlaps; the coin stack was already the rule.)
- **Stacks (faces or coins) = Credential Sport stack:** 24 circles, gap −2, `itemReverseZIndex` (first on top), 2px OUTSIDE ring in the surface color behind. The ring lives in the component (Avatar XS and Sport dot default to surface/bg); the component that places the stack on a colored surface (Event card, Event tile) sets the ring to its own fill. That ring color is the only allowed override.

Override audit (read-only `use_figma`): for every INSTANCE, read `instance.overrides` and flag `fills, strokes, strokeWeight, strokeAlign, dashPattern, cornerRadius, effects, opacity, fontSize, fontName, textStyleId, itemSpacing, padding*` — skipping icon vector strokes (label recolor) and width/height. Run it on library pages too: an instance inside a main component with a visual override is the worst case, because it spreads to every screen.

## Audit before handing to Eli

Run a `use_figma` read-only check on the frames you made or changed and report: multicolored icons or icons that don't match their label, fills/strokes/text not bound to a variable, text not using a 01 style, truncated button labels and caps labels (a button or metric label ending in “…” is a bug: drop the icon, shorten, or let it hug — never ship a cut-off action), detached or non-library instances, instances with local visual overrides (see Check against the component), and frames missing a size or theme. Fix what's yours; list the rest.

## Pitfalls

- **Swapping a button icon resets its color.** An INSTANCE_SWAP on a Button / Button/Compact / Icon button icon takes the icon's own color (icon/primary), not the variant's. After every icon swap, set the icon vectors to the variant's icon color, and run the library-wide icon check (every button instance: visible icon color = its main variant's icon color) before handoff. Found 14 wrong on Dec 6.
- **On colored fills use the on-tone variants**, never overrides: Button and Button/Compact `Style=On tone`, Attendance `Surface=Tone`, RSVP `Surface=Tone`. The avatar ring stroke matching the card fill is the only allowed instance override.
- **Event color follows code `EVENT_TONE`** (practice sun, scrimmage aqua, game tangerine, lineup lavender, coaching sky, social mango, volunteer bubblegum, cancelled graphite). Event row and Date tile take the same Type set.
