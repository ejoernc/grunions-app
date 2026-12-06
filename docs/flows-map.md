# Flows map — every screen, consolidated

Source of the screen list: **Figma `za2gIOHLfOZyYCWqp6rc4Z` (Regulars flows)**, pages 02–13 (roles) and 17–20 (competitions). Frames are named `role/area/NN-state`. They are captures of the app as coded today (pre-v3), so they tell us **what screens and states exist and who sees them**; the v3 library (`UawfbpdpVhsGuLY9yUlVsg`) and `docs/decisions.md` tell us **how they look now**. The Regulars 2.0 workflow pages (`X1hA7Tpq3qoRN9fKMPEw3R`, 12 Member / 13 Coach / 14 Admin) give the **journey order**.

~1,200 captures collapse to **~190 unique screens and sheets**. Most roles see the same screen; differences are states, not new screens.

## How we consolidate

- **One screen page per area, not per role.** A role is a *state* of a screen (a banner, a button, a tab), drawn as a variant beside the default.
- **Member states** (pending · uncleared · trial · expired · cleared) differ only by a gate/notice on Schedule, Practice and Lineup. One component state each, not five screens.
- **Staff states** (practice coach · coach · board · admin lite · admin · owner) differ by coach tools, Manage access and which sheets open. "Same as …" captures are already deduped in the file.
- **`*-open` frames are sheets/menus**, mapped to 07 recipes (see `.cursor/skills/regulars-design-system/overlay-map.md`). `crestmenu`, `mapsheet`, `createsheet` repeat on every area: they're the nav crest menu, the map sheet and the create sheet — one recipe each.
- **`*-forbidden` frames are refusals**: one Empty/Error state pattern, worded per area.
- Phone first (390), then tablet 1112 (rail) and desktop 1280 (sidebar); sheets become right side panels (D-030).

## Areas

| Page (v3) | Area (flows) | Unique screens & states | Roles that differ | Built |
|---|---|---|---|---|
| A1 · Event page | practice | detail, past, edit; coach: assigned (practice coach), hostedit, check-in entry | uncleared/expired/trial/pending: requirement gate on Going; coach: Start check-in, coach tools; admin: assign, cancel, delete, when, divisions, levels | **Partly** — member/coach/lineup, tabs, tablet/desktop. Missing: past event, member-state gates, edit screen |
| A1 sheets (07) | practice `*-open` | pqmore (⋯), pqcoaches, pqask, pqwhen, pqdivs, pqlevels, notes, plan, message, image, social, cancel, delete, assign, cfocus, sheet* (name, sport, date, time, venue, cover, coaches, division, levels, social…) | coach vs admin/owner | **Partly** — Notes, Cancel, Assign coaches, Event details, When & where in 07. Missing: message, image/cover, social, plan, divisions, levels, name, sport |
| A2 · Member flow | (2.0 workflow 12) | 15 steps, invite → profile | — | **Built** (journey). Re-point each step to its area page below |
| A3 · Schedule | schedule | home, list (upcoming), past, empty, drawer peek/half/full (map + sheet) | member states: gate/notice; none for staff | **Not yet** (A2 step 6 is the first-run home only) |
| A4 · Lineup | lineup | all, event, new (staff), email sheet, evmore, division/levels sheets | board/admin/owner create | **Partly** — lineup event in A1 |
| A5 · Chat | chat | see Inventory · Chat | coaches room for coaches/board/admin/owner | **Built** — 29 phone screens + desktop; open items listed under Inventory · Chat |
| A6 · Me | calendar, profile | calendar upcoming, availability; profile me, settings, notifications, privacy, appearance; sheets edit, delete, photo, selfmenu; theme toast | none | **Partly** — A2 step 15 (profile) |
| A7 · Check-in | checkin | today, going (board/admin/owner), check-in sheet, calendar popover | practice coach refused | **Not yet** (rule: only coaches check in, D-030) |
| A8 · Create | create | event, create sheet, focus sheet, set notes/reg/social/vol, sheets coaches/days/division/ends/freq/lead/levels/skips, date, time | coach+ | **Not yet** (several bodies exist in 07) |
| A9 · Manage | manage | home, activities, people, member, coaches, admins, leaders, permissions, plans (passes), documents (+read/edit/publish), waiver, email, reminders, requests, expiring, participants, venues, sports, usage, transfer, widget, QR; sheets color, embed, import, msg, opens, paidnew, passnew, status, tabs | coach & admin lite: activities + home only; board/admin/owner: all; paidnew admin/owner only | **Partly** — profile Manage tab, Paying member, USA Water Polo form, Change role |
| A10 · Access | sign-in, sign-up, onboarding, refusal, errors, rsvp | splash, sign-in form, gate redirect, unknown-sent, landed-home; sign-up empty/filled/error/created; onboarding week; refusals (manage, people, checkin); 404; not-going saved | guest vs signed-in | **Partly** — A2 steps 1–6 |
| A11 · Competitions | setup, workspace, join, public, embed | setup basics/sports/competition/registration/review (+empty/filled/error/date); workspace overview, schedule (planner, slate, select, time), teams/roster, results/standings, pricing, settings, sports; join open/closed/registered; public page; embed widget/register | organizer vs org host vs participant vs signed out | **Not yet** (nav place + crest only) |

## What A1 and A2 need from the flows (audit, Dec 5)

**A1 · Event page**
1. **Member-state gate on Going** — uncleared/expired/pending/trial captures show "Requires USA Water Polo…" under the answer. v3: a Callout on the event page for any member who isn't cleared, opening First Going step 1 (D-036). One state, not four screens.
2. **Past event** (`practice/past-ready`, all roles) — no answer, no getting there; attendance becomes "N went", chat read-only.
3. **Coach entry to check-in** (`Start check-in`) — matches our Going-tab Check in button; route it to A7.
4. **Edit screen** (`practice/edit-ready`, coach+) and its sheets (name, sport, date, time, venue, cover, coaches, division, levels, social, notes, plan, message, image) — the 07 bodies cover date/time/place/notes/coaches; missing image/cover, social, plan, message, division, levels, name, sport → reuse Field / Options / Upload bodies, no new markup.
5. Today's capture still shows the **Numbers strip** (05 going · 02 coaches · 01 checked in) — removed by Eli in v3 (D-027); the code must drop it.

**A2 · Member flow**
1. Step 6 home is the **first-run** state of `schedule/home-ready`; build the normal state (A3) and point step 6 to it.
2. Step 15 profile → `profile/me-ready`; settings, notifications, privacy, appearance are separate screens in the flows (A6).
3. Step 14 practice chat → `chat/team-ready`; the chat list (`chat/list-ready`) is missing.
4. Join steps 1–3 ↔ `sign-up/*` and `onboarding/week-ready`; add the **club waiver at team sign-up** (Eli, Dec 5).
5. `rsvp/not-going-saved` → Pass saved state (toast) is missing.

## Build order

1. A3 Schedule (every member lands here) → 2. A1 gaps (gate, past, edit) → 3. A6 Me → 4. A5 Chat → 5. A4 Lineup → 6. A7 Check-in → 7. A8 Create → 8. A9 Manage → 9. A10 Access → 10. A11 Competitions.
For each: list its screens from this map, pull the capture to see what the code shows, rebuild from v3 components and existing 07 recipes, add role/member states as variants, then phone → tablet → desktop, audit, and update this table.

## Inventory · Chat (area audit, Dec 6)

Sources: `/chat` (app.py 3786), `T["chat"]`, `T["poll_*"]`, `T["chat_polls"]` (ui.py), `team_chat_html`, `personal_chat_html`, `practice_picker_html`, `practice_switcher`, `_thread_bar` + `_actions_bundle`, `requests_list_html`, `_request_*`, `pickPeople` / `newChat` / `channelSheet` (app.py 3264–3337), `/chat/channels`, `/chat/info`, `/chat/person`, `components.poll_card` / `poll_bar`; flows captures `*/chat/*`; 2.0 page 23.

| Feature | Lives in | Who | States | v3 | Built |
|---|---|---|---|---|---|
| Chat list: Personal messages row, Practice chat, team channels (#everyone + channels, Following / Leave), Past practices · N, Ask the club, Your requests | `team_chat_html`, `/chat?view=list` | all | unread, muted, pinned, no practice chat | Chat row, List row, Event tile, Badge | ✓ (no muted/pinned/past) |
| Personal (Me › Chat): Direct list, Board room (board only), "No direct messages yet" | `personal_chat_html` | all; board room = board | empty | Chat row | ✓ (A5 23) |
| + New chat sheet: New message · New group · New channel (staff) | `newChat` | all; channel = staff | — | Recipe / New chat (Menu) | ✓ Recipe / New chat (A5 20) |
| Pick people: search, Recent, Next · N, group name | `pickPeople` | all | empty search | Body / People Pick + Input | ✓ Recipe / Pick people (A5 21) |
| New channel: name, everyone/by sport/by role/pick people, who can post, members can leave, auto-add/remove | `channelSheet`, `/chat/channels` | coaches & admins | — | Recipe / New channel (Body / Form) | ✓ Recipe / New channel (A5 22) |
| Channels page: Create channel, list, "#everyone is always here" | `/chat/channels` | staff | — | screen | ✗ |
| Chat header + ⋯ chat actions: Channel info, Edit channel, Mute (1 h / 8 h / until tomorrow / until I turn it on), Pin to top, Mark as read, Polls, Leave, Delete channel (typed name), DM: View profile, Block, Delete chat | `_thread_bar`, `_actions_bundle` | by channel type & role | muted | Top bar Type=Chat + Recipe / Chat actions, Mute, Delete channel | ✓ Top bar Chat, Recipe / Chat actions, Mute, Delete channel (A5 18–19) |
| Practice chat switcher: Tonight · date, Up next, Earlier, Jump/Back to tonight, Cancelled, search | `practice_switcher`, `practice_picker_html` | all | cancelled, read-only after it ends | Week strip (A1/A2) + Practice chats screen | partial |
| Messages: day divider, system line, theirs/mine, reactions, seen by | `T["chat"]` | all | — | Chat message, Chat divider | ✓ |
| Photo message (up to 10, JPG/PNG/HEIC), save photo | `T["chat"]` | all | — | Chat message Content=Photo | ✓ Chat message Content=Photo (A5 9) |
| Load earlier messages | `#earlier` | all | — | Button Ghost | ✗ |
| Read-only: "this practice ended" | `chat_locked` | all | locked | Chat composer State=Locked | ✓ Chat composer State=Locked (A5 10) |
| Composer: + attach (empty) ↔ Send (typing) | `#attach` | all | empty, typing, locked | Chat composer State | ✓ Chat composer Empty/Typing (A5 6) |
| Reply bar (quote who + text, ✕) | `#quoteBar` | all | — | Chat composer State=Reply | ✓ State=Reply (A5 7) |
| Edit bar ("Editing", ✕) | `#editBar` | own msgs | — | Chat composer State=Edit | ✓ State=Edit (A5 8) |
| Attach sheet (phone): "Add to chat · A photo or a poll": Take photo, Choose photos, Poll, Cancel | `#attachSheet` | all; Poll if `polls_enabled` | — | Attach tile + Recipe / Add to chat | ✓ Recipe / Add to chat (A5 11) |
| Attach (desktop): drop zone "Drop an image here", Choose from computer, New poll, count | `#attachSheet` wide, `#dropveil` | all | dragging, n images | Recipe / Add to chat · Desktop | ✓ Recipe / Add to chat · Desktop (drop veil not drawn) |
| Poll attached preview above composer (edit ✎ / remove ✕) | `#pollAttach` | author | — | Chat composer State=Poll attached + Poll card | ✓ State=Poll attached (A5 13) |
| Poll card in chat (kicker "POLL · N VOTED · ENDS …", title, lime bars + counts) | `poll_card` compact | all | open, closed, anonymous | Poll card | ✓ Poll card (A5 14) |
| Sticky poll bar: unanswered "NEW POLL · ENDS … · title · Vote"; answered: leader % + Results | `poll_bar`, `#pollSticky` | all | unanswered, answered | Poll bar | ✓ Poll bar (A5 14) |
| New poll: title, questions (single/multiple), options (add/remove), settings (anonymous, let people add options), ends (optional), Preview poll | `T["poll_new"]`, `/polls/new` | all where enabled | errors | screen | ✓ (A5 12) |
| Poll page: questions, choices, "Counts as your answer", Vote / Change vote, Results, End poll now, Edit poll | `T["poll_page"]`, `/polls/<id>` | all; end/edit = author/staff | voted, closed | screen | ✓ vote + results (A5 15–16) |
| Edit poll | `T["poll_edit"]` | author | — | screen | ✗ |
| Polls list: Open · Closed, empty "No polls yet. Start one from the + in the chat." | `T["chat_polls"]`, `/chat/polls` | all | empty | screen | ✓ (A5 17) |
| Message actions: reactions + more emoji, Reply, Copy text / Save photo, Report, Edit, Delete (confirm), Seen by | `#actSheet` | theirs / mine, text / photo | — | Recipe / Message actions | ✓ (photo variant ✗, delete confirm ✓ A5 29) |
| Who reacted | `#whoSheet` | all | — | Recipe / Who reacted (Body / People Seen) | ✓ Recipe / Who reacted (A5 28) |
| Seen by | `#seenSheet` | own msgs | — | Recipe / Seen by | ✓ |
| Requests: list (To coaches / To the board), New request sheet (to, which coaches, subject, message), thread head (status: waiting / replied / resolved), Resolve / Reopen / Assign | `requests_list_html`, `_request_*` | member asks; staff assign/resolve | open, resolved | screens + Recipe / New request | ✓ list, Ask the club, thread (A5 24–26); assign sheet ✗ |
| Coaches channel / board room | `ch=coaches`, `board` | coaches+/board; admin lite refused | forbidden | refusal pattern | ✓ refusal (A5 27), board room row (A5 23) |
| Icons: camera, image, reply, copy, flag, trash, bell, pin, mute | `_NAV3_GLYPHS` | — | — | 03 Icons | ✓ 9 icons in 03 + ui._NAV3_GLYPHS |


All chat rows built (Dec 6): also Load earlier (A5 2), Practice chats (30), Channels (31), Edit poll (32), photo actions (33), DM actions (34), Edit channel (35), Assign request (36), desktop drop veil, tablet, Nav item unread badge. Open: none in design; code still needs the v3 components (components.py) to match.

## Inventory · Schedule (area audit, Dec 6)

Sources: `/practices` and `/home` → `combined_view` (app.py 7064), `T["home"]` (ui.py: `schedule_feed` macro, week drawer, map, rides), `schedule_rows`, `schedule_home_rows`, `setup_card` (flows2.setup_steps), `push_card`, `components.event_card / event_row / social_card / checklist / callout_card / usawp_card / map_unavailable`, `rideAsk` / `rideOffer`; flows captures `*/schedule/*` (home, list, past, empty, drawer peek/half/full) all roles.

| Feature | Lives in | Who | States | v3 | Built |
|---|---|---|---|---|---|
| Map behind the week (pins, legend, pin chip, controls) | `map_boot`, `r2_legend`, `.mappinchip`, `.mapcontrols` | all | no pins → Map unavailable | Map canvas, Map pin, Map controls, Legend | ✗ |
| Map unavailable ("We can’t show the map right now. Your week is below…") | `components.map_unavailable` | all | — | Map canvas State=Unavailable | ✗ |
| Drive chip: Show my drive time → "22 min · leave by 6:05 · updated 2m" | `.drivechip`, `drive_*` | going to next practice | off, saved, stale | Drive chip | ✗ |
| Week drawer over the map: half / full (no peek: half is the floor, code 04.01); ≥768 a floating right panel | `.weekdrawer`, `metrics()` | all | half, full, panel | Week drawer (Half, Full, Panel) | ✓ library |
| + New event (top right) | `rg_plus('/events/new')` | `can_host_practice()` | — | Icon button Primary | ✗ |
| ~~Not cleared banner + USAWP card~~ | removed by D-037 | — | insurance asked per sport at first Going | — | n/a |
| Finish setup (Teams · Account · Your week · Notifications, n of 4) | `setup_card()` | new sign-ups, first 2 weeks | done, dismissed | Checklist (component) | hand-built in A2 → make component |
| ~~Notifications callout~~ | removed by D-037; Finish setup step opens the prompt | — | — | Checklist | n/a |
| Notices / announcement card ("ELI · Bring both caps…") | `notices`, `ann`, `.anncard` | all | — | Announcement card | ✗ |
| This week / Next week / Week of …, See all › | `.weekhead` | all | next week fallback | Section header | ✗ |
| Day group: date gutter (TUE 24) + sessions | `schedule_feed` | all | today, cancelled | Day group (Date gutter) | ✗ |
| Featured next session (big card with RSVP) | `ns.featured` | all | going, pass, cancelled | Event card ✓ | ✓ component |
| Other sessions (compact: sport, title, 7:00 PM · venue, N GOING, ›) | `components.event_row` | all | cancelled, past | Event row | ✗ |
| Before/after socials (condensed row: icon · when · place · going · Join; joined: who’s there, Directions) | `components.social_card` | all | condensed, joined | Social card | ✗ |
| Drive card (YOUR DRIVE · 22 MIN · Leave by, traffic tone) at the top of the week when going | `r2_drive_card`, `show_drive` | going to next practice, coffee window | clear, slow, jammed | Drive card | ✓ library (missed in first pass) |
| Ride buttons when going today (Need a ride? · Offer a ride) | `.ridebtns`, `rideAsk`/`rideOffer` | going today | — | Buttons + Recipe / Ask for a ride, Offer a ride ✓ | partial |
| View full schedule › | `.fullsched` | all | — | Button Ghost | ✗ |
| List: My week › Schedule., Upcoming · Past · All, month headers, day groups, socials | `?view=list&when=` | all | upcoming, past (N WENT), all, empty | Segmented ✓, Event row, Day group | ✗ |
| Empty: "Nothing coming up." (+ suggest one / ask) | `rg_empty` | all | can host vs not | Empty state ✓ | ✗ screen |
| Tablet/desktop: map left, week on the right (side panel) | — | all | — | layout | ✗ |

Schedule components built in the library (Dec 6, unpublished): Event row (8 types), Social card (Condensed, Joined), Checklist item + Checklist, Announcement. Reused: Date tile (day gutter), Section header (This week · See all), Callout (not cleared), Empty state, Segmented control. Added variants: Button and Button/Compact Style=On tone, Attendance Surface=Tone. Map & week section built: Map pin (Practice, Social, Teammate, You), Map legend, Map controls, Drive chip (Ask, Time), Map unavailable, Map canvas (Pins, Unavailable), Week drawer (Peek, Half, Full). Q-007 decided as D-037: insurance per sport at first Going; schedule has one setup checklist.
