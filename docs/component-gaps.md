# Component gaps — what the live app has that the v3 library doesn't (Dec 5, 2026)

Compared: the live app (flows file `za2gIOHLfOZyYCWqp6rc4Z` — role captures + page 23 · App components) and `components.py` (83 functions) against the v3 library (`UawfbpdpVhsGuLY9yUlVsg`, pages 02–08). Rule: **every repeated piece is a library component named after its code function** (AGENTS.md). Build bones first, then components, then recipes. Eli likes how chat works today: rebuild it faithfully in v3, don't redesign it.

## Chat (live app — keep the behavior, rebuild in v3) · priority 1 — **built Dec 5** (Badge, Chat row, Top bar Type=Chat, Chat divider, Reaction chip, Chat message reactions + Seen by, _Reactions, Menu Show reactions, Recipe / Message actions · Mine/Theirs, Body / People Mode=Seen + Recipe / Seen by; screens in A5 · Chat). Also built Dec 6: Chat message Content=Photo, Chat composer (Empty/Typing/Reply/Edit/Poll attached/Locked), Poll card, Poll bar, Attach tile, Body / Attach, Recipes Add to chat (phone/desktop), Chat actions, Mute, New chat, Pick people, New channel, New request, Delete message, Delete channel, Who reacted; icons Camera, Image, Reply, Copy, Flag, Trash, Bell, Bell off, Pin top. Nav item Show badge, Recipes Message actions · Photo, Chat actions · DM, Edit channel, Assign request also built. Chat design is complete; code next.

| Missing | What it is in the live app | Code | Build as |
|---|---|---|---|
| **Chat list row** (channel) | crest/letter avatar in team tone · `#name` + member count badge · last message "Cora: Caps are in the bin…" · time · unread count dot | chat list (app.py) | List row preset: Leading = channel crest, Meta = time, Trailing = unread badge |
| **Unread badge** | lime count dot (on rows, and on the Chat nav item) | nav badge | New 04 component `Badge` (Count / Dot) — reused by Nav item |
| **Practice chat card** | lime card at the top of Chat: "PRACTICE CHAT · TUE · 7:00 · Water Polo · Preview Pool · 9 going · last message" | `checkin_hero`/practice chat | Event card preset (Tone, no RSVP) or new `Chat card` — decide after audit |
| **Chat header** | ‹ back · channel crest · `#everyone` · "11 people · Grunions Aquatics" · ⋯ | 2.0 / Chat header (Back=Yes/No) | 08 `Top bar` Type=Chat |
| **Day divider** | caps "THIS MORNING · 8:16 AM" centered | — | 06 `Chat divider` (Day / System event: "Practice moved to lanes 3–4 · by Marcus") |
| **Reactions** | emoji chips under a bubble "👍 1" | — | 06 `Reaction chip` + Chat message `Show reactions` |
| **Seen by** | "Seen by 6" under your last message → Seen by sheet | 2.0 / Sheet / Seen by | Chat message `Show seen` + Recipe / Seen by (Body / People list) |
| **Message actions** | sheet: emoji row (12) + Reply · Copy text · Report (theirs) / Edit · Seen by · Delete (mine); Photo variants | 2.0 / Sheet / Message actions, `chatActions`/`actSheet` | `Reaction picker` row + Menu → Recipe / Message actions (Theirs/Mine × Text/Photo) |
| **Reply quote bar / Edit bar** | above the composer when replying or editing | `quoteBar`/`editBar` (ui.py) | Chat composer `Mode=Reply/Edit` |
| **Photo message** | image bubble | — | Chat message `Content=Photo` |
| **Personal messages row** | "Personal messages · Opens your personal chat" | — | List row (icon leading) |
| **New chat / Channel / Pick people** sheets | start a DM or channel | 2.0 / Sheet / New chat, Channel | Recipes on Body / People + Body / Field |
| **Ask the club rows** | "Ask the Water Polo Coaches · Practices, gear, teams", "Your requests" | requests | List row + Recipe / New request |

## Bones & core (04–05) · priority 2

| Missing | Live / code | Note |
|---|---|---|
| `Badge` (count, dot) | nav unread, chat rows | used by Nav item and List row |
| `Search field` | 2.0 / Search field, `search_field` | Input variant or own component; used in People, Members, chat |
| `Checklist` + `Checklist step` | 2.0 / Checklist, `checklist`, `steps` | Finish setup is hand-assembled from List rows today → make it a component |
| `Table row` | 2.0 / Table row, `kv_rows` | Manage tables, usage |
| `Key–value rows` | `kv_rows`, `detail_group` | Event details, member status |
| `Notice` (inline banner) | `notice` | vs Callout — confirm it's a Callout tone, then delete |
| `Row menu` (popover on a row) | Audit / Row menu | Menu Presentation=Popover covers it — confirm |
| `Code block` | `code_block` (embed) | Body / Code exists; check it's the same |

## Cards & rows (06) · priority 3

| Missing | Live / code |
|---|---|
| `Event row` / `Event line` | 2.0 / Event row, `event_row`, `event_line` — schedule list, calendar, lineup lists (compact, date gutter) |
| `Pass card` | 2.0 / Pass card, `pass_card` — Me › Memberships, Manage › Plans |
| `Social card` | 2.0 / Social card, `social_card` |
| `Drive card` | 2.0 / Drive card, `drive_card` — Go now / leave-by (hand-built in A2 step 13) |
| `Direction step` | 2.0 / Direction step — Go now turn list |
| `Sport tile` | 2.0 / Sport tile — Me / sports |
| `Cover image` | 2.0 / Cover image, `sheetcover` — event cover upload |
| `Standings row` | 2.0 / Standings row — competitions |
| `Leadership group` | 2.0 / Leadership group, `group_card` — Manage › Leaders |
| `Membership chart` | 2.0 / Chart / Membership, `chart_switch` — Manage › Usage |
| `Poll card` + `Poll bar` | `poll_card`, `poll_bar` (Progress covers the bar) |
| `Manage tile` / `Hub tile` / `Stack tile` | `manage_tile`, `hub_tile`, `stack_tile` — Manage home grid |
| `Check-in hero` + `Check-in row` | `checkin_hero`, `checkin_row` — A7 |
| `QR card` | `qr_card` — Manage › QR |
| `Person status` / `Status list` | `person_status`, `status_list` — member status drawer (Credential Expanded may cover) |
| `Practice actions` | 2.0 / Practice actions, `practice_actions` |
| `Count chips` / `Choice chips` | `count_chips`, `choice_chips` — filters |
| `Week grid` | `week_grid` — Your week availability |

## Sheets (07) · priority 4

Week drawer (Home), Plan editor (practice plan), Membership plan (pass editor), Settings / Privacy, Member status, New request, Channel, New chat, Seen by, Message actions, Select sheet (Body / Options covers it — confirm).

## Map (07) · priority 5

Map pin, Map controls, Traffic legend, Map unavailable (`map_unavailable`) — Body / Map has only the canvas + one pin.

## Email (new page) · priority 6

Email / Header, Greeting, Field row, Details box, Button, Footer — 32 templates (page 15 of the flows file). Needed for D-032 ride asks and every notice.

## Order

Chat (as Eli likes it) → Badge, Search field, Checklist, Event row → the rest of 06 cards by the area being built (flows-map.md build order) → sheets → map → email. Each new component: name it after its code function, add it to `components.py`'s Figma mapping, run the component check and the icon contrast scan.
