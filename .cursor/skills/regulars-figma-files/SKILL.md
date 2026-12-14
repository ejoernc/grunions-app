---
name: regulars-figma-files
description: Use before any Figma read or write for Regulars. Says which file a piece of work belongs in (the Regulars Design System library or Regulars · Main, where every screen and flow lives) and which files are reference only.
---

# The Regulars Figma files

| File | Key | What it holds | What never goes in it |
|---|---|---|---|
| **Regulars Design System** (library) | `UawfbpdpVhsGuLY9yUlVsg` | Tokens and the reusable parts: 01 Foundations, 02 Brand, 03 Icons, 04 Controls, 05 Building blocks, 06 · Regulars (domain components), 07 · Overlays & pickers (bones, bodies, shells, recipes), 08 · Navigation. Published and used by Regulars · Main. | Screens, flows, feature pages, role rows, specs for one feature, data models. |
| **Regulars · Main** (the app file) | `1EEHL6aiLXSrCofvBryMqm` | Every screen and flow, built from library instances. 00 Cover, Product map, Read me · Merge map · 10–14 Foundations (architecture, current app, competition engine, roles & permissions, group flows) · 20–29 App: A1 Event page, A2 Member flow, A3 Schedule, A4 Lineup, A5 Chat, A6 Me, A7 Check-in, A8 Create, A9 Manage, A10 Access, Refusals, Email · A12 Start a group, A13 Invitations & claims · 30–39 Groups · 40–58 Competitions & Leagues · 60 Website · 70 Components · Proposed for library · 99 Archive. App pages are laid out as one row per role (Pending, Uncleared, Trial, Expired, Cleared member, Practice coach, Coach, Board, Admin lite, Admin, Owner). | New components or variants (propose them on 70, then make them in the library), local styles or variables. |

Reference only, never built in:
- The files merged into Main on Dec 13, 2026 (pages kept their source prefix; see Main › 00 Read me · Merge map): **Regulars · App** (`0SoNyF1LIJdCmYOVA58T2N`), Competitions & Leagues (`9N28WGD97UPbIswcqedM8u`), Groups (`qtrBGmyPlyNbstGJmOkvsS`), Onboarding (`573RULAcPiTGJ3g2RrJ4Il`), Website (`U3WAFFgH8xEbgnH1OekUDT`). Node IDs in older notes (e.g. `288:28576`) point into these sources.
- **Regulars 2.0** (`X1hA7Tpq3qoRN9fKMPEw3R`), the earlier handoff file.

The Claude Code hook asks before any write to a source file.

## Where does it go?

- A reusable part (a row, a field, a body, a sheet pattern) → **library**. A recipe (a real sheet: shell + body + text) is a library component on 07.
- A screen, a flow, a feature's model or spec, anything per role → **Regulars · Main**, on the area page it belongs to (pricing and payments → A9 Manage for admin, A6 Me for members, A7 Check-in, A2 Member flow for Going; competitions and leagues → 40–58; groups, invitations and claims → A12, A13 and 30–39; the public site → 60).
- A new feature page doesn't go in the library. If no area page fits, ask Eli before adding a page to Main.
- Need a part the library doesn't have? Propose it on Main › 70, add it to the library, publish, then place instances in Main. Never draw it locally in Main.

## Publishing

Regulars · Main can only use **published** library components, and only once the Regulars Design System library is added to it (Assets › Libraries; the Dec 13 merge audit found it wasn't yet, so check before placing instances). Anything new on the library (a variant, a recipe) has to be published by Eli (Assets › Publish) before it can be placed in Main. Agents can't publish. Finish and audit the library part first, ask Eli to publish, then build the screens.

## App file layout

Each area page is a column of Figma **sections**, one per role (Pending, Uncleared, Trial, Expired, Cleared member, Practice coach, Coach, Board, Admin lite, Admin, Owner), 2400 × 1100. Inside: the role title, a one-line `Note` (what's different for this role and the decision IDs), then 390 × 844 screen frames from x 40, y 140. Screens use library instances only.

## Before writing

1. `create_session` with the key of the file you'll write to.
2. Follow `.cursor/skills/regulars-figma/SKILL.md` and `layout.md` (black canvas, one `Page ·` frame, sections).
3. Read the target page first and match its rows and frames.

Lesson (Dec 6, 2026): pricing screens and the feature model were put on a new library page (09 · Pricing & payments), because the app file's key wasn't recorded anywhere. They belong in the app file (now Regulars · Main).

## App file coverage (Dec 6, 2026)

Built in the source Regulars · App and carried into Main 20–29 on Dec 13; A11 Competitions is now Main › 99 Archive · App A11, superseded by 40–58 Competitions & Leagues. Phone (390, dark) on every page: A1 Event page, A2 Member flow (join steps on Pending, first-Going gates on Uncleared/Trial, payment by billing rule on Cleared member), A3 Schedule, A4 Lineup, A5 Chat, A6 Me, A7 Check-in, A8 Create, A9 Manage (all Activities, People, Club, Tools pages and pricing), A10 Access, A11 Competitions (Organizer, Org host, Participant, Signed out), Refusals, Email (every automatic email, 600 wide), 01 Roles & permissions (matrix + states). Every role row shows its screens. Where a role sees the same screen as another, the source screen is a local component and the row holds linked instances (nav bar swapped to Staff or Member); the Note says which row is the source. Edit the source; copies update. Never leave a row with only a Note. Future areas are marked LATER in row notes: networks (A5 Board), share to teams (A4 Coach), start a team (A10 Cleared member), competitions in Discover (A10 Guest).

Not done yet: tablet (1112), foldable cover (476), desktop (1280) and light mode for the new screens; full-screen focus editors for long forms; QR image; Manage charts; library parts for "Check in as…" and the Create menu; an email kit in the library (emails are composed from app components for now).

## Needs publish
- ~~Dec 6, 2026: `Clearance line` (new, 06 · Regulars) and `Credential` Expanded variants now use it; Role default is Member · Grunions. App A6 role rows get per-sport states after publish.~~ Published Dec 6; A6 updated.
- Dec 6, 2026 (2nd): `Map unavailable` (pin bubble, no ghost text), `Week drawer` Show greeting (off), `Map canvas` legend under the title, new `Month divider`. After publish: A3 top bars + month dividers in date lists.
- ~~Dec 6, 2026 (3rd): `Body / Email block` (Header, Text, Practice, Image, Button, Schedule) and recipes `Recipe / Email · Template | Add block | Header | Text | Practice | Image | Button | Schedule | Send`. After publish: A9 email screens (builder fixes, every sheet, preview, report sheets, unsubscribe).~~ Published; A9 email screens built.
- ~~Dec 6, 2026 (4th): `Numbered step`, `Body / Website` (Message, Embed) and `Recipe / Website · Message | Tabs | Opens on | Color | Embed`. After publish: A9 website sheet screens + Open full preview.~~ Published; A9 website sheets built (Open full preview is a button on the Website screen; it opens the public widget).
