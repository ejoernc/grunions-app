# v3 component patterns (approved in Figma, not yet in code)

Source: the Regulars Design System library file (`UawfbpdpVhsGuLY9yUlVsg`), page **06 · Regulars**. Decisions: D-015 to D-019 in `docs/decisions.md`.
When you build any of these in code, add it to `components.py` under the Figma component name, use palette tokens only, and measure it against the Figma frame (AGENTS.md, Matching Figma). If code and this file disagree, the Figma frame and `docs/decisions.md` win; flag the gap as NEEDS DECISION.

## Shape language (D-018)
- Buttons, segmented controls, chips, RSVP pills: full radius (pill).
- "Open the next layer" is a round 32px ↗ button (Icon/Arrow Up Right) on tiles, callouts and cards. Tap opens a sheet on Compact, a panel on Expanded, then the full page.
- Glass (`surface/glass` 82% + background blur 24, `border/glass` hairline) only for controls that float over a photo or color.
- Callouts have no left accent bar.

## Sport coin and member badge
- **Sport coin:** 24px circle, the team's chosen tone (D-017: each team picks its tone), 2-letter sport code as text (WP water polo, SW swim, OW open water). Ringed 2px in the page surface so stacked coins stay distinct. On a color fill, invert: ink coin with the code in the fill's tone.
- **Member badge:** the R mark in a lime coin = paid member. Accessible name "Paid member".

## Credential (personal chip)
One element instead of 4–6 chips. Depth: Inline → Expanded (in place or popover) → sheet → profile page.
- **Inline:** plain avatar (no ring) and one coin per sport ("+N" past two). **No Regulars member badge.**
- **Coin color = that sport's rolled-up status**, worst item wins (D-029):
  - **Red · Not cleared:** not paying (no current membership and no paid drop-in for this event), governing-body membership (USA Water Polo, USMS…) expired or missing, or waiver missing.
  - **Yellow · Attention:** only a governing-body membership (USA Water Polo or the sport's NGB insurance) expiring within 30 days. **Payment never goes yellow** — paying is green, not paying is red.
  - **Green · Cleared:** paying, membership current, waiver signed.
  - Unknown (grey): nothing on file yet.
  Status tones (`Sport dot` Tone=Cleared/Attention/Not cleared/Unknown) are used only inside a Credential; team tones everywhere else. The subtitle always says why in words ("Not cleared · waiver missing", "Drop-in · not paid", "expires in 12 days"); color never carries the meaning alone.
- **In list rows (who's going, people):** split it. Left = plain avatar (`Show sports` off); right = the status coins (`Show avatar` off). Identity left, credentials right; never coins between the avatar and the name.
- **Expanded:** name + role, Member pill, one row per sport: coin, "Sport · governing body", clearance spelled out in its status color ("Cleared · Aug 2027", "Expires in 12 days", "Not cleared"). In an event context, the event's sport row comes first. Meaning never relies on ring color alone.

## Attendance (who's coming)
- Solid avatars = Going. Dashed-outline avatars = Interested (tentative). Up to 3 faces per group, then the number: "12 going", "4 going · 9 interested", "12 / 14 going · 3 waitlist".
- Data: `lineup_rsvps.state` (going · interested · notgoing · waitlist), `lineup_events.capacity`. No schema change.
- Tap → **Who's going sheet**: tabs with counts (Scheduled: Going · Pass; Lineup: Interested · Going), rows = Credential (ring for this event's sport) + name + clearance or "Interested 2 days ago".

## RSVP on cards (D-019)
- Labels: scheduled events (practice, game, scrimmage) **✓ Going · ✕ Pass**; lineup events at the interest stage **✋ Interested · ✓ Going** (no Pass on lineup cards). "Pass" replaces "Not going"; accessible name "Pass, not going". When full, Going reads "Waitlist".
- Icons always shown: check, close, and a new raised-hand glyph (add `hand` to `ui._NAV3_GLYPHS`; Figma Icon/Hand `68:2`).
- Behavior:
  - Tap **Going** → the buttons are replaced by "✓ You're going" (no buttons). Undo only on the event page by tapping Going again.
  - Tap **Interested** or **Pass** → that pill stays highlighted, Going stays available. Tap the highlighted pill again → clears.
- Colors: on a tone card, unselected = ink 10% wash with ink text; selected = ink pill with the card's tone as text. On a photo card, unselected = glass; selected Going/Interested = lime with ink text; selected Pass = primary.

## Event card
- `Type` Scheduled | Lineup × `Banner` Tone | Image.
- Body is two groups: **Info** (title, time, venue; 4px apart) and **Response** (attendance, RSVP; 12px apart), with 12px (`gap/item`) between groups.
- **Tone banner:** event tone fill, ink text.
- **Image banner:** photo fills the card (cover). Every word sits on glass: sport chip and ↗ on glass pills, the rest on one glass panel inset 8 (radius md inside lg). On glass over a photo, **all text uses primary text color**: secondary grey measures 3.1:1 there; primary is ≥ 9.2:1 on any photo. Hierarchy comes from size and weight. Min height 400 so photo shows. The tone stays behind the photo as the loading color. Never put text directly on a photo.

## Event tile vs Stat tile (dashboards)
- **Stat tile:** one number. Caps label, numeral + unit, one caption, ↗. For attendance, dues.
- **Event tile:** the next event, a small event card. Reading order: sport + name → time → where/who.
  - Square (168): coin · ↗ / name (2 lines) / time / "Thu · 12 going". No RSVP: tap opens the event. Venue lives one tap deeper.
  - Wide (348): coin · name · ↗ / time / venue ↔ attendance / Going · Pass bar.
  - Content rules: the big number is the **time only** ("10:30"), never the day. The square's line is day · going count only.
- At most **one Brand (lime) tile per view** (D-017).

## Other new components
- **Week strip:** 7 pill days, 44 wide. Today = outline; selected = lime with ink. Dot = has events (team tone). Swipe = week; month label opens a month sheet.
- **Segment meter:** 5 segments, each filled independently. Always pair with a number ("3 of 5").
- **Metric:** caps label, then value + unit on one baseline.

## Text overflow (applies to all)
Components hug content between min/max widths. Labels: 1 line + ellipsis. Subtitles: 2 lines. Body and helper text wrap. Display numbers never clip, so keep them short by content rule, not by shrinking type.

## Surface ladder (applies everywhere)
Page = `surface/bg` → containers (cards, sheets, popovers, dialogs) = `surface/default` → items inside a container (rows, fields, segmented tracks, time boxes) = `surface/raised`. In light mode raised is a darker inset (#E6E2D9 on #FFFFFF), so the ladder still separates. Never put an item on a container of the same surface.

## Selection rule
Rows select with a **lime ring** (and a lime radio/checkbox/check). Pills and day cells select with a **lime fill** and ink text. Today = outline (`border/control`), never lime.

## Overlays and pickers (Figma page 07 · Overlays & pickers)
- **One shell, `Overlay`,** with a swappable Content: Date picker, Time picker, Select list (and later Confirm, Menu).
  - Compact = **Sheet**: full width, grabber, top radius xl, backdrop `overlay/backdrop`, drag down or tap backdrop to close.
  - Medium+ = **Popover**: 360 wide, radius lg, anchored under the field that opened it, no backdrop, Esc / click outside closes.
  - **Dialog** (360, centered, radius xl, backdrop) only for decisions that must be answered (Confirm), or date/time with no anchor.
- **Every picker** = Picker header (caps eyebrow + live value: "Thu, Dec 11", "7:30 PM", "2 selected") → content → Picker footer.
- **Picker footer:** Cancel (secondary) hugs its label, Done (primary) fills the rest; Done can read "Save · 2 selected". Single-choice lists hide Cancel.
- **Date picker:** View=Day (month label ▾ jumps to View=Month; prev/next icon buttons; 7×40 grid; legend Today / Has practice) and View=Month (year nav, 3×4 month chips, Part of month chips: All month (default) · Early · Mid · Late). Past days disabled only when creating an event. Never for birthdays: date of birth is three typed fields (MM · DD · YYYY), 18+ only.
- **Time picker:** View=List (15-min steps from start, duration as meta, "Custom time…" last) and View=Custom (hour/minute Time fields, AM/PM = Segmented control, any minute, "720p" typing on desktop, end before start = inline error).
- **Select list:** Single (radio rows, Done) or Multi (checkbox rows, Cancel + "Save · N selected"). More than 7 options: scroll + a search field under the header.
- Months and parts of month use the existing **Chip**; time/list rows use **Option row**. Don't add new pill or row components for pickers.

## Overlay system: bones → shells → bodies → recipes (supersedes "One shell, Overlay" above)
Structure lives in **bones**, look lives in **tokens**. Change a bone or a token and every sheet updates.
- **Bones** (private, `_` prefix): `_Handle` (bottom sheet grabber), `_Header` (Back · eyebrow/title/subtitle · Action · Close), `_Footer` (Secondary hugs · Primary fills · optional helper; Tone Default/Destructive), `_Row` (Leading slot · title/subtitle · meta · Trailing slot; Selected = lime ring), `_Check`.
- **Presets of bones:** Option row = `_Row` with radio/checkbox/check; Menu item; person rows = `_Row` with avatar or Credential leading.
- **Shells:** `Sheet` with Presentation = Bottom sheet (Compact, 390, grabber, backdrop) · Side panel (Medium 400 / Expanded 440, floating 12 from the right, full height, footer pinned, no backdrop, page stays usable) · Dialog (360, centered, backdrop, Confirm only). `Menu` = sheet on Compact, 256 popover at the ⋯ on Medium+. `Toast` = inverse pill, one line, optional Undo/Retry, 4 s.
- **Bodies** (no padding, fill the shell): Calendar (Schedule day · Form day · Month · Year), Time (List · Custom), Options (Single · Multi), Field (Single · Multi line), People, Payment, Document, Summary, Message.
- **Recipes** = shell + body + header/footer text, one component per real sheet (Going · Membership, Waiver, Pick date, Assign coaches, Notes, Cancel practice, Event details). The full code-to-recipe map is `overlay-map.md`.
- **Push, don't stack:** a field inside a shell pushes its picker into the same shell. Root view footer secondary = **Cancel** (closes); pushed view = **Back** (returns). No inline "← Back" links. A pushed view with no footer shows Back in the header.
- **Calendar:** Month ▾ and Year ▾ are separate controls (Year pages a decade). Schedule day shows practice dots + legend and disables past days; Form day has no dots, no legend, every day selectable (birthdays, deadlines).
- **Input:** `Lines=Multi` is the text area (min 112, grows to 6 lines then scrolls).
- **In code:** one `components.sheet(...)` renders the shell; the presentation is CSS by size class, not separate markup. Don't write a new `<dialog>` by hand.

## Icons are one color
- An icon is **one color, always the color of the label next to it** (destructive ✕ is the same tangerine as "Cancel event"; on lime it is ink like the text). Never two colors in one icon, never an icon a different color from its label.
- In code every glyph uses `stroke="currentColor"` / `fill="currentColor"` and inherits from its text; no named or hex colors inside an SVG.

## Navigation (Figma 08 · Navigation; Nav 3.0 from Regulars 2.0 — "the crest is the menu")
- **Crest** = where you are: a team (its picked tone + initials), Explore (compass), Me (your avatar), Visiting (team tone + dashed ring), Competition (rounded square: never a circle, so it can't read as a team). Tap → crest menu; long-press → last place.
- **Tabs follow the place:** Explore: Discover · Map · Chat. Me: Calendar (default) · Chat · Profile. Team member: Schedule · Lineup · Chat. Team staff (coach or admin): + Manage. Visiting: About · Schedule · Lineup · Join (no Chat). League or competition: Schedule · Standings · Chat · About. Chat sits in the same slot everywhere.
- **By size class:** Compact = floating glass Nav bar (crest + tabs, 24 above the safe area, content clearance = bar + 24). Medium = floating glass Nav rail (88 wide, inset 12, crest on top opens a popover; content starts at 112). Expanded/Large = Sidebar (264, switcher card with role caps + place name + ▾; staff get a Manage group: Overview · Activities · People · Club · Tools).
- **Active state:** lime pill (icon + label) / lime rail indicator / lime sidebar row. Manage active = tangerine. Icons take the label's color (on-color inside a filled indicator).
- **Crest menu** (Body / Places): Go to (Explore, Me) · Your teams with your role chip · Leagues (season play, "Week 4 of 8") and Competitions (tournaments, meets) as separate sections — only ones hosted on Regulars that you're registered and paid for; rounded-square crest; Playing / Registered chip · Saved · Log out — no "Find or join a team" (that's Explore); current place has the lime ring. Sheet on phones, popover on tablet, dropdown from the switcher on desktop.
- **Top bar:** Large on top-level pages (caps eyebrow = place, Display/M title, optional primary + for roles that can create; no border). Compact on every page below (‹ + the page you go back to, optional ⋯). Task for create/edit (✕ + task name + Save, disabled until valid).

## Sheet titles wrap
The `_Header` title wraps to as many lines as it needs; it never truncates (Eli caught "First time with the Grunio…").

## Keyboard only when asked (D-031)
No page, sheet or dialog opens the keyboard on its own. The keyboard appears only when the person taps a text field.
- Never `autofocus` a text input or textarea. A dialog's own `showModal()` focuses its first field, so every sheet is guarded globally (`grunionsNoAutoKeyboard` in `ui.py` blurs a text field that got focus on open and focuses the sheet panel instead). Don't remove it; don't work around it.
- No `.focus()` on a text field on page load, on sheet open, after a save or after a validation error. On an error, scroll to the field and show the message; the person taps to fix it.
- Allowed: focusing a field right after the person taps a control whose only job is to type there (Reply, Edit message, Add option, Customize title).
- In Figma, sheets are drawn with the keyboard closed; a keyboard-open frame only shows a field the person tapped.

## Actions are buttons, settings are switches
A Toggle is only for a setting that stays on or off (notifications, appearance). An action on a person or event — check in, mark paid, RSVP — is a button: Primary "Check in"; once done, the time and who did it, with Secondary "Undo". Never a switch.

## Same component, same treatment
- **List row leading icons** use **Slot/Icon** (32 circle, the Avatar placeholder fill, 20 icon), never a bare icon in the 48 slot: a bare icon scales up and its stroke thins. Icon rows line up with avatar rows.
Every repeated piece renders from its component with no local restyling, in Figma (`regulars-figma` "Check against the component") and in code (`components.py`: pass a variant argument; never add classes or inline styles on a page to restyle a component). When a pattern already exists in a core component, every other use copies that spec. **Stacks** (avatars in Attendance, coins in Credential): 24 circles, overlap 2 (gap −2), first on top, 2px ring in the color of the surface behind. In CSS that is one shared `.stack` rule (negative margin + `box-shadow: 0 0 0 2px var(--surface)`, set `--surface` on the card), never a per-component copy. Going = solid avatar; Interested = dashed (`Ring=Interested`).

## Profile sheet (Body / Person)
From Regulars 2.0 / Person profile; a sheet that becomes a right side panel on tablet/desktop. Identity: avatar, name, pronouns · sports, and **only the team in view** ("Grunions since 2023"). Message · Ask for a ride.
- Teammate / Outside team: no tabs — practices · this month · events, About + sport chips, **Teams & groups** (every team and group they're on), Going together, Drives to practice.
- Coaches and admins: tabs **About · Manage**, **Manage open by default**. Manage: (coaches) this practice's check-in (button, not switch); **Membership** — USA Water Polo row opens Recipe / USA Water Polo (Body / Form Form=USA Water Polo): membership number; tabs by role — **Athlete:** level (Bronze · Silver · Gold) + valid until; **Coach:** valid until + background check valid until; **Referee:** valid until + referee test passed date. **A blank date means none on file** (red). Opens on the person's role tab; SafeSport valid until (date picker; blank = no current training); legal first/last; **Legal sex** — options come from that governing body (USMS and USA Water Polo differ) and the answer is saved per membership (D-035); not gender, which is asked at sign-up. Other governing bodies (USMS…) use the same form layout with their own fields. Every date opens the Form-day date picker. Nothing to mark: status follows the dates (past = red, within 30 days = yellow, else green) and shows under each date; Liability waiver; Paying member (admins: Change). Season: attendance, trial, staff notes; admins: emergency contact. **Editing the member is not in the body:** admins get **Edit** in the sheet header (Ghost button beside ×, like Event details) → Menu: Edit details · Role · Merge duplicate · Remove from Grunions. Coaches get no Edit.
- **Paying member drawer** (admins, pushed from Change; Back · Save): Plan ▾, Status ▾, Valid from and Paid through (full-width date pickers, stacked), **No end date** checkbox (disables Paid through; stays paying until an admin ends it — `paid_through` empty), status line from Paid through (green while paid, red once past — never yellow), Notes (admins only), End membership (Destructive → Confirm). These are the code's `paidSheet` fields. Drop-ins are paid per event, not here.

## Event page (Figma A1 · Event page)
- **Order, every event:** Compact top bar (‹ Schedule / Lineup, ⋯) → hero (Event card with `Show RSVP` and `Show action` off — no ↗, you're already here) → **Your answer** → **Notes** (only when the event has notes; no empty state) → **Getting there** (List row: pin, "22 min drive · leave by 6:05 PM", opens directions) → **Tabs** → tab content. Edit, cancel and delete live in ⋯ (Menu). No numbers/stats strip.
- **Your answer:** Going · Pass (lineup: Interested · Going · Pass — the page offers Pass even though lineup cards don't). The chosen pill is lime; a line under it says how to undo: "You're going. Tap Going again to undo." This is the only place Going is undone.
- **Tabs:** practices: Segmented control Options=4 **Going · Coaches · Rides · Chat** (short labels so four fit at 390). Lineup events: Options=3 **Going · Rides · Chat** — no coaches on lineups for now (D-030). Tabs switch in place; the page doesn't navigate.
- **Who can do what (D-030):** only **coaches** check people in (Going's Check in button, the profile's Checked in toggle) and see coach tools; admins who aren't coaching don't. Only **admins** mark payment. **Members** see who's coaching and the head coach, nothing else from staff.
  - **Going:** everyone going, in full — no "See all", no row limit. List rows with the credential split (avatar left, coins right). Coaches get a Primary **Check in · N of M here** button at the top; nobody else does. Lineups list Going, then Interested.
  - **Coaches:** coaches see **Coach tools** first (Check in · Practice plan · Assign coaches), then everyone coaching (head coach labeled). Members see only who's coaching. Coach tools never sit above the tabs.
  - **Rides:** Ask for a ride is always available, even with no drivers; the sheet says "We'll email everyone going and the coaches." (D-032). Your ride (who's driving you, pickup time/place, Change) → Drivers with seats left (meta "2 of 3") → people Asking for a ride (drivers can Offer) → Ask for a ride · Offer seats.
  - **Chat:** the practice chat itself, in the tab. On top, the date selector: month ▾ (opens the month sheet) with ‹ › and a **Week strip** whose dots are practices; the selected day is the practice whose chat you're reading (today stays an outline). Then a caps day label, **Chat message** rows (Them: Avatar XS beside the top of the first bubble — never down by the reactions — name/time above, surface/raised bubble; Me: right-aligned lime bubble) and the **Chat composer** (pill field + Primary send).
- **Tablet/desktop (Medium+):** two columns under the Compact top bar, padding 24, gap 32. Left 400: event card, your answer, notes, getting there; it stays put. Right fills: the tabs and their content, scrolling on their own (Chat keeps the composer at the bottom of the column). Tablet uses the Nav rail, desktop the Sidebar. Tapping a person opens the Profile sheet as a side panel. From a schedule, a card opens Event details in the side panel first; "Open event" lands on this page.
