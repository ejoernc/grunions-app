# Regulars decisions

The log of what Eli has decided. Agents build from this before anything they'd choose themselves.

**Where guidance comes from, in order**

1. What Eli asked for in the current chat
2. This file
3. Figma Regulars 2.0 (`X1hA7Tpq3qoRN9fKMPEw3R`): 00 Read me (Decided, Nov 11), 01 Foundations, 02 Components, the area page (03–11), 12–14 Workflows, 15 Map
4. `AGENTS.md` and `.cursor/skills/`
5. Existing components and code

If none of these answers a visual or behavior question, the agent doesn't invent an answer. It uses the closest existing pattern, adds the question under **Open** below, and tells Eli `NEEDS DECISION`.

**How an entry moves**

- An agent adds a question under **Open**: what's unclear, 1–3 options, its recommendation, and what's blocked.
- Eli answers (in chat or by editing here). The agent moves it to **Decided** with the date and Eli's words. Agents never move an item to Decided on their own.
- If a decision changes a design, Figma is updated to match, so Figma and this file never disagree.

---

## Open — needs Eli


### Q-001 · Short question
- **Context:** feature / screen, and what's unclear
- **Options:** A) … B) … C) …
- **Recommendation:** … because …
- **Blocks:** what can't ship until this is answered
- **Raised:** YYYY-MM-DD by <agent>
-->

---

## Decided
### D-037 · Insurance is asked per sport, at the first Going; the schedule doesn't ask (Dec 6)

Insurance belongs to the sport's governing body (`programs.governing_body`): USA Water Polo for water polo, USMS for swimming, none for some programs. So the schedule never asks for a USAWP number.
- **Removed from Schedule:** the NOT CLEARED YET banner and the USAWP card (number field and trial link).
- **Where it happens:** the first time someone taps Going on an event in a sport whose body requires insurance, First Going step 1 asks for that body's number and legal sex (options per body, D-035), with No number yet and the free trial where the body allows it (D-036). A sport with no body skips step 1.
- **Finish setup** keeps Teams · Account · Your week · Notifications. The separate Notifications callout (`push_card`) goes; the checklist step opens the permission prompt.
- **Status:** coaches still see per-sport cleared / not cleared on the person and the credential coin (D-029). A member who is cleared for water polo but not swimming is asked again at their first swim Going.
- Code: drop `.clearbanner` and `rg_usawp_card` from `/home`; `push_card` off the schedule; First Going reads the event's program body. Additive only.


Decisions already recorded elsewhere still stand. Don't contradict them:

- Figma › 00 Read me › "DECIDED (Nov 11) — build to these" (waiver, manual insurance, payment links, trial, adults only, members-only chat, who creates events, location privacy, nav, official vs personal chats)
- `docs/regulars-2.0-flows.md` › "Decided (Nov 11)" and "Data that must survive"
- `AGENTS.md` (components, colors, icons, Matching Figma)

Added since:

### D-001 · Roles are per club, never global (Nov 2026)
People can belong to several clubs and be an admin of only one. Roles (Admin, Coach…) show per club, never as a global label under someone's name.

### D-002 · Navigation depth and back (Nov 2026)
Top-level areas may look different, but every drill-down page (2nd level and deeper) has the same back header. Back goes up one level to the parent view, never back through history into a deeper layer. A segmented control must never take you to a page that lacks that segmented control.

### D-003 · Manage structure (Nov 2026)
The main Manage page is the dashboard (charts and widget tiles). Activities, People, Club and Tools are areas opened from it, each with a back button to Manage. Tools' areas aren't designed yet.

### D-004 · Insurance and compliance (Nov 13, 2026)
No automatic USAWP lookup; admins check by hand via "Check insurance". There's no separate Compliance page, since compliance is covered per sport. Existing USAWP numbers are preserved so no one re-enters them. Members without one are asked only when they tap Going on a water polo practice. Membership data should allow other insurances (e.g. USMS) later. If a club's governing body isn't listed, admins can define one, or pick None or Self-insured.

### D-005 · Leadership and board chat (Nov 13, 2026)
Leadership is the Board plus leadership for each sport, each with defined roles and its own chat. Adding someone to leadership with a role puts them in that chat. If no board is defined, the board chat and member requests to the board are off.

### D-006 · Practice page (Nov 2026)
Participant, coach and admin views. Coaches and admins add coaches, assign the head coach, check in and add the practice plan right on the page. Editing the whole practice, cancel and delete live behind the ⋯ menu. The chat button is "Practice chat", with no dropdown.

### D-007 · Me / Profile (Nov 2026)
Lineup and Hosting live in the person's calendar, not as Profile tabs. Profile shows "Cleared sports" grouped by team (e.g. Grunions → sports), with no documents in that list.

### D-008 · Lineup and messaging (Nov 2026)
There's a Lineup event type for gauging interest before committing. Groups can block outside-group sign-up on Lineup events. Members can message individuals in groups they're in, ask the coaches, or ask the board. When the 2.0 branch merged, the main team chat became the "Everyone" chat.

### D-009 · Club documents (Nov 2026)
Clubs add a waiver, membership agreement or code of conduct by URL, PDF upload or pasted text. Members accept it at practice sign-up or when joining a team.

### D-010 · Location and texts (Nov 2026)
Each member's last location is stored for leave-by alerts and travel time. Sharing a trip by text from the member's phone is fine; the club itself doesn't send texts/SMS yet.

### D-011 · Membership sex (Nov 2026)
Store the sex on the member's governing-body membership profile, plus how they identify. Never ask what someone is legally. Both appear in the members CSV export.

### D-012 · Club email and data transfer (Nov 2026)
A club email page sends emails from a template builder and shows past emails. Google Sheet sync is removed from Data transfer.

### D-013 · Leagues and tournaments (Nov 15, 2026)
Next major feature. Any club can host; any sport with simple scoring. Build the structure first; payments come last.

### D-014 · Guardrails (Dec 5, 2026)
Agents follow this file, Figma and `AGENTS.md` instead of their own design taste. Hooks in `.cursor/hooks.json` enforce colors, protected files and data safety; `scripts/check_design.py` runs on every pull request. See `docs/guardrails.md`.

### D-015 · Design System v2 foundations (Dec 5, 2026)
Eli approved the v2 foundations in the **Regulars Design System** Figma library (`UawfbpdpVhsGuLY9yUlVsg`, page 01 · Foundations). From now on it's the source for tokens. The Regulars 2.0 file stays the reference for existing screens until the app file is rebuilt.
1. **Window size classes, not devices:** Compact < 600 · Medium 600–839 · Expanded 840–1199 · Large ≥ 1200. Navigation: bottom bar → rail (96) → sidebar (260). List-detail (list pane 360) from Expanded up. These replace the 768 / 1280 breakpoints.
2. **Two text weights:** Plus Jakarta Sans Medium (500) and Bold (700); Space Grotesk Bold (700). No SemiBold.
3. **16 text styles** on one ladder (12 · 14 · 16 · 18 · 20 · 24 · 32 · 40 · 56 · 80 · 120), line heights on the 4-pt grid. Display sizes step up one rung at Expanded and Large (phones get 80/56/40/32); 32 and below never change. Body is 16. Display text containers never clip descenders.
4. **Corners:** sm 8 · md 12 · lg 20 · xl 32 · full, nested (inner = outer − padding). Chips are pills.
5. **Spacing:** 4 · 8 · 12 · 16 · 24 · 32 · 48 · 64 · 96 only.
6. **Controls:** 32 / 40 / 48 heights with a 44 minimum hit area; chip 32, avatar 48, nav item 48.
7. **Accessibility:** every text token ≥ 4.5:1 and every icon/control border ≥ 3:1 on every surface, dark and light. Text on any colored fill is ink. Each tone has a `/text` variant (deeper shade in light mode) for colored text.
8. **Motion and layers:** 5 durations (0 · 150 · 250 · 400 · 700), 4 easings, 7 layers (0–60), one shadow (Overlay).
Visual direction: **Volt** (D-016).

### D-016 · Visual direction: Volt (Dec 5, 2026)
Eli compared three directions (Volt, Signal, Lane) and chose **Volt**: near-black and paper neutrals, acid lime `#C8FF3C` brand, Space Grotesk display over Plus Jakarta Sans text. Brand color lives in its own primitives (`color/brand/*`), so a future rebrand is a primitive change, not a redraw. Known overlap kept from 2.0: brand lime is also the Cleared status color, so status always pairs color with a label.

### D-017 · Credential and tile rules (Dec 5, 2026)
- **Team coins:** each team picks its own tone for its coin. The 2-letter sport code is text, so a coin never relies on color.
- **Clearance ring:** the ring on a person's credential shows clearance for the sport of the event in view only, never a roll-up across sports. With no event in view (Home, roster browse, search), there is no ring (`Status=None`); Eli: "A is fine for now" (was Q-001). Per-sport clearance is spelled out at the Expanded level.
- **Brand tile:** at most one Brand (lime) tile per view, so lime keeps its weight.

### D-018 · v3 shape language (Dec 5, 2026)
Eli approved the v3 push from his Cosmos board: pill (full-radius) buttons and segmented controls; a round 32px ↗ action as the "open the next layer" affordance on tiles, callouts and cards; and glass (background blur 24) for controls that float over imagery or color.

### D-019 · RSVP on the event card (Dec 5, 2026)
Eli wants answers surfaced on the card, not behind a tap into the event.
- **Labels:** Going · Pass on scheduled events (practice, game, scrimmage); Interested · Going on lineup event cards (no Pass on the card; Eli, Dec 5). "Pass" replaces "Not going" (shorter); its accessible name is "Pass, not going". "Waitlist" replaces Going when an event is full.
- **Icons, always shown:** Going ✓ (check), Pass ✕ (close), Interested ✋ raised hand ("put me in"). The hand is a new glyph: add `hand` to `ui._NAV3_GLYPHS` when this ships.
- **Data:** no schema change; writes `lineup_rsvps.state` (interested · going · notgoing · waitlist).
- **Answer behavior (Eli, Dec 5):** Tap **Going** → the buttons are replaced by "✓ You're going" (no buttons on the card); to undo, open the event and tap Going there to deselect. Tap **Interested** or **Pass** → that answer stays highlighted and **Going** stays available on the card; tapping the highlighted answer again clears it. Square tiles show the going count only (tap opens the event); wide tiles show Going · Pass.

### D-020 · Overlay system, surface ladder, selection rule (Dec 5, 2026)
Eli asked for a componentized overlay system ("bones") where content plugs into sheets and sheets become right-side panels on tablet and desktop. Claude made the calls as the designer, per Eli's direction:
- **Shells:** bottom sheet on phones; side panel on the right on tablet (400) and desktop (440), full height, page stays usable; centered dialog only for Confirm; ⋯ menus are a sheet on phones and a small popover at the button on bigger screens; toast for quiet confirmation.
- **Bones → shells → bodies → recipes.** Structure in private bones (`_Header`, `_Footer`, `_Row`, `_Handle`), look in tokens. Every real sheet is a recipe: shell + body + text. Map: `.cursor/skills/regulars-design-system/overlay-map.md`.
- **Push, don't stack.** One overlay at a time; pickers push into the same shell. Root view secondary = Cancel, pushed view = Back (Eli, Dec 5).
- **Calendar:** separate Month and Year controls; Schedule day (practice dots, legend, past disabled) vs Form day (no dots, everything selectable) — Eli, Dec 5.
- **Surface ladder:** page `surface/bg` → containers `surface/default` → items inside `surface/raised`.
- **Selection rule:** rows select with a lime ring; pills and day cells with a lime fill; today is an outline.

### D-021 · Going payment sheet (Dec 5, 2026)
Shown only to people not marked paid. Choices: **Become a member** ($45/mo, finish on Club Assistant) or **Drop-in** (the club's drop-in fee via its payment link). No "I've already registered" option: paid members never see the sheet. The pick is recorded; the board tracks payment. The primary button follows the choice. (Eli, Dec 5; supersedes "drop-in hidden for now".)

### D-022 · Sheet states and completed body blocks (Dec 5, 2026)
Every sheet can show Loading, Empty, Error, Success, Keyboard-open and Typed confirm (overlay-map.md). Built bodies: Form (picker fields push), Stepper row (wraps the one Stepper control), Upload, Place (club pools first, verified ✓), Map, Team color (graphite excluded), Code, Calendar Range (away dates) and Multi (skip dates). Coaches and head coach are one list. One Toast (05) and one Stepper control (04): duplicates removed.

### D-023 · Team colors (Dec 5, 2026)
Teams can pick any tone **except lime** (brand, Selected and Cleared) **and graphite** (Cancelled). Eli, Dec 5 (was Q-002).
Eli also approved a design-check rule flagging new hand-written `<dialog>` markup outside `components.py` (existing ~115 recorded as accepted debt). Pending: `scripts/check_design.py` and the baseline are protected files, so Eli applies that change.

### D-024 · Navigation v3 (Dec 5, 2026)
Rebuilt Nav 3.0 from Regulars 2.0 in the v3 library (page 08): crest + place tabs; floating glass bar on phones, floating rail on tablets, sidebar with switcher and a Manage group on desktop; crest menu; top bar Large / Compact / Task. Consolidation: 2.0's identical "Team · Coach" and "Team · Admin" bars are one "Team · Staff"; role differences live inside Manage. New icons: Info (About), Person (Profile).

### D-025 · Explore (Dec 5, 2026)
The place beyond your own teams (other clubs, open events, pickup sessions, the map — the Meetup-style network) is called **Explore**; its crest is a lime **compass** (new icon `compass`). Replaces "Everything" / `//` from Regulars 2.0. Tabs stay Discover · Map · Chat. Eli, Dec 5.

### D-026 · Competitions in the crest menu (Dec 5, 2026)
The crest menu lists **Leagues** and **Competitions** (tournaments, meets) as separate sections (Eli, Dec 5): ones hosted on Regulars that you're registered and paid for (Playing / Registered). Competitions not hosted on Regulars never appear. Competition crests are rounded squares. "Find or join a team" is removed from the crest menu (it lives in Explore); Saved stays. Eli, Dec 5. New icon: standings.

### D-027 · Event page (Dec 5, 2026)
The event page follows one order for every event (see v3-patterns "Event page"): hero (no ↗, no RSVP) → your answer → notes (only if present) → getting there → tabs Going · Coaches · Rides · Chat. No numbers strip. Going is undone only here: tap the selected Going again. Lineup pages offer Interested · Going · Pass. Going lists everyone going with a Check in button for coaches/admins; coach tools live in the Coaches tab; Chat shows the practice chat in the tab, with a Week strip date selector (dots = practices) to read another practice's chat. From a schedule, cards open Event details in the side panel before the full page.

### D-028 · Tapping a person (Dec 5, 2026)
Tapping anyone opens the Profile sheet (side panel on tablet/desktop) with the Regulars 2.0 Person profile content, by viewer: Teammate, Coach, Admin, Outside team. Message and Ask for a ride sit in the body (no footer). Coaches and admins get a "Coaches & admins only" block where they mark check-in for the event in view; admins also change payment and manage the member (role, details, merge, remove). Leading icons in rows use Slot/Icon (32). 2.0 shows the profile as a pushed screen; here it's a sheet, per Eli's request for overlays (Q-006).

### D-029 · Credential coins show rolled-up status (Dec 5, 2026)
In list rows the avatar has no ring and the Regulars member badge is gone. Each sport coin is colored by that sport's rolled-up status, worst item wins: red if not paying (no membership, no paid drop-in) or the governing-body membership (e.g. USA Water Polo) is expired or missing, or the waiver is missing; yellow only if the USA Water Polo / NGB insurance membership expires within 30 days (payment is never yellow: paid = green, not paid = red); green when all current. Replaces the D-017 avatar ring. The subtitle states the reason in words.

### D-030 · Roles on the event page (Dec 5, 2026)
Answers Q-005 and Q-006. Sheets (the profile included) become right side panels on tablet and desktop; the profile stays a sheet. Only admins mark payment (coaches see it read-only). Only coaches check people in: the Going tab's Check in button, the profile's Checked in toggle and the coach tools are for coaches, not admins who aren't coaching. Members only see who's coaching and the head coach. Lineup events have no coaches for now: tabs are Going · Rides · Chat. Coach lineup picking is parked.

### D-031 · Profile tabs, USA Water Polo entry, no surprise keyboard (Dec 5, 2026)
Coaches and admins see the profile as About · Manage, Manage first. USA Water Polo is entered as fields: number; Athlete · Coach · Referee tabs — athlete: level (Bronze/Silver/Gold) + valid until; coach: valid until + background check date; referee: valid until + referee test date; a blank date means none on file; SafeSport valid-until date; legal name; legal sex (as on the insurance; code: legal_gender / membership_sexes — gender identity is asked separately at sign-up). Status follows the dates, nobody marks it current. Code needs additive columns for coach/referee valid-until, referee test date, athlete level and SafeSport date where missing (background expiry already exists). The identity line shows only the team in view; About lists all teams and groups. Check-in is a button with Undo, never a switch. No page or sheet opens the keyboard unless the person taps a field (global guard in ui.py, test in test_redesign.py).

### D-032 · Asking for a ride (Dec 5, 2026)
Anyone going can ask for a ride, whether or not anyone has offered seats; the button is always there (Rides tab and the profile). An ask emails (and pushes) everyone going to that event plus all of its coaches, whether or not the coaches are going. Today the code only pushes drivers with open offers (`practice_rides`, action ask) — change the recipients and add email. Ride requests stay visible on the Rides tab until someone picks them up.

### D-033 · Me tabs (Dec 5, 2026)
Answers Q-003: the Me place has three tabs — Calendar · Chat · Profile.

### D-034 · Competition tabs (Dec 5, 2026)
Answers Q-004: a competition place has Schedule · Standings · Chat · About (nav bar, rail and sidebar).

### D-035 · Legal sex is per governing body (Dec 5, 2026)
Each insurance / governing body (USA Water Polo, USMS…) has its own legal-sex reporting options, and a person can answer differently for each. The options already come from each sport's settings (`clubadmin.sex_options(program)`, Club › Sports); the answer must be stored per governing-body membership, not as the single `members.legal_gender` (additive: a per-membership column/table; keep `legal_gender` as the fallback, migrate nothing destructively). The membership form is one layout per governing body with its own fields and roles. Gender identity stays separate, asked at sign-up.

### D-036 · First Going is three steps (Dec 5, 2026, revised)
The first time someone taps Going, one sheet walks three steps with a step bar (Segment meter, 3 segments): 1 · Your insurance — USA Water Polo # and legal sex (that body's options, D-035), once; A **No number yet** checkbox under the number disables the member # field; they can only start the free week (step 2 shows Free trial alone). **When the free week ends**, the next Going asks step 1 again without that checkbox (number required) and step 2 no longer offers Free trial. 2 · How are you coming? — the club's passes (Membership · Practice pass · Drop-in · Free trial, `passes.NEW_KINDS`). 3 · Sport waiver — only if the sport has its own: read, agree, typed name. Root step says Cancel, later steps Back. The final primary follows the pass (Go to Club Assistant · Buy pass · Pay drop-in · Start my free week). **The club waiver is not here — it's signed at team sign-up.** Later unpaid Goings still get the D-021 sheet. Sheet titles wrap; they never truncate.
