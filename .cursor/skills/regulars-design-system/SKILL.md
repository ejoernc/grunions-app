---
name: regulars-design-system
description: Use when changing Regulars (Grunions) UI code. Tokens, components, shared classes, light and dark, and what not to restyle.
---

# Regulars

`AGENTS.md` wins wherever this file disagrees. Decisions live in `docs/decisions.md`. For a new feature or screen, start with `.cursor/skills/regulars-feature-pipeline`.

**v3 patterns:** before building a credential, attendance strip, RSVP buttons, event card, event or stat tile, week strip, or meter, read `v3-patterns.md` in this folder. It holds the approved behavior, data mapping, and content rules (D-015 to D-019). Where it conflicts with an older line below (for example RSVP "Not going"), `v3-patterns.md` wins.

**Start with `components.py`.** Screens are composed from its functions (Jinja `rg_*`), listed in `docs/components.md`. If nothing fits, add a component first; don't hand-write card or row markup on a page.

Flask, Jinja, and vanilla CSS. Do not add React, Tailwind, or shadcn code.

**Colors** are only the Figma 01 Foundations palette in `regulars/foundation.css`: `--ink #0B0B0C`, `--carbon #17181A`, `--graphite #24262A`, `--smoke #8B8F93`, `--paper #F6F4EF`, `--lime #C8FF3C`, `--tide`, and the `--team-*` colors, plus `--fixed-ink`/`--fixed-paper` for text on colored fills. Screens use those tokens or the semantic names that point at them (`--color-bg`, `--color-surface`, `--color-text`…). Event color comes from `components.event_tone(kind)`. The old names (Deep Forest, Clubhouse, Muted Lime, Deep Cyan, Coral, `--bg`, `--accent`…) are aliases; don't use them in new code. A raw color anywhere else is blocked by the hooks and fails the pull request check (`scripts/check_design.py`). Email HTML (`mailhtml.py`, `clubemail.py`) is the exception, because email clients don't support CSS variables.

The product paints dark. `[data-theme=light]` is the light theme. Lime is primary action, selected and cleared. Tangerine is admin, destructive and not cleared. Sun is expiring.

**Icons** are the 20×20 stroke set in `ui._NAV3_GLYPHS` (Figma 02 G), shown at 16 / 20 / 24 with `rg_icon`. Older notes below that say "Phosphor" describe the same slots; use `rg_icon`, not Phosphor files.

**Type:** headings use Space Grotesk (`--font-display`), everything else Plus Jakarta Sans (`--font-sans`). Never set `font-family` directly.

The Figma skill page (`2688:3905`) installs React, Tailwind, and `npx shadcn`. Do not run that. Map its roles onto the classes below.

**Strokes:** read each stroke's alignment in Figma (`strokeAlign`). INSIDE = `border` with `box-sizing:border-box`; OUTSIDE (Avatar XS, Attendance faces, Sport dot coin rings) = `box-shadow: 0 0 0 <w> <color>` on a content-box element, so the content keeps its full size.

**Controls Figma lacks:** when the code has a filter or control the Figma frame doesn't, design the merge first (e.g. one chip row with a Filter chip that opens a sheet, D-036) and ask Eli before shipping a stacked second row.

**One filter pattern:** a filter on any list or dashboard reuses the People pattern (D-029, D-120): Section header with a Filter (· N) action → the Filter sheet → active filters as removable chips. Never a new segmented control or chip row for filtering.

**Sizes snap to the scale:** padding, margin, gap, radius and font size use the tokens in `foundation.css` (`--space-*`, `--gap-*`, `--inset-*`, `--radius-*`, the text-style sizes). A value no token has is blocked (`off-scale`); a raw number a token already has is flagged (`raw-size`, write `var(--…)`). If Figma has an off-scale value, that's drift in Figma: raise it, don't copy it.

**Own top bar = sheet:** a page that draws its own top bar is registered as a sheet in `nav.py`, so the shell doesn't add a second header.

**Wrappers that lay out as absent:** a `display:contents` wrapper (e.g. `[data-live-results]`, D-108) must be added to every child-combinator rule of its parent (`.rg-ck>[data-live-results]>*`), or the children lose the parent's spacing rules.

**Height needs min-height:** when a container resizes buttons, set `min-height` too; `.rg-btn`'s own min-height otherwise wins.

**Icon buttons:** measure the icon's box inside the button (equal insets on all sides) and reset inherited `svg` size, `line-height` and pseudo-elements on the button itself.

**Optional marks keep their space:** in a row of cells (week strip dates), every cell reserves the space of optional marks (dots), so cells without one don't sit lower.

**Swipes:** follow the finger and swap prefetched pages in place (`grunionsApply`); never a full page load per swipe.

**Templates:** read a `<template>`'s text from `.content`, not `.textContent` (always ""). A seed that silently fails must fail a test.

**`.rg-ic` is only the icon wrapper:** an old block reused the class name and gave every icon a 12px top and bottom margin (removed Dec 7). Never reuse a component's class name for a layout block.

**Hug metrics can't be size containers:** `.rg-metric` carries `container-type:inline-size`, which makes a tile ignore its own content width. Where a Metric hugs (Person sheet), reset it to `container-type:normal`.

**Push, don't stack, in code:** a link with `data-push` loads its route's `?sheet=1` view into the sheet it sits in (or its own sheet). The view underneath is only hidden, so its listeners survive; `[data-sheet-back]` pops. Tap-a-person links use it with `components.person_sheet`.

**Hidden parts leave no space:** when an optional part of a component is off (RSVP, action, subtitle), check that no fixed or minimum size still holds its space. Minimums belong only to the variant that needs them (Square Event tiles match in a row; Wide hugs).

## Where to change things

All of these are in `regulars/foundation.css`. `:root` is dark. `[data-theme=light]` overrides the same names.

| Change | Token |
| --- | --- |
| Font | `--font-sans` |
| Lime brand | `--color-lime` (alias `--color-primary`, `--accent`) |
| Background, surfaces, text, borders | `--color-bg`, `--color-surface`, `--color-surface-2`, `--color-text`, `--color-border` |
| Map canvas and pin | `--color-map`, `--color-selected`, `--color-bg` |
| Chat bubble | `--color-surface` for others, `--color-surface-2` for mine |
| Sheet, handle, row | `--color-sheet`, `--color-sheet-border`, `--color-sheet-handle`, `--color-sheet-row` |
| Cleared, attention, not cleared | `--color-status-cleared`, `--color-status-attention`, `--color-status-not-cleared` |
| Card gap (12px on Home) | `--space-card`. The Home dock gap stays the literal `12px`. |
| Card, button, field, sheet, pill roundness | `--radius-card` 20, `--radius-button` 12, `--radius-input` 12, `--radius-control` 16, `--radius-overlay` 24, `--radius-chip` 999 |
| Button height, chip height, nav icon | `--size-button`, `--size-chip`, `--icon-nav` |
| Nav offset, circle, and content clearance | `--nav-offset-bottom` (24px), `--nav-pad`, `--nav-gap`, `--nav-circle`, `--nav-clear` |
| Selected chip or Schedule card | `--color-selected`, `--color-on-selected` |
| Focus ring | `--color-focus` |

Do not paste a new hex into a screen. Use a token or an existing class.

Allowed literals: SVG data URIs (a variable can't live inside the image), the Google mark's brand colors, CSS mask colors, and email HTML. Everything else uses a token.

## Classes

- Buttons: `btn btn-primary`, `btn btn-secondary`, `btn btn-danger`, `btn quiet`, `iconbtn`. RSVP uses one macro, `rsvp_btn`: selected is lime `btn-primary` with a leading Phosphor check (`svg.rsvpcheck`); unselected is outlined `btn-secondary`. Labels are Going and Not going (Lineup also has Interested).
- Upload field: `upload_field(name, mode, hint, accept, src, clear_name)`. One 140px zone for images and files. Dashed 1.5px `--color-border`, radius `--radius-overlay`. Image mode uses a Phosphor image icon, lime “Upload an image”, and “PNG or JPG”, then a thumbnail. File mode uses a Phosphor file icon, lime “Upload a file”, and the accepted types (such as “CSV or Excel”), then the filename and size. The whole area opens the hidden input. A desktop drag highlights the border. Replace and Remove sit on the chosen file.

- Chips: `chip`, `chip chip-active on`, `chip-info`. Sibling views (Chat, Admin, Profile) use these pills. There is no underline tab.
- Admin page header: `admin_page(title, subtitle)`. One Title 1 H1 with an optional `btn quiet pageact` on the right, then an optional Body 2 subtitle (`pagesub`). Gap from the header block to content is `--space-4` (`.pagehead` margin-bottom). Management pages use a back control to Manage. One H1 per page.
- Manage rows: `manage_row` inside `.mlist` on `.mgroup`. Raised surface, 32px rounded icon, title, one description line, a count (`.mbadge`) only when it is above zero, and a trailing chevron. Requests uses `.mbadge info` (`--color-badge-info`). Compliance uses `.mbadge warn` (`--color-badge-warn`, the attention yellow). Groups are Activities, People, and Club settings. People lists Members, Coaches, Admins, Referees, and Compliance. The growth chart sits on Manage, above Activities, and opens Members.
- Segmented: `actseg` (Exact dates / Month only, Away / Hosting, Considering / Official)
- Status line: `roster_status` (dot plus one line)
- Cards: `card`. Event pages share the hero, stat tiles, and location card. Icon rows on Schedule, Lineup, and the Home next card use `.nxrow`. The gap between those rows is `--space-meta` (2px). The icon-to-text gap stays `--space-2`. Practice cards put skill and division on that people line (`5 going · All levels · Co-ed`) and do not list coaches. The practice page keeps `.sportline` under the title. Location fields use `data-places`: a custom dropdown from `/api/places`, not a native datalist. Club pools come first. Picking a suggestion shows the verified check. The field label and that badge share one row, centered, with an 8px gap before the check.
- Chat: `.m .txt`, `.m.mine .txt`
- Sheets: `dialog.botsheet .sheet`, `dialog.modal .sheet`. Chat and settings sheets stay bottom sheets with a grab handle. Date and time pickers are a centered dialog (`dialog.matpick`) with Cancel and OK. Schedule ghosts days with no events, shows a dot on event days, and mutes past days. Form calendars leave every day selectable. Time is a clock. `grunionsOpenDate` and `grunionsOpenTime` open them for every `input[type=date]`, `input[type=time]`, and `input[type=month]`. Create event When starts with Exact dates | Month only for coaches and admins, on Team schedule and Lineup. Members only get a specific date, and they do not see Team plan. Month only hides the start and end. Tapping Month opens the same centered dialog as a month and year picker: heading Select month, the chosen month and year in large type, a year row with arrows, a year list when the year is tapped, and a 3 by 4 grid of month chips. The selected month is a lime pill. Past months are ghosted. All month, Early, Mid, and Late sit under that grid. All month is the default and sorts after Late. The field stores the month and year.
- Map: `.homemap` with `.mpin`
- Top bar: one `app_header` (`header.homehead.apphead`) on Home, Schedule, Lineup, Chat, and Manage. It is 76px plus the safe area. The title, Chat pills, plus circle, and avatar share that 44px row. The plus opens Create event for the same roles as before, including on Manage. On Manage Schedule the plus opens Team schedule. On Manage Lineup it opens a Lineup event. Those two pages do not repeat a Create text action in the title row. Home’s membership chip sits under the title and does not change the row. A verified membership uses the same teal filled check-circle as People rows, before the USAWP number. Other states keep the status dot. The bar has no border, shadow, or edge sliver.
- Nav: `nav.tabs` — a floating pill of 52px circles, 8px gaps, 8px padding, 24px above the safe area. Members get Home, Lineup, Chat. Coaches and admins also get Manage (SquaresFour). No text labels. Unselected circles are Clubhouse with Chalk Phosphor Regular icons. The selected circle is Electric Lime with a Forest Ink Phosphor Fill icon. Built by `_nav_anchor`.
- Icons: `ICONS` in `ui.py`

Figma roles: Button `72:2719`, Badge `72:2718`, Avatar `72:2717`, Card `72:2721`, Input `73:1977`, Tabs `73:2899`, Toggle group `73:2902`, Dialog `73:227`, Sheet `73:1988`.

Preview: `/design-system` (admins). Human notes: `docs/design-system.md`.

Do not restyle the map pin position, the 12px Home card gap, the greeting crossfade, day chips, or People rows unless that is the task. Bump `/sw.js?v=` when shared CSS changes.
