# Flows map

## Inventory · Manage (Dec 6, 2026)

Top bar rule for Regulars · App screens (Dec 8): the compact bar names the page itself (‹ Staff), with no large heading in the body; `page(..., bar_self=True)`, ⋯ menus via `bar_action=components.more_button(...)` and `components.menu(...)`.

Source of truth: routes in `app.py`, templates in `ui.py`, `clubemail.py`, `publicfeed.py`. Built? = a v3 screen exists in Regulars · App A9 (Admin row; Board and Owner get linked copies; Admin lite and coaches per D-025).

| Feature | Lives in code | Who | States | Built? |
|---|---|---|---|---|
| Manage dashboard, areas | `/manage` (`manage_hub_html`), `/manage/area/<area>` | Admin, Board, Owner (Admin lite: no People, no pricing); coaches: Activities + Check-in | — | Yes · code ✅ Dec 8 (hub measures the frame: bar 78, search 82, callout 182, tiles 286, 168 squares; Stat tile is a new component; charts Q-043; areas are List rows with a meta) |
| Search | `/manage/search` | same | results, empty | Yes (Admin, Board, Owner; empty state not drawn) |
| Activities · Schedule, Requests, Request detail, Weekly schedule (sport, day) | `/manage/schedule` (`manage_schedule_html`), `/manage/requests[/<id>]`, `/manage/usual-schedule[/<slug>[/day]]` | coaches, Admin lite, Board, Admin, Owner | pending, approved, declined; day add, edit, remove | code ✅ Dec 8 (Schedule is the next four weeks as Event rows; request detail leads with the Event card; a weekday that shared a slot moves to its own; Show on the website toggle kept) |
| People list, filters, person | `/members` (`people_html`), person sheet `/chat/person/<id>?sheet=1` | Admin, Board, Owner | default, filtered, filter sheet | Yes · code ✅ Dec 8 (People area opens the list; v2 page at `?old=1`; Export these N) |
| Approvals queue | `/approvals` (`can_host_practice`) | Admin, Board, Owner, Admin lite, active coaches | list, event, empty | Yes (list + event; empty state not drawn) |
| Email home (templates, drafts, scheduled, sent) | `/manage/email`, `T["email_home"]` | Admin, Board, Owner, Admin lite | empty, drafts, sent | Yes (list) |
| Email builder (To, Subject, blocks, Preview, Send…) | `/manage/email/<id>`, `T["email_builder"]` | same | draft | Yes (To first, no header Save, draft note, Delete draft) |
| Template sheet | `templateSheet` | same | — | Yes |
| Add block sheet (Header, Text, Practice, Image, Button, Footer) | `addBlock` | same | — | Yes |
| Block editors: Header (kicker, big text, headline, color), Text, Practice (pick a practice), Image (alt, link), Button (label, link); Move up/down, Remove | block sheets | same | — | Yes |
| Preview (Send test to me, Schedule, Send) | `/manage/email/<id>/preview` | same | — | Yes |
| Send confirm | `sendSheet` | same | — | Yes |
| Schedule (when, Pacific) | `scheduleSheet` | same | — | Yes |
| Report (Duplicate, Didn't open, Bounced) | `/manage/email/<id>/report` | same | sent, sheets | Yes |
| Unsubscribe page | `T["email_unsub"]` | anyone with the link | done | Yes (A10 Guest) |
| Website widget (message, weekly, accent, embed code, platform steps, share link) | `/manage/widget` | Admin, Board, Owner (`admin_required`; not Admin lite) | — | Yes (main screen + sheets Message · Tabs · Opens on · Color · Embed) |
| Public widget preview | `/widget` | visitors | schedule, empty | No |
| Public team page (D-030 “Use Regulars for our website”) | new | visitors | — | Yes (A10 Guest › Team page · about / schedule) |
| Club: Sports, Sport, divisions, requirements | `/manage/club/programs…` (`sports_list_html`, `sport_hub_html`) | Admin, Board, Owner | on, Off section, Not on yet | Yes · code ✅ Dec 8 (sports that are on, then Off; Add sport in the ⋯ menu; v2 at `?classic=1`; Sex on a membership is a row that opens a sheet, D-067) |
| Club: per-sport rules, usual schedule day | `…/rules`, `…/schedule` | same | — | Yes (Requirement · edit, Weekly schedule · day) |
| Club: venues, documents, staff, permissions, reminders | `/manage/club/…` (`club_venues`, `club_documents`, `staff_html`, `club_reminders`) | same | reminders off/on, Send now when on with a practice today | Yes · code ✅ Dec 8 (Venues: Add venue in ⋯; Documents: Add a document sheet; Staff: Board + each sport with Coaches, callout links to Permissions; Reminders: each control saves itself, The evening before at 7 PM added (D-067); v2 at `?classic=1`; permissions not rebuilt yet) |
| Club: leadership (board, per sport), coach pages | `/manage/club/leadership`, `/leaders`, `/coaches/<slug>` | same | — | Partly (merged into Club · Staff; public coach pages not drawn) |
| Club: compliance requirements list and editor | `/manage/club/compliance`, `/requirements` | same | — | Partly (per-sport editor; club-wide definition editor not drawn) |
| Club: integrations | `/manage/club/integrations` | same | — | No |
| Pricing: plans, fee, drop-in, pack, trial, approval, hidden | `/manage/club/plans` (`pricing_list_html`, `plan_editor_html`, `save_plan_v3`), `/manage/club/plans/<id>/questions/<qid>`, `/manage/club/plans/tracking`; data `pricing.py` | Admin, Board, Owner (never Admin lite) | empty, plans, each type, approval, hidden, question | Yes · code ✅ Dec 8 (editor is a full page on phones per the spec; Sports is a chip set; Track charges under the list and a Charges row to People › Owes, D-065; old detail at `?detail=1`) |
| Pricing: payment providers (temporary Club Assistant link) | `/manage/pricing/providers` | same | — | Yes (Stripe off · coming later) |
| Tools: QR, transfer, usage, weather | `/manage/tools/…` | Admin, Board, Owner, Admin lite | — | Yes |
| Tools: import members | `/import` | same | upload, done | Yes (upload + result on Data transfer) |
| Tools: export (CSV, Google Sheet, all.zip) | `/export…` | same | — | Yes |
| Tools: email test | `/admin/email-test` | Admin | — | No |

## Inventory · Event page (A1 practice, Dec 18, 2026)

Before the rebuild to Regulars · Main › A1 · Event page (368:15246 … 365:16433, D-160): every feature of `T["practice"]` (view mode) and `practice_page`, where it lives now.

| Feature (before) | Who | Now | Built? |
|---|---|---|---|
| Map or cover image above the card (`event_hero`) | everyone | Cover image: the event card's Banner=Image. Map: removed (not in A1); Getting there opens Leave by | yes · map removed |
| Event card with faces and "N going" | everyone | Card without attendance; "N going" on Who's going | yes |
| Going · Pass pills + "Tap Going again to undo" | members | Going · Pass on the card until you answer (368:15246); then You're going / You passed · Change your RSVP → Your answer sheet (367:15497). Clearing an answer back to none is gone (switch Going ↔ Pass) | yes |
| Cancelled · You went · This practice is over notices | everyone | kept under the card | yes |
| Weather callout | everyone | kept under the card (not in A1) | yes |
| First-time gate hint, insurance sheet | members | kept under the answer | yes |
| Notes | everyone | Overview › Practice details › Notes | yes |
| Skill levels card (with descriptions) | everyone | Practice details › Skill level (names; descriptions dropped), Division added | yes |
| Getting there (leave-by estimate) | everyone | Overview row, compass | yes |
| Before / after social cards | everyone | Overview, after Getting there (not in A1) | yes |
| Info › check-in two sections, slide-up, search (PR 310) | can_check_in | Manage practice › Check in (`?view=checkin`) | yes |
| Info › Checked in / Going names (members) | members | People › Checked in · N / Going · N, or N going | yes |
| Info › Details: Skill level · Division · Cover image sheets | editors | Manage practice › Practice settings (Edit practice) | yes · quick sheets no longer opened |
| Coaches › Check in row (to /admin) | hosts | Manage practice › Check in | yes |
| Coaches › Practice plan | hosts | Manage practice › Practice plan | yes |
| Coaches › Assign coaches (pqCoaches) | hosts | Manage practice › Coaches | yes |
| Coaches › N coaching list (+ focus group for hosts) | everyone | People › N coaching (name and role; focus group dropped) | yes |
| — | can_check_in | Manage practice › Eligibility (`?view=eligibility`, not drawn: People frame rows) | yes |
| Rides: your ride, drivers, asking, Ask / Offer | everyone | Rides tab, List rows with avatars (no leave/pickup time: not recorded) | yes |
| Chat tab: text messages + one-line input | everyone | Practice dates (Month · week strip) + the full Chat thread and composer (photos, polls, reactions, dictation) | yes |
| Chat › practice chats open /chat?c=practice:N | everyone | open /practices/N?tab=chat (Chat list, Practice chats list, Following) | yes |
| ⋯ menu, Ask an admin, cancel / delete dialogs | hosts | unchanged (Slice 5) | unchanged |
| Public view (no tabs) | visitors | unchanged | unchanged |
| Tablet, desktop, Lineup event page | — | not redrawn in A1; same markup, phone layout | not redrawn |

## Inventory · Access (A10, Dec 7, 2026)

Figma App A10 (`1:166`) › Guest row. Code: `/login`, `/join`, `T["login"]`, `T["join"]`, `T["auth_notices"]`, `components.auth_head` / `brand_mark` / `crest`. Tests: `test_access.py`.

| Screen (Figma) | Code | States | Built? |
|---|---|---|---|
| Sign in `58:2` | `/login` | Google (when configured), email, New here? row | ✅ measured: lockup 32, top bar 92, content 194 |
| Sign in · check your email `58:387` | `/login?sent=1` after POST | same words for known/unknown addresses; Resend · Use a different email | ✅ (wording keeps "If that email is on the team", Q-027) |
| Sign in · link expired `138:54343` | `/auth/<tok>` → notice | | ✅ text from the frame |
| Sign in · Google failed `138:54371` | Google callback → notice | | ✅ title from the frame |
| Sign in · email not found `138:54399` | Google: callback notice; email link: Check your email | | ◐ by design (Q-027) |
| Join · create account `58:568` | `/join` | values kept on error | ✅ measured: crest 32, top bar 112, fields 214 … 838, button 978, row 1050 |
| Join · under 18 `58:818` | POST `/join` | DOB error, nothing stored | ✅ |
| Unsubscribe / done `144:20562` | `/e/u/<token>` | | not re-measured here |
| Discover `58:1012` / Discover · competitions `74:7107` | `/discover` | all, Teams, Events, Competitions; signed in or out | ✅ measured (chips 82, sections 138); "Shared with your network" LATER; Explore nav not shown to guests; the Discover tab stays hidden in the nav (`SHOW_DISCOVER = False`, live setting) |
| Team page · about / schedule `58:1294` · `58:1576` (Visiting nav) | `/t/<slug>`, `/t/<slug>/schedule`, `/t/<slug>/lineup` | off (404) · on; schedule empty | ✅ Dec 11 (D-091): measured at 390 (eyebrow 12, title 30, content 82, gaps 24). Differences: cards show the day with the time and counts without initials (public pages never name athletes); board rows have no chevron (public coach pages not drawn); Lineup tab reuses the Schedule pattern (no frame) |
| Message the coaches / board (rows on About) · message sheet `241:48023` · thread `241:48196` · Make your account `241:48286` | `/t/<slug>/message?to=`, `/messages`, `/messages/<id>`, `/account/new`, `/a/<tok>` | signed out → Sign in (New here? → Make your account) · sent · answered · resolved | ✅ Dec 11 (D-093). Thread measured at 390: same marks as Chat (A5 · 26), within ±10 of the frame (top bar and nav offsets as Chat). No + in the composer (visitors can't attach); the reply's name shows without a role |
| Club side: visitor message in Requests · thread (A5 · 37 `241:48431`) | `/manage/visitor/<id>` | Who answers only (D-092) | ✅ Dec 11 |
| Pending onboarding 1–6 (linked from A2) | `/join` → `/setup/week` … | | ☐ not rebuilt here (Q-027) |
| Crest menu `81:81770` | `ui.TABS #crestMenu` | Competitions section added (Hosting · Registered) | ◐ Competitions rows only; Leagues and Saved sections not built |
| Start a team · 1 team · send for review `253:7157` · in review `253:7284` · Regulars admin `253:7565` · team to approve `253:7622` | `/start`, `/regulars`, `/regulars/teams/<id>` | form · in review · approved · declined | ✅ Dec 11 (D-097): Discover + opens it; approval by Regulars admins (REGULARS_ADMINS, else the bootstrap admins) creates the club and its owner. Steps 2–3 (import, invite) after approval are not built yet; the owner lands in the new club and adds people from Manage |

## Inventory · Chat (A5, Dec 7, 2026)

Figma App file page A5 · Chat (cleared member row `1:92`, 37 screens; the same set repeats per role). Code: `/chat` (app.py ~3786), `team_chat_html`, `T["chat"]` (ui.py, thread + composer JS), `chat_sheets`, `_actions_bundle`, `_request_dialog`, polls routes (`/polls/*`, `/chat/polls`).

| # | Screen (Figma) | Code | Who | v3 component / recipe | Built? |
|---|---|---|---|---|---|
| 1 | chat/list · Chat | `/chat?view=list` · `team_chat_html` | all | Top bar Large · Chat row · Event tile Wide · Slot/Icon row | ✅ Dec 7 |
| 2 | chat/team · #everyone | `/chat?c=team` · `T["chat"]` | all | Top bar Chat · message bubbles · composer | ✅ Dec 7 (Seen by under your last message) |
| 3 | Message actions · theirs | `#actSheet` (react, reply, copy, report) | all | Menu · Show reactions | ✅ Dec 7 |
| 4 | Message actions · mine | `#actSheet` (edit, delete) | all | Menu · Show reactions | ✅ Dec 7 |
| 5 / 5b | Seen by › Person | `#seenSheet` (`rg_sheet`, times from `chat_read_marks`) → `data-push` `/chat/person/<id>?sheet=1` (`components.person_sheet`) | all | Recipe / Seen by · Recipe / Person · Teammate | ✅ Dec 7 (About text and sport chips wait for an About field in Me › Profile; Ask for a ride waits for a ride ask outside a practice) |
| 6 | Typing | composer `.typing` (D-047) | all | Chat composer · Typing | ✅ Dec 7 (ChatGPT layout per D-047, not the 2.0 pill) |
| 7 | Reply | `#quoteBar` | all | Chat composer · Reply | ✅ Dec 7 |
| 8 | Edit | `#editBar` | all | Chat composer · Edit | ✅ Dec 7 |
| 9 | Photo messages | photo bubbles · `/api/messages` | all | Chat message · Content=Photo | ✅ Dec 7 (220×160, cover) |
| 10 | Read-only practice chat | `chat_locked` · `_thread_bar` for practice chats | all | Top bar · Chat + Chat composer · Locked | ✅ Dec 7 (the old yellow practice card and date picker are gone; switching practices is screen 30) |
| 11 | Add to chat (+) | `#attachSheet` (photo · poll) | all | Recipe / Add to chat | ✅ Dec 7 phone; Dec 8 desktop drop veil (`#dropveil`, Desktop · Drop a photo) |
| 12 / 32 | New poll · Edit poll | `T["poll_new"]` / `T["poll_edit"]` | all | Input · Option inputs · Toggle rows | ✅ Dec 7 (top bars show the parent per the Top bar rule; the frames show the page name and a ⋯ with nothing behind it. Edit keeps the Let people add options toggle the frame leaves out) |
| 13 | Poll attached | `#pollAttach` | all | Chat composer · Poll attached | ✅ Dec 7 |
| 14 | Poll in chat · not voted | `components.poll_card` · `poll_bar` | all | Poll card · Poll bar | ✅ Dec 7 (kicker ends as "ENDS FRI" within a week) |
| 15 / 16 | Poll page · vote / results | `T["poll_page"]` (`?change=1` reopens the choices) | all | Option rows · Poll card · Your poll | ✅ Dec 7 (Back goes to the poll's chat, D-049; tapping a results row opens Who voted, D-048) |
| 17 | Polls list | `/chat/polls` · `T["chat_polls"]` | all | Section header · Poll card · New poll | ✅ Dec 7 |
| 18 / 34 | Chat actions · DM actions | `data-kind` action sheet (`_actions_bundle`) | all | Menu · Sheet | ✅ Dec 7 (Leave channel is hidden where it can't be done, e.g. #everyone, though frame 18 draws it; Mark as read shows only from the Chat list) |
| 19 | Mute | `/chat/mute` (`#actMutes` pushed in the same sheet) | all | Recipe / Mute | ✅ Dec 7 |
| 20 / 21 | New chat · New group | `.chatplus` → `chat_sheets` | all | Recipe / New chat · Pick people | ✅ Dec 7 (New chat is a Menu · Sheet: New message · New group · New channel for coaches and admins; asking the club moved to Requests. The picker is pushed from it with Option rows, Avatar S, Back · Next · N, then an optional group name) |
| 22 / 35 | New channel · Edit channel | `_channel_sheet(d, current)` · POST `/chat/channels`; edit = sheet over `/chat?c=ch:<slug>&edit=1` (⋯ › Edit channel opens it in place) | admin, board, owner (coaches create) | Sheet · Input · Option row · Toggle row · `sheet_footer` | ✅ Dec 7 (By sport / By role / Pick people push their pick inside the sheet (D-052, library Recipe / New channel · By sport / By role / Pick people); Back restores, Done writes the pick into the row's subtitle) |
| 23 | Personal messages (Me › Chat) | `/inbox?place=me` · `_chat_title("direct")` | all | Top bar Large (YOU) · Chat rows | ✅ Dec 7 (ME eyebrow; Direct, then Board room for board members; Your teams shows only in Explore) |
| 24 | Your requests | `/chat?c=requests` · `requests_list_html` | members | Chat rows | ✅ Dec 7 (rows: subject, To/From · status, Today/date; search for coaches and the board) |
| 25 | Ask the club | `_request_dialog` | members | Recipe / New request | ✅ Dec 7 (To · Which coaches · Subject · Message; the topic list and the privacy footnote are gone, as drawn) |
| 26 / 36 | Request thread · Assign | `/chat?c=req:<id>` · `/chat/requests/<id>/assign` | all · staff | thread · Recipe / Assign request | ✅ Dec 7 (26: subject over To/From · status, Mark resolved for the person who asked. 36: Assign opens `_assign_sheet` — Search, Coaches then Board person rows with checkboxes, chosen first; several can pick it up (`club_requests.assignees`, additive). The frame's fourth row is a plain Member; only coaches, admins and board can be assigned, so the board shows as its own group) |
| D / T | Desktop · Chat · Tablet · Chat | every thread: `<aside class=chatpane>` = `team_chat_html(sheets=False)` beside it from 768 | all | Sidebar / Nav rail · list pane (340 tablet, `--pane-list` 360 from 1280) · thread with 24 side padding, composer 24 from the bottom | ✅ Dec 8 (the sidebar is 260 here vs 264 in Figma, and the tablet rail is flush 96 vs a floating 88 at 12: both belong to the nav area, so every column sits 4px left; the desktop frames still show the old composer, ours is the updated library one) |
| 27 | Coaches room · not for you | coach channel refusal | members | Empty / refusal | ✅ Dec 7 (403 with the Chat top bar and an Empty state; icon is the frame's calendar default) |
| 28 | Who reacted | `#whoSheet` (`rg_sheet`) · `/api/messages/<id>/reactors` (all emoji unless `?emoji=`) | all | Recipe / Who reacted | ✅ Dec 7 |
| 29 | Delete message | `#delConfirm` (`rg_confirm`) | sender, admin | Confirm dialog | ✅ Dec 7 |
| 30 | Practice chats | `/chat?view=practices` · `practice_picker_html` · `_session_row` | all | Top bar Compact · Input (search, `text_field(lead_icon=)`) · List row + Date tile | ✅ Dec 7 (bar reads ‹ Chat, the parent, like the poll pages; ⋯ left out: nothing for it to open yet; Lineup events you're Going to join Up next and Earlier) |
| 31 | Channels | `/chat/channels` · `channels_html` · `_channel_line` | coaches, admins | Top bar Compact (nav) · Chat row · Button primary (opens `#channelSheet`) | ✅ Dec 8 (D-053: second line = last message or poll, "You're a member" before the first; reached from the chat ⋯ › Channels; rows open the channel) |
| 33 | Photo actions | photo `#actSheet` (Save photo = `rg_menu_item` with the image icon) | all | Menu · Show reactions | ✅ Dec 7 |
| — | Left channels · Rejoin | `_rejoin_form` in list | all | Chat row + Rejoin | kept, restyled rows |
| — | Following a practice (not going) | `chat_follows` row + Leave | all | Chat row | kept, restyled rows |

## Inventory · Create (A8, Dec 8, 2026)

Figma App file page A8 · Create (`1:140`): Coach `1:145` (8 screens; Board, Admin lite, Admin, Owner are linked copies), Cleared member (A5 Ask the club, linked), Practice coach (A1 plan and notes, linked). Code: `/events/new` (`create_html`, `apply_create_extras`), Lineup lane `/events/new?lane=lineup` (A4), old form `?classic=1`.

| # | Screen (Figma) | Code | Who | v3 component / recipe | Built? |
|---|---|---|---|---|---|
| 1 | New event · 1 what | `create_html` step 1 | coaches, Admin lite, Board, Admin, Owner | Top bar Task · Option rows (Team schedule · Lineup event → A4) · Segmented control · Sport chips · Input · Text area · Button | ✅ Dec 8 (color dots after Sport, D-066) |
| 2 | New event · 2 when & where | step 2 | same | Segmented Exact dates · Recurring · Date / Day chips, Starts, Ends · Start · End · Location · Skip dates · Callout | ✅ Dec 8 (Month only stays a Lineup option; Verified address not shown) |
| 3 | New event · 3 coaches & details | step 3 · `apply_create_extras` | same | Section header Assign · rows · Details (Skill level chips, Division, Season, D-066) · Pricing option rows · Notify toggle · Publish | ✅ Dec 8 |
| 4 | New event · 3 custom price | step 3 reveal | same | Price · Memberships still cover it · Charged | ✅ Dec 8 (practices.price_mode/price_cents/members_covered/charge_on) |
| 5 | New event · assign coaches | `#assignSheet` inside the form | same | Sheet · People pick · Head coach | ✅ Dec 8 (head coach is a radio list under the people) |
| 6 | New event · when & where sheet | — | same | Sheet with Apply to (This · Following · All) | ✅ Dec 11 on the practice page: When & where sheet (A1 80:12415) with Apply to This event · Following · All on a series (time and venue go to the series and the dates after; a new date stays on this one); Skill level and Division sheets moved to the v3 Sheet. Native date/time text (not "Thu, Dec 11"); Venue has no place-search chevron |
| 7 | Manage series | `/practices/series/<id>` | Admin, Board, Owner | List rows · Edit dates · Cancel dates · Skipped | ✅ Dec 11 (`series_manage_html`) |
| 8 | Manage series · skip dates | `/practices/series/<id>` | same | Month calendar multi-pick | ✅ Dec 11 (`calendar_multi`) |

## Inventory · Check-in (A7, Dec 8, 2026)

Figma App file page A7 · Check-in (`1:129`): Coach `1:130` (6 screens), Board / Owner (linked copies of Admin), Admin lite (linked copies of Coach, no plan reviews), Admin `1:136` (8 screens). Code: `/admin` (`checkin_html`), `/expiring` (`expiring_html`), person sheet `/chat/person/<id>?sheet=1` (`person_manage_groups`), `/members/<id>/notes`.

| # | Screen (Figma) | Code | Who | v3 component / recipe | Built? |
|---|---|---|---|---|---|
| 1 | Check-in · going | `/admin` · `checkin_html` · `checkin_card` / `checkin_line` · POST `/admin` (check in, undo) | coaches, admins | Chips (Today · next session · Pick a date) · Metrics Going/Here/Pass · Segmented control · Input (Search) · List rows (`components.checkin_row`, new) | ✅ Dec 8 (measures 60/116/228/292/416, rows 72, gap 8; bar shows the parent page; event chips only when a day has more than one event, D-063) |
| 2 | Check-in · here | `/admin?filt=here` | coaches, admins | same, checked-in rows raised with a border/control edge, Undo | ✅ Dec 8 |
| 3 | Check-in · walk-in search | `/admin?q=` | coaches, admins | Input · List rows (Didn’t say Going · New · first visit) · Callout | ✅ Dec 8 (checking in marks them Going) |
| 4 | Check-in · person | `/chat/person/<id>?sheet=1&ck=&ev=` (data-push) · `components.person_sheet(manage=…)` | coaches, admins (admins: Edit, Change payment; emergency contact) | Recipe / Person · Admin: About · Manage tabs, event row (Check in / Undo, time · by whom), Membership, Season, Status pill (`components.status_pill`, new) | ✅ Dec 8 (Attendance counts all practices until seasons exist, D-061; staff notes and emergency contact are new columns, the contact entered in Edit profile (D-064); Edit opens the member page) |
| 5 | Check-in sheet (not in Figma) | `#ckSheet` | coaches, admins | Sheet · Option rows (Drop-in / Guest) · flag rows | ✅ kept from v2: flagged or non-member check-in, D-064 |
| 6 | Expiring | `/expiring?days=` · `expiring_html` | admins | Segmented 30/60/90 · List rows (item · days left, Check) · Callout | ✅ Dec 8 |
| 7 | Requirements | `/requirements` → club programs | admins | List rows · Add a rule form | ✅ Dec 11 in A9 (`/manage/club/programs/<slug>/requirements`) |
| 8 | Check-in · pending request | `checkin_html` (pending `plan_applications`) | coaches (plans coaches approve), Board/Admin/Owner | List row “Pending · plan · Review” → review | ✅ Dec 8 |
| 9 | Check-in · review request | `/plan-requests/<id>` (pushed) · Change plan `?change=1` | coaches (D-024), Board/Admin/Owner | Sheet: answers, Note, Change plan · Approve | ✅ Dec 8 (the note goes to the person as a direct message) |
| 10 | Staff notes (pushed) | `/members/<id>/notes` · `components.pushed_view` (new) | coaches, admins | Pushed view · Text area · Save | ✅ Dec 8 |

## Inventory · Me (A6, Dec 8, 2026)

Figma App file page A6 · Me (Cleared member row `1:115`, 13 screens; other rows are linked copies with role overrides: Profile/Settings say the role per club, Calendar marks Coaching; Pending/Uncleared/Trial/Expired change clearance lines). Code: `/calendar` (app.py ~1491, `when=upcoming|past|availability`), `flows2.AVAIL_WEEK`, `/availability*`, `/profile` (`T["profile"]`), `/settings` (`T["settings"]`), `/notifications`, `/privacy`, `/appearance` (`ui.APPEARANCE_PAGE`), `/rides/settings`, `/leave-by/settings`, `/profile/leave` (`/profile/delete` still answers for pages opened before Dec 14, 2026).

| # | Screen (Figma) | Code | Who | v3 component / recipe | Built? |
|---|---|---|---|---|---|
| 1 | Me · Calendar | `/calendar?week=&day=` · `me_calendar_html` · `_me_week_items` · `your_week_line` | all | Top bar Large (ME) · Week strip (`components.week_strip`, new) · Empty · Section header + Event rows · Your week (Section header Edit + List row) | ✅ Dec 8 (one week at a time; swipe the strip for the next/previous week, which replaces Upcoming/Past and the type filters; the Hosting filter is gone, hosted events stay on Lineup; every row says Going/Coaching/Interested — the frame leaves it off one Thursday row; Figma has no Your week empty line, so it reuses "Set the days you can usually play") |
| 2 | Me · Your week | `/calendar?when=availability` · `me_week_html` · POST `/availability/days`, `/availability/auto` | all | Top bar Compact · Section header · Chips (save as you tap) · Option row Checkbox · Section header + Add · List rows | ✅ Dec 8 (bar reads ‹ Calendar, the parent; time windows, How your teams fit and Max travel are no longer on this page — the routes stay; unpicking a day removes its windows) |
| 3 | Me · Away dates | `#awaySheet` · POST `/availability/away` (id edits in place, keeps the note) | all | Sheet · Body / Calendar · Range (`components.calendar_range`, new, with Month and Year views) · Cancel · Save | ✅ Dec 8 (editing: Remove takes the secondary button, D-056) |
| 4 | Me · Profile | `/profile` · `me_profile_html` · `profile_sports` · `_sport_requirement_rows` · POST action=usawp | all, role per club (`club_role_word`) | Top bar Large (ME) · Credential Expanded + Clearance line (new components) · List row · Metric row · Section headers · Sheets (sport requirements, USA Water Polo) | ✅ Dec 8 (coins use status tones per D-028, the frame shows team tones; only active sports, gray until asked; Member badge = an active club membership plan, D-055; This season from Sep 1 until Q-033; Finish setup (Pending row) not built yet); This season hidden until seasons exist, D-061 |
| 5 | Me · Edit profile | `/profile/edit` · `me_edit_profile_html` (saves via `/profile` identity / photo) | all | Top bar Compact (nav) · Avatar L + Change photo · Section headers · Inputs · selects · Save | ✅ Dec 8 (Change photo opens the device picker and saves; the old crop step is gone; In your words appears only for Self-describe) |
| 6 | Me · Settings | `/settings` · `me_settings_html` | all | List rows with values · Button secondary (Log out) · Button destructive | ✅ Dec 8 (Log out kept above Leave {group} and lands on Sign in, D-059; the club row opens the Schedule until a club page exists) |
| 7 | Settings · Notifications | `/notifications` · `me_notifications_html` · POST `a6` (practice_reminder, team_chat, lineup, expiry) | all | Option rows Checkbox (save as you tap) · Callout | ✅ Dec 8 (Practice reminders reads the club's real lead time, "About N hours before"; Push on this phone row kept for device permission) |
| 8 | Settings · Privacy | `/privacy` · `me_privacy_html` · POST `/privacy/location/forget` | all | Section headers · List row · Option rows Checkbox · Button secondary · Callout | ✅ Dec 8 (Profile visible to is read-only "Your teams"; the pronouns row has no subtitle when none are set) |
| 9 | Settings · Appearance | `/appearance` · `me_appearance_html` | all | Option rows Radio | ✅ Dec 8 |
| 10 | Settings · Rides | `/rides/settings` · `me_rides_html` · new column `ride_ask` | all | Option row · Inputs · Option row | ✅ Dec 8 (Women & non-binary only row stays for eligible members) |
| 11 | Settings · Leave-by | `/settings/leave-by` · `me_leave_by_html` · POST `/leave-by/settings` `a6` | all | Option row · Input (select) | ✅ Dec 8 (matches Figma after D-060 removed Usually leave from and Drive / Transit) |
| 12 | Settings · Leave {group} | `#leaveGroup` (`components.confirm`) · POST `/profile/leave` | all | Dialog · Stay · Leave {group} | ⚠️ Dec 14: code says Leave {group} (D-155); Figma still draws Delete account with type DELETE |
| 13 | Me · What you owe | `/me/owe` (pushed from the Profile row) | members on end-of-period billing | Sheet: Next charge metric · sessions · how the plan prices them | ✅ Dec 8 (the row shows only when something is upcoming) |

## Inventory · Competitions (A11, Dec 7, 2026)

Figma App file page A11 · Competitions (`1:191`): Organizer `1:192` (17 screens), Org host `1:194` (3), Participant `1:196` (5), Signed out `1:198` (4). Code before this: none (an older first pass sits on the `tournaments` branch, not merged). Code now: `competitions.py` (tables, fees, review, fit, standings) and the `# ---------- Competitions` block in `app.py`; demo seed in `scripts/render_screens.py` (`seed_competitions`); tests `test_competitions.py`. Measured at 390×844 against the frames.

| # | Screen (Figma) | Code | Who | Library parts | States | Built? |
|---|---|---|---|---|---|---|
| 1 | My competitions `70:2` / org host `71:788` / playing `71:1600` | `/competitions` `competitions_home` | everyone signed in (01 Roles: Organize = every role) | Top bar Large (+) · Section header · List row (meta) | hosting, draft "setup N of 5", org-hosted (2-line subtitle), playing, open to join ("Join"), empty | ✅ (entry point Q-021; + for players Q-022) |
| 2 | Setup · 1 basics `70:399` | `/competitions/new`, `/competitions/<id>/setup/basics` | organizer | Top bar Task (✕ · Save) · Input · Segmented control · Option row | default, org host (Organization field) | ✅ (dates show the browser format, Q-025) |
| 3 | Setup · 1 basics · error `70:658` | same, POST with errors | organizer | Callout Critical · Input Error | name, start date, end before start | ✅ nothing is saved until valid; Save with a name keeps a draft |
| 4 | Setup · 2 sports `70:867` | `/setup/sports` | organizer | Chip (form) · Section header (Add division) · List row | sports picked by chip (saves on tap), divisions per sport, swimming rows | ✅ Add division / edit / remove are Sheets (no frame; Sheet + Input) |
| 5 | Setup · 2 sports › Swimming events `111:84007` | `/setup/swimming` | organizer | Top bar Compact · Section header (Select all) · Chip | events, genders, relays, Done count live (D-031) | ✅ |
| 6 | Setup · 3 format `70:1116` | `/setup/format` | organizer | Segmented control · Input (select) · Option row | simple, custom points | ✅ (custom fields Q-023) |
| 7 | Setup · 4 registration `70:1351` | `/setup/registration` | organizer | Segmented control · Input · List row · Option row (checkbox) | windows + add-ons add/edit/remove in Sheets | ✅ |
| 8 | Setup · 5 review · ready `70:1607` | `/setup/review` | organizer | List row · Callout Brand · Button | ready → Publish (status live) | ✅ |
| 9 | Setup · 5 review · needs attention `70:1841` | same | organizer | Callout Critical · List row (meta Fix) | no name/dates, no sports, swimming no events, division < 2 spots | ✅ Publish refused server-side |
| 10 | Workspace · overview `70:2049` | `/competitions/<id>` (organizer) | organizer | Top bar Large · Metric ×3 · Event row (Game) · List row · Nav bar Competition | on deck, needs you (not cleared per team, unpaid), no games yet | ✅ (+ destination Q-023; nav has no Chat, Q-020) |
| 11 | Workspace · overview · org host `71:1137` | same, host_mode org | organizer | + Callout Neutral | | ✅ |
| 12 | Workspace · teams `70:2328` | `/competitions/<id>/teams` | organizer | Top bar Compact · Chip row (division · count) · List row | players · clearance · paid/unpaid/host | ✅ team row opens a players Sheet (Q-023); ⋯ not shown |
| 13 | Workspace · schedule `70:2552` | `/competitions/<id>/schedule` (organizer) | organizer | Event row (count = score, "final") | on deck, by day | ✅ rows open Enter result |
| 14 | Workspace · fit planner `70:2807` | `/competitions/<id>/fit` | organizer | Input (select) · Callout · Button | fits, partly fits, already scheduled, < 2 teams | ✅ round robin; nobody back to back when the window allows (bracket Q-023) |
| 15 | Workspace · standings `70:3028` | `/competitions/<id>/standings` | everyone | Chip row · List row (no trailing) | per division, empty | ✅ |
| 16 | Workspace · enter result `70:3291` | `/competitions/<id>/games/<gid>` | organizer | Input ×2 · Option row (Final) · Callout | saves score, Final pushes the score to both teams | ✅ |
| 17 | Workspace · registration & charges `70:3505` | `/competitions/<id>/registration` | organizer | Metric ×3 · List row (meta Mark paid) · Callout | owed → Mark paid (Confirm dialog) → paid; `charges` ledger | ✅ Confirm dialog added (closest pattern) |
| 18 | Public page · host view `71:1372` | `/competitions/<id>?view=public` (organizer) | organizer | Top bar Large · Info block ×3 · Button Secondary | | ◐ no link to it yet (Q-021) |
| 19 | Join · open `71:1799` | `/competitions/<id>` + POST `/join` | signed in, not on a team | Info block · Metric · Option row · Input (select) · Option row (checkbox) · Button | captain (fee by window, owed charge), player (pick team), clearance statement required | ✅ |
| 20 | Join · already registered `71:2051` | same | captain or player | Callout Brand · Event row | next game, games on Me › Calendar | ✅ (no nav bar as drawn, Q-024) |
| 21 | Join · closed `71:2242` | same | signed in | Callout · Button Secondary (Message the organizer → DM) | closed by date, full, not live | ✅ |
| 22 | Workspace · not for players `71:2455` | teams / fit / results / registration as a player | players | Empty state · Button | | ✅ |
| 23 | Public page · open `71:2636` | `/competitions/<id>` signed out | visitors | Top bar Large · Info block · Metric · Buttons · Nav bar Competition | Sign in to register / Join Regulars come back here | ✅ |
| 24 | Public page · schedule `71:2872` | `/competitions/<id>/schedule` (not organizer) | everyone | Top bar Large · Event row · Nav bar | | ✅ |
| 25 | Public page · closed `71:3091` | `/competitions/<id>` signed out, closed | visitors | Callout | | ✅ |
| 26 | Not found `71:3300` | any unknown or draft id (404) | everyone | Empty state · Button (Discover competitions) | | ✅ |
| — | Competition chat (nav tab) | — | — | — | | ☐ Q-020 |

## Audit · merged main file vs live app (Dec 14, 2026)

Every live feature per area, where it lives in code, who sees it, its states, and whether the merged main file (1EEHL6aiLXSrCofvBryMqm) has it. Status: Present, Partial, Missing, Dropped (superseded by a decision). Checked Dec 14, 2026 against main. Flows captures and Regulars 2.0 were not checked (Figma read limit).

This audit updates the Built? columns above, which were checked against the older Regulars · App file. Totals: 373 present, 109 partial, 146 missing, 10 dropped.

### Group 1 · Event page, Schedule, Lineup, Create

Sources: the live code (read only, the repo, branch main) and the merged main Figma file 1EEHL6aiLXSrCofvBryMqm (read-only scripts only). **Flows captures (za2gIOHLfOZyYCWqp6rc4Z) and Regulars 2.0 (X1hA7Tpq3qoRN9fKMPEw3R): not checked**, so every "2.0" line below says so. A cross-page text search of the merged file was used to see whether a feature is drawn on another page. "99 Archive" hits count as Missing.

Status counts exclude rows marked "not checked".

---

#### A1 Event page (merged page: A1 · Event page, 247:190402)
Code: app.py `practice_page` (10912), `handle_practice_post` (10105), `chat_person` (7671, `?sheet=1`), `person_manage_groups`; ui.py `T["practice"]` (7955–8240), pqMore/pqAsk/pqWhen/pqCoaches/pqLevels/pqDivs/cancel/assign/cfocus dialogs, `practice_extra_dialogs`; components.py `person_sheet`, `r2_social_card`; sub-routes `/practices/<pid>/rides`, `/leave-by`, `/signup`, `/participate`, `/wrap`, `/event.ics`, public `/e/p-<id>`. Flows captures: not checked. Merged frames: Member (Going, lineup · Going, Coaches, Rides, Chat, who's going, ask/offer a ride, teammate, waitlist, cancelled, past, Desktop, Tablet), Practice coach (plan, notes), Coach & Admin lite (Coach · Going, Coach · Coaches, Desktop · coach · Chat, assign coaches, practice plan, notes, when & where, ask an admin, cancel practice), Admin/Board/Owner (person from Going, mark payment). 2.0: not checked.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Event card hero (sport · kind, title, time, venue, initials, going count) | ui.py T["practice"] rg_event_card | All | normal, cancelled | Present | Coach · Going, Member · Going |
| Map / cover-image hero (`event_hero`) | ui.py T["practice"] | All | map, cover image, none | Missing | Card hero only; no map or cover on any A1 frame |
| Your answer: Going · Pass (practice) + "Tap Going again to undo" | handle_practice_post going/notgoing/clear | Members, staff | unanswered, going, pass | Present | Member · Going (undo hint not checked) |
| Lineup answer Interested · Going · Pass on the event page | components.rsvp_bar_lineup | Members | 3 answers | Present | "lineup · Going" frame |
| Cancelled notice ("Going and Pass are off; the chat stays open") | T["practice"] status notices | All | cancelled | Present | Member · cancelled |
| Past: "You went · Practice #N this season" / "This practice is over" | T["practice"] | All | went, missed | Present | Member · past |
| Weather callout (`practice_weather`) | T["practice"] | All | heat/rain notice | Missing | Not on any A1 frame |
| Gate hint "Requires USA Water Polo + club waiver… First time only" → /signup | T["practice"] gate hint | Uncleared members | shown/hidden | Missing | Not on A1. The /signup and /participate flows are A2 (not checked here) |
| Going → signup gate (/signup) and payment choices (/participate) | handle_practice_post going; sportspay.require_rsvp | Members | needs signup, needs payment | not checked | A2 · Member flow |
| Notes (for everyone going) | note action, notes dialog | All (hosts write) | none, text | Present | Coach · notes, Practice coach · notes. Code: the notes dialog in `practice_extra_dialogs` has **no opener** (orphaned) |
| "Getting there" row → leave-by planner (/practices/<id>/leave-by, /api/leave-by) | flows2.LEAVE_BY | Going | live minutes | Partial | Row drawn on Coach · Going; the planner page is only on A2 as a lock-screen push (12 · 04.11) |
| Before/after social card on the event page (I'm coming / Joined / Directions) | r2_social_card, social_join/leave | Going | open, joined, cancelled | Missing | Drawn only on A3 Schedule, not on the event page |
| Tabs Info · Coaches · Rides · Chat (D-105) | T["practice"] tabs | All | — | Partial | Drawn as "Going · Coaches · Rides · Chat"; D-105 calls the first tab Info |
| Who's going list ("N going"), tap a person | T["practice"] Info tab | All | empty, list | Present | Member · Going, who's going sheet |
| Hold reasons + clearance coins on going rows | T["practice"] (hosts only) | Hosts | on hold, cleared | Partial | Drawn in the Member view; code shows them only to hosts |
| "Pass · N" names | T["practice"] Info tab | All | — | Missing | Not on any frame |
| Host "Check in · X of Y here" → /admin check-in | T["practice"] | Hosts | counts | Present | Coach · Going, Coach · Coaches |
| Tap a name → check-in person sheet with event row Check in / Undo (D-112) | chat_person ?ck&ev; person_manage_groups | Hosts | not here, checked in | Partial | Person · Admin is drawn without the event row and Check in / Undo |
| Admin Details rows: Skill level, Division (custom), Cover image sheets | pqLevels, pqDivs, image dialog | Admin | set, not set | Missing | Not on any A1 frame |
| Coach tools: Practice plan sheet ("Copy to the coaches chat") | plan / coach_plan actions | Hosts, practice coach | empty, written | Present | Coach · practice plan, Practice coach · practice plan (copy toggle not checked) |
| Assign coaches sheet (search, head coach, "Use for every <weekday> practice") | pqCoaches, assign<id>; coaches action series_all | Admin, coaches | — | Present | Coach · assign coaches (series toggle not checked) |
| Per-coach focus (head coach, groups, plan details) | cfocus dialogs | Hosts | — | not checked | |
| Rides tab: your ride, drivers · seats left, asking; Ask / Offer → ride board | flows2.RIDE_BOARD | Going | matched, waiting, none | Present | Member · Rides, ask for a ride, offer a ride |
| Chat tab: last 40 messages, inline composer "Message everyone going", empty state, locked | channel practice:<pid>, /api/messages | Going | empty, messages, locked | Partial | Member · Chat is drawn as a week calendar with dots; Desktop · coach · Chat exists. The empty and locked states are not drawn |
| Admin ⋯ menu: Edit practice, Start check-in, Duplicate, Copy link, Cancel, Undo cancel, Delete | pqMore (ui.py:2646) | Admin | live, cancelled | Missing | ⋯ is drawn in the top bar; the sheet is not drawn anywhere ("Start check-in" appears only in the Email page) |
| Coach ⋯ menu: "Ask an admin to change it" → request sheet | pqAsk → ask_admin (club_requests) | Non-admin hosts | — | Present | "ask an admin to change it" (Figma uses a New request recipe with To/Subject/Message; code is one text area plus "Send to the admins") |
| Cancel practice sheet (N going notified, social cancelled, series scope, reason) | cancel action | Admin | — | Present | Coach · cancel practice (series scope not checked) |
| Undo cancel | restore action | Admin | cancelled | Missing | Not drawn |
| Delete practice confirm with scope This · Following · All | delete action, rg_confirm | Admin | — | Missing | Not drawn ("Delete practice" not found in the file) |
| Duplicate → /events/new?lane=schedule&copy=id | duplicate | Admin | — | Missing | Not drawn on A1 or A8 |
| Edit practice full form (?edit=1): name, sport, date + scope, time, venue, coaches, plan, note, social, cover, Save | T["practice"] editor | Admin | — | Missing | Only in "99 Archive · 20 App · A1" note |
| When & where sheet (Date/Start/End/Venue, Apply to This · Following · All) | pqWhen, when action | Admin | — | Partial | Drawn (Coach · when & where). In code the sheet has **no opener** (`data-open-dialog=pqWhen` nowhere), so it can't be reached |
| Skip this date / Undo skip from the page | skip/unskip; profilehero | Admin | skipped | Partial | Code buttons sit in `profilehero`, hidden by CSS (ui.py:392); reachable only via Manage series (A8) |
| Person sheet, teammate view (Message, stats, Teams & groups, Going together, Drives to practice) | components.person_sheet | Members | — | Present | Person · Teammate |
| Person sheet, staff Manage tab (Membership, waiver, Paying member Change, Roles, Season: Attendance, Trial, Staff notes, Emergency contact) | person_manage_groups | Staff / admin | — | Present | Person · Admin |
| Person sheet: pending Plan request → Review, Charges row | person_manage_groups | can_settle | pending, none | Missing | Not on A1 (Charges is only on A9 Person · Charges) |
| Mark payment | /admin/member/<id>#paid | can_settle | — | Present | Admin · mark payment (Mark payment · No end date) |
| "You're going" email with calendar links / .ics | send_practice_signup, /event.ics | Going | — | Present | Email page "Email · You're going" (.ics not checked) |
| Practice wrap-up (/practices/<pid>/wrap) | flows | Hosts | — | not checked | A7 |
| Public event page /e/p-<id> | practice_page public | Signed out | — | not checked | W3 |
| Desktop / tablet | — | All | — | Present | Desktop, Tablet 834 |

Counts: Present 18 · Partial 7 · Missing 12 · Dropped 0 (4 not checked).

##### Gaps in A1, ranked
1. Admin ⋯ menu (Edit practice, Start check-in, Duplicate, Copy link, Undo cancel, Delete with This · Following · All) — Missing. Admins have no designed way to edit, copy, restore or delete a practice, and deletes across a series need the scope confirm. Code: ui.py:2646 pqMore; app.py handle_practice_post (restore, duplicate, delete).
2. Edit practice full form (?edit=1) — Missing. Every field change (name, sport, time, venue, coaches, social, cover), with series scope, has no target design. Code: T["practice"] editor branch.
3. Check-in person sheet event row (Check in / Undo, D-112) plus Plan request and Charges rows — Partial/Missing. Hosts checking someone in from the going list, and treasurers reviewing a plan request, lose their action. Code: person_manage_groups.
4. Admin Details rows (Skill level, Division, Cover image) — Missing. Admins can't set level, division or cover after creating. Code: pqLevels, pqDivs, image dialog.
5. Chat tab — Partial. The inline practice chat, composer, empty state and locked state are drawn as a calendar. Members lose the "message everyone going" path. Code: T["practice"] Chat tab, /api/messages.
6. Social card on the event page — Missing. Going members can't join the before/after social from the event. Code: r2_social_card in T["practice"].
7. Pass list, weather callout, gate hint, map/cover hero — Missing. These are smaller state gaps. Code: T["practice"].
8. Undo skip / Skip this date on the page — Partial. Both are hidden in code and reachable only through Manage series. Code: ui.py:392 hides `.profilehero`.

Code-side findings (no design change needed, but the code is out of step): the pqWhen sheet and the notes dialog have no opener; the profilehero buttons (Skip this date, Edit series, Manage series, Undo skip) are hidden; hold reasons and coins are host-only in code, but drawn for members.

---

#### A3 Schedule (merged page: A3 · Schedule, 247:169148)
Code: `/home` and `/practices` → app.py `combined_view` (10610); ui.py `T["home"]` (5495), sched_home map + #schedSheet drawer, list view `/practices?view=list&when=…`; r2_event_card, r2_drive_card, r2_social_card; rideAsk/rideOffer sheets. Related: `/calendar` (A6, week swipe), `/t/<slug>/schedule` (W2), `/manage/schedule` (A9). Flows captures: not checked. Merged frames: sections Cleared member / Trial / Practice coach, Pending, Uncleared, Expired, Staff; home half/full, map unavailable, list upcoming/past/empty, going today · rides, announcement & social, cancelled, Competition games, Games changed after publishing, weather request, desktop/tablet. 2.0: not checked.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Map: pins, route, zoom +/−, legend, pin chip | sched_home | All | — | Present | home half/full |
| Map unavailable state | sched_home | All | no map | Present | map unavailable |
| Week drawer peek / half / full (starts full when not cleared or setup open) | #schedSheet | All | peek, half, full | Present | home half, home full |
| Drawer header: team eyebrow, "Hi, <name>" | T["home"] | All | — | Present | home frames |
| "+ New event" in the drawer header | rg_plus /events/new | Hosts | — | not checked | |
| Drive chip "Show my drive time" (ask) / saved drive line | T["home"] | All | ask, saved | Partial | Saved line drawn; ask state not drawn |
| Not-cleared notices (expired: "Renew it to say Going." / no number: "Add your USAWP number…") | T["home"] | Uncleared, expired | — | Present | Uncleared, Expired sections |
| Pending setup ("Finish setup 2 of 4") | T["home"] setup | Pending | — | Present | Pending section |
| Flash notes, push card | T["home"] | All | — | not checked | |
| Announcement | T["home"] | All | — | Present | announcement & social |
| Weather request form (Post heads-up / Email everyone in sport / Cancel practice → Send) | T["home"] | Staff | — | Present | weather request (staff) |
| "This week" + "See all" → list | T["home"] | All | — | Present | home frames |
| Drive card → leave-by | r2_drive_card | Going today | — | Present | going today · rides |
| Ride buttons when going today (Need a ride? / Offer a ride sheets) | rideAsk / rideOffer | Going today | — | Present | going today · rides ("Ride to coffee?" variant not checked) |
| Day groups: first session as a big card, the rest as rows | T["home"] | All | — | Present | home frames |
| Cancelled rows | T["home"] | All | cancelled | Present | cancelled |
| Before/after social cards (Join / Joined / Directions) | r2_social_card | All | open, joined | Present | announcement & social |
| "Next week" section | T["home"] | All | — | Present | home full |
| Fallback when this week is over or empty: "Next week" / "Week of <date>" | combined_view | All | empty week | Missing | "Week of" label and fallback state not drawn |
| Drawer empty state, staff: "Add to the schedule" → /events/new?lane=schedule | T["home"] | Staff | empty | Partial | Staff empty frame uses the member copy |
| Drawer empty state, member: "Suggest an event" → /events/new?lane=lineup | T["home"] | Members | empty | Missing | Not drawn |
| List view Upcoming · Past · All, month dividers, date tiles, Going / Went, socials | /practices?view=list | All | upcoming, past, all | Present | list upcoming/past |
| List empty states (past copy, host CTA, member "Coaches post practices here…") | T["home"] list | All | empty | Partial | list empty drawn; host CTA not drawn |
| Filters (sport filters, unseen-chat badge) | `#sportFilters` in legacy homedock branch | All | — | Missing | Dead code (unreachable branch) and not drawn. `kind_n` is computed but unused (possibly dropped? no decision found; D-115 removed only the calendar Hosting filter) |
| Week navigation (prev / next week) | `week_strip` computed, not rendered | All | — | Missing | Not in code or design on Schedule; only /calendar (A6) has week swipe |
| Per-role views: cleared, trial, practice coach, pending, uncleared, expired, staff | combined_view | All roles | — | Present | One section per role |
| Desktop / tablet | — | All | — | Present | desktop/tablet frames |
| Public team schedule /t/<slug>/schedule | public route | Signed out | — | not checked | W2 |

Counts: Present 18 · Partial 3 · Missing 4 · Dropped 0 (3 not checked).

##### Gaps in A3, ranked
1. Week navigation and filters — Missing in both. The brief lists them under Schedule, but code renders neither (`week_strip` is unused; sport filters live in an unreachable branch). Members can't look past next week or narrow by sport on Schedule; they must use /calendar. Code: app.py combined_view; ui.py T["home"] legacy homedock branch.
2. Empty-week fallback ("Week of <date>") and member drawer empty state ("Suggest an event") — Missing. A member in a quiet week sees an undesigned state and loses the only path to suggest something. Code: combined_view fallback; T["home"] empty branch.
3. Staff empty state with "Add to the schedule" — Partial. Hosts with an empty week get member copy and no create CTA. Code: T["home"] empty branch.
4. List view host empty CTA — Partial. Code: T["home"] list branch.
5. "Show my drive time" ask state — Partial. Code: T["home"] drive chip.

---

#### A4 Lineup (merged page: A4 · Lineup, 247:178487)
Code: `/lineup` (app.py 12770), `/lineup/<eid>` lineup_detail + ui.py `T["lineup_event"]` (7042), `/lineup/<eid>/interest` (`T["interest_results"]`), `/lineup/<eid>/edit` (`T["lineup_edit"]`), `/lineup/new`, `/lineup/<eid>/email`, `/lineup/<eid>/shifts` (07.16/07.17, .ics); lineupfeed.py (FEED_CATEGORIES, EVENT_TYPES, MEMBER_TYPES, FILTER_GROUPS, TYPE_MENU, hosting/co-host helpers, save_event, can_edit_event); interest.py (ensure/get/save/mine/answer/results/short_pick); `_promote_waitlist`; `SHOW_INTEREST_CHECK=False` (app.py:11309). Flows captures: not checked. Merged frames: Lineup · Upcoming, Past, Empty, Event · Interest check, Official, Who's going, Can't make it, Shared by another group, Lineup · Organizer, Event · Organizer, Interest results, Interest results · By group, Share with groups, Email this event, Cancel this event, desktop/tablet. 2.0: not checked.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Upcoming · Past filter (no All, D-102) | /lineup when= | All | — | Partial | Lineup · Upcoming still draws "Upcoming · Past · All" |
| Type filter sheet (Competitions / Camps / Trips / Community) | lnTypes, FILTER_GROUPS | All | filtered | Missing | Not drawn |
| Metrics Hours · Signed up · To decide | /lineup | All | — | Present | Lineup · Upcoming |
| Pinned featured cards with RSVP bar | /lineup official | All | — | Present | Pinned section |
| Coming up rows, incl. interest-check rows with count | /lineup | All | — | Present | "April · interest check" row |
| Past section (went, service hours, cancelled) | /lineup when=past | All | — | Present | Lineup · Past |
| Empty states ("Nothing on the Lineup yet." etc.) | /lineup | All | empty | Present | Lineup · Empty (other copies not checked) |
| Event RSVP Interested · Going · Pass | rsvp_bar_lineup | Members | 3 answers | Present | Event · Official, Who's going |
| Waitlist when full ("Waitlist" pill, "On the waitlist", "You're in" push on promotion) | rsvp_bar_lineup, _promote_waitlist | Members | full, waitlisted, promoted | Missing | Not on A4; "Sold out · Waitlist" exists only for competitions (A11.4) |
| "Registration is closed" after the deadline | lineup_detail reg_deadline | Members | closed | Partial | Only the public page (W3 "Public page · Closed"); in-app state not drawn |
| Cancelled event notice with reason (event page) | T["lineup_event"] | All | cancelled | not checked | Cancelled list rows are drawn |
| Interest check: "Which work for you?" date picks, "You won't be signed up or charged" | /lineup/<id>/interest, interest.answer | Members | open | Present | Event · Interest check |
| "You passed" | T["lineup_event"] | Members | passed | Present | Can't make it |
| Official: When / Where (directions) / Host; Registration Cost · Spots · Deadline · Register | T["lineup_event"] | All | — | Present | Event · Official (with co-host) |
| Details: description More/Less, sports line, skill levels | T["lineup_event"] | All | — | not checked | |
| Volunteers section: shifts list; organizer Add shift | T["lineup_event"] | All / organizer | — | Present | Official, Event · Organizer |
| Shift pages: pick a shift (07.16), shift done with service hours and share (07.17), shift .ics | /lineup/<id>/shifts | Volunteers | — | Missing | Only "99 Archive · 23 App · A4" note |
| Who's going sheet, Interested / Going toggle, coins when insurance is needed (D-111) | whoSheet | All (coins for staff) | — | Present | Who's going (coins not checked) |
| Organizer answers link ("See answers →") and metrics | T["lineup_event"] | Organizer | — | Present | Event · Organizer (GOING 18/24, INTEREST, EMAILED) |
| Interest results: counts, per-option counts, who's in, Make it official, Nudge, Call it off, closed note | T["interest_results"] | Organizer | open, decided, closed | Present | Interest results (Figma labels Interested/Going/Pass; code labels In/Maybe/Not this time) |
| "Make official" button on the event (considering) | lineup_detail official | can_review | considering | Missing | Not drawn on the event |
| Interest-check question sheet (icSetup: Month / Dates / yes-no, options, rough cost, need at least, answer by; "Edit the question") | icSetup | Organizer | — | Missing | Not drawn ("Check interest" not found). Code: the "Check interest first" notice is hidden by SHOW_INTEREST_CHECK=False |
| Organizer ⋯ menu (Copy link, Edit event, Email this event, Cancel event) | evMore | can_edit | — | Partial | Copy link and Email everyone are inline buttons on Event · Organizer; the menu is not drawn |
| Email this event (note, Send me a test, Email everyone) | emailSheet, /lineup/<id>/email | can_mail | — | Present | Email this event |
| "Email everyone?" confirm and Sent log | emailConfirm | can_mail | sent before | Missing | Not drawn |
| Cancel event sheet (reason, "Email the club" toggle) | cancelSheet | can_edit | — | Partial | Cancel this event drawn with the reason optional; code requires it (toggle not checked) |
| Edit event page (/lineup/<id>/edit: banner, color, hosting, co-hosts, plans, dates, times, city, venue, description, link, volunteer link, capacity, cost, register by) | T["lineup_edit"] | can_edit | draft, live, past blocked | Missing | No edit page on A4 (the A8 create forms cover new events only); past-event block (PAST_EVENT_MSG) also not drawn |
| Delete event (creator: own draft / declined / changes requested) | T["lineup_edit"] show_delete | Creator, admin | — | Missing | "Delete event" not found in the file |
| Draft preview with Edit / Save (publish → announce email) | lineup_detail draft | Organizer | draft | Missing | Organizer list shows a Drafts section; the preview bar is not drawn |
| Review note (changes requested / declined) | T["lineup_event"] | Suggester | changes requested, declined | Missing | Not drawn |
| Announce on publish (announce_lineup_later email) | lineup_detail | Club | — | not checked | Email page lineup announcement not checked |
| Event types (Tournament, Competition, Clinic, Trip, Social, Volunteer, Fundraiser, Meeting, Other) | lineupfeed.EVENT_TYPES | Organizer | — | Dropped (Q-323) | Q-323 Lineup list is Competition · League · Social · Camp or clinic · Trip · Volunteer. Fundraiser, Meeting, Other and Tournament (as a type) are gone; League is new |
| Hosting: Our org / Another org, co-hosted, host org, co-host orgs | lineupfeed hosting helpers | Organizer | — | Present | Official (co-host shown), A8 lineup form "Who's hosting?" (co-host picker not checked) |
| Share to teams / groups | — | — | — | — | Not in code; see New in Figma |
| Claims-related Lineup parts | only `claim_notice` (notification dedupe) | — | — | not checked | No claims UI in Lineup code; A13 Invitations & claims is its own page |
| Desktop / tablet | — | All | — | Present | desktop/tablet frames |

Counts: Present 16 · Partial 4 · Missing 11 · Dropped 1 (4 not checked).

##### Gaps in A4, ranked
1. Edit event page and Delete event — Missing. Organizers can't change or remove a Lineup event after posting, in design. Code: app.py /lineup/<eid>/edit; ui.py T["lineup_edit"].
2. Waitlist states and promotion — Missing. Members at capacity events see an undesigned Waitlist pill, and the "You're in" push has no screen. Code: components.rsvp_bar_lineup; app.py _promote_waitlist.
3. Interest-check setup (icSetup) and the "Make official" button on the event — Missing. Organizers can't set up or convert an interest check from the event. (The code notice is also off: SHOW_INTEREST_CHECK=False.) Code: ui.py T["lineup_event"] icSetup; lineup_detail official.
4. Volunteer shift pages (07.16 pick, 07.17 done with service hours, .ics) — Missing (archive only). Volunteers lose sign-up and their service-hours confirmation. Code: /lineup/<eid>/shifts.
5. Draft preview (Edit / Save → publish and announce) and review note (changes requested / declined) — Missing. Suggesters and organizers can't see the publish step or why a suggestion bounced. Code: lineup_detail draft branch.
6. Organizer ⋯ menu, "Email everyone?" confirm and Sent log — Partial/Missing. Risk of double-emailing the club. Code: evMore, emailConfirm.
7. Type filter sheet — Missing. Code: lnTypes, lineupfeed.FILTER_GROUPS.
8. "All" still drawn on the Lineup filter — Partial (design out of step with D-102). Cancel reason is optional in Figma but required in code — decide which is right.

---

#### A8 Create (merged page: A8 · Create, 246:203535)
Code: `/events/new` event_new (app.py 13559) → `create_html` (13443, three steps) for staff on the schedule lane; `T["event_new"]` (ui.py 7337) for the lineup lane and `?classic=1`; `apply_create_extras` (price_mode/cents/members_covered/charge_on, season, skips → replace_future_skips + sync_series, notify_practice_published); `/practices/series/new` (save_series); `/practices/series/<sid>` → series_manage_html (11028), `T["series_edit"]`. Flows captures: not checked. Merged frames: New practice · 1 what; New event · 2 when & where; 3 coaches & details; 3 custom price; assign coaches; when & where sheet; Manage series; Manage series · skip dates; 3 custom price · Lineup event; Create · What are you adding? (from Schedule / from Lineup); New competition · Quick start; Competition · Posted · Schedule it; New league · Quick start; League · Posted · Interest by group; New lineup event · Social, camp or trip · Gauging interest; New lineup event · Trip · Attending; Cleared member (Your requests, Ask the club, Request thread); desktop/tablet. 2.0: not checked.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Step 1 lane choice (Team schedule / Lineup event) + Practice / Scrimmage / Game seg | create_html step 1 | Staff | — | Dropped (Q-323) | Replaced by "What are you adding?", one list from either + (Scheduled · Lineup) |
| Step 1 what: sport chips, color dots, display name Automatic / Customize, short description | create_html step 1 | Staff | — | Partial | New practice · 1 what has sport, name and description; color dots not drawn |
| Step 2 when & where: Exact dates / Recurring, day chips, Start / End, Starts, Ends (Never / Ends on / After N), location, skip dates, "Never keeps about six months" | create_html step 2 | Staff | exact, recurring | Present | New event · 2 when & where ("Ends on" and "After N" variants not checked) |
| Step 3 coaches: assign sheet + head coach | create_html step 3, assignSheet | Staff | — | Present | 3 coaches & details, assign coaches |
| Step 3 details: skill level, division | create_html step 3 | Staff | — | Present | 3 coaches & details |
| Season select + New season (name, start, end) | create_html step 3, apply_create_extras | Staff | none, new | Missing | No Season row on step 3 (the A8 league quick start says "Seasons are shared with practices") |
| Pricing: Club plans / Free / Custom (price, members covered, charged at Going or at check-in) | apply_create_extras price_mode | Staff | 3 modes | Present | 3 custom price ("at check-in" option not checked; member-discount price is new, see below) |
| "Notify the team" toggle → push + email "New on the schedule" | notify_practice_published | Staff | on, off | Present | Step 3 frames |
| Publish; top bar Save | create_html | Staff | — | Present | All step frames |
| Duplicate (?copy=id prefill, opens a week later) | event_new copy | Admin | — | Missing | Not drawn on A8 or A1 |
| Member create on the lineup lane (MEMBER_TYPES, "Sent to admins for review") | event_new (members forced to lane=lineup) | Members | pending | Missing | Possibly dropped? The A8 member note says members "suggest one with Ask the group (A5 · Chat › requests)"; no D- or Q- number found. Code still runs the member create flow |
| Lineup lane form: name, type, Who's hosting, plans Gauging / Attending, Exact dates / Month only, city, description | T["event_new"] | Organizer | gauging, attending | Partial | Social, camp or trip · Gauging interest; banner image, color, co-hosted toggle and co-host chips not drawn |
| Lineup lane attending: starts / ends, times, venue, capacity, cost, register by, volunteer link, pin | T["event_new"] | Organizer | — | Present | Trip · Attending |
| "Who can sign up": Anyone / Our network / Team members only | T["event_new"] | Organizer | — | Missing | Not drawn |
| Before/after social, notes on create (classic form) | T["event_new"] | Staff | — | Missing | Not on any create frame (nor the A1 edit form, which is also missing) |
| Preview → draft, back to edit via ?draft=id | T["event_new"] draft_form | Organizer | draft | Partial | "Save draft" drawn; preview step not drawn |
| Recurring series save (/practices/series/new) | save_series | Staff | — | Present | Via step 2 Recurring |
| Manage series: dates with going count / Cancelled / Not open yet, Skipped dates with Undo skip | series_manage_html | Admin | — | Present | Manage series |
| Edit dates sheet (Start / End / Location) | series_manage_html edit_selected | Admin | — | Partial | Button drawn; sheet not drawn |
| Cancel dates sheet (reason required) | cancel_selected | Admin | — | Partial | Button drawn; sheet not drawn |
| Skip dates (calendar_multi, "Save · N dates") | skip_dates | Admin | — | Present | Manage series · skip dates |
| Series ⋯ menu: Edit series (→ T["series_edit"]) | seriesMore | Admin | — | Missing | Not drawn |
| Delete selected dates | delete_selected | Admin | — | Missing | Not drawn |
| Desktop / tablet | — | Staff | — | Present | desktop/tablet frames |

Counts: Present 11 · Partial 5 · Missing 7 · Dropped 1.

##### Gaps in A8, ranked
1. Member create / suggest path — Missing, and design and code disagree. Code lets members create Lineup events that go to admin review; the design sends them to Ask the group (A5) with no decision cited. Members either lose the flow or the code keeps one the design dropped. Decide and log it. Code: app.py event_new (member branch), MEMBER_TYPES.
2. Season select and New season on step 3 — Missing. Staff can't attach a practice series to a season, which competitions and leagues now share. Code: create_html step 3; apply_create_extras.
3. Duplicate (?copy=) — Missing. Admins lose the fastest way to repeat a one-off. Code: event_new copy.
4. Series Edit dates / Cancel dates sheets, Edit series, Delete selected — Partial/Missing. Admins can reach the buttons but not the sheets, and can't edit or delete the series. Code: series_manage_html; T["series_edit"].
5. Lineup form pieces: Who can sign up, banner, color, co-hosts, preview — Missing/Partial. Organizers can't limit sign-up to members. Code: T["event_new"].
6. Color dots on step 1 and before/after social on create — Missing. Code: create_html step 1; T["event_new"].

---

#### New in Figma, not in code (brief)
- A8: "What are you adding?" single Create list (Q-323) with Competition, League, Camp or clinic types. Competition and League quick starts, "Competition · Posted · Schedule it" setup hub (1 of 4), "League · Posted · Interest by group" (shared with groups, co-host offers, "not on Regulars"). None of this is in code; Create has only the two lanes.
- A8: Custom price with a member-discount price ("Members get a discount", member price), and custom pricing for Lineup events ("3 custom price · Lineup event", charged at Going). Code prices only schedule-lane events. Lineup has a free-text cost.
- A8: Cover image row on step 3 (code sets the cover only from the practice page).
- A4: Share with groups, Interest results · By group, "Shared by another group" event view. No sharing-to-teams code exists.
- A4: Drafts section on the organizer Lineup list (code has no drafts list on /lineup).
- A3: Competition games on Schedule and "Games changed after publishing" (combined_view shows no games).
- A1: Practice waitlist ("Member · waitlist"). Code has a waitlist only for Lineup events.
- A1: Rides and Chat tabs on Lineup events ("lineup · Going"). Code has them only on practices.
- A1: Coach "ask an admin" uses a full New request (To / Subject / Message), where code has one text area.

### G2 · Member flow, Check-in, Refusals, Email

Audit date 2026-12-14. Code: the repo, branch main, read only.

**What was checked, and what wasn't**
- **Code:** read in full for each area (routes, templates, dialogs, JS handlers, role gates, every `send_email` call site).
- **Merged main file (1EEHL6aiLXSrCofvBryMqm):** four pages read with read-only `use_figma`: sections, Role/Note text, frame names, and overlay instance names. The pages are A2 247:190415, A7 246:198604, Refusals 247:190475 and Email 247:204472. On A2 the screen text was also read.
- **Figma limit:** after six `use_figma` calls the Figma MCP seat limit was reached ("tool call limit for your Full seat"). Because of that:
  - The text inside A2 recipe instances was not read. Text on the A7, Refusals and Email frames was not read (only frame and overlay names).
  - Other merged pages (A1, A3, A5, A6, A9, A10, W3) were **not searched**. A feature marked "Missing on this page (Ax not checked)" may still be drawn on that other page.
- **Flows captures (za2gIOHLfOZyYCWqp6rc4Z):** only `get_metadata` still worked. I read the page list, page 15 Email templates (32 renders of the `mailhtml.preview_catalog`, not sent), page 04 Uncleared (frame names) and page 21 Coverage gaps.
  - Coverage gaps confirms the captures never reached the first-Going gate sheet, `/participate`, the membership drawer, `#ckSheet` or any sent email. Only "Going and Not going" for Cleared, and "Manage 403", "check-in 403" and "People 403" as bare pages.
- **Regulars 2.0 (X1hA7Tpq3qoRN9fKMPEw3R):** not opened (Figma limit). Intent came from `docs/regulars-2.0-flows.md` and `.cursor/skills/regulars-design-system/overlay-map.md` instead.
- **Status key:** "Not checked" means I could not confirm it either way.

**Counts (rows in the tables below; Dropped = 0 in every area):**

| Area | Present | Partial | Missing | Not checked | Other |
|---|---|---|---|---|---|
| A2 Member flow | 11 | 8 | 6 | 4 | — |
| A7 Check-in | 11 | 4 | 4 | 5 | 1 n/a |
| Refusals | 6 | 2 | 10 | 2 | 1 New in Figma, 2 n/a |
| Email | 9 | 2 | 14 | 0 | 1 New in Figma, 4 n/a |

---

### Group 2

#### A2 Member flow (merged page: A2 · Member flow 247:190415)

**Code:**
- Joining: `/join` (`join`, `join_pick_page`, `_join_page`), `/join/<slug>`, `/join/questions`, `/setup/week`, `setup_card` with `flows2.setup_steps`, `push_card` (ui.py:2678).
- Going: `handle_practice_post` (app.py:10105) runs `auto_start_trial`, then `signup_needs` → `/practices/<pid>/signup` (`practice_signup`, `flows2.SIGNUP`, `flows2.gate_needs`, `clubdocs.pending`), then `sportspay.decide` → `/practices/<pid>/participate` (`sportspay.participate_page`).
- Membership drawer: `#goingMemSheet` (`_MEMBERSHIP_DRAWER`, `/api/membership/prompt`, `/membership/ack`).
- Charges: `price_session` / `pricing.charge_session`.
- Waiting for approval: `waiting_approval` / `_waiting_is_read_only` (D-074/075).
- Home: the USAWP card (`components.usawp_card` + `#trialDialog`, POST `/home`).
- Card status: `sport_card_status` → `sportspay.card_status`.

**Flows captures:** the gate was never captured (Coverage gaps). Uncleared covers sign-in, schedule, practice, lineup, chat, profile, calendar, setup week and Manage 403.

**2.0 intent (from the doc):**
- One gate sheet, then "Before you go" (trial / drop-in / pass / membership). The doc says this copy "still need[s] to match 05.x".
- The notification pre-ask (06.17) and team picker (10.30) were "not done" in the Nov 12 build.

**Merged sections:** Pending (join 1–6) · Uncleared (8, 8d) · Trial (8e, 8f, 8g) · Expired and Cleared member (7, 8b, 8c, 9–15, Member price, Club fee due, Plans with approval, Apply ×2, desktop/tablet 8b).

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Join · invite link / code | `/join/<slug>`, `/join?code=` | Guest | open, code found | Present | "1 · 10.29 · Invite" |
| Join · pick groups (teams) | `join_pick_page` / `join_pick_post` | Guest | one or several groups | Present | "2 · 10.30 · Teams" |
| Join · account form, 18+ DOB, under-18 refusal | `join` POST, `flows2.is_adult` | Guest | errors: DOB missing, under 18 (nothing stored) | Not checked | Not on A2; belongs on A10 (not searched) |
| Join · intake questions, one page per group | `/join/questions`, `_intake_field` | New member | yes/no, choice (rows, or a dropdown for more than 4), text; required error "Answer this one to finish joining" | Not checked | Not on A2; spec puts it on A10 191:5700 (not searched) |
| Your week | `/setup/week`, `flows2.WEEK` | New member | days picked, "N of the next M practices fit", toast "Saved your week." | Present | "3 · 10.31 · Your week" |
| Notifications ask | Home `#pushCard` (Allow notifications); iOS "add to Home Screen" hint; blocked-in-browser state | Everyone, Home | default, iOS not installed, denied | Partial | Figma draws it as join steps 4–5 (06.17 + 06.18 system prompt). Code has no join step, only the Home card. The iOS hint and denied states are not in the frame names. |
| Home + Finish setup checklist | `setup_card`: Teams · Account · Your week · Notifications; `/setup/dismiss`; first 14 days only | New member | n of 4, dismissed, hidden while waiting for approval | Present | "6 · 10.33 · Home + Finish setup". Dismiss not verified. |
| Welcome toast / back to public event | `join` → `/setup/week` with "Welcome to the X! Find a coach on deck to get checked in."; from `/register` or `/lineup/` it returns straight to the event | New member | two exits | Partial | Figma has "You're in. Welcome to…". The return-to-event path is not drawn. |
| Waiting for approval, read only (D-074/075) | `waiting_approval`; Home notice "Waiting for approval"; toast "You're waiting for approval. Chats and Going open once you're approved." on any blocked POST or chat | Pending | pending, declined | Missing on A2 | The Pending section shows join steps only. Possibly on A10 (not searched). |
| Practice page gate hint | ui.py:8110: callout "Requires USA Water Polo + club waiver (+ club documents)" · "First time only" · Once → `/signup` | Uncleared, first-timers | per need | Present | Frame 7: "First time? We'll ask once / USA Volleyball # and the group waiver…" |
| First Going · insurance number | `flows2.SIGNUP`: number (4–10 digits), membership sex (`rg_membership_sex`), "A coach or admin checks it by hand. You can still go while it's pending." | Uncleared | invalid number error, pending check | Present | "8 · 05.15 · First Going · 1 insurance". The sex field and pending line were not verified. |
| First Going · "No number yet? Start a free trial instead" | `practice_signup` action=trial (D-026); toast "Trial started. N days to get your USA Water Polo membership." | Uncleared, no trial yet | offered only when no trial was used | Present | "8d · no number yet" |
| First Going · club waiver | `club_waiver` (versioned; URL, PDF or text; "Read it here"); checkbox "I'm 18+ and agree…" | Anyone who hasn't signed this version | new version → sign again | Partial | "8c · 3 sport waiver" draws a **sport** waiver ("Volleyball waiver · version 2"). In code the waiver is club-wide (`clubdocs` key `waiver`). |
| First Going · club documents (several) | `clubdocs.pending`: one box per document (membership agreement, code of conduct…) in the same sheet; heading counts "One / Two / A few things, then you're in." | Anyone with pending docs | 1..n docs | Missing | Only one waiver step is drawn, with no multi-document state. |
| First Going · typed full-name signature | `typed_name`, `flows2.typed_name_ok`; error "Check each box and type your full name, including your last name, to sign." | Same | error | Not checked | Recipe text not readable (Figma limit) |
| Auto-start free trial at first Going (D-114) | `auto_start_trial`; toast "Going · 2-week free trial started, through Dec 26" | New member, nothing covers the practice | started, not eligible | Partial | "8e · free week only" shows the trial as a pass to pick ("Free trial / First 2 weeks…"). D-114 says no plan list, just the toast. The Trial note says "free week", which D-026 bans. |
| Trial over → insurance → pass | `gate_needs` asks the number again once `trial_active` is false; then `/participate` | Trial ended | — | Present | "8f trial over · insurance", "8g trial over · pass" |
| Participate · pick a plan | `/participate` → `sportspay.participate_page`: "Choose How to Participate", plan cards (Become a Member / Pay Drop-In external link) | Not covered (scenario B) | — | Partial | "8b · First Going · 2 pass" covers the pick. The self-report "I've completed payment" was removed Dec 14 (D-021). |
| Participate · payment verification needed | `payment_checks` pending; "Payment Verification Needed · Once your payment is confirmed, you can complete your registration." | After self-report | pending | Missing | No frame or state |
| Participate · Verification required (scenario C) | "Verification required · {sport} needs a verified {body}… Open membership" | Sport program's clearance not met | — | Missing | No frame. The Uncleared note calls clearance gaps "gates", but this hard block isn't drawn. |
| Participate · expired paid membership (scenario E) | "Your paid membership is not active. Renew it or use another option." | Expired | — | Partial | The Expired note says Going shows the plan choice again. There's no expired-copy frame. |
| Participate · no drop-in configured | "Single Practice · A Water Polo drop-in is not configured. Contact the organizer." | Edge | — | Missing | Edge state; aquatic copy |
| Membership drawer on Going | `#goingMemSheet` via `/api/membership/prompt`: "Membership fees are due {Dec 1, 2026}… Enroll in membership / Not now"; `/membership/ack` records a payment check; admin preview `?try=membership` | Anyone without a monthly membership who hasn't answered | before or after the start date, preview | Partial | The plan choice is drawn in 8b. "I've already registered" was removed Dec 14 (D-021). "Not now" and the due-date copy are not drawn. |
| Paying by billing rule | `price_session` at Going and check-in, `pricing.void_session` on Pass/clear; silent ledger (Track charges) | Everyone when Track charges is on | covered, discounted, past the included limit, free, custom | Partial | Figma note: covered no step, end-of-period toast, at Going "pay for this practice". Code shows no step or toast at Going; charges appear only in Me › What you owe. |
| You're going toast | "You're going. Saved to your profile, so next time Going is one tap." | — | — | Present | "9 · 05.17 · You're going" toast |
| Post-Going journey (rides, matched, leave-by, Go now, practice chat, Me) | `/practices/<pid>/rides`, `/leave-by`, practice chat | Going members | — | Present | Frames 10–15 (owned by A1/A5/A6) |
| Home USAWP card + 2-week USAWP trial confirm | `components.usawp_card`, `#trialDialog` ("I will complete the USA Water Polo 2-week trial…", I confirm / Get USAWP trial membership) | Members with no number | trial offered or not | Missing on A2 | Possibly on A6 (not searched). Aquatic-only copy (all-sports rule). |
| Schedule card sport status | `sport_card_status`: Going / Eligible to register / Verification required / Payment required | Members | 4 | Not checked | A3 (not searched) |
| Uncleared can still go; clearance shows only at check-in | `hold_reason`, `checkin_info` | Uncleared | — | Present | The Uncleared note and A7 cover it |

##### Gaps in A2, ranked
1. **Plans with approval: members can't apply in code.** Figma has it ("Going · Plans with approval", "Apply · Financial aid / Military"), so it is New in Figma, not a merged-file gap. No route creates a `plan_applications` row (only `scripts/render_screens.py` seeds one). The review side (A7/A9 `/plan-requests/<id>`) is live, so its queue can only fill from seeds. Build this, not just draw it.
2. **Waiting for approval (D-075) read-only state** is missing on A2 and Refusals. A pending member gets a toast on every Going or chat attempt, plus a Home notice. Affects every group that turns on approval. Code: app.py:3695–3713, app.py:32.
3. **Several club documents in the first-Going sheet** are Missing. Only one sport waiver is drawn, and members sign every pending club document in that sheet. Code: `flows2.SIGNUP`, `clubdocs.pending`.
4. **Membership drawer (`#goingMemSheet`)** is Partial ("I've already registered" removed Dec 14, D-021). It is the most-seen payment prompt for non-members. Code: app.py:20511–20580, ui.py:2822–2826.
5. **Participate states missing:**
   - Verification required (scenario C): a hard block that stops Going.
   - Payment verification needed: shown while a payment check is pending.
   - Expired copy.
   - Code: `sportspay.participate_page`, app.py:12051.
6. **D-114 auto-trial drawn wrong.** 8e shows a plan list and says "free week". It should show no plan list, the "2-week free trial started" toast, and no insurance until the trial ends.
7. **Billing-rule feedback:** the code shows no price or toast at Going. Figma has Member price and Club fee due steps that code lacks (New in Figma). Decide which one wins before the rework.
8. **Home USAWP card + trial dialog:** missing here, and aquatic-only. It needs an all-sports insurance version, or confirmation that it moved to A6.
9. **Notifications ask:** code has the Home card only, with iOS and denied states. Figma draws join steps.
10. **Return-to-event after join** (from `/register` or Lineup) is not drawn.

---

#### A7 Check-in (merged page: A7 · Check-in 246:198604)

**Code:**
- Check-in: `/admin` (`admin`, `checkin_html`, `checkin_card`, `checkin_line`, `CHECKIN_JS`, `#ckSheet`, `#ckDate`), behind `checkin_required` (`can_host_practice`: admins, Board, active coaches, Admin lite).
- Person sheet: `/chat/person/<id>?ck=&ev=` (`person_manage_groups`, app.py:7536).
- Other pages: `/members/<id>/notes` (`staff_notes`), `/plan-requests/<id>` (+ `?change=1`), `/expiring` (`expiring_html`), `/requirements` (retired: 301 → `/manage/club/programs`), `/practices/<pid>/wrap`.
- Entry points: Manage check-in tiles (`manage_checkin_tiles`, D-104/D-120), practice Info Who's going name tap for hosts (ui.py practice page, commit 90235fa).

**Flows captures:** per Coverage gaps, "check-in filtered to Going" and "check-in 403" were captured. `#ckSheet` and the person sheet were not reached.

**2.0 doc:** "Check-in Hold + walk-in" (reason line, Hold confirm), "Walk-in QR + Wrap up buttons on check-in", and Wrap up 08.10.

**Merged sections:** "Coach and Admin lite" (going, here, walk-in search, person: Recipe/Person·Coach, pending request, review request: Recipe/Review application, desktop, tablet). "Admin, Board and Owner" (same plus Expiring, Requirements; person: Recipe/Person·Admin).

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Check-in · Going list + Going/Here/Pass metrics | `checkin_html`, `components.checkin_row`, `metric_row` | Coach, Admin lite, Admin, Board, Owner | rows, empty "No one has said Going yet." | Present | "Check-in · going" in both role rows |
| Here + Undo | POST `/admin` action=undo; toast "Undid check-in for X." | same | empty "No one is checked in yet." | Present | "Check-in · here" |
| Pass tab | `seg` filter `pass` | same | empty "No one has passed." | Partial | No Pass frame |
| Date chips Today · next session · Pick a date | `components.filters`; `#ckDate` sheet (Show / Cancel) | same | picked date | Partial | No `ckDate` overlay on any frame |
| Event chips when a day has more than one event (D-063) | second `filters` row | same | — | Not checked | Frame text not read |
| Week swipe; "Nothing on {date}" empty | `?week=&near=`, `checkin_week` | same | empty week | Missing | No frame |
| Walk-in search (live, D-108) | `?q=`; callout "Checking in marks them Going · Walk-ins get the same check as everyone"; empty "No one matches" | same | results, no match | Present | "Check-in · walk-in search" |
| Row status lines | `checkin_line`: Not cleared · X missing/expired → **Fix**; Pending · check in progress; "{item} expires in N days"; New · first visit; Didn't say Going · Cleared; Said Pass · Cleared; Cleared · {plan}; Checked in {time} · Drop-in/Guest → Undo | same | 9 | Not checked | Frame text not read |
| Check-in sheet (`#ckSheet`, D-064) | `data-ckflag` → "Check in {first}?"; Drop-in / Guest radios for non-members; flags USA WATER POLO (# missing), PAYMENT ("Picked X. Not recorded yet."), WAIVER; "Check in anyway" (noted for the board) / Not today | Coach and up, for non-members or flagged people | no flags + visit, 1–n flags | Missing | No sheet overlay on any A7 frame; flows-map row 5 says "not in Figma". D-064 keeps it. |
| Fix → Edit membership | Fix row → `/admin/member/<id>?edit=1` | Admin / staff | — | Partial | Only reachable through the person sheet; the Fix meta is not drawn |
| Person sheet · event row | Check in / Undo; "Checked in {time} · by {name}" | Coach and up | in, not in | Present | Recipe / Person · Coach and · Admin. Details not verified. |
| Person sheet · Membership group | USA Water Polo (#, valid until → edit); Liability waiver status pill; Paying member (Change for Board/Admin/Owner); Plan request Review row; Charges (owed / upcoming) | Coach (read), settlers (Change, Charges) | per row | Present | The A7 Admin note names Edit, Change on Paying member and Roles (D-127). Charges row not verified. |
| Person sheet · Roles (admin) | `person_role_rows` | Admin, Board, Owner | — | Present | Named in the note (D-127) |
| Person sheet · Season | Attendance (n practices, last date), Trial (active · ends / finished), Staff notes, Emergency contact (admins only) | Coach and up; emergency contact admins only | — | Not checked | Recipe text not read |
| Staff notes (pushed view) | `/members/<id>/notes`, `components.pushed_view`; "Only coaches and admins see these"; toast "Saved notes for X." | Coach and up | empty, saved | Missing | No frame or overlay |
| Pending plan request row | `checkin_html`: "Pending · {plan} · Review" → `/plan-requests/<id>?back=` | Settlers; coaches when approvers = admins_coaches | — | Present | "Check-in · pending request" in both rows |
| Review request | `plan_request`: answers, Note to {first}, Approve / Change plan; the note goes as a DM; "Already decided" | same | decided | Present | Recipe / Review application |
| Change plan (pushed) | `?change=1`: plan choices, note, Save change | same | no other plan: "Add another plan first." | Partial | No frame |
| Expiring | `/expiring?days=30/60/90`; rows "{item} · N days left / expires today / expired N days ago" → Check; empty "Nothing runs out in N days"; callout "Check each person on Sport:80 … A daily report goes to admins." | Admin, Board, Owner | 3 windows, empty | Present | "Expiring" in the Admin row. The callout's daily-report claim is false: `daily_expiry.py` prints a report and posts in-app reminders; it emails no one. |
| Requirements | `/requirements` → 301 `/manage/club/programs` (retired; per sport, D-126) | Admin | — | Present (stale) | "Requirements" frame still on A7. In code it lives in Group settings › Sports & venues. |
| Check-in for Lineup events that day | `admin_day_events`, `mark_event_going` (lineup_rsvps) | Coach and up | — | Not checked | — |
| Checking in charges the session (Track charges) | `price_session(... "checkin")` | — | — | n/a | Invisible |
| Entry points | Manage Check-in tiles (Wide or one Square per sport, D-104/D-120); practice Info Who's going name tap (host) → person sheet with check-in; Manage schedule "Check in" | Coach and up | — | Not checked | Not on A7; A1 / A9 not searched |
| Wrap up | `/practices/<pid>/wrap`: attended / no-show / walk-in counts, admin note, recap posted to practice chat, Close ("Practice closed.") | Coach and up | open, closed | Missing on A7 | A1 not searched |
| Desktop / tablet | — | Coach | — | Present | "Check-in · going · Desktop / Tablet" (Coach row only) |

##### Gaps in A7, ranked
1. **Check-in sheet `#ckSheet`** (Drop-in / Guest, the USA WATER POLO / PAYMENT / WAIVER flags, Check in anyway) is not drawn. Coaches see it for every non-member or flagged walk-in, every session. Code: app.py:17280–17345 (`checkin_card` flags), app.py:17725–17749 (sheet + JS).
2. **Row status lines and Fix** were not verifiable. Make sure all nine states (especially Not cleared → Fix, and Pending check) are on the going frames. Code: `checkin_line` app.py:17259.
3. **Staff notes pushed view** is missing. Coaches write these in the person sheet. Code: app.py:17537.
4. **Wrap up** is not on A7 (and A1 was not checked). Code: app.py:21108.
5. **Pass tab, Change plan, Pick-a-date sheet, week swipe and empty day** are Partial or Missing.
6. **Expiring callout copy** promises a daily admin report that doesn't exist (no email is sent). Fix the copy or build the report.
7. **The Requirements frame is stale** against D-126. Remove it from A7 or point it to Sports & venues.

---

#### Refusals (merged page: Refusals 247:190475)

**Code:**
- There is no `@app.errorhandler(403/404/500)`; only 413 is handled. So every `abort(403)` renders Flask's bare "403 Forbidden" page. That is 94 sites in app.py, plus every route behind the role decorators: 102 `@admin_required`, 2 `@checkin_required`, and `_cmp_organizer_or_403`.
- The only designed refusal is Coaches room (`/chat`, app.py:6793, A5·27), returned with a 403 status.
- Other refusal-like states:
  - Signed-out `login_required` redirects to `/login?next=` (keeps `rsvp=`).
  - Removed members go to `/rejoin`.
  - Waiting-for-approval shows a toast.
  - Locked practice chat returns a JSON 403 plus the banner "Read-only · this practice ended."
  - A blocked DM returns a JSON 403.
  - Assorted flash refusals.

**Flows captures:** "Manage 403" (all member roles), "check-in 403" (Practice coach), "People returns 403" (Coach, Admin lite), all as bare pages.

**Merged sections:** Guest (Member link · signed out, Chat · signed out) · Pending (Before setup) · Members (Manage, Coaches room) · Practice coach (Check-in) · Coach (People, Plans & payments) · Board/Admin/Owner (Removed from group) · Admin lite (People).

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Generic refusal / not-found fallback | none: Flask default "Forbidden" / "Not Found" | Anyone hitting any of the ~200 gated routes | 403, 404 | Missing | The page rule "never a dead end" has no generic pattern for routes not drawn individually |
| Member link · signed out | `login_required` → `/login?next=…&rsvp=` | Guest | — | Present | Figma draws a refusal with Sign in / Join; code just redirects to Sign in |
| Chat · signed out | same redirect | Guest | — | Present | — |
| Waiting for approval (read only) | toast "You're waiting for approval. Chats and Going open once you're approved." + Home notice | Pending (approval on) | pending, declined | Missing | The Pending row draws "Before setup" instead (see below). Possibly on A10. |
| "Before setup: Going waits until setup is done" | **not in code**: setup is optional; Going is never blocked by setup | Pending | — | New in Figma | Drawn but not live, and contradicts code |
| Manage refusal | `/manage` → `can_open_manage` → 403 | Members | — | Present | "Manage". Code is the bare 403. |
| Coaches room | `/chat?c=coaches` / `coach:` → "This room is for coaches and admins · Ask the coaches from Ask the club instead." | Members | — | Present | "Coaches room" |
| Check-in refusal | `checkin_required` → 403 | Practice coach, members | — | Present | "Practice coach · Check-in". The member case is not drawn (low). |
| People refusal | `/members*`, `/expiring`, `/admins` (`admin_required`) | Coach, Admin lite | — | Present | "Coach · People", "Admin lite · People" |
| Plans & payments refusal | `/manage/pricing*`, `/manage/club/plans*` (`admin_required`); `/manage/club/plans/tracking` | Coach, Admin lite | — | Partial | Drawn for Coach only. The Admin lite note mentions pricing and charges, but only People is drawn. |
| Charges refusal | `/members/<id>/charges` (`can_settle`) | Coach, Admin lite | — | Missing | — |
| Plan request refusal | `/plan-requests/<id>` (`can_review`) | Coach on an admins-only plan | — | Missing | Low: the row is hidden for them |
| Group settings / tools for Admin lite | `/manage/club/*`, `/manage/email*`, `/manage/tools/*`, export (`admin_required` = `is_admin` or Board; **Admin lite excluded**) | Admin lite | — | Missing | The Figma note says "Admin lite runs … group settings and tools". Code refuses most of them with a bare 403 (only `/manage/club/g/<key>` and `/manage/area/<area>` let staff in, filtered). Verify which is right. |
| Removed after a long break (D-116), or left from Settings (D-155) | `/rejoin`: "You were away a while · You were taken off {club}'s roster… · Rejoin {club}"; after leaving, "You left {club} · Your history is still here…" | Removed member | — | Partial | Figma draws "Removed from group … Find or join a group" (admin removal). The rejoin screen is not drawn. |
| Lineup host-only actions; hidden events | `/lineup/<eid>/edit`, `/email`, `/interest` setup, `/shifts` add → 403; unseen event → 404 | Members | — | Missing | Low: buttons hidden |
| Competition organizer-only | `_cmp_organizer_or_403` | Non-organizers | — | Missing | A11 (not searched) |
| Poll edit / end, poll in locked chat | 403 | Non-creator; locked chat | — | Missing | Low |
| Practice chat read-only (7 days after) | banner "Read-only · this practice ended."; JSON 403 on send | Everyone | — | Not checked | A5 (not searched) |
| Blocked DM | JSON 403 "This chat is blocked." | — | — | Not checked | A5 |
| Weather request (non-staff) | `_weather_request` 403 | Members | — | Missing | Low |
| Inline refusals (flash / toast) | "Tap Going first to ask for or offer a ride." · "That request isn't open to you." · "You can only submit a membership number 3 times per hour." · "The last admin cannot be removed." · "This practice is cancelled." · "Registration stays closed until the free-trial requirements are met." | various | — | Missing | Not on Refusals; owners A1/A6/A9/W3 not searched |
| Platform admin `/regulars*` | 404 (hidden) | non-Regulars admins | — | n/a | Intentionally hidden |
| Machine endpoints `/api/expiring`, `/api/practice-reminder/tonight` | key check → 403 | cron | — | n/a | Not UI |

##### Gaps in Refusals, ranked
1. **No generic refusal page in code or Figma.** Every role refusal except Coaches room is Flask's bare "Forbidden" page (captured as such). Members hit this on Manage, and coaches on People and Pricing. Design one generic refusal (what it is, who it's for, one way forward) and wire an `errorhandler(403)` (and 404). Code: app.py (no handler; 94 `abort(403)` sites).
2. **Waiting for approval** is not drawn; "Before setup" is drawn instead, and that state doesn't exist in code.
3. **Admin lite scope conflict.** The Figma note says Admin lite runs group settings and tools; code gives Admin lite a 403 on `/manage/club/*`, email and tools. Settle the rule (D-025 covers pricing only), then draw the right refusals.
4. **Rejoin (D-116)** is not drawn.
5. **Charges and plan-request refusals** for Coach and Admin lite.
6. Inline flash refusals have no designed toast or inline states (low, spread across areas).

---

#### Email (merged page: Email 247:204472)

**Code:**
- Sending: `send_email` (app.py:4043; HTML only when `mailhtml.html_emails_enabled()`; optional `.ics`).
- Templates: `mailhtml.py`.
- Club email builder sends: `clubemail.py`, plus `_email_send_one` / `_email_deliver` / `run_scheduled_emails` / `run_repeat_emails`.
- Scheduler (`start_scheduler`):
  - `run_notify_jobs` every 15 min: reminders, expiry, nudges, auto-RSVP, leave alerts, scheduled club emails, People over time.
  - `run_signup_confirm_job` every 1 min.
  - `run_chat_email_job` every 5 min.
  - Weather every 30 min.
  - Daily sheet sync.
- Club switches (`AUTO_SWITCHES`: expiring, signup_confirm, chat_email, nudges; D-118 Automated communications).
- `daily_expiry.py` (cron script: prints the expiry report, and with `--remind` posts **in-app** reminders; no email).
- Admin test sender `/admin/email-test` (`mailhtml.preview_catalog`).
- There are **no password emails.** Sign-in is a magic link only (Coverage gaps confirms "no password and no reset route").

**Flows captures:** page 15 = 32 renders of the preview catalog (not sent). Chat, poll, request-resolved, signup-batch and event-cancelled emails postdate the capture.

| Feature | Code | Who gets it | States / trigger | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Member sign-in link | `send_link` → `mailhtml.sign_in_html`; subject **"Your {group} login link"**; plain text "Tap to sign in to {group} … {group's full name}" (Dec 14, 2026; was Grunions in every group) | Member | 15 min, once; throttled per IP and per email; same "Check your email" screen | Present | "Email · Sign-in link". |
| Regulars account sign-in link (no club, D-093) | `_send_account_link` "Your Regulars sign-in link" (plain text only) | Visitor account | — | Partial | Only the member link is drawn |
| Confirm your Regulars account | `/account/new` → "Confirm your Regulars account" (plain text) | New visitor account | — | Missing | — |
| You're going (single) | `_send_signup_single` → `practice_signup_html` + `.ics` + Google Calendar link; queued 1 min (`practice_signup_queue`); off if reminders are off or the club switch is off | Member who taps Going / registers / is checked in | — | Present | "Email · You're going" |
| Signed up for several practices (batch) | `_send_signup_batch` → `practice_signup_batch_html` ("You're signed up for 12 … practices", up to 20 rows, `.ics` for all) | Member with 2+ queued | — | Missing | — |
| Practice reminder | `_deliver_practice_reminder` → `practice_reminder_html`, "Sign up for practice"; per club settings (hours, evening before, whole team or going only); manual Send from `/manage/club/reminders`; `/api/practice-reminder/tonight`; unsubscribe `/practice-reminders/off/<token>` | Team or Going | email / in-app / both / off per member | Present | "Email · Practice reminder". The Figma note says "with the coach's notes"; code has no coach notes in it. |
| Practice cancelled | `notify_practice_cancelled` → `practice_cancelled_html` (reason) | All members | — | Present | "Email · Practice cancelled". Plain text ends "Grunions Water Polo". |
| New on the schedule | `notify_practice_published` (plain text; "New on the schedule · N dates") | Joined members with email reminders on | — | Missing | — |
| Lineup new event | `announce_lineup_event` → `lineup_new_html` (banner, kind label, I'm going / Interested / Volunteer / View; host, cost, organizer note "Note from X"); auto on publish; manual "Email everyone" or Test from Edit (`/lineup/<eid>/email`); off via `lineup_email`; logged in `lineup_emails` | Everyone (lineup_email on) | auto, manual, test, with/without note | Present | "Email · Lineup event". Manual / test / note variants not verified. |
| Lineup event cancelled | `email_lineup_cancelled` → `event_cancelled_html` (reason) | Lineup-email members | — | Missing | Nothing on the Email page |
| Membership (insurance) expiring 7 / 1 / 0 days | `deliver_expiry` kind=membership → `expiry_html`; text "Your **USA Water Polo** membership expires…"; "Get a USAWP membership" link; plain text "Grunions Water Polo" | Members with a valid-until date | 7, 1, today | Present | "Email · Insurance expiring". Code copy is USAWP-only (D-118 says insurance is per sport). |
| Insurance expired (after the date) | not sent (only 7/1/0) | — | — | New in Figma | "Email · Insurance expired" has no sender in code |
| SafeSport expiring 7 / 1 / 0 | `deliver_expiry` kind=safesport | Members with the requirement | — | Present | "Email · SafeSport expiring" |
| Background screening expiring 7 / 1 / 0, and expired (day after) | `deliver_expiry` kind=background (coaches only; −1 = expired) | Coaches | 4 | Partial | Expiring drawn; the expired variant isn't |
| Free trial ending 7 / 1 / 0 | `deliver_expiry` kind=trial: "Your 2-week USAWP trial ends…" | Trial members not verified | 3 | Present | "Email · Free trial ending". USAWP-only copy. |
| Unread team-chat digest | `run_chat_emails` / `send_chat_email` → `chat_unread_html` (messages unseen 30 min, last N shown, "+N earlier"); off via `/chat-emails/off/<token>` or Notifications; club switch | Chat members not watching | — | Missing | Not on the Email page (A5 not searched) |
| New poll | `send_poll_emails` → `poll_html` (questions, pick one / any, closes); off via `poll_email` | Chat members except the author | — | Missing | Not on the Email page (A5 not searched) |
| Request resolved | `email_request_resolved` → `request_resolved_html` (thread excerpt, "Open the request and tap Reopen") | Member who asked | — | Missing | — |
| Weather heads-up | `_weather_send_email` → `render_v2` "Heads up" ("Weather update: {practice}") | Everyone in the sport | from the weather request (Send email) | Missing | A3 / A5 not searched |
| Club email builder sends (newsletter, scheduled, weekly repeat D-084) | `_email_send_one` / `_email_deliver`: `clubemail.render`, open pixel `/e/o`, click tracking `/e/c`, unsubscribe `/e/u/<token>`; scheduled and repeat runs; test to self from Preview | Audience chosen by the admin (not opted out) | draft, scheduled, sending, sent, bounced | Present | "Email · Newsletter (email builder)". The builder UI belongs to Manage. |
| Unsubscribe pages | `/e/u/<token>` (T["email_unsub"]: "Unsubscribe / Unsubscribed · Practice and account emails still come through."); `/chat-emails/off/<token>` and `/practice-reminders/off/<token>` (bare unstyled `<p>`) | Recipients | before, after, invalid link | Missing | Not drawn. Two of the three are unstyled HTML. |
| Visitor message → club staff | `_vreq_tell_club` (plain text "{line}: {subject} · Reply: …") | Club staff in the audience | — | Missing | D-093 |
| Club replied → visitor | `_vreq_tell_visitor` ("{dest} replied: {subject}") | Visitor | — | Missing | D-093 |
| Start a group: "New team to approve" | `start_team` → Regulars admins (plain text) | Platform admins | — | Missing | Also uses "team" wording (Q-306 says "Start a group") |
| Start a group approved or declined | `regulars_team` ("{name} is approved" / "About {name}") | Requester | approved, declined | Missing | "team" wording |
| Setup invites "Join {club} on Regulars" | `club_setup` act=invite (plain text) | Imported people | — | Missing | A12 (not searched) |
| Admin email test tool | `/admin/email-test?email=&to=` sends any catalog template | Admin | list, sent, errors | n/a | Dev or admin tool; not designed |
| Join request / verify / verification result | push only (`notify_join_request`, `notify_new_verify_request`, `notify_verification_result`) | — | — | n/a | No email |
| Stale-request nudge, auto RSVP ask, leave-by | push / notice only | — | — | n/a | "No email" in code |
| `daily_expiry.py` | prints the report; `--remind` posts in-app reminders | Admin cron | — | n/a | Not an email ("Wire the output to email later") |

##### Gaps in Email, ranked
1. **Unread chat digest and New poll emails** are not on the Email page. Every chat member gets them weekly. Code: app.py:19672 and 20348; `mailhtml.chat_unread_html`, `poll_html`.
2. **Signed up for several practices (batch)** is missing. It is sent whenever someone says Going to 2+ sessions within a minute. Code: app.py:20042.
3. **Lineup event cancelled** and **New on the schedule** are missing. Code: app.py:11544 and 13545.
4. **Request resolved** and **Weather heads-up** are missing. Code: app.py:~8030 and 19511.
5. **Unsubscribe and turn-off pages** are missing; two are unstyled. Code: app.py:12761, 15243, 19738.
6. **Account and visitor emails** (Regulars account sign-in, Confirm account, visitor ↔ club, Start a group approve/decline, setup invites) are missing. They are plain text in code.
7. **Copy debt to carry into the rework:**
   - ~~The sign-in subject "Your Grunions login link"~~ and ~~"Grunions Water Polo" plain-text footers~~: each group's own name since Dec 14, 2026.
   - USAWP-only expiry and trial copy and "Get a USAWP membership" (vs per-sport insurance, D-118).
   - Practice-reminder defaults "Water Polo" / "the pool".
   - "team" in Start a group emails.
8. **Background screening expired** is not drawn.

---

#### New in Figma, not in code (brief)
- **A2 · Going · Plans with approval + Apply (Financial aid, Military):** there is no member apply route in code (the review side exists).
- **A2 · Going · Member price** ("$16 for this practice… 20% off"): code charges silently; no step.
- **A2 · Going · Club fee due** ("Before your first practice · Due first"): `due_rule=first_going` is a setting only; no Going step.
- **A2 · join steps 4–5** (Notifications ask, System prompt) as join steps: code has only the Home card.
- **A2 · 8c sport waiver** (per sport): code has one club waiver plus club documents.
- **Refusals · Pending "Before setup":** code never blocks Going on setup.
- **Refusals · Removed from group** (admin removal, "Find or join a group"): code has the D-116 rejoin screen only. What a member removed by an admin sees was not traced.
- **A7 · Requirements:** retired in code (301 to Sports & venues, D-126).
- **Email:** these are drawn but never sent by code (some templates exist in `mailhtml.py` only as preview-catalog entries):
  - Schedule change, You passed (`rsvp_not_going_html`), Coach roster, Registered (`lineup_registered_html`), Event reminder (`event_reminder_html`).
  - Membership confirmed (`membership_confirmed_html`), Free trial started (`trial_started_html`; D-114 uses a toast), Insurance expired.
  - Payment received, Bill coming, Club fee due, Request approved, Plan changed. Code sends the approver's note as a chat DM, not an email.

#### Possible drops to confirm
- `#goingMemSheet` "I've already registered" was removed from code Dec 14 (D-021).
- The Trial note on merged A2 says "free week"; D-026 says always "2-week free trial".

### G3 · Chat and Me

Read-only audit, Dec 14, 2026. Code: the repo main @ 07ea444. Merged file 1EEHL6aiLXSrCofvBryMqm: pages A5 · Chat (247:190428) and A6 · Me (247:190441) read in full (sections, role notes, frame names, overlay instances, visible text of 40+ frames); A9 Manage (223:12), A14 Discover & networks (247:270864) and A10 Access (247:47820) searched by frame name for chat, thread, network, visitor and weather.

**Limits (be aware):** the Figma MCP call limit was reached partway through. As a result:
- **Not checked:** flows captures (za2gIOHLfOZyYCWqp6rc4Z); Regulars 2.0 (X1hA7Tpq3qoRN9fKMPEw3R); A2 Member flow (to see whether the insurance number sheet lives there); the text inside A9's Threads/Network frames; library component states (the composer's Listening state, the emoji picker, the photo lightbox).
- Rows that depend on these say "not checked". Code-side inventory is complete for both areas.

Status key: Present / Partial / Missing / Dropped / n/a (lives in another area, or is not a screen).

#### A5 Chat (merged page: A5 · Chat)

Code:
- Routes in app.py: `/chat` (`?view=list|practices`, `?c=` team · coaches · coach:<sport> · board · th: · xb: · grp: · dm: · ch: · ask: · req: · practice:), `/inbox?place=me`, `/chat/{follow,mute,pin,read,leave,rejoin,hide,block}`, `/chat/info`, `/chat/channel-delete`, `/chat/channels`, `/chat/dm`, `/chat/person/<id>`, `/chat/requests` (+ `/resolve`, `/reopen`, `/assign`), `/api/messages` (+ react, reactors, edit/delete, typing, reactions), `/polls/new`, `/polls/<id>` (+ edit, end), `/chat/polls`, `/api/polls/<id>/draft`, `/api/polls/sticky`, `/messages`, `/messages/<id>` (+ resolve), `/t/<slug>/message`, `/manage/visitor/<id>` (+ resolve), `/manage/club/threads*`, `/n/<tid>`.
- Templates and helpers: `T["chat"]`, `T["poll_new"]`, `T["poll_page"]`, `T["poll_edit"]`, `T["chat_polls"]` (ui.py); `team_chat_html`, `personal_chat_html`, `_inbox_role_sections`, `_actions_bundle`, `_request_dialog`, `requests_list_html`, `_request_resolve_bar`, `_assign_sheet`, `_channel_sheet`, `_pick_people`, `_new_chat_sheet`, `practice_picker_html`, `channels_html`, `_weather_actions`, `xb_api`.
- Modules: polls.py, xthreads.py, visitors.py.

Merged file:
- A5 sections: Member roles (Pending–Cleared, Practice coach) with 40 frames; Coach and Admin lite (25); Admin, Board and Owner (22, 35, 36, 37); Board (networks, marked "LATER").
- A9 Group settings › Communication: Chat threads, Coaches chat, Board chat, New thread (+ open), New network (+ public), Network · Bay Area boards (+ invited), Invite a group, Automated communications. Tools · Weather tracking.
- A14: Group page · message, message thread, Regulars account · create, Messages · Regulars account (no group), Network page · public, Network page · another club's board.

Flows captures: not checked. 2.0: not checked.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Chat list (team) | `/chat?view=list` · `team_chat_html` | all | unread, muted, pinned first | Present | A5 · 1 (+ Coach) |
| Personal messages row | `team_chat_html` → `/inbox?place=me` | all | N unread · names | Present | A5 · 1 |
| Practice chat tile (next practice you're Going to) | `team_chat_html` event_tile | all | N new | Present | A5 · 1 |
| Following a practice (not Going) row + Leave | `chat_follows`, POST `/chat/follow` | all | — | Missing | No frame shows Following or Leave |
| No practice chat right now + Past practices · N row | `team_chat_html` else-branch | all | empty | Missing | Not drawn |
| Team channels (#everyone + official) | `chat_channels` kind=official | all | last line, "You're a member", unread, Muted | Present | A5 · 1, 31 |
| Pin to top / Unpin | POST `/chat/pin`, `_pins_first` | all | pinned / not | Present | Item in 18 · Chat actions and 34; pinned order not shown |
| Long-press / right-click a row → Chat actions | `_actions_bundle` (pointerdown 480ms, contextmenu) | all | from list adds Mark as read | Partial | 18 opens from a thread; the from-list variant (with Mark as read) isn't drawn |
| Left channels · Rejoin | `_without_hidden`, `_rejoin_form`, POST `/chat/rejoin` | all | left | Missing | No Left section. Code's flash also says "rejoin from Browse channels", which doesn't exist |
| Coaches section: each sport's coaches chat + "<Sport> requests" row | `_inbox_role_sections` | coach (assigned sports); legacy room for coach with no sport | open count / "No open requests — nice." | Missing | 1 · Coach shows the member list (Ask the group rows) and no Coaches section |
| Admin section: Board room + Board requests; admins see every sport's coaches chat ("you can view it") | `_inbox_role_sections` | board, admin | — | Missing | Not on any A5 list frame (Board room appears only in Me › Chat, 23) |
| Threads section (role threads th:) + "<Thread> requests" row | `_inbox_role_sections`, `my_threads` (D-081) | roles in the thread | thread blurb before 1st message | Missing | Managed in A9 Chat threads; never shown in the Chat list |
| Ask the club: The board, <Sport> coaches, Your requests | `_ask_rows`, `_requests_inbox_meta` | members | badge, status line | Present | A5 · 1 "Ask the group" |
| Ask the club: askable threads ("Ask the people in it") | `_ask_rows` → `_askable` (D-081/D-092) | members | — | Missing | Not drawn |
| Coach's Ask the club = "Request the board" only | `_inbox_role_sections` | coach | board requests on/off | Missing | 1 · Coach copies the member rows (Volleyball coaches, Your requests), which code doesn't show a coach |
| Thread view (#everyone): bubbles, time bursts, event lines, Load earlier | `T["chat"]`, `/api/messages` | all | — | Present | A5 · 2 |
| Thread top bar (mark, name, "N people · club", ⋯; tap name = actions) | `_thread_bar`, `_thread_subtitle` | all | per chat kind subtitles (ended, cancelled, To/From · status) | Present | 2, 10, 26, 34 |
| Composer: Empty / Typing / Send, + | `T["chat"]` (D-046/047) | all | disabled when locked | Present | 2, 6 |
| Dictation mic (Listening) | `#micBtn`, SpeechRecognition | all, where the browser supports it | listening | not checked | Library composer state not inspected |
| Someone typing | `/api/typing`, X-Chat-Typing (D-094) | readers | 1 / 2 / several | Present | 6b · Someone typing |
| Reply | `#quoteBar` | all | — | Present | A5 · 7 |
| Edit (+ "edited") | `#editBar`, POST `/api/messages/<id>` | sender | — | Present | A5 · 8 |
| Message actions · theirs (quick reactions, Reply, Copy text, Report) | `#actSheet` | all | — | Present | A5 · 3 |
| Message actions · mine (Edit, Seen by, Delete) | `#actSheet` | sender | — | Present | A5 · 4 |
| More emoji (+ → picker) | `.rg-reactmore`, `#emojiMore` | all | open | not checked | Not visible in frame text; icon-level check not done |
| Reaction pills · Who reacted | `/api/messages/<id>/reactors`, `#whoSheet` | all | — | Present | A5 · 28 |
| Seen by › Person | `#seenSheet` → `/chat/person/<id>?sheet=1` | sender | — | Present | 5, 5b |
| Delete message confirm | `#delConfirm` | sender, admin | — | Present | A5 · 29 |
| Report → opens Ask the club, subject "Report a message" | `#actReport` handler | not sender | — | Partial | The Report item is drawn; where it leads isn't |
| Photo messages | `/api/messages` image | all | Sending…, sent | Present | A5 · 9 |
| Photo actions (Save photo) | `#actSheet` photo | all | — | Present | A5 · 33 |
| Photo lightbox (full view + Save photo) | chat JS `.lightbox` | all | — | Missing | No frame (library not checked) |
| Add to chat (Take photo · Choose photos · Poll) | `#attachSheet` | all | poll hidden where polls are off or the chat is locked | Present | A5 · 11 |
| Desktop attach (Add an image drop zone, Choose from computer, New poll), paste, drop veil | `.attachwide`, `#dropveil` | all ≥768 | idle / hot / error | Partial | Only "Desktop · Drop a photo" is drawn; the wide attach dialog and its error line are not |
| Send pending / failed | chat JS "Sending…", error JSON | all | — | Missing | Not drawn (low impact) |
| Read-only practice chat | `practice_chat_locked` (7 days) | all | locked | Present | A5 · 10 |
| Practice chats (search, Tonight / Up next / Earlier, Lineup events, cancelled, Read-only) | `/chat?view=practices` | all | empty: "No practice chats yet" | Present | A5 · 30 (empty state not checked) |
| Chat actions · channel (Channel info, Mute, Pin, Polls, Leave) | `#chatActions` | all | Leave hidden for #everyone, required and permanent rooms | Present | A5 · 18 |
| Chat actions extras: Mark as read (list), Channels (coach/admin), Edit channel, Delete channel | `#chatActions` | coach, admin | — | Partial | 18 · Chat actions · Coach shows the member set. Edit channel is drawn as 35; Channels, Mark as read and Delete channel aren't in any menu |
| Channel info page | `/chat/info` | all | why you're in it, mute note | Missing | Only the LATER "Network · channel info" exists |
| Delete channel (type the name to confirm) | `#actDeleteForm`, POST `/chat/channel-delete` | admin | error flash | Missing | Not drawn |
| DM actions (View profile, Mute, Pin, Block, Delete chat) | `#chatActions` kind=direct | all | — | Present | A5 · 34 |
| Blocked DM (hidden from list; "This chat is blocked.") | `/chat/block`, `_dm_blocked` | all | blocked | Missing | No blocked state |
| Mute (1h · 8h · Until tomorrow · Until I turn it back on · Unmute) | `/chat/mute` | all | muted shows Unmute | Present | A5 · 19 (Unmute state not drawn) |
| New chat menu (New message · New group · New channel) | `_new_chat_sheet` | all; New channel for coach/admin | — | Present | A5 · 20 |
| New message picker (1:1) | `_pick_people` mode direct | all | search, empty "No one on your teams by that name" | Present | Same Pick people recipe |
| New group → Group name (optional) → Create | `_pick_people`, POST `/chat/dm` | all | Next · N, name step | Partial | 21 shows the pick step only; the Group name / Create step isn't drawn |
| Group DM thread (grp:) | `/chat?c=grp:` | members of it | — | Partial | Row in 23 (Carpool · Fountain Valley); thread not drawn |
| New channel / Edit channel (Who's in, Who can post, Settings) | `_channel_sheet`, POST `/chat/channels` | create: coach, admin; edit: admin | — | Present | A5 · 22, 35 |
| Channel Who's in push views (By sport / By role / Pick people) | `_CHANNEL_VIEWS_JS` (D-052) | — | — | not checked | Recipes not inspected |
| Channels page | `/chat/channels` · `channels_html` | coach, admin | — | Present | A5 · 31 |
| Coaches room · not for you | `/chat` 403 | members | — | Present | A5 · 27 |
| Coaches chat thread (per sport; "N coaches · Admins & Board can view") | `coach:<sport>` / `coaches` | coaches; admins/board read | off when disabled in Staff | Missing | Only the refusal is drawn |
| Board room thread | `/chat?c=board` | board | off when disabled | Partial | Row in Me › Chat (23); thread not drawn |
| Role thread (th:) conversation | `/chat?c=th:` | roles in it | — | Missing | Not drawn on A5 |
| Personal messages (Me › Chat): Direct, Board room, Threads, Requests | `personal_chat_html` | all | empty "No messages yet" | Partial | 23 has Direct, Board room and Requests; the **Threads** group and the empty state are missing |
| DM thread | `dm:` | 2 people | — | Present | 34 background |
| Your requests (member) | `/chat?c=requests` | members | Open · N, Resolved, empty | Present | A5 · 24 |
| Staff request lists (per sport / board / thread; search; From X; Visitor rows) | `requests_list_html` sport=/audience= | coach, board, thread askers | — | not checked | 24 · Coach exists; its text wasn't read |
| Ask the club sheet (To, Which coaches, Subject, Message) | `_request_dialog`, POST `/chat/requests` | members | locked To (board / sport / thread); "not taking requests" | Present | A5 · 25 |
| Request thread, asker (Mark resolved) | `_request_resolve_bar` | asker | — | Present | A5 · 26 |
| Request thread, staff bar ("Ana is on it", Assign, Mark resolved) | `_request_resolve_bar` staff | staff | — | Partial | 36 shows the Assign sheet; the staff bar with the on-it line isn't separately drawn |
| Resolved request + Reopen ("Still need help? Reopen"; staff Reopen; "asked something after it was resolved") | `/chat/requests/<id>/reopen` | asker, staff | resolved | Missing | No resolved or reopen state anywhere |
| Assign request (several can pick it up) | `_assign_sheet` | staff | — | Present | A5 · 36 |
| Weather request actions in thread (Cancel practice · Email N · Post in #channel) | `_weather_actions` | staff on a weather request | — | Missing | A9 has Tools · Weather tracking; the thread actions aren't on A5 (A9 frame text not checked) |
| Visitor request, club side | `/manage/visitor/<id>` | who answers | resolved | Present | A5 · 37 |
| Visitor side: message sheet, thread, Messages (no club) | `/t/<slug>/message`, `/messages*` | Regulars account | — | Present | A14 Visiting a group |
| New poll (questions, One / Several, Anonymous, Let people add options, Ends, Preview) | `T["poll_new"]` | readers where `polls.enabled` | error line | Present | A5 · 12 |
| Poll attached (+ edit before posting `?from=`) | `#pollAttach`, `/api/polls/<id>/draft` | creator | — | Present | A5 · 13 |
| Poll card in chat + sticky poll bar | `components.poll_card` / `poll_bar`, `/api/polls/sticky` | readers | not voted, voted, closed | Present | A5 · 14 |
| Poll page · vote (Add an option) | `T["poll_page"]` | readers | ended toast | Present | A5 · 15 |
| Poll page · results, Change vote, Your poll (Edit, End now) | `T["poll_page"]` | creator, admin | closed | Present | A5 · 16 |
| Who voted sheet (tap a results row) | `#voteSheet` (D-048) | readers, unless anonymous | — | Missing | Not drawn |
| Polls list (Open / Closed, New poll) | `/chat/polls` | readers | empty "No polls yet" | Present | A5 · 17 |
| Edit poll | `T["poll_edit"]` | creator, admin | — | Present | A5 · 32 (Let people add options toggle missing, per flows-map) |
| Person sheet from chat (Message, Ask for a ride, stats, Teams, Going together, Drives) | `/chat/person/<id>?sheet=1` | all; staff get Manage groups | — | Present | 5b |
| Full person page (non-sheet) | `/chat/person/<id>` | all | — | Missing | Low impact; the sheet is drawn |
| Desktop / tablet panes | `<aside class=chatpane>` | all ≥768 | — | Present | Desktop · Chat, Tablet · Chat, Tablet 834 |
| Network thread in chat (xb:, names tagged with club, text only, boards only) | `xb_api`, D-083/D-095 | board | photos refused | Partial | A5 Board section is labeled LATER and draws another model (invite teams not on Regulars by email, share Lineup events) that conflicts with D-083/D-095; no club-tagged thread |
| Network management (list, New network, Private/Public, Invite by search or code, Join/Decline, approve requests, Leave) | `/manage/club/threads*`, xthreads.py | board, admin | invited, requested | Partial | A9 Communication has 6 network frames. Approve-request confirm, Visibility sheet and Leave network aren't frames of their own (contents not checked) |
| Network public page + Ask to join | `/n/<tid>` | anyone; other boards ask | requested | Present | A14 Networks |
| Role threads management (roles in it, Who answers, Allow requests, open thread) | `/manage/club/threads/<key>` | admin | — | Present | A9 Chat threads, Coaches chat, Board chat, New thread (+ open) |

##### Gaps in A5 Chat, ranked
1. Coaches chat thread and the Coaches section in the Chat list — Missing.
   - Coaches lose their daily room. Each sport's coaches chat and its "<Sport> requests" row aren't drawn; only the refusal is.
   - The coach list frame wrongly shows the member's Ask the group rows.
   - Code: `_inbox_role_sections`, `coach:<sport>`.
2. Request resolved state and Reopen — Missing.
   - Every request ends resolved: the asker's "Still need help? Reopen", the staff Reopen, and the "asked something after it was resolved" hint are undrawn.
   - Code: `_request_resolve_bar`, `/chat/requests/<id>/reopen`.
3. Admin/Board section and Board room thread — Missing / Partial.
   - The board's room and Board requests queue don't appear on the team Chat list.
   - Admins' read-only view of every sport's coaches chat isn't drawn.
   - Code: `_inbox_role_sections`.
4. Role threads (D-081) in Chat — Missing.
   - The Threads section (list and Me › Chat), its "<Thread> requests" row, the askable-thread rows in Ask the club, and the thread itself.
   - Managed on A9 but invisible where people use them.
   - Code: `my_threads`, `_ask_rows`, `personal_chat_html`.
5. Staff request bar and request lists — Partial / not checked.
   - "Ana is on it" + Assign + Mark resolved bar.
   - Per-sport, board and thread lists with search and Visitor rows (verify 24 · Coach).
   - Code: `_request_resolve_bar`, `requests_list_html`.
6. Coach's Ask the club = "Request the board" — Missing.
   - Code: `_inbox_role_sections`.
7. Weather request actions in the request thread — Missing.
   - Coaches' Cancel / Email / Post choices.
   - Code: `_weather_actions`.
8. Chat actions for staff — Partial.
   - Mark as read from the list, Channels, Delete channel (type the name), Channel info page.
   - Code: `_actions_bundle`, `/chat/info`, `/chat/channel-delete`.
9. Left channels · Rejoin; Following a practice + Leave; practice-chat empty and Past practices rows — Missing.
   - Code: `team_chat_html`.
10. Network thread in chat — Partial.
    - The merged A5 Board section is a LATER concept that contradicts built D-083/D-095 (no email invites to clubs off Regulars, no shared events; club-tagged names, text only).
    - Code: `xb_api`, xthreads.py.
11. Who voted sheet (D-048) — Missing.
    - Code: `T["poll_page"]` `#voteSheet`.
12. Blocked DM state; New group name step; Group DM thread — Missing / Partial.
    - Code: `/chat/block`, `_pick_people`.
13. Report destination, photo lightbox, desktop attach dialog, send pending/failed, full person page — Partial / Missing (lower).

#### A6 Me (merged page: A6 · Me)

Code:
- Routes in app.py: `/calendar` (`?week=&day=`, `?when=availability`, `&sheet=away`), `/availability` (windows), `/availability/{days,auto,away,fit,travel}`, `/profile` (actions photo · identity · usawp · save), `/profile/edit`, `/settings`, `/notifications`, `/privacy` (+ `/privacy/location/forget`), `/appearance`, `/rides/settings`, `/settings/leave-by` + `/leave-by/settings`, `/profile/leave`, `/me/owe`, `/inbox?place=me`.
- Helpers: `me_calendar_html`, `_me_week_items`, `your_week_line`, `me_week_html`, `me_profile_html`, `profile_sports`, `_sport_requirement_rows`, `club_role_word`, `me_edit_profile_html`, `me_settings_html`, `me_notifications_html`, `me_privacy_html`, `me_appearance_html`, `me_rides_html`, `me_leave_by_html`.

Merged file: A6 sections Pending, Uncleared, Trial, Expired, Cleared member (17 frames incl. desktop/tablet), Practice coach, Coach, Board, Admin lite, Admin, Owner. Flows captures: not checked. 2.0: not checked.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Calendar: Week strip (today outline, selected day, dots), swipe / prev-next weeks | `components.week_strip`, swipe JS | all | today, selected | Present | Me · Calendar |
| Calendar: day sections with Event rows (Going) | `_me_week_items` | all | — | Present | Me · Calendar |
| Calendar: Coaching marker | `practice_coaches` | coaches | — | Present | Calendar · Coach / Practice coach |
| Calendar: Lineup Interested rows, past "Went", competition GAME rows | `_me_week_items` | all; players on competition teams | — | Partial | No Interested, Went or GAME (competition) row drawn |
| Calendar: empty week ("Nothing scheduled this week") | `me_calendar_html` | all | empty | Present | Calendar · Pending (per section note; text not read) |
| Calendar: Your week row (days, "evenings", Away …) + Edit | `your_week_line` | all | unset: "Set the days you can usually play" | Present | Me · Calendar (unset line not drawn) |
| Your week: Days you usually come (chips, save on tap), Mark me Going on my days | `me_week_html`, `/availability/days`, `/availability/auto` | all | — | Present | Me · Your week |
| Away list rows (range · note · no reminders) | `flows2.away` | all | — | Present | Me · Your week |
| Away dates sheet: add | `#awaySheet`, POST `/availability/away` | all | — | Present | Me · Away dates (Recipe / Away dates) |
| Away dates sheet: edit with Remove (D-056) | same, `id` set | all | editing | Partial | Only the add state (Cancel · Save) is drawn |
| Time windows, How your teams fit, Max travel | `/availability`, `/availability/fit`, `/availability/travel`, `flows2.AVAIL_FIT` | all | — | Missing (possibly dropped?) | flows-map Dec 8 says they're "no longer on this page — the routes stay". They're reachable only by redirect and feed the "Going tomorrow?" auto-RSVP push (`run_auto_rsvp_asks`) |
| Profile: Credential (name, role per club, Member badge D-055, sport coins) | `components.credential`, `club_role_word` | all roles | — | Present | Me · Profile + one per role |
| Profile states: Pending, Uncleared, Trial, Expired | `profile_sports` | — | — | Present | Pending/Uncleared/Trial/Expired frames |
| Profile: Edit profile row; What you owe row (end-of-period billing only) | `me_profile_html` | all | owe row conditional | Present | Me · Profile |
| Profile: This month / This season (D-061) | metric_row | all | season hidden unless running | Present | Me · Profile |
| Profile: Cleared sports rows | `profile_sports` | asked sports | cleared / not / expired / trial | Present | Me · Profile (+ states) |
| Sport requirements sheet (tap a sport row) | `components.sheet("sport-<slug>")` | all | empty "Nothing to add" | Missing | No overlay on any Profile frame |
| Profile: Compliance rows (governing body record, sport requirements) | `_sport_requirement_rows` | all | Missing, Expired, waiting for a check, valid until | Present | Me · Profile (+ states) |
| Governing-body number sheet (number, sex on membership, coach background expiry, Send for a check) | `#usawpSheet`, POST `/profile` action=usawp (D-057; manual, not the dropped auto lookup) | all; coaches see background | rate limit 3/hr | Missing (A2 not checked) | No overlay on A6. Compliance rows have nowhere to open |
| Edit profile: photo, legal name, personal, gender identity, sex on membership | `me_edit_profile_html` | all | — | Present | Me · Edit profile |
| Edit profile: Emergency contact (D-064) | same, `emergency_name/phone` | all | — | Missing | Not in Me · Edit profile |
| Edit profile: "In your words" (Self-describe) | `data-gender-self` | all | self chosen | Missing | State not drawn (minor) |
| Settings: club · role, Notifications, Privacy, Appearance, Your week, Rides, Leave-by with values | `me_settings_html` | all roles | — | Present | Me · Settings + one per role |
| Settings: Log out (D-059) | `components.button("Log out")` | all | — | Missing | Not on any Settings frame |
| Leave {group} dialog (D-155) | `#leaveGroup`, POST `/profile/leave` | all | — | Partial | Figma Settings · Delete account still draws the old type-DELETE dialog |
| Notifications (Push on this phone, 4 kinds, callout) | `me_notifications_html` | all | push unsupported = disabled | Present | Settings · Notifications. Copy differs: code says "About N hours before" from the club's setting; Figma says "The evening before and 2 hours before" |
| Privacy (profile, messages, club emails, location, Forget my location) | `me_privacy_html` | all | — | Present | Settings · Privacy |
| Appearance | `me_appearance_html` | all | — | Present | Settings · Appearance |
| Rides (Offer, Seats, Leaving from, Ask me each time) | `me_rides_html` | all | error flashes (street address, missing area) | Present | Settings · Rides |
| Rides: Women & non-binary only | `flows2.wnb_eligible` | eligible members | — | Missing | Not drawn |
| Leave-by (alerts, Arrive early by) | `me_leave_by_html` | all | — | Present | Settings · Leave-by |
| What you owe (Next charge, sessions Going / Checked in, how the plan prices) | `/me/owe` | end-of-period billing | nothing to pay | Present | Me · What you owe (Recipe / My balance) |
| Personal chat / inbox (Me › Chat) | `personal_chat_html` | all | — | Partial | See A5 row: Threads group and empty state missing |
| Desktop / tablet | — | all | — | Partial | Calendar and Profile drawn; Settings sub-pages, Your week and Edit profile have no medium frames |
| Passes | none in Me | — | — | n/a | No member-facing passes screen in code. Passes are Manage › Plans (passes.py) and the membership drawer (A2) |
| Profile cancel × (D-113) | ui.py `#profileCancel` on tab=member (admin member editor) | admin | editing | n/a | Not in Me: /profile/edit uses ‹ Profile. Check under A9 People |
| Your week onboarding sheet + setup card | `/setup/week`, `setup_card` | new sign-ups | — | not checked | Belongs to A2/A10 |

##### Gaps in A6 Me, ranked
1. Governing-body number sheet and Sport requirements sheet — Missing (A2 not checked).
   - Members can't add or renew their insurance number or see a sport's requirements from Profile.
   - Every Compliance row and Cleared-sports row opens one of these.
   - Code: `me_profile_html` `#usawpSheet` / `sport-<slug>`, POST `/profile` action=usawp.
2. Log out — Missing (D-059).
   - Every user needs it; it's absent from all 7 Settings frames.
   - Code: `me_settings_html`.
3. Emergency contact in Edit profile — Missing (D-064).
   - Admins rely on it at check-in.
   - Code: `me_edit_profile_html`.
4. Calendar rows for Interested, Went and competition games — Partial.
   - Players on competition teams lose their games in Calendar.
   - Code: `_me_week_items`.
5. Away dates edit with Remove — Partial (D-056).
   - Code: `me_week_html`.
6. Rides: Women & non-binary only — Missing.
   - Code: `me_rides_html`.
7. Time windows, How your teams fit, Max travel — Missing.
   - Confirm whether they're dropped: the routes and the auto-RSVP fit check still use the windows.
   - Code: `/availability*`, `run_auto_rsvp_asks`.
8. Desktop/tablet for Settings, Your week and Edit profile; Self-describe state; Your week unset line — Partial (low).

#### New in Figma, not in code (brief)
- Me · Profile · Pending: Finish setup (2 of 4), with Teams · Account · Your week · Notifications. Code has a setup card on Schedule instead (flows-map: not built).
- A5 Board section (LATER): Networks that invite teams not on Regulars by board email and share Lineup events; Network · channel info with Shared events. This conflicts with the built D-083/D-095.
- 31 · Channels row subtitles "By sport · you follow it", "Picked people · coaches post": channel following (D-053 "later").
- 5b Person sheet: About text and sport chips (flows-map: waits on an About field).
- Settings · Notifications copy "The evening before and 2 hours before" (code reads the club's single lead time).

### A9 Manage (admin side)

Audit date Dec 14, 2026. Code: the repo main @ 07ea444 (read-only). Merged file `1EEHL6aiLXSrCofvBryMqm`, page **A9 · Manage (223:12)**: 16 sections read in full (every frame name, its direct overlay instances, and its text), plus frame lists of A10 Access, A13 Invitations & claims, A12 Start a group and Email.

**What was not checked (honest limits):**
- The Figma MCP call limit was hit partway through, so the **flows captures file (za2gIOHLfOZyYCWqp6rc4Z) and the Regulars 2.0 file (X1hA7Tpq3qoRN9fKMPEw3R) were not opened**. Every row below comes from code plus the merged file only.
- Merged pages **A4 Lineup, A5 Chat, A14 Discover & networks, W1–W3 and A11** were not searched. Rows that might live there say "not checked".
- docs/flows-map.md "Inventory · Manage" (Dec 6) was the starting point. Every row below was checked again against current code. Many of its rows have since been renamed or moved (D-116…D-128).

Role key: **Adm** = Admin, Board, Owner (`is_club_admin`). **Lite** = Admin lite. **Co** = active coach (`can_host_practice`). **Settle** = `can_settle` (Admin, Board, Owner, never Lite, D-025). **RA** = Regulars admin (`REGULARS_ADMINS`).

---

#### 1. Manage home (merged: A9 › Manage home · Admin / New group's owner / Admin lite / Coach)
Code: `/manage` → `manage_hub_html` (app.py 13980), `_manage_catalog` (13855), `manage_checkin_tiles`, `manage_insights[_html]` (D-120), `/manage/search` JSON, `/manage/area/<area>`, `/manage/attendance` (redirect).

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Club app head (team · Manage) | shell, D-119 | Co, Lite, Adm | — | Present | "EASTSIDE REC CLUB · Manage" on every home frame |
| Search field, live (D-106/D-108) | form `data-live` + `_manage_search` | all who open Manage; People results Adm only | typing, results (People · Settings), no matches | Present | "Search · Results as you type" and "Search · No matches" |
| Reviews needed callout (join requests, then not cleared per sport) | `components.notice("Reviews needed")` | Adm | none, join requests, per-sport not cleared, one sport | Present (redesigned as Needs you, Q-309) | "Needs you" lists Join requests, Possible duplicates, Not cleared per sport, Invitations, Merge listings. Hidden when empty ("One sport · Nothing waiting") |
| Check-in tiles: Wide (one sport) or a Square per sport (D-104/D-120) | `manage_checkin_tiles` | Co, Lite, Adm | one sport, many sports, only one sport with a practice, none | Present | "CHECK-IN · VOLLEYBALL / KICKBALL" squares; Wide "CHECK-IN" on the one-sport frame |
| Area stat tiles: Activities · People · Club settings · Tools, with counts | `components.stat_tiles` | People tile Adm only; a tile shows only if it has rows | — | Present | 4 tiles on Admin; Admin lite without People; Coach only Activities |
| Insights: Avg checked in · Participants by main sport / Clearance · Members | `manage_insights_html` | Adm | all sports, one sport, empty ("No practices yet this year") | Partial | Charts and the filtered-chip state are drawn ("Insights · Filtered to volleyball"). The **Insights filter sheet** (`insightsFilter`) and the chart empty states are not drawn |
| Board chat entry | catalog `activities` row | Board (`is_board`) | — | Present | Activities › "Board chat · Private to the board" |
| Coach home | catalog filtered by `can_host_practice` | Co | — | Present | "Manage · Coach" |
| Admin lite home | same | Lite | — | Present | "Manage · Admin lite" |
| Desktop / tablet layouts (D-090) | size classes | all | — | Present | "Needs you · Desktop / Tablet" |
| `/manage/attendance` page | redirect to Insights | — | — | Dropped (D-120) | Attendance tile and page are gone |
| `/manage?classic=1` old dashboard | `T["manage"]` | Adm | — | Dropped (superseded by the v3 hub) | Legacy view, not linked anywhere |

##### Gaps in Manage home, ranked
1. Insights filter sheet — Partial. Admins with 2+ sports can't see how to filter. Only the result chip is drawn. Code: `manage_insights_html`, dialog `insightsFilter`.
2. Insights empty states ("No practices yet this year", "No participants yet") — Partial. A new group sees these first. Code: `manage_insights`.

---

#### 2. Activities (merged: A9 › Activities · Admin, Board and Owner / Activities · Coach)
Code: `/manage/area/activities`, `/manage/schedule` (`manage_schedule_html`), `/manage/lineup` (`T["manage_lineup"]`), `/manage/requests[?view=]`, `/manage/requests/<eid>`, POST `/admin/approvals` (approve · changes · decline), `/manage/usual-schedule[/<slug>[/day]]`.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Activities list (Board chat, Schedule, Weekly schedule, Lineup, Requests + count) | `manage_area("activities")` | Co (no Weekly schedule, no Board chat), Adm | — | Present | "Activities" and "Activities · Coach" |
| Schedule: next 4 weeks grouped Practice · Scrimmage · Game, Event rows with going count | `manage_schedule_html` | Co, Lite, Adm | list, **cancelled row**, **empty** ("Nothing in the next four weeks") | Partial | List drawn. Cancelled row (graphite, "Cancelled · sport") and empty state not drawn |
| Lineup manage list + "New lineup event" + | `/manage/lineup` | Co, Adm | coming events | Not checked | Row present in Activities. The page itself is likely on A4 Lineup, which wasn't searched |
| Requests: Pending · Approved · Declined, one row per request | `manage_requests` | Co, Lite, Adm | 3 tabs, empty per tab | Partial | Tabs and list drawn. The empty states ("No requests waiting." etc.) are not |
| Request detail: Event card, Suggested by, member note, "Your last note", Note to X, Approve & publish · Request changes · Decline | `manage_request` + `/admin/approvals` | Co, Lite, Adm | pending / changes_requested, published ("View on Lineup"), declined | Partial | "Requests · Detail" (pending) drawn, plus "Events to approve · Event". **"Your last note" notice and the published state (View on Lineup) are not drawn** |
| Approve sends "Published" toast and notifies the host; changes and decline need a note | `/admin/approvals` | same | validation "Add a note for the host." | Partial | Note helper drawn; the error state isn't |
| Weekly schedule list (sports that are on, with General info notice) | `manage_usual_schedule` | Adm | none on: "Turn a sport on…" | Present | "Activities · Weekly schedule" |
| Weekly schedule · sport: day rows, Add a day, **Show on the website** toggle | `manage_usual_sport` | Adm | no times, days | Partial | "Weekly schedule · Volleyball" has rows and Add a day. **The Show on the website toggle (`public`) is missing** |
| Weekly schedule · Day sheet: Day, Start, End, **Venue**, Save, Remove | `manage_usual_day` | Adm | add, edit (split shared slot) | Partial | "Weekly schedule · Day" has Day, Start, End, Save, Remove. **No Venue field** |
| Lineup categories admin (add category, toggle) | POST `/admin/approvals` `category_add/toggle` | Co | — | Missing (possibly dead) | No v3 UI calls these actions. Only old `T["approvals"]` did. Possibly dropped; no decision found |
| Quick create session from approvals (`create_session`) | POST `/admin/approvals` | Co | — | Missing (possibly dead) | Same: legacy form, no v3 entry point |

##### Gaps in Activities, ranked
1. Weekly schedule · Show on the website toggle — Partial. Admins can't hide a sport's times from the website/widget. Code: `manage_usual_sport` (app.py 16697).
2. Weekly schedule · Day Venue field — Partial. Each weekly slot carries a place shown on the website. Code: `manage_usual_day`.
3. Request detail "Your last note" and the published state — Partial. Coaches and admins re-reviewing a request don't see what they said. Code: `manage_request`.
4. Schedule cancelled row and empty states (Schedule, Requests) — Partial. Code: `manage_schedule_html`, `manage_requests`.
5. Lineup categories / quick create on `/admin/approvals` — Missing, likely dead code. Confirm and drop.

---

#### 3. People (merged: A9 › People / Person / Duplicates / Charges and plans)
Code: `/members` → `people_html` (filters Role · Sport · Clearance · Membership · Status), `/members.csv`, `/chat/person/<id>?sheet=1` + `person_manage_groups`, `/members/<id>/sports/<slug>` (D-127), `/members/<id>/notes`, `/members/<id>/charges`, `/plan-requests/<aid>`, `/admin/member/<id>` (full edit: Personal, Clearance, Paid membership), `/profile/<id>` staff view + `/profile/<id>/role|details|merge|remove`, `/profile/merge/<uid>/undo`, `/manage/join-requests[/<id>]`, `people_time` (inactive/removed), `/rejoin`, `/members/<id>/status` + `/members/<id>/roles` (drawer), `?view=coaches|admins|referees|compliance` card views.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| People list: search (live), "N people", one row per person (status · plan · role) | `people_html` | Adm | default, search, empty | Present | "People" frame. Search empty-result state not drawn (minor) |
| Filter sheet: Role · Sport · Clearance · Membership (plan / has / none) · Status (Active · Inactive · N) | `peopleFilter` sheet | Adm | off, Filter · N, chips removable, Clear all | Present | "People · Filter" (adds Removed, Banned, Account: new in Figma) and "People · Filtered" with chips |
| Sport-specific clearance when a sport is picked (D-120/D-028) | `people_html` | Adm | — | Present | "People · Filtered" (Volleyball · Not cleared) |
| Inactive view (D-116) | `status=inactive` | Adm | — | Present | "People · Inactive" |
| Export CSV / Export these N | `/members.csv?ids=` | Adm | all, filtered | Present | "Export CSV", "Export these 2" |
| Owes filter (Charges → People who owe, D-041) | `/members?filt=owes` | Adm | — | Partial | Code routes owes through the old `_participants_page` view, not the v3 list. Figma has no "Owes" filter chip or view |
| Person sheet (Coach & admin view): Message, Ask for a ride, stats, Teams, Going together | `chat_person?sheet=1` | Co, Adm | self / other | Present | "Person · Manage" |
| Person › Manage › Membership: insurance number + valid until, Liability waiver (signed / not), Paying member + Change (Settle), Plan request › Review, Charges row | `person_manage_groups` | Co (read), Settle | waiver not signed, no plan, plan pending, owes | Present | "Person · Manage" (Membership group). Not-signed waiver and plan-pending row states not drawn (minor) |
| Person › Manage › Roles: Club role + each sport's roles (D-127) | `person_role_rows` | Adm | — | Present | "Group role", "Volleyball · Player · Referee" |
| Sport roles view (Coach checkbox for coaches; picked roles) | `/members/<id>/sports/<slug>` | Adm | coach / non-coach | Present | "Person · Volleyball roles" |
| Person › Season: Attendance, Trial, Staff notes, Emergency contact (Admins) | `person_manage_groups` | Co, Adm | — | Present | "Person · Manage" Season group |
| Staff notes editor (pushed view, Save) | `/members/<id>/notes` | Co, Adm | empty, saved | Missing | Only the row is drawn; the editor isn't |
| Check-in row inside the person sheet (Check in / Undo) when opened from check-in | `person_manage_groups(ck_date)` | Co | checked in / not | Not checked | A7 Check-in area |
| Change club role sheet (Member, Coach, Part-time coach, Admin, group roles) | `/profile/<id>/role`, `roleSheet` | Adm | last-admin guard toast | Present | "Person · Change role" + "Recipe / Change role". Last-admin error not drawn |
| Edit details (legal first/last, preferred, email, phone) | `/profile/<id>/details`, `editDetails` | Adm | email in use, bad input | Present | "Person · Edit (admin)" (adds pronouns, gender, sex on sport membership) |
| **Edit clearance / Check insurance by hand** (insurance number, verified yes/no, membership type, valid until, note; SafeSport, background, referee) | `/admin/member/<id>` `memberManual`, `save_sport80_recheck`; `insSheet` "Check insurance" in classic list | Adm | not verified, verified, expired, verify request pending | **Missing** | No per-person verify or clearance-edit screen on A9. "Person · Edit (admin)" has no clearance section. The requirement frame only says "Admins fill it in". This is the manual check that D-098 keeps |
| Paid membership: add (plan, status, valid from, paid through / no end, notes), **history**, end | `/admin/member/<id>#paid`, `paidNew`, `paidHistory` | Settle | active, ended, no end date | Partial | "Person · Mark payment" (with End membership). **Membership history sheet not drawn** |
| Charges: owed first (pick to settle), Mark N paid, Waive, history | `/members/<id>/charges` | Settle | owed, none, "Pick a charge first" | Present | "Person · Charges" |
| Plan request review: answers, note, Approve, Change plan | `/plan-requests/<aid>` | Settle (or coaches when `admins_coaches`) | pending, "Already decided" | Present | "Person · Review request", "Person · Change plan" |
| Merge duplicate: pick the other account, choose name/email/phone/photo, Merge | `/profile/<id>/merge`, `mergeSheet` | Adm | likely matches (same phone, similar name) | Present | "Merge duplicate · Pick the other account", "Merge into Jane Doe", "Possible duplicates" |
| Merge undo (30 days) and the "Merged" confirmation | `/profile/merge/<uid>/undo` | Adm | merged, undone | Missing | Neither the Merged sheet nor Undo is drawn |
| Merge when the other account belongs to other clubs: "Send request" (ask) | `merge step=ask` | Adm | — | Missing | Not drawn |
| Remove from club (account stays) | `/profile/<id>/remove`, `removeSheet` | Adm | — | Present | "Person · Remove?", "Person · Removed", "People · Removed" |
| Removed after N days (automatic, D-116) + member's Rejoin page | `people_time.run_removals`, `/rejoin` | Adm / removed person | — | Partial | Admin side drawn ("Removed · can rejoin"). The member's **Rejoin screen** ("You were away a while", Rejoin) is not on A9 or A10 |
| Report a person / Block | `/profile/<id>/report`, `/chat/block` | any member | — | Not checked | Member-side, likely A5/A6 |
| Join requests list → review (answers, note, Decline · Approve; Approve adds club fee) | `/manage/join-requests[/<id>]` | Adm | waiting, "No one is waiting." | Present | A10 › "Manage · Reviews needed · join request"; A9 Needs you › Join requests |
| Legacy role card views (Coaches / Admins / Referees / Compliance) + status drawer + roles drawer | `_participants_page`, `/members/<id>/status`, `/members/<id>/roles` | Adm | ready, unpaid, uncleared, both | Missing (possibly dropped?) | Still reachable through `?view=` and `?filt=` URLs. Figma covers these with the Role filter; no drop decision found |
| `/expiring`, `/admins`, `/requirements` old pages | `T["expiring"]` etc. | Adm | — | Missing (possibly dropped?) | Retired or legacy; Clearance · Expiring filter covers expiring |

##### Gaps in People, ranked
1. Edit clearance / Check insurance by hand — Missing. Admins clear players every week, and D-098 makes the hand check the only way. Code: `/admin/member/<id>` (app.py 17166), `save_sport80_recheck`, `memberManual` (ui.py 6306).
2. Staff notes editor — Missing. Coaches use it at practice. Code: `/members/<id>/notes` (app.py 17537).
3. Owes filter / view — Partial. The Plans › Charges row and D-041 lead here. Code: `members()` `filt=owes` (app.py ~18233).
4. Paid membership history — Partial. The board checks past payments. Code: `paidHistory` dialog in `T["member"]`.
5. Merge undo and the "Merged" result — Missing. A mistaken merge has no visible way back. Code: `/profile/merge/<uid>/undo`.
6. Rejoin screen for removed people — Missing (member-side). Code: `/rejoin` (app.py 16556).
7. Merge "ask the other club" — Missing (rare).
8. Legacy card views and drawers — decide whether to drop.

---

#### 4. Group settings › General (merged: A9 › Group settings · General)
Code: `/manage/area/club` (`_club_settings_rows`, CLUB_GROUPS, D-118), `/manage/club/g/<key>`, `/manage/club/profile` (+ `/image`, `/city-search`, D-128), `/manage/widget` (`T["website"]`), `/manage/club/group-search` (D-069), `/widget` public, `/qr.svg`.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Club settings hub: 5 groups (General, Sports & venues, Membership & payments, Roles & staff, Communication) | `_club_settings_rows` | Adm (a group shows only with rows) | — | Present | "Group settings" (renamed Q-316) |
| General group list (Group profile, Website & sharing) | `/manage/club/g/general` | Adm | — | Present | "General" |
| Group profile: Group card preview (logo in crest, banner), sports on, Name, City (search), Color (13 tones), About | `club_profile` | Adm | — | Partial | "Group profile" and "City search (typing)" drawn. **No Color field in the frame text** (code has the team-color picker) |
| Logo sheet and Banner sheet (upload, remove) | `/manage/club/profile/image` | Adm | none, set | Partial | Logo and Banner rows drawn; the upload/remove sheets are not |
| Website & sharing main: widget on/off, team page on/off + link, What visitors see (7 toggles), Choose passes, Set weekly times, Add to your site, Share link, Group search row | `manage_widget`, `T["website"]` | Adm (not Lite) | on, off | Present (restructured, D-121) | "Website & sharing · Page on / Sharing / Page off", "Schedule embed" with all 7 visitor items |
| Sheets: Message, Tabs, Opens on, Color, Embed (platform steps, Copy code, Email it) | `msgSheet`, `tabsSheet`, `opensSheet`, `colorSheet`, `embedSheet` | Adm | — | Present | "Schedule embed · Message / Tabs / Opens on / Color / Embed code" |
| Group search: listed, or private with a 6-digit join code (New code) | `club_group_search` | Adm | listed, private | Present | "Discover listing · Listed / Private"; also A10 |
| Public widget page `/widget?g=` | `widget_frame` | visitors | schedule, empty | Not checked | "Open full preview" is drawn; W2/W3 were not searched |
| Schedule QR + share link (D-086) | `/qr.svg?for=schedule` | Adm | — | Present | "Sharing › QR codes · Join · Schedule" |

##### Gaps in General, ranked
1. Group profile Color field — Partial. The team color drives tags everywhere (D-067). Code: `club_profile` (app.py 14097).
2. Logo and Banner sheets — Partial. Code: `/manage/club/profile/image`.

---

#### 5. Group settings › Sports & venues (merged: A9 › Group settings · Sports & venues)
Code: `/manage/club/programs` (`sports_list_html`), `/programs/new` (`add_program_html`), `/programs/<slug>` (`sport_hub_html`), `/insurance`, `/venues`, `/requirements` + `/rules/new|<id>` (`_rule_form_v3`), `/roles/<role>`, `/divisions[/new|/<id>]`, `/schedule/new|<id>`, `/leadership/...`, `/manage/club/venues[/new|/<id>]`, `/manage/club/compliance…` and `/manage/club/requirements…` (retired), `sportroles.py`.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Sports & venues: sports On/Off, Add a sport, venues (city · sports), Add a venue | `sports_list_html` | Adm | no sports, no venues | Present | "Sports & venues" |
| **Add a sport** form (name, sport family / new family, governing body, activities) | `club_program_new`, `add_program_html` | Adm | validation | Missing | Only the button is drawn |
| Sport hub: Who can join (Insurance, Requirements), Practices (Weekly schedule, Venues, Divisions & levels), People (Leads, Coaches & referees), Sport is on | `sport_hub_html` | Adm | on/off (off sport still opens, e6a5f6a) | Present | "Sport · Volleyball" (adds Roles row, D-127) |
| Insurance: governing body pick / Self-insured / No insurance; What it records: Sex on a membership, Free trial | `sport_insurance_html` | Adm | association, self, none | Present | "Volleyball · Insurance" |
| Sex on a membership sheet (choices, one per line) | `sexSheet` | Adm | — | Partial | The row is drawn ("Man, Woman, Prefer not to say"); the editing sheet is not |
| Add a governing body (club-wide) | `add_body` (classic sport page only) | Adm | — | Present (redesigned) | "Request an association" (reviewed by Regulars). Code has no review |
| Requirements list per role (Athletes · Coaches · Referees), ⋯ Add requirement, empty | `sport_requirements` | Adm | empty, association, self, none | Present | Three variants (association / self-insured / no insurance) |
| Requirement editor: pick existing or new name, Kind (6 typed kinds), Who, When (before Going / first Going / within N days), Days, Verification, Tracks expiration, Remove from this sport | `_rule_form_v3`, KIND_LABELS | Adm | add, edit | Present (redesigned) | "Add a requirement" (+ Make your own, Certification, Your own certification, CPR detail, Add a field, USA Volleyball membership). The old "Checked automatically" verification option was removed (D-098, Dec 14): admin review or self-confirmation only |
| Role rules view `/roles/<role>` | `sport_role_rules` | Adm | — | Present | Folded into the per-role sections of Requirements |
| Club-wide requirement definitions / Compliance page | `/manage/club/compliance…`, `/manage/club/requirements/<id>` | Adm | — | Dropped (D-118/D-126) | Covered per sport |
| Sport › Venues: plays at (tap to remove), other club venues (tap to add), Add a new venue | `sport_venues_html` | Adm | none | Present | "Volleyball · Venues" |
| Venue form: Name, Address, Notes for visitors, Sports chips, Save, Remove venue | `_venue_form` | Adm | new, edit | Present | "Venue" |
| Club venues page with ⋯ Add venue | `club_venues` | Adm | — | Present (merged into Sports & venues) | — |
| Divisions & levels list | `sport_divisions` / `divisions_html` | Adm | — | Present | "Volleyball · Divisions & levels" |
| Division editor: add, name, Move up/down, Remove (archived, sessions keep it) | `sport_division_edit`, `division_edit_html` | Adm | — | Missing | Not drawn |
| Per-sport weekly schedule day (`/programs/<slug>/schedule/<id>`) | `sport_schedule_day_edit` | Adm | — | Present | Same as the Weekly schedule · Day sheet (see Activities gaps) |
| Leads / Coaches & referees per sport | links to `/manage/club/leaders` | Adm | — | Present | See Roles & staff |

##### Gaps in Sports & venues, ranked
1. Add a sport form — Missing. A new group can't add its second sport. Code: `club_program_new` (app.py 14616), `clubadmin.add_program_html`.
2. Division editor (add, reorder, remove) — Missing. Code: `sport_division_new/edit` (app.py 15975), `division_edit_html`.
3. Sex on a membership sheet — Partial. Code: `sport_insurance_html` `sexSheet`.
4. Done Dec 14: the "Checked automatically" verification option is gone from both rule forms (D-098); saved 'auto' rules show as admin review.

---

#### 6. Group settings › Membership & payments (merged: A9 › Group settings · Membership & payments)
Code: `/manage/club/plans` (`pricing_list_html`), `/plans/new?kind=`, `/plans/<id>` (`plan_editor_html`, `save_plan_v3`; old `?detail=1` / `?classic=1`), `/plans/tracking`, `/plans/<id>/questions/<qid>`, `/manage/pricing/*` (old sportspay pages), `/manage/club/integrations` (redirect), `/manage/club/intake[/<qid>]`, `/manage/club/documents[/<key>[/people]]`, `/club-docs/<key>.pdf`, `/manage/club/waiver`, `/manage/club/people-over-time`.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Membership & payments group list | `/manage/club/g/membership` | Adm | — | Present | "Membership & payments" |
| Plans list (name · price · scope · rule), Add a plan | `pricing_list_html` | Adm (never Lite) | empty "Practices are free", plans | Present | "Pricing · Plans", "Pricing · Empty" |
| **Charges row** on Plans ($ owed · N people → People owes) | `pricing_list_html` | Adm | shown when anyone owes | Missing | Not in "Pricing · Plans" text |
| **Track charges toggle** (off by default; Admin/Owner only) | `/manage/club/plans/tracking` | Adm with `is_admin` | on, off | Missing | Not in "Pricing · Plans" text |
| New plan type sheet (Membership, Session pack, Drop-in, Free trial, Group fee) | `planType` sheet | Adm | — | Present | "Pricing · New plan · type" |
| Editors: Membership (billed every, covers every / part / set number, discount, charge timing, payment link, default plan), Group fee, Drop-in, Session pack, Free trial (days / sessions / insurance, start at first Going, new only, once, offer at insurance step) | `plan_editor_html` | Adm | each type | Present | 7 editor frames. Free trial "Start at their first Going" (`auto_start`, D-114) is not seen in the frame text |
| Who can get it: Everyone / New / Approved (application questions, approval lasts, who approves) / Specific people (hidden plan) | same | Adm | — | Present | "Who can get it · Approval", "Hidden plan" |
| Application question editor (prompt, type, choices, required, Delete) | `club_plan_question` | Adm | new, edit | Present | "Pricing · Application question" |
| Payment providers | `/manage/pricing/providers` (hidden since Nov 13) | Adm | Stripe off | Present | "Pricing · Payment providers" |
| Integrations page | redirect to plans | — | — | Dropped (folded into Plans & payments) | — |
| Old plan detail (on/off, price history, duplicate, archive, show public) | `?detail=1`, `T["pass"]` | Adm | — | Missing (possibly dropped?) | Not reachable from v3 editor except by URL; "show on team page" moved to Website & sharing › Plans |
| Joining: Approve new members switch (adds club fee) | `club_intake` POST | Adm | on, off | Missing | "Joining · Intake questions" shows no switch; A10 "Manage · Intake questions" not opened |
| Intake questions list (Add) + sport-questions notice | `club_intake` | Adm | empty | Present | "Joining · Intake questions" |
| Intake question editor (shared question form) | `club_intake_question` | Adm | new, edit, delete | Partial | Same form as Application question, but no intake frame is drawn |
| Documents list: Accepted at sign-up · Not added · Add another document | `club_documents` | Adm | empty | Present | "Documents" |
| Document: accepted version, signatures (people), Edit text (typo fix), Publish a new version, Required toggle, Open PDF/link, Remove | `club_document`, `docRead`, `docEdit`, `docPublish` | Adm | — | Partial | "Document" rows drawn. **Read / Edit / Publish sheets, the signers list (`/people`) and Remove are not drawn** |
| `/manage/club/waiver` (old waiver page) | `manage_waiver` | Adm | — | Dropped (superseded by Documents, D-117) | — |
| People over time: Inactive after, Removed after (picker sheets), notes | `people_over_time` | Adm | Never / N days | Present | "People over time" (picker sheets not drawn, minor) |

##### Gaps in Membership & payments, ranked
1. Track charges toggle — Missing. Charging only starts when an admin turns this on, so it's the master switch for payments. Code: `pricing_list_html` (app.py ~16085), `/manage/club/plans/tracking`.
2. Charges row on Plans — Missing. It's the board's way to see who owes. Code: `pricing_list_html`.
3. Approve new members switch — Missing on A9. It gates every join request. Code: `club_intake` (app.py 16352).
4. Document sheets (read, edit, publish), signers list, remove — Partial. Code: `club_document` (app.py 21184), `T["document"]`, `/manage/club/documents/<key>/people`.
5. Free trial "Start at their first Going" (D-114) — Partial. Code: `plan_editor_html` `auto_start`.
6. Intake question editor — Partial.

---

#### 7. Group settings › Roles & staff (merged: A9 › Group settings · Roles & staff)
Code: `/manage/club/roles[/new|/<id>]` (grouproles.py), `/manage/club/permissions[/new|/<id>]`, `/manage/club/leaders?view=board|leads|coaches`, `/manage/club/leaders/board|<slug>` (`T["leaders_group"]`: roleAdd, seatSheet, Chat & requests toggles), `/manage/club/leadership…`, `/programs/<slug>/leadership…`, `/manage/club/coaches/<slug>` (redirect).

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Roles & staff group list | `/manage/club/g/roles` | Adm | — | Present | "Roles & staff" |
| Roles list (name, access, count), ⋯ New role | `club_roles` | Adm | — | Present | "Roles & permissions" |
| Role editor: name, access (Member / Coach / Admin), coaches' pass, threads; ⋯ Delete role | `club_role_edit` | Adm | new, edit, delete | Partial | "Role · Part-time coach", "Role · Board". New role and Delete role are not drawn |
| Permissions list + per-person edit (areas) | `club_permissions`, `club_permission_edit` | Adm | — | Present | "Permissions", "Permissions · Marco Ruiz". Add person (`/permissions/new`) not drawn |
| Board & leadership: titles + holder, Add | `club_leaders?view=board`, `leaders_group` | Adm | not filled | Present | "Board & leadership", "Board title · Treasurer" |
| Sport leads per sport | `view=leads`, `/leaders/<slug>` | Adm | — | Present | "Sport leads" |
| Coaches & referees per sport (counts) | `view=coaches` | Adm | — | Partial | Summary drawn. **The per-sport coach and referee lists with add/remove** (`/leaders/<slug>#coaches`) are not |
| Seat sheet: assign a person (search, "No one by that name", "Everyone is already here") | `seatSheet` | Adm | — | Partial | "Held by" row shown; the picker isn't |
| Add a role sheet (title, access, board toggle) | `roleAdd` | Adm | — | Partial | Board title editor drawn; adding a title isn't |
| Chat & requests toggles on the leaders page (board chat on, member requests) | `leaders_group` toggles `chat`, `requests` | Adm | — | Present (moved) | Covered by Chat threads and Contact permissions |
| Custom sport roles (Line judges) | `sportroles` reads `club_sport_roles`; no UI writes it | — | — | n/a | New in Figma (see end) |

##### Gaps in Roles & staff, ranked
1. Coaches & referees per-sport list (add/remove coach, referee) — Partial. Adding a coach makes them active. Code: `_leaders_group` (app.py ~15360).
2. Seat picker (assign a person to a title) — Partial. Code: `seatSheet` in `T["leaders_group"]`.
3. New role and Delete role — Partial. Code: `club_role_new`, menu "Delete role".

---

#### 8. Group settings › Communication (merged: A9 › Group settings · Communication; A10 Unsubscribe)
Code: `/manage/club/threads[/<key>[/invite]]` (D-080/D-081/D-083/D-092/D-095), `/manage/club/contact` (D-119), `/manage/club/reminders` (+ `/send/<pid>`), `/practice-reminders/off/<token>`, `/manage/club/automated` (D-118), `/manage/email` (`T["email_home"]`), `/manage/email/<id>` (builder), `/repeat`, `/preview`, `/report`, `/e/u/<token>` (unsubscribe), clubemail.py.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Communication group list | `/manage/club/g/communication` | Adm | — | Present | "Communication" |
| Chat threads list (roles in it, asked) | `club_threads` | Adm | — | Present | "Chat threads" |
| Thread editor: roles in it, which can be asked, Allow requests, about, name; ⋯ Delete thread, Open the chat | `club_thread` | Adm | coaches, board, custom | Partial | "Coaches chat", "Board chat", "New thread", "New thread · open". **Delete thread is not drawn** |
| Board-to-board / network thread: visibility, invite a club (search or code), join, decline, leave (D-083/D-095) | `club_thread_invite`, network page | Adm/Board | private, public, invited | Present | "New network", "Network · Bay Area boards", "· invited", "Invite a group" |
| **Contact permissions** page: Members can ask the board / each sport's leads (switches) | `contact_permissions` | Adm | no board yet, no coach yet | **Missing** | Only the row is drawn in "Communication"; there's no page frame |
| Practice & event reminders: on/off, When chips, Who gets it, preview, Send tonight's reminder now | `club_reminders`, `reminders_html` | Adm | off, on, on with a practice today | Present | "Practice & event reminders" |
| Reminder email "turn off" link page | `/practice-reminders/off/<token>` | member | done | Not checked | Not on A10's frame list (A10 only has the newsletter Unsubscribe) |
| Automated communications: rows that open pages (Practice reminders, Weekly roundup, Weather) + switches (Expiring, Sign-up confirmation, Unread chat email, Request nudges) | `automated_comms` | Adm | on, off | Present | "Automated communications" (adds "Dues reminders", which code says doesn't exist) |
| Announcements home: New email, drafts, scheduled, sent, empty, "Automatic emails aren't listed" | `email_home` | Adm, Lite | empty, drafts, scheduled, sent | Partial | Drafts and Sent are drawn. **The Scheduled row state ("Scheduled · Dec 12") and the empty state are not** |
| Start from sheet (Blank, Weekly roundup, Schedule change, Practice cancelled, Welcome) | `startFrom` | Adm, Lite | — | Present | "New email · start from" |
| Builder: To (audiences: Everyone, sport, Members, Not cleared, Going next practice), Subject, blocks, Add block, Preview, Send…, Delete draft, Repeat row | `email_builder` | Adm, Lite | draft | Present | "Announcements · New email", "Template" |
| Add block sheet: Header, Text, Practice, Image, Button, **Schedule (live), Birthdays (live), Lineup events (live)**, Footer | `addBlock`, BLOCK_KINDS | Adm, Lite | — | Partial | The drawn sheet lists Text, Practice, Image, Button. **No live blocks; Header and Footer not seen** |
| Block editors (Header, Text, Practice, Image, Button) + Move up/down, Remove | block sheets | Adm, Lite | — | Present | 5 "Edit … block" frames |
| Live Schedule block editor (range week / month) | block sheet `range` | Adm, Lite | — | Missing | Weekly roundup shows the live blocks, but there's no editor for them |
| Repeat (Send every week, Day, Time) | `email_repeat` | Adm, Lite | off, on | Present | "Announcements · Repeat", "Weekly roundup" |
| Preview: Send test to me, Schedule (Pacific), Send confirm | `email_preview`, `scheduleSheet`, `sendSheet` | Adm, Lite | SMTP not set error | Present | "Preview", "Schedule", "Send" |
| Report: Sent / Opened / Clicked, Didn't open sheet, Bounced sheet, Unsubscribed, Duplicate | `email_report` | Adm, Lite | — | Present | "Report", "· Didn't open", "· Bounced" (adds "Resend to 15") |
| Unsubscribe page (and done) | `/e/u/<token>`, `T["email_unsub"]` | anyone with the link | — | Present | A10 › "Unsubscribe", "Unsubscribe · done" |

##### Gaps in Communication, ranked
1. Contact permissions page — Missing. It decides whether members can ask the board or each sport's leads, which drives weekly requests (D-119). Code: `contact_permissions` (app.py 16574).
2. Add block live kinds (Schedule, Birthdays, Lineup) + live Schedule block editor — Partial/Missing. The weekly roundup depends on them (D-084). Code: `clubemail.BLOCK_KINDS`, `T["email_builder"]`.
3. Announcements Scheduled state and empty state — Partial. Code: `email_home` (app.py 12546).
4. Delete thread — Partial. Code: `club_thread` menu "Delete thread" (D-081).
5. Practice-reminder turn-off page — not checked.

---

#### 9. Tools (merged: A9 › Tools · Admin, Board, Owner and Admin lite)
Code: `/manage/tools/qr`, `/qr`, `/qr.svg`, `/manage/tools/transfer` (`transfer_v3`, `importSheet`, `take_import`), `/import`, `/export*`, `/members.csv`, `/export/practices.csv[?detail=1]`, `/export/payments.csv`, `/export/all.zip`, `/export/sheet`, `/manage/tools/usage` (+ `/manage/usage`), `/manage/tools/weather`, `/admin/email-test`.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Tools list (QR, Data transfer, Usage count, Weather On/Off) | `manage_area("tools")` | Adm (code); Figma says Lite too | — | Present | "Tools" |
| QR codes: Join notice, Download QR code, Copy join link | `tools_qr` | Adm | — | Present | "Tools · QR codes" |
| QR codes › Website schedule: Download schedule QR, Copy schedule link (D-086) | `tools_qr` | Adm | only when a public schedule exists | Partial | Not on the Tools QR frame. It's in Website & sharing › QR codes ("Join · Schedule") |
| Data transfer: Import Members from CSV (upload sheet), Imported notice | `transfer_v3`, `importSheet` | Adm | idle, imported (rows / matched / not in app), can't read file | Present (redesigned) | "Data transfer", "· Import", "· Preview", "· Imported · Invite now or later" |
| Exports: Members & clearance, Practices, Attendance, Payments recorded, Everything (zip) | `transfer_v3` | Adm | — | Present | "Tools · Data transfer" |
| Google Sheet sync (Sync now, status) | `/export/sheet`, `sheet_configured` | Adm | configured only | Dropped (decision: Google Sheet sync removed) | **Figma still draws "Google Sheet · Sync to Google Sheet now"**, and the code still has it. Both should follow the drop |
| Usage: map calls today vs daily limit, notice | `tools_usage` | Adm | — | Present | "Tools · Usage" |
| Weather tracking: switch + How it works | `tools_weather` | Adm | on, off | Present | "Tools · Weather tracking" |
| Email test (send a sample email to an address) | `/admin/email-test` | Admin | — | Missing | Dev/support tool; low priority |

##### Gaps in Tools, ranked
1. Google Sheet sync still drawn in Figma and live in code — conflicts with the decision. Remove it from the Figma "Tools · Data transfer" frame and from `transfer_v3` (app.py 18852).
2. Schedule QR on Tools › QR codes — Partial; it now lives in Website & sharing. Make sure one place is the source.
3. Email test — Missing (low).

---

#### 10. Platform and other admin surfaces
| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Regulars admin: Teams to approve list, empty, notice | `/regulars` (app.py 2477) | RA | list, empty | Partial | A12 › "Regulars admin · Groups to approve". Empty state ("No teams to approve") not drawn |
| Regulars admin: review a team, Approve · Decline, already decided | `/regulars/teams/<id>` | RA | pending, already approved/declined | Present | A12 › "Review a group", "Decline" (the already-decided state isn't drawn, minor) |
| New team setup steps 2–3 (bring people, invite) | `/manage/setup` | new owner | — | Present | A12 › "Start a group · 2 / 3" |
| New group's first visit (Finish setup) | — | new owner | — | Present (Figma) | A9 "Manage · First visit". There's no Finish setup checklist in code (`/setup/week` is the member "your week") |
| Visitor message thread (club side): reply, Resolve | `/manage/visitor/<rid>` (D-093) | who answers (D-092) | open, resolved | Not checked | Code cites A5 · 37 Visitor request; A5 wasn't searched |
| Competitions hosted list in Manage | none in code | — | — | n/a | Code has no Manage entry for competitions. Figma adds Activities › Competitions (new in Figma) |

##### Gaps in platform/other, ranked
1. Visitor message thread — not checked (A5).
2. Regulars admin empty state — Partial (low).

---

#### Counts per area (rows in the tables above)

| Area | Present | Partial | Missing | Dropped | Not checked / n/a |
|---|---|---|---|---|---|
| 1 Manage home | 8 | 1 | 0 | 2 | 0 |
| 2 Activities | 3 | 6 | 2 | 0 | 1 |
| 3 People | 14 | 3 | 6 | 0 | 2 |
| 4 General | 6 | 2 | 0 | 0 | 1 |
| 5 Sports & venues | 11 | 1 | 2 | 1 | 0 |
| 6 Membership & payments | 10 | 3 | 4 | 2 | 0 |
| 7 Roles & staff | 5 | 4 | 0 | 0 | 1 |
| 8 Communication | 11 | 3 | 2 | 0 | 1 |
| 9 Tools | 6 | 1 | 1 | 1 | 0 |
| 10 Platform/other | 3 | 1 | 0 | 0 | 2 |
| **Total** | **77** | **25** | **17** | **6** | **8** |

"Possibly dropped?" rows count as Missing: Lineup categories, quick create, legacy People card views, `/expiring`/`/admins`, old plan detail.

#### Top gaps across A9 (by impact)
1. **Edit clearance / Check insurance by hand** — Missing. This is the weekly admin step that clears players, and D-098 makes it the only way. `/admin/member/<id>`, `save_sport80_recheck`.
2. **Track charges toggle + Charges row on Plans** — Missing. This is the master switch for charging plus the board's view of who owes. `pricing_list_html`, `/manage/club/plans/tracking`.
3. **Contact permissions page** — Missing. It decides whether members can send requests to the board or a sport's leads. `contact_permissions`.
4. **Approve new members switch** — Missing on A9. It gates every join request. `club_intake`.
5. **Staff notes editor** — Missing. `/members/<id>/notes`.
6. **Owes filter/view in People** — Partial. `members()` `filt=owes`.
7. **Weekly schedule: Show on the website toggle + Venue in the day sheet** — Partial. `manage_usual_sport`, `manage_usual_day`.
8. **Announcements live blocks (Schedule, Birthdays, Lineup) in Add block + their editor** — Partial/Missing. `clubemail.BLOCK_KINDS`.
9. **Add a sport form** and **Division editor** — Missing. `club_program_new`, `sport_division_edit`.
10. **Coaches & referees per-sport list + seat picker** — Partial. `_leaders_group`.

Code-side conflicts with decisions (fix in code, not Figma): Google Sheet sync in Data transfer (app.py 18852) vs the removal decision, which Figma "Tools · Data transfer" also still draws.

#### New in Figma, not in code (brief)
- Needs you extra kinds: Possible duplicates (auto-detected), Invitations, Merge listings; "Possible duplicates" page.
- People: Account filter (Joined · Invited · Not invited), Invite N people / Send invites, Removed and Banned statuses; Ban / Lift the ban — code has no ban.
- Person Edit: pronouns, gender identity, sex on sport membership, Change photo.
- Group settings › Website & sharing: team page sections (This week, Where we play, Plans, People, Documents, Photos, Sponsors, Contact), Add sponsor, Photos, own domain (later).
- Sports: per-sport Roles + Add a role (custom roles such as Line judges; code reads `club_sport_roles` but nothing writes it); association-locked requirements, typed requirement fields (Add a field), certification catalog, Request a change / Request an association (Regulars review).
- Pricing: "Dues reminders" in Automated communications (code says there's no automatic dues reminder).
- Activities › Competitions (hosted and entered) and "Events to approve" as its own list.
- Manage first visit: Finish setup checklist (1 of 4) and pinned invitation for a new group's owner.
- Data transfer: column matching, preview with fixes, invite now or later (D-012).
- Announcements report: "Resend to N".

### G5 · Access, Start a group, Invitations & claims, Discover & networks

Sources checked: live code the repo (main @ 07ea444, read only) and the merged main file `1EEHL6aiLXSrCofvBryMqm` (pages A10 247:47820, A12 191:94, A13 201:1489, A14 247:270864; frame names searched on A9 223:12, A5 247:190428, A6 247:190441, A2 247:190415, A4 247:178487, W2 248:291896, Refusals 247:190475, Email 247:204472).
**Not checked:** the flows captures file (za2gIOHLfOZyYCWqp6rc4Z) and Regulars 2.0 (X1hA7Tpq3qoRN9fKMPEw3R). The Figma MCP seat hit its call limit partway through, so neither file was opened. Some sheets and dialogs on the merged pages (named below) were matched only by frame name, not by their text. Those rows say "name only".

Recent code that touches these areas (git log since Dec 8): groups platform and join codes (Dec 10), board-to-board threads → networks (D-083/D-095), visitors and Regulars account (D-093), Start a team + Regulars admin + setup steps 2–3 (D-097, Dec 11), Discover and Everything turned off on live (D-106, Dec 12), one top bar for Regulars admin and Start (Dec 13), group logo (D-128, Dec 13).

---

#### A10 Access (merged page: A10 · Access)
Code: `app.py` `/login`, `/auth/<tok>`, `/auth/google(+/callback)`, `/logout`, `/join` (+ `join_pick_page`, `join_pick_post`, `_join_page`, `JOIN_PICK_JS`), `/join/<slug>`, `/join/questions`, `/groups/<slug>`, `/groups/<slug>/switch`, `/account/new`, `/a/<tok>`, `/setup/week`, `/setup/dismiss`, `setup_card()`, `/rejoin`, `_waiting_is_read_only`, `nav_context()`/`my_groups()`/`_account_nav()`; `ui.py` `T["login"]`, `T["join"]`, `T["auth_notices"]`, `#crestMenu` (ui.py 2788–2806); `flows2.py` `WEEK`, `SETUP_CARD`, `setup_steps`; `visitors.py` (account tokens); `platform_groups.py` (listed, codes, groups_for). Flows captures: not checked. 2.0: not checked.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Sign in: Continue with Google, email one-time link, New here? | `/login`, `T["login"]` | Guest | Google only when configured | Present | "Sign in" (+ Desktop, Tablet). Copy drift: code row says "Join a team", Figma "Join a group" (D-070) |
| Sign in remembers where you were going (`?next=`: practice, `/register?event=`, `/lineup/N?rsvp=`, `/start`, team-page message, `/messages`) | `login()`, `safe_return_path`, `auth()` next_path, `login_required` | Guest | link opens in another browser and still returns | Partial | Drawn only for invitations (A13 "Sign in · Keeps the invitation") and Refusals "Member link · signed out". No frame for coming back to an event/RSVP or to /start |
| New here? → "Make a Regulars account" (shows when next is a team page) | `T["login"]` conditional row → `/account/new` | Guest | — | Partial | Account form drawn (A14 "Regulars account · create"); the Sign in variant with this row isn't drawn |
| Check your email (Resend link · Use a different email; same words for known/unknown emails, also when throttled) | `send_link`, `/login?sent=1` | Guest | sent · throttled (same screen) | Present | "Sign in · check your email" |
| Link expired / invalid (member `/auth` and account `/a` tokens) | `auth()`, `account_auth()` | Guest | — | Present | "Sign in · link expired" |
| Google failed / Google email not verified | `auth_google_callback` | Guest | — | Present | "Sign in · Google failed" |
| Google email has no registration (Google never makes an account) | `auth_google_callback` flash + Sign up button | Guest | — | Present | "Sign in · email not found" |
| Sign-in link email | `send_link` → `mailhtml.sign_in_html` | Guest | — | Present | Email page "Email · Sign-in link" |
| Regulars account emails: "Confirm your Regulars account" and "Your Regulars sign-in link" | `_send_account_link` | Guest / no-group account | — | Missing | Not on the Email page (only the member sign-in link is drawn) |
| Join step 1 · Pick groups (search, listed groups as checkboxes, Next · N, Already a member?) | `join_pick_page`, `JOIN_PICK_JS` | Guest | 0 picked = Next off | Present | "Join · pick groups" |
| Pick groups · no search match ("No groups by that name. Ask the group for its code.") | `choice_list` empty | Guest | — | Missing | No empty-search frame (low) |
| Have a code? row opens the 6-digit field in place; → enabled at 6 digits | `join_pick_page` code_state | Guest | closed · typed | Present | "Join · code · typed" |
| Code found → "Is this your group?" sheet (group card, description, sports) → Add | `join_pick_post` action=code/add, `_group_sheet_body` | Guest | — | Present | "Join · code · found" [Sheet] |
| Code added ("<Group> added · add another code"); private group pinned on top, checked | `join_pick_page("added:")`, `_pick_rows` | Guest | — | Present | "Join · code · added" |
| Code no match / rate-limited (10 checks an hour, same error) | `_code_throttled` | Guest | — | Present | "Join · code · no match" (throttle shares it) |
| Group link or QR `/join/<slug>` (private needs `?code=`) skips to step 2; signed in → group page | `join_group_link` | Guest / Member | wrong code = 404 | Present | Covered by the "Join a group" section note; no separate frame |
| Step 2 · Create account, one group ("Join <group>") or several ("Join N groups", crests) | `_join_page`, `T["join"]` | Guest | values kept on error; missing fields notice | Present | "Join · create account", "Join · create account · 2 groups" |
| Under 18 blocked, nothing stored | `/join` POST, `/account/new` POST | Guest | DOB missing · under 18 | Partial | "Join · under 18" drawn; the same error on Make your account isn't drawn (low) |
| Email already in a picked group → sign-in link, same Check your email screen (D-072, Q-027) | `/join` POST | Guest | — | Present | By design, same screen as above |
| Step 3 · Intake questions, one page per group, "Next · <next group>" | `/join/questions`, `_intake_field` | New member | required error "Answer this one to finish joining" | Present | "Join · intake questions" |
| Joining from a public event goes straight back to the event with a welcome toast (skips Your week) | `/join` POST dest `/register?`/`/lineup/` | Guest | — | Missing | Not drawn on A10/A2/W3 (name search) |
| After joining: welcome flash, then Your week | `/join` POST → `/setup/week` | New member | — | Present | Pending "3 · 10.31 · Your week" |
| Your week (`/setup/week`): Optional chip, day picker, "N of the next M practices fit", Save my week, Later | `setup_week`, `flows2.WEEK` | Member | none picked · picked | Present | "3 · 10.31 · Your week" (also A6 "Me · Your week") |
| Finish setup checklist on Schedule home (Teams · Account · Your week · Notifications), first 14 days, dismissable | `setup_card`, `flows2.SETUP_CARD`, `/setup/dismiss` | New member | done N of 4 · dismissed · hidden while waiting | Present | "6 · 10.33 · Home + Finish setup". Dismiss control not verified (name only) |
| Waiting for approval: read only; notice on Schedule; toast when trying Going/chat | `waiting_approval`, `_waiting_is_read_only`, home notice | Pending member | pending | Partial | "Schedule · waiting for approval" drawn; the blocked-action toast isn't (name only check) |
| Join request declined | `approval='declined'` (same read-only state and notice as waiting) | Declined member | declined | Missing | No declined state on any page (possibly intended to look like waiting? Not decided anywhere I saw) |
| Admin approves/declines join request (note to them, club fee added, "You’re in" push) | `/manage/join-requests/<mid>` | Admin | approve · decline · with fee | Present | A10 "Manage · Reviews needed · join request" [Sheet]; the push isn't drawn |
| Signed in + another group's link/QR → group page with Join sheet → intake questions or Schedule (D-072) | `group_join_signed_in` | Member | has questions · none · already in → switch | Present | "Signed in · group page · Join" [Sheet] |
| Crest menu · Me row and Your groups with role chips; tap switches group (`/groups/<slug>/switch`, push deep links use `?next=`) | `my_groups`, `switch_group`, `#crestMenu` | Every signed-in role | current group highlighted | Present | "Crest menu" [Recipe / Crest menu]: Me, Your groups (Member/Coach/Admin) |
| Crest menu role chip "Waiting" for a group still pending approval | `_role_in` → "Waiting" | Pending member | — | Missing | Crest menu shows only Member/Coach/Admin chips |
| Crest menu · Competitions (live ones you host or play in: Hosting / Registered) | `_crest_competitions` | Signed in | — | Present | Crest menu "Competitions … Registered"; Figma also adds Leagues and Saved (new) |
| Crest menu · Regulars admin row ("Teams to approve") for Regulars admins | `#crestMenu` `regulars_admin()` | Regulars admin (Eli) | — | Missing | Not in the crest menu frame or on A12; only way into /regulars in the design is unstated |
| Crest menu · Everything/Explore row and "+ Find or join a group" | flags `SHOW_EVERYTHING`, `SHOW_FIND_TEAM` (both off on live, D-106) | Signed in | flag on · off | Present | Figma draws "Explore" row; Find or join is in the section note, not in the frame text (name only) |
| Log out | `/logout` | Signed in | — | Present | Crest menu "Log out" |
| Regulars account with no group: Me nav with only Chat (`/messages`) | `_account_nav`, `visitor_messages` | No-group account | — | Present | A14 "Messages · Regulars account (no group)" |
| Rejoin after being removed for inactivity ("You were away a while" · Rejoin <group>, D-116) | `/rejoin`, `login_required` redirect | Removed member | — | Missing | Refusals "Removed from group" is a different case (owner removed you; offers Find or join, no Rejoin). A9 "People over time" says "They can rejoin" but the member's screen isn't drawn |
| Unsubscribe / done | `/e/u/<token>` | Guest | — | Present | "Unsubscribe", "Unsubscribe · done" |

##### Gaps in A10, ranked
1. **Rejoin after inactivity removal (D-116)**: Missing. Any member who comes back after the Removed-after window lands on this screen and must press Rejoin to get Schedule, Going and chat back. Code: `app.py` `/rejoin` (~16556) and `login_required`.
2. **Sign in returns you to the event or RSVP you came from**: Partial. This is how guests get from a public event link to Going. Only the invitation version is drawn. Code: `safe_return_path`, `auth()` next_path, `/join` POST fast path back to `/register?`/`/lineup/` (also Missing as its own row).
3. **Crest menu Regulars admin entry**: Missing. It is Eli's only way in to approve new groups. Code: ui.py 2805.
4. **Waiting for approval, blocked-action toast + crest "Waiting" chip, and the Declined state**: Partial/Missing. People in groups that approve members see these. Code: `_waiting_is_read_only`, `_role_in`, `approval='declined'`.
5. **Regulars account emails (confirm, sign-in)**: Missing from the Email page. Code: `_send_account_link`.
6. Sign in variant with "New here? · Make a Regulars account"; under-18 error on Make your account; Pick groups empty search: low-impact state gaps.

---

#### A12 Start a group (merged page: A12 · Start a group)
Code: `app.py` `/start` (`start_team`, `_START_JS`), `_approve_team`, `/manage/setup` (`club_setup`, `_plain_people`, `_add_people`, `_setup_invitees`, `_SETUP_JS`), `/regulars`, `/regulars/teams/<rid>`, `REGULARS_ADMINS`/`regulars_admin()`; `clubstart.py` (parse, create, pending_for, pending, decide, to_set_up, mark_set_up, SPORTS); `nav.py` start_team/club_setup/regulars_home/regulars_team. Entry: Discover top bar action (app.py 1794), approval email → `/login?next=/start`. Flows captures: not checked. 2.0: not checked.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Entry: Discover top bar "+" | `discover()` top_bar action `/start` | Anyone | Discover is off on live (D-106), so the entry is hidden there | Present | A14 note "Start a group is the top bar’s +" (D-133); "Discover · Map · Nothing here" also has Start a group |
| Signed out → Sign in → back to /start | `start_team` → `/login?next=/start` | Guest | — | Present | A12 "Signed in" note ("signed out: A10 Sign in first") |
| Step 1 form: name, sports (chips) with a governing body each, city, organization email, "Use Regulars for our website" toggle (hides Website), review notice, Send for review | `start_team`, `clubstart.parse` | Account holder | — | Present | "Start a group · 1 Your group", "· 1 Regulars hosts our website". Code's sport list is aquatic (Water polo, Swimming, Open water, Other) against D-125; Figma uses volleyball, kickball and others |
| Form errors (name, sport, city, email) as a notice | `clubstart.parse` ValueError | Account holder | — | Present | "Start a group · 1 Needs fixing" (Figma puts the errors on each field) |
| Email to Regulars admins: "New team to approve" | `start_team` POST | Regulars admin | — | Missing | Not on the Email page |
| In review ("<name> is in review", Back to Discover) | `clubstart.pending_for` | Requester | — | Present | "Start a group · In review" |
| Regulars admin · Teams to approve list | `/regulars` | Regulars admin | has items · empty ("No teams to approve") | Partial | "Regulars admin · Groups to approve" drawn with items; the empty state isn't |
| Regulars admin · Review a team: Sports, City · email, Website, From <who>, Approve / Decline | `/regulars/teams/<rid>` | Regulars admin | pending · already approved/declined | Partial | "Regulars admin · Review a group" + "· Decline" [Recipe / Decline group]; the "Already approved/declined" state isn't drawn |
| Approve creates the group (own DB, listed, team page on if asked), makes the requester owner, approval email | `_approve_team`, `clubstart.decide` | Regulars admin | — | Partial | Behaviour covered by notes; the approval email ("<name> is approved") isn't on the Email page |
| Decline + decline email ("We couldn't approve this team") | `regulars_team` POST decline | Regulars admin → requester | — | Partial | Figma "Not approved" with a reason and "Edit and send again" is richer than code (code: email only, form starts empty again). Decline email not on the Email page |
| Approved → /start opens the new group as owner at /manage/setup (resume until finished) | `clubstart.to_set_up`, `start_team` | New owner | — | Present | "Start a group · Pick up where you left off" |
| Step 2 · Bring your people: Upload a CSV (Sport:80 export runs the import; other files add names/emails) · Paste a list · Start empty; chosen file row with Change | `club_setup` step=people, `import_roster`, `_plain_people` | New owner | file picked · paste open · empty | Present | "Start a group · 2 Bring your people". Paste-open state not drawn separately (low). Figma adds Match columns, Review people, Couldn’t read the file, Copy from another app (new) |
| "Insurance numbers carry over" notice when the file has them; "N people added" toast | `club_setup` | New owner | — | Present | "Association numbers carry over" on 2 Bring your people |
| Step 3 · Invite: Send invites (N people by email, confirm) · Invite link Copy · QR code Download · You're the owner · Open <group> | `club_setup` step=invite, `components.confirm("setupInvite")` | New owner | no invitees (no Send row) · email not set up flash | Present | "Start a group · 3 Invite", "· 3 Invite · Send invites?" [Recipe / Send invites]. Figma adds "Turn on your team page" |
| Setup invite email "Join <group> on Regulars" with /join/<slug> | `club_setup` action=invite | Invitees | — | Missing | Not on the Email page |
| Open <group> finishes setup → Schedule | `clubstart.mark_set_up`, redirect `/practices` | New owner | — | Partial | Figma lands on Manage › Needs you with Finish setup (A9 "Manage · Needs you + Finish setup · Desktop"), a different landing. Design intent, not yet in code |
| "Start a team" wording (nav titles, Discover action, form labels "Team name") | nav.py 265–266, app.py 1794, 2280+ | — | — | Dropped (Q-306) | Renamed to "Start a group" in Figma; code copy still says team |

##### Gaps in A12, ranked
1. **Lifecycle emails (new group to approve, approved, declined, invite people)**: Missing from the Email page. Every new group depends on them. Code: `start_team`, `regulars_team`, `club_setup`.
2. **Crest menu way into Regulars admin**: Missing (also listed under A10). Code: ui.py 2805.
3. **Regulars admin empty and already-decided states**: Partial. Code: `/regulars`, `/regulars/teams/<rid>`.
4. **Open <group> landing**: Partial. Code goes to Schedule, Figma goes to Manage › Needs you. Pick one before the rebuild.
5. Code copy is out of date ("Start a team"; aquatic-only sport list in `clubstart.SPORTS` against D-125). These are code problems, not Figma gaps.

---

#### A13 Invitations & claims (merged page: A13 · Invitations & claims)
Code: grep `invit|claim` across *.py. **Live code has no event or group invitations and no claims.** The A13 page (register a team, co-host, share events, claim an event, claim a group someone named) is all design ahead of code. What code does have: network (board-to-board) invitations and requests, `xthreads.py` (`invite`, `answer`, `ask_to_join`, `answer_request`, `leave`, `set_public`), `app.py` `_xb_manage` (~15573), `/manage/club/threads/<key>/invite` (`club_thread_invite`), `_xb_invite_push`, `_xb_request_push`; people invites in setup (A12) and the group join link/QR/code (A9 Tools › QR, Website & sharing › Group search). The only "claim" in code is the free-trial self-claim on `/register` (`action=claim`, publicfeed.py 1665), which belongs to A2/Register, not A13. Flows captures: not checked. 2.0: not checked.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Invite a club to a network: search listed groups or a 6-digit join code | `club_thread_invite` | Board/Admin of a joined club | no match ("There's no club with that code") | Present | A9 "Network · Invite a group"; A5 "Network · invite a team" |
| Invited board's view: "<Club> invited your board" + clubs list + Decline / Join | `_xb_manage` mine=invited | Invited club's admins | accept → chat · decline | Present | A9 "Network · Bay Area boards · invited" |
| Push "<Club> invited your board" / "<Club> asked to join" | `_xb_invite_push`, `_xb_request_push` | Board | — | Missing | Notifications not drawn anywhere I searched (low) |
| Network requests to join: row → "Let <club> in?" confirm (Approve / Decline) | `_xb_manage` approve/refuse | Any joined board | — | Partial | "Requests to join" rows on "Network · Bay Area boards"; the confirm dialog isn't verified (name only) |
| Network settings: name, About, Visibility sheet (Private/Public + why go public), clubs with status words, Save, Leave network confirm, ⋯ Open the chat | `_xb_manage` | Joined board | private · public | Partial | Main frame present on A9; Visibility sheet, Leave confirm and ⋯ menu not seen as frames (name only) |
| Threads list shows invited networks ("Invited · your board decides") | `club_threads` | Admin | — | Present | A9 "Chat threads" (name only) |
| Invite people to the group (email, link, QR, code) | `club_setup`, `club_group_search`, `/manage/tools/qr` | Admin | private shows code + New code | Present | A12 "3 Invite"; A9 "People · Send invites?", "Tools · QR codes", "Discover listing · Private" |
| Event/group invitations (register a team, co-host, share events), claim links, claiming events or groups | none | — | — | n/a (not in code) | See New in Figma |

##### Gaps in A13, ranked
1. **Network invite/request push notifications**: not drawn. This is how a board finds out it was invited. Code: `_xb_invite_push`, `_xb_request_push`.
2. **Network sheets (Visibility, Leave, Let them in?)**: only matched by name, not verified on A9.
3. Nothing else in code is missing. A13 is a design-first page.

---

#### A14 Discover & networks (merged page: A14 · Discover & networks)
Code: `app.py` `/discover` (~1787), `SHOW_DISCOVER`/`SHOW_EVERYTHING`/`SHOW_FIND_TEAM` (~542), `_everything_off`, `/find`, `/t/<slug>` + `/schedule` + `/lineup` (`_team_visit`, `_team_about`, `_team_page`, `_team_not_found`, `_visiting_nav`), `/t/<slug>/message`, `/messages`, `/messages/<rid>` (+resolve), `/manage/visitor/<rid>` (+resolve), `_vreq_*`, `/n/<tid>` (`network_page`), `/group-logo`, `/group-banner`; `visitors.py`, `platform_groups.py`, `xthreads.py`. Flows captures: not checked. 2.0: not checked.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| SHOW_DISCOVER off on live: /discover → Schedule when signed in; Explore and Find hidden | `_everything_off`, flags | Signed in | flag on · off | Present (as a state) | D-106; Figma draws the on state |
| Discover top bar (EXPLORE · Discover · + Start a group) | `discover()` | Everyone | — | Present | "Discover · List" (+ Desktop, Tablet) |
| Kind chips Teams · Events · Competitions (tap again to clear) | `components.filters` | Everyone | all · one kind | Present | Figma chips Groups · Events · Competitions · Networks, plus search and List/Map (new) |
| Teams near you: rows open your own Schedule, a team page when on, otherwise Join | `discover()` rows | Everyone | — | Present | "Groups near you"; the row-to-Join fallback isn't drawn (low) |
| Networks section (public networks · N clubs) → /n/<id> | `discover()` nets | Everyone | — | Present | "Discover · List (scrolled)" "Public networks" |
| Open to visitors (next practice + 2 Lineup events) | `discover()` events | Everyone | empty "Nothing open yet" | Partial | List present; empty state not drawn (only "Map · Nothing here") |
| Open for registration (live competitions accepting teams) | `discover()` competitions | Everyone | empty with "New competition" for signed in | Partial | List present; empty + New competition button not drawn |
| Everything place: Discover · Map (/home pins) · Chat tabs | `nav_context` place=everything | Signed in | — | Dropped (Q-308, D-122) | Map tab merges into Discover List/Map |
| Team page About / Schedule / Lineup with Visiting nav (dashed crest, About · Schedule · Lineup · Join), counts only, "Join to say Going" notice | `/t/<slug>`, `team_page_events` | Visitor (signed in or out) | page off/unknown → not found | Partial | W2 "Group page · about", "· schedule", "Team page · off or not found"; the Lineup tab has no frame |
| Visiting your own group: message rows go to Ask the club (`/chat?c=requests`) | `_team_about` member branch | Member | — | Missing | Not drawn (low) |
| Team page links to its public networks ("Part of <network>") | `_team_about` | Visitor | — | Present | W2 sections list Networks (D-121); not frame-verified |
| Message a thread from the team page (sheet: Subject optional, Message, Send) | `/t/<slug>/message` | Regulars account | signed out → Sign in | Present | "Group page · message" [Recipe / New request] |
| Visitor thread: "Message sent · to …", "<name> picked this up", replies, Mark resolved | `/messages/<rid>`, `_vreq_items` | Visitor | waiting · answered · resolved | Present | "Group page · message thread" |
| Visitor Messages list (Requests, unread) | `/messages` | No-group account | empty "No messages yet" | Partial | "Messages · Regulars account (no group)"; empty state not drawn. In a club it redirects to Me › Chat (A5 "24 · Your requests") |
| Make your account (18+, email link confirm, "TO MESSAGE <CLUB>") | `/account/new`, `/a/<tok>` | Guest | already on Regulars → sign-in link | Present | "Regulars account · create" |
| Club side: visitor message in Requests, answer, resolve (Who answers only) | `/manage/visitor/<rid>` | Who answers | — | Present | A5 "37 · Visitor request" |
| Notices, push and email for visitor messages (to the club, and replies to the visitor) | `_vreq_tell_club`, `_vreq_tell_visitor` | Both | — | Missing | Emails not on the Email page (low) |
| Network page: title, NETWORK · N CLUBS, About, Clubs (rows open team pages when public) | `/n/<tid>` | Everyone | not found/private → empty 404 | Partial | "Network page · public"; not-found state not drawn |
| Ask to join a network (club board/admin) → "Your club asked to join" | `network_page` POST | Other club's board | requested | Partial | "Network page · another club's board" (Ask to join); the requested notice isn't drawn |
| Create a network (New thread → A network of clubs, Private/Public) | `club_thread` who=boards | Admin/Board | — | Present | A9 "Chat threads · New network", "· public"; A5 "Network · start" |
| Network chat (xb channel) for boards | `xb_api`, chat channel | Board | — | Present | A5 "Chat · networks", "Network · channel info" |
| Group search listing / private with 6-digit code, New code, Copy code | `club_group_search` | Admin | listed · private | Present | A10 "Website & sharing · Group search · listed/private"; A9 "Discover listing · Listed/Private" |
| Sharing an event to other groups | none in code | — | — | n/a (not in code) | A4 "Share with groups", "Event · Shared by another group" are new in Figma |

##### Gaps in A14, ranked
1. **Team page Lineup tab**: Partial. Visitors browse a group's events here before joining. Code: `team_page_events` (`/t/<slug>/lineup`).
2. **Discover empty states (Open to visitors, Open for registration + New competition)**: Partial. A new city or a new platform will show these first. Code: `discover()`.
3. **Network page states (requested, not found)**: Partial. Code: `network_page`.
4. **Visitor messages list empty state and visitor-message emails**: Partial/Missing. Code: `/messages`, `_vreq_tell_*`.
5. **Visiting your own group's team page (rows route to Ask the club)**: Missing, edge case.

---

#### New in Figma, not in code (brief)
- A10: Pending onboarding "Invite" landing (invited by a coach, DOB first, Google), "Teams" picker step, Notifications ask + system prompt as steps; Refusals "Before setup" (Going blocked until setup); crest menu Leagues and Saved groups ("Following · not a member", Visit); Sign in Desktop/Tablet.
- A12: Start a group variants From an invitation, Moving from another app, Already on Regulars (ask to help run it), Not approved with reason + Edit and send again, Decline sheet asking what to fix; step 2 Copy from another app, Match columns, Review people (duplicates, fixes), Couldn’t read the file; step 3 Turn on your team page; Open lands on Manage › Needs you + Finish setup; Desktop/Tablet.
- A13: the whole page: invitations to register a team, co-host or share events (admin, coach, signed-out views; answered, ended, withdrawn), Interested without an account, invite the host of an off-platform event, claim an event (verify, fix details, already claimed, link expired, not ours, merge with yours), claim a group someone named → Start a group from a claim; A9 Needs you "Invitations".
- A14: Discover search, List/Map with pins, group preview (Open page, Directions), Networks chip, "See all", Desktop/Tablet; network page Discover/Chat nav.
- A4: Share with groups; Event · Shared by another group.

### G6 · Competitions (A11)

Scope: every live competition screen, action and state in code, mapped to the five merged A11 pages (A11 Competitions 247:215849, A11.1 Setup & leagues 247:216890, A11.2 Registration & teams 247:251425, A11.3 Schedule & game day 247:252948, A11.4 Results & standings 247:261231), plus W3 (248:286223) and the pages that hold entry points (A8 Create, A10 Access crest menu, A14 Discover, A3 Schedule, A6 Me). The old A11 page in 99 Archive (172:2) was not counted.

Code (read on main, Dec 14): `competitions.py` (562 lines: tables, fees, windows, review, fit, standings), `app.py` "# ---------- Competitions" block lines 2737–3522 (12 routes), competition nav and crest menu `app.py` 549–583 / 640–645, Discover `app.py` 1787–1855, Me › Calendar games `app.py` 2537–2585, crest menu template `ui.py` 2801–2803, routes in `nav.py` 251–258, tests `test_competitions.py` (10 tests). Starting inventory: `docs/flows-map.md` "Inventory · Competitions (A11, Dec 7)" (26 rows) — verified row by row against current code; no competition code changed since Dec 8 (`git log --since=2026-12-08` shows no commits to competitions.py or the block).

Flows captures (za2gIOHLfOZyYCWqp6rc4Z): pages 16–20 "Competitions · …" located; Organizer (1:18) and Org host (1:19) each hold one section ("Competitions · Organizer · flows", "· Org host · flows"). Frame-level read of these and of Participant (1:20) / Signed out (1:21) was NOT done: the Figma MCP call limit was reached mid-audit. States were taken from code instead, which is the source of truth.
2.0 (X1hA7Tpq3qoRN9fKMPEw3R): NOT checked (same call limit).
Merged file: all frames on the five A11 pages, W3, and competition mentions on A3, A4, A5, A6, A8, A9, A10, A14 were read (frame names + visible text). Overlay detection: no sheet/dialog/confirm instances were found inside any A11 phone frame.

Decisions applied: Q-301 (one way in, interest check → "Set it up" basics → readiness overview; the five steps become its sections), Q-302 (place tabs Players Schedule · Results · Chat · About; Staff … · Manage), Q-303 (crest menu lists yours; Manage › Activities › Competitions lists the group's; games land on Schedule and Calendar), Q-304 (roles Director · Staff · Captain · Player · Signed out), Q-305 (build scope now; large-event and online payment LATER), Q-313 (Standings tab is Results), Q-323 (one Create list from either +; Competition/League quick start, scheduled from their hub).

#### A11 · Competitions — the place, players, join (merged page: A11 Competitions; public parts W3)
Code: `/competitions/<id>` `competition_page` (+ `_cmp_join`), POST `/competitions/<id>/join`, `_competition_nav`, `_crest_competitions`, `competitions_home` (Playing part), `_cmp_not_for_players`, `_cmp_not_found`, `/discover?view=competitions`, `_me_week_items`.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| My competitions · Playing (registered row with team + next game day; "Registration open until …" row with Join) | `/competitions` `competitions_home` | anyone signed in | registered, open to join | Present | A11 › Player › "My competitions · Playing" (247:215853): "Eastside Rec · registered · Sat, Feb 7", "Registration open until Mar 1 · Join" |
| Competition place nav (code: Schedule · Standings · About; crest = tone + initials) | `_competition_nav` | everyone incl. signed out | tab lit per screen | Present (changed by Q-302/Q-313) | Player frames carry "SL · Schedule · Results · Chat · About"; Standings renamed Results (Q-313), Chat added (Q-302). Staff "Manage" tab variant seen only on desktop sidebar frames |
| Crest menu › Competitions (live ones you host or play in, chip Hosting / Registered, max 6) | `_crest_competitions`, `ui.py` 2801–2803 | signed in | Hosting chip, Registered chip, current place highlighted | Partial | A10 Access › "Crest menu" (247:50025) / "Recipe / Crest menu" (247:50031) show Competitions › Mission Bay Invitational · Registered. Hosting chip (organizer) not drawn anywhere |
| Competition games on Me › Calendar (GAME row, links to competition schedule) | `_me_week_items` 2575–2585 | captain + roster players | game in week | Partial | Drawn on A3 › "Schedule · Competition games" (247:170917) and "Schedule · Games changed after publishing" (247:170981). No A6 Me › Calendar frame shows a competition game (Q-303 says Schedule and Calendar) |
| Discover › Competitions chip + "Open for registration" (live, still open; kicker sport · TOURNAMENT/LEAGUE, teams count) | `discover` 1843–1854 | everyone | list, empty "Nothing open for registration" + New competition | Present (empty state not checked) | A14 › "Discover · List" chip Competitions; "Discover · List (scrolled)" Open for registration. Note: live has SHOW_DISCOVER off |
| Join · Open: info blocks WHEN/WHERE/HOSTED BY, metrics TEAMS n/cap and FEE/per, "Register <team>" as captain (fee by window, early price line), "Join as a player" (disabled when no teams), Division select, Team select (player), clearance checkbox, Register · $fee | `_cmp_join` | signed in, not on a team | captain picked, player picked (team picker shown, division hidden), no teams yet (player disabled), error callout | Partial | A11 › "Join · Open" (247:216200) draws the captain state fully. Player-picked state (Team select) and "no registered teams yet" disabled state not drawn. A11.2 Register · Choose/Fee/Questions/Review/Registered is a richer replacement flow (see A11.2) |
| Register POST: captain creates team + captain as first player + owed charge (reason competition, due = close date); player joins roster (+ player-fee charge when fee per player); clearance required else 400 | `competition_join`, `register_team`, `join_team` | signed in | team fee, player fee | Present | A11.2 "Register · Fee & add-ons" ("Who pays …"), "Register · Review", "Register · Registered"; A11.2 note "Payment is a charge in the group's ledger (D-132)" |
| Join · Already registered ("<team> is registered", next game row, "Your games show on your Calendar") | `competition_page` (team branch) | captain or player | with / without next game | Present | A11 › "Join · Already registered" (247:216285); copy now "show on your Schedule" |
| Join · Closed (closed by date "Registration closed Mar 1" / full / not live) + Message the organizer → DM | `competition_page` closed branch, `dm_channel` | signed in | closed by date, full, generic closed; organizer button hidden when you are the organizer | Present (full state changed) | A11 › "Join · Closed" (247:216315). "Full" now drawn as A11.4 "Sold out · Waitlist" (waitlist is new; code just closes) |
| Public page · Open (signed out): info, metrics, Sign in to register / Join Regulars, both returning to the page | `competition_page` (not m, open) | signed out | open | Present | W3 › "Public page · Open" (247:216698); section note "Sign in to register or follow … Signing in keeps the page pinned" |
| Public page · Closed (signed out, compact bar back to Discover, "Registration is closed · Schedule, results and standings stay public") | same | signed out | closed | Present | W3 › "Public page · Closed" (247:216821), same copy |
| Public / non-organizer schedule (all games, read-only, "No games yet" empty) | `competition_schedule` (not org) | everyone | games, empty | Partial | W3 › "Public page · Schedule" (247:216768). Signed-in player version in A11 › "Competition · Schedule" (247:215954) is drawn as the group's Schedule ("MY SCHEDULE", group nav), not the competition's full schedule. Empty state not drawn |
| Workspace · Not for players (Organizers only + Back to the competition) on teams / fit / game / registration | `_cmp_not_for_players` | players, others | — | Present | A11 › "Workspace · Not for players" (247:216422), same copy |
| Not found (unknown id or someone else's draft, 404; back to Competitions or Discover; Discover competitions) | `_cmp_not_found` | everyone | signed in / out back target | Present | W3 › "Not found" (247:216870), same copy |
| Draft opened by its organizer redirects to its setup step | `competition_page` | organizer | — | Present (as behaviour) | Readiness overview is where a draft opens (Q-301); no separate frame needed |

##### Gaps in A11, ranked
1. Competition games on Me › Calendar — Partial — players look at Calendar weekly; code puts their games there (`app.py` 2575–2585) but A6 Calendar frames show none (only A3 Schedule does).
2. Join · Open player path — Partial — the "Join as a player → pick a team" state and the "no teams registered yet" (player option disabled) state are not drawn; this is how every non-captain gets onto a roster today (`_cmp_join`, `app.py` 3196–3229).
3. Signed-in player's view of the whole competition schedule — Partial — A11 "Competition · Schedule" shows the group Schedule, not the competition's full game list that code shows under the competition nav (`competition_schedule`, `app.py` 3356–3384); schedule empty state not drawn.
4. Crest menu Hosting chip — Partial — organizers' live competitions listed with "Hosting" (`app.py` 555) not drawn.

#### A11.1 · Setup & leagues (merged page: A11.1 Setup & leagues)
Code: `/competitions` (Hosting part), `/competitions/new`, `/competitions/<id>/setup/<basics|sports|format|registration|review>`, `/competitions/<id>/setup/swimming`, `_cmp_save_division`, `_cmp_save_price_row`, `_cmp_overview`, `competition_page` host view (`?view=public`).

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| My competitions (Hosting: live row "dates · city · Live/Over" + team count; draft row "Draft · setup N of 5" resuming at its step; org-hosted 2-line subtitle) + top bar + New competition | `competitions_home` | anyone signed in (organizes) | hosting live, over, draft, org-hosted | Present | A11.1 › Director › "My competitions" (247:216894); "My competitions · Co-host" (247:219051) "Hosted by Bay Club Volleyball · Live" |
| My competitions empty ("No competitions yet" + New competition) | `competitions_home` | signed in, none | empty | Missing | Not drawn on any merged page |
| New competition entry point (+ on My competitions, Discover empty-state button) | `/competitions/new` | signed in | — | Present (moved, Q-301/Q-323) | A8 › "Create · What are you adding?" (from Schedule 295:5794 / from Lineup 295:5945) → Competition / League; "New competition · Quick start" (247:181248); "Competition · Posted · Schedule it" (247:181601) |
| Setup · Basics (Name, Tournament/League, Host it myself / An organization hosts it + Organization field, Venue with verified address, Starts/Ends, Next: sports, Save) | `_cmp_basics_form` | organizer | default, org host (Organization field shown) | Partial | A11.1 › "Basics" (247:217409) draws default with both host options; the org-host state with the Organization field is not drawn |
| Setup · Basics error (callout "Add a name and dates" / "Check the dates"; name, start, end-before-start; Save with a name keeps a draft) | `basics_errors`, `_cmp_errors_callout` | organizer | missing name/date, end before start | Partial | A11.1 › "Basics · Error" (247:217486) draws name + start-date errors; "Check the dates" (end before start) not drawn |
| Save keeps a draft at the current step ("Draft · setup 3 of 5") | `competition_setup` go=save | organizer | — | Present | "Save" in every setup frame; "Draft · setup 3 of 5" row on My competitions |
| Readiness overview replacing the 5-step wizard (Q-301) | not in code (code is a 5-step wizard) | director | — | Present (decision) | A11.1 "Setup · Phone" (247:217214): Basics & sports · Divisions & format · Registration & fees · Schedule & staff, "3 of 4", Open registration; "Readiness overview · Desktop" |
| Sports chips (save on tap) | `_cmp_sports_body`, `set_sports` | organizer | picked / not | Present | A11.1 › "Sports & divisions" (247:217524) chips (all-sports set) |
| Divisions per team sport: section "Add division", rows "<format> · N teams" | same | organizer | list | Present | Same frame: "Add division", "Open · Round robin → bracket · 6 teams" |
| Add division sheet (Name, Teams) / Edit division sheet (Name, Teams, Save, Remove; remove refused while teams registered) | `_cmp_sheet_form` cmpDiv-*, cmpDivEdit-*, `_cmp_save_division` | organizer | add, edit, remove, remove blocked | Missing | No sheet frame or overlay instance on A11.1 (flows-map also said "no frame") |
| Events sub-step (code: Swimming events · 1 Events · 2 Genders · 3 Relays, Select all per group, live "Done · N events, N relays") | `competition_swimming`, `save_swimming` | organizer | picks, select all, live count | Present (content inconsistent) | A11.1 › "Sports & divisions › Running events · Track" (247:217621) has all three groups, Select all and "Done · 18 events, 4 relays", but its title reads "Kickball events" over swim-stroke event names — label and content disagree (sport-neutral rewrite half done) |
| Events summary rows on Sports (Events / Genders / Relays → sub-step) | `_cmp_sports_body` | organizer | — | Present | Sports & divisions frame: "Events · 18 selected…", "Genders", "Relays" |
| Format: Round robin / Bracket / Both, Game length, Break, Scoring Simple | `_cmp_format_body` | organizer | simple | Present | A11.1 › "Format" (247:217940) |
| Format: Custom points (Win · Tie · Loss fields shown) | same | organizer | custom | Missing | Only the Simple state is drawn on any merged page |
| Registration: Team fee / Player fee, Base fee, Windows (+ Add), Add-ons (+ Add), Require insurance for every player | `_cmp_registration_body` | organizer | with / without windows and add-ons | Present | A11.1 › "Registration" (247:218136) |
| Add window / edit window sheet (Name, Until, Fee, Remove); Add add-on / edit add-on sheet (Name, Fee per person, Remove) | `cmpWinNew`, `cmpWin-*`, `cmpAddNew`, `cmpAdd-*`, `_cmp_save_price_row` | organizer | add, edit, remove | Missing | No sheet drawn; "Pricing setup · Desktop" (247:218355) exists but its contents were not read (call limit) — treat as not verified |
| Review · Ready (rows Basics/Sports/Format/Registration each opening its step; "Ready to publish … Registration opens now"; Publish) | `_cmp_review_body` | organizer | ready | Present | A11.1 › "Review · Ready" (247:218493) |
| Review · Needs attention ("N things to fix", rows with Fix) and Publish refused server-side | `review`, POST go=publish | organizer | no name/dates, no sports, no events, no divisions, division < 2 spots | Present | "Review · Needs attention" (247:218558); "Publish · Blocked · Desktop" (247:218599) |
| Edit a live competition (same steps, title "Edit competition") | `_cmp_task` | organizer | — | Present (as readiness overview) | No in-app link in code (URL only); Figma edits from the readiness overview. Title state itself not drawn |
| Workspace · Overview: eyebrow LIVE/OVER · dates, metrics TEAMS/GAMES/PLAYED, + Fit the schedule, On deck (2) → Enter result, Needs you (N not cleared per team → Teams; N teams unpaid → Charges) | `_cmp_overview`, `_cmp_needs` | organizer | games, needs, none | Present | A11.1 › "Workspace · Readiness overview" (247:216939): metrics, On deck, Needs you "2 players not cleared · Review", "1 team unpaid · Charges" |
| Workspace · Overview empty ("No games yet · Fit the schedule") | `_cmp_overview` | organizer | no games | Missing | Not drawn |
| Workspace · Overview · org host (eyebrow HOSTED BY …, no On deck header, no Needs you, callout "You manage it because you created it …") | `_cmp_overview` host_mode org | organizer of org-hosted | — | Present | A11.1 › "Workspace · Overview · Co-host" (247:219071), same callout copy |
| Public page · Host view (`?view=public`: info + Open workspace) | `competition_page` | organizer | — | Present (entry point open) | A11.1 › "Public page · Host view" (247:219139). Code has no link to it (Q-021 still open in code); Figma entry not verified |

##### Gaps in A11.1, ranked
1. Division add / edit / remove sheets — Missing — without them a director cannot create the divisions that registration, fit and Results depend on; remove is blocked while teams exist (`app.py` 2964–2977, 3005–3024).
2. Window and add-on add / edit / remove sheets — Missing — early-bird pricing and add-ons are set only here (`app.py` 2980–2993, 3086–3114); "Pricing setup · Desktop" not verified.
3. Custom points state (Win · Tie · Loss) — Missing — changes how Results rank teams (`_cmp_format_body`, `competitions.py` save_format).
4. Basics org-host state (Organization field) and end-before-start error — Partial (`_cmp_basics_form`, `basics_errors`).
5. My competitions empty state and Workspace overview "No games yet" — Missing — first-run states for every new organizer.
6. Events sub-step labelling — content inconsistency: titled "Kickball events" but lists swim strokes and relays; fix before handoff.

#### A11.2 · Registration & teams (merged page: A11.2 Registration & teams)
Code: `/competitions/<id>/teams` `competition_teams`, `/competitions/<id>/registration` `competition_registration`, `mark_paid`, `team_paid`, `team_owed`, `_cmp_wp_cleared`, `_cmp_division_chips`.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Workspace · Teams: division chips "Name · count" (2+ divisions), row per team "N players · all cleared / N not cleared · paid / unpaid / host" (host first) | `competition_teams` | organizer | one division (no chips), many, host team, empty "No teams yet" | Partial | A11.2 › "Workspace · Teams" (247:251874) draws chips and all row variants; empty state not drawn |
| Team players sheet (TEAM eyebrow, person rows Cleared / Not cleared, "No players yet") | `cmpTeam-*` sheet | organizer | players, empty | Missing | No sheet on A11.2. Captain's "Roster · Captain" (247:251721) shows a roster but for the captain role, with different actions |
| Clearance per player (water polo: USA Water Polo verified and current, or the club's active trial counts) | `_cmp_wp_cleared` | organizer | cleared, not cleared, trial | Present (generalised) | Teams rows and Needs you show not-cleared counts; "Why not cleared · Desktop" (247:252775) and "Join · Not cleared" (A11) explain reasons. Trial-counts-as-cleared rule not shown |
| Workspace · Registration & charges: metrics REGISTERED n/cap · PAID · OWED, rows "$ · window/fee · paid|owed", Mark paid, ledger callout | `competition_registration` | organizer | owed, paid, host excluded | Present | A11.2 › "Workspace · Registration & charges" (247:251938), same copy |
| Mark paid confirm dialog ("Mark <team> paid? … It stays in the charges history", Mark paid / Cancel) | `components.confirm` cmpPaid-* | organizer | confirm, cancel | Missing | Row shows "Mark paid" but the confirm dialog is not drawn |
| Register as captain / join roster (see A11) | `competition_join` | signed in | captain, player | Present | A11.2 Register · Choose → Fee & add-ons → Questions → Review → Registered (new, richer than code) |

##### Gaps in A11.2, ranked
1. Mark paid confirm — Missing — the only money action directors take today; the confirm protects a ledger change (`app.py` 3511–3515).
2. Organizer's team players sheet — Missing — the only way a director sees who is on a team and who isn't cleared (`app.py` 3348–3351).
3. Teams empty state — Partial (`app.py` 3353).

#### A11.3 · Schedule & game day (merged page: A11.3 Schedule & game day)
Code: `/competitions/<id>/schedule` (organizer), `/competitions/<id>/fit` `competition_fit`, `cmpn.fit`, `round_robin_pairs`.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Workspace · Schedule: On deck (1), games by weekday, Event row with score + "final", rows open Enter result | `competition_schedule` (org) | organizer | games, empty "No games yet · Fit the schedule" | Partial | A11.3 › "Workspace · Schedule" (247:252952) draws On deck and Saturday with finals; empty state not drawn |
| Fit planner: Division, Window starts/ends (day + time), Pools (comma list), result callout, Fit schedule (places round robin, nobody back to back when the window allows) | `competition_fit` | organizer | fits; partly fits ("N of M games fit · Make the window longer or add a pool"); already has games (button disabled); fewer than 2 teams | Partial | A11.3 › "Workspace · Fit planner" (247:253031) draws "15 games fit in 2 venues"; Pools renamed Venues. Partly-fits, already-scheduled and needs-2-teams states not drawn |
| Overview "+" = Fit the schedule | `_cmp_overview` top bar action | organizer | — | Not checked | Readiness overview text has no "Fit the schedule"; top-bar action not inspected |

##### Gaps in A11.3, ranked
1. Fit planner non-happy states (partly fits, already scheduled, needs 2 teams) — Partial — each changes what the director can do; "already has games" disables Fit (`app.py` 3419–3433).
2. Organizer schedule empty state — Partial (`app.py` 3378–3379).

#### A11.4 · Results & standings (merged page: A11.4 Results & standings)
Code: `/competitions/<id>/standings` `competition_standings`, `/competitions/<id>/games/<gid>` `competition_game`, `cmpn.standings`, `record_line`, `save_result`, `push_member(... "competition" ...)`.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Standings (now Results, Q-313): division chips, "rank · team" over "W–L(–T) · pts · ±GD", ranked pts → GD → GF → name | `competition_standings` | everyone incl. signed out | per division, empty "No standings yet" | Partial | A11.4 › "Workspace · Results" (247:261235) and A11 › "Competition · Results" (247:216019) draw the table; empty state not drawn |
| Enter result: two scores, Final checkbox (on by default for a new game), Save result, callout "Standings update right away · Teams get a push" | `competition_game` | organizer | new, edit, final / not final | Present | A11.4 › "Workspace · Enter result" (247:261322), copy now "Results update right away" |
| Push to every player on both teams when a result is Final ("Home h–a Away · Final · <name>" → standings) | `competition_game` 3470–3476 | players | — | Present (as callout) | Enter result callout; A11.3 "Score entry" adds Unofficial → Final flow (new) |

##### Gaps in A11.4, ranked
1. Results empty state ("No standings yet") — Partial (`app.py` 3397).

#### New in Figma, not in code (brief)
- Competition Chat tab and Staff "Manage" tab (Q-302); Spectator "Competition · Follow" with Get updates.
- Player hub "Competition · My competition" (record, announcements), Captain "Team" readiness, Profile "Competition history" and "Affiliations".
- "Join · Not cleared" (renew membership before check-in).
- A11.1: readiness overview (phone + desktop), Start from a template, Sports & disciplines / Stage · Format / Registration form builder / Pricing setup (desktop), Leagues (Seasons, Phases, Fixtures), Hosts & staff, Co-host invite, Add external club.
- A11.2: Register flow (free agent, join via captain invite, Questions, promo code, refund policy, Pay), Roster · Captain with invites/locks, Relay order, Skill scores, Scramble, Requirements, Why not cleared.
- A11.3: Venue grid, Auto schedule, League calendar, Matchups, Delay · Cascade, Live board, Check-in, Score entry (offline, Unofficial), Timing · Heat, scoped Scorekeeper.
- A11.4: Bracket, Heat results, Team points, Finance, Attendance, Archive & duplicate, Next season, Sold out · Waitlist, Postponed, Canceled.
- A8: Create list with Competition / League and Competition quick start (Q-323).

### G7 · Public web (W1 Marketing site · W2 Team page · W3 Event & competition pages)

Sources checked:
- **Code:** repo the repo, branch main at `07ea444`, read only. Files: `app.py` routes listed per area, `publicfeed.py`, `visitors.py`, `ui.py` `T["website"]`, `docs/flows-map.md`, `docs/decisions.md`.
- **Merged file `1EEHL6aiLXSrCofvBryMqm`:**
  - Pages read in full: W1 `248:286378`, W2 `248:291896` and W3 `248:286223`, with sections, frames, overlay instances and text.
  - Searched for public features: A9 `223:12` (Group settings › General › Website & sharing, Tools › QR), A10 `247:47820`, A14 `247:270864`, A5 `247:190428`, A11 `247:215849`, A11.2 `247:251425`, A11.4 `247:261231`, Refusals `247:190475` and Email `247:204472`.
- **Not checked:**
  - **Flows captures `za2gIOHLfOZyYCWqp6rc4Z`:** I could list its pages (02 Guest, 20 Competitions · Signed out and others) but not their frames. The Figma MCP call limit was hit at that point, so I used the captures index in `docs/flows-map.md` rows 27–58 and 158–186 instead.
  - **Regulars 2.0 `X1hA7Tpq3qoRN9fKMPEw3R`:** not opened, for the same reason.

Rules applied: D-091 (public pages never name athletes), D-093 (visitor messages), D-095 (networks), D-096 (team page in Explore; /widget "isn't designed as a separate screen"), D-121 (team page = website), D-123 (plans, then Join), D-125 (no aquatic language).

---

#### W1 · Marketing site (merged page: W1 · Marketing site)
Code: there are **no marketing, landing, pricing or help pages** in code. `static/` has only fonts, icons, brand marks and splash images, with no HTML pages.
- `/` sends a signed-out visitor to `/join` (Join a group) and a signed-in person to `/practices` (`app.py:1785`).
- Other signed-out pages: `/login`, `/account/new`, `/e/u/<token>`, `/practice-reminders/off/<token>` and `/chat-emails/off/<token>`.
- Not screens: `/manifest.webmanifest`, `/design-system` (admin only).

Flows captures: per the flows-map index, Guest Sign in, Join and Unsubscribe frames exist. 2.0: not checked.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Signed-out home = Join a group (search, Have a code?, Next, Already a member? Sign in) | `/` → `/join`, `join_pick_page` app.py:3922 | Signed out | pick, code typed/found/no match | Present | A10 › Access · Join a group: Join · pick groups, code ×4. W1 "Home" is a new marketing home; nothing yet decides whether `/` becomes it |
| Sign in (from every public page's Sign in) | `/login`, `T["login"]` | Signed out | email, check your email, link expired, Google failed, email not found | Present | A10 › Access · Guest, including Desktop and Tablet frames |
| Newsletter unsubscribe | `/e/u/<token>`, `T["email_unsub"]` | Email recipient | ask, done | Present | A10 Unsubscribe · Unsubscribe · done |
| Practice-reminder emails off (one-tap link) | `/practice-reminders/off/<token>` app.py:15243 | Email recipient | done, invalid link | Missing | Code returns bare text with no page; not drawn anywhere |
| Unread-chat emails off (one-tap link) | `/chat-emails/off/<token>` app.py:19738 | Email recipient | done, invalid link | Missing | Same as above |
| PWA manifest, app icon, boot mark | `/manifest.webmanifest`, `static/icons` | Everyone | — | n/a | Not a screen |
| Marketing pages: Home, For athletes, For organizers, Features, Pricing, Compare costs, Organization websites, Competitions, Resources, About, Help | none | — | — | (New in Figma) | See the end of this file |

##### Gaps in W1, ranked
1. Practice-reminder and chat-email opt-out landing pages: **Missing**. Everyone who taps "turn off" in an email lands on unstyled text with no way back into the app. Code: app.py:15243 and app.py:19738.
2. *(Decision gap, not a drawing gap.)* Nothing says whether signed-out `/` should go to the W1 marketing Home or stay on Join. The live app sends people to Join. Code: app.py:1785.

---

#### W2 · Team page (merged page: W2 · Team page, plus A14, A10, A5, A9 and Email for linked flows)
Code:
- Pages: `/t/<slug>` (`team_page`, `_team_about` app.py:1900–1943) and `/t/<slug>/schedule` and `/t/<slug>/lineup` (`team_page_events` app.py:2224).
- Messaging: `/t/<slug>/message` (`msgSheet`, opened by script on load), `/messages`, `/messages/<rid>`, `/messages/<rid>/resolve`, `/manage/visitor/<rid>` and its resolve, `/account/new`, `/a/<tok>`, using `visitors.py`.
- Nav: `_visiting_nav` app.py:592.
- Flags: `public_page` on the platform group, `leads_requests_on`, `board_requests_on`, `grouproles` threads that allow requests, and whether the viewer is in this club.

Flows captures: per the index, Team page · about/schedule `58:1294`/`58:1576` and message `241:48023`, `241:48196`, `241:48286`. 2.0: not checked.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Team page on/off per group (D-091) | `public_page`, `_team_visit` | Admin sets it; visitors see it | on, off | Present | A9 Website & sharing · Page on (`243:41`) and Page off (new group) (`243:67`) |
| About tab: top bar with sport · city eyebrow and name | `_team_page` | Anyone, signed in or out | — | Present | W2 › In the app (Visiting) › Group page · about `247:47914`; website hero in Eastside Rec frames |
| Visiting nav: About · Schedule · Lineup · Join, crest in the group's tone and initials | `_visiting_nav` | Anyone | each tab active | Present | Nav bar in `247:47914`, `247:47931` and the Compact 390 frames |
| Practices line, one per sport when there are several ("VOLLEYBALL PRACTICES") | `_team_about` | Anyone | one or several sports | Present | About frame "PRACTICES"; website WHEN/WHERE with sport chips |
| WHO (group description, else "Adults 18+") | `_team_about` | Anyone | with or without description | Present | About and website frames |
| Board list: name over their roles, no chevron | `_team_leaders` | Anyone | none (section hidden), list | Present | About frame "Board"; website "People" |
| Message the coaches row (when a sport's leads allow requests) | `_visitor_threads` | Anyone | shown or hidden | Present | About frame, website People |
| Message the board row (board requests on) | `_visitor_threads` | Anyone | shown or hidden | Present | Same |
| Message <custom thread> rows (any thread with Allow requests, D-092) | `_askable`, `grouproles.thread_rules` | Anyone | 0..n rows | Partial | Only the coaches and board rows are drawn |
| Member of this club viewing its team page: rows open Ask the club (`/chat?c=requests`), not the visitor sheet | `_team_about` `member` branch | Member of that club | — | Missing | No frame shows a member on their own club's team page |
| "Part of <network>" rows → `/n/<id>` | `xthreads.public_for_group` | Anyone | 0..n | Present | About frame; website "Part of SoCal Volleyball" |
| Join <group> button → `/join/<slug>` (private groups add `?code=`) | `_team_visit` join href | Anyone | listed, private | Present | About frame button; A10 join flows; A10 "Signed in · group page · Join" sheet |
| Schedule tab: next 7 days of practices as Event cards with no RSVP bar, counts only | `team_page_events` | Anyone | list | Present | Group page · schedule `247:47931`; website "This week" |
| Schedule tab empty ("Nothing this week") | same | Anyone | empty | Missing | Not drawn on any page |
| Lineup tab: up to 12 upcoming published Lineup events, Going + Registered count | same | Anyone | list | Partial | The web frames have a "Games, tournaments and socials" section, but there is no in-app Visiting Lineup frame (W2 › In the app has About and Schedule only) |
| Lineup tab empty ("No Lineup events yet") | same | Anyone | empty | Missing | Not drawn |
| "Join to say Going" callout | same | Anyone | — | Present | `247:47931` Callout |
| Off or not found: 404 "We can't find that team" with back to Discover | `_team_not_found` | Anyone | 404 | Present | W2 › States `248:292206`. Figma copy differs ("This page isn't public", adds "Have a join code?"); code has no join-code action |
| Message sheet: Subject (optional, 80), Message (2000), Send; empty gives the toast "Write a message." | `/t/<slug>/message` `msgSheet` | Anyone with a Regulars account | open, validation | Present | A14 Group page · message `247:47966` (Recipe / New request). Validation toast not drawn |
| Signed out → Sign in with next → back here with the sheet open | same, `session["next"]` | Signed out | — | Present | A10 Sign in. Return-to-sheet is behaviour only |
| Make your Regulars account ("TO MESSAGE <CLUB>", 18+, under 18, address already on Regulars → sign-in link) | `/account/new` | Signed out, in no club | form, under 18, check your email | Present | A14 Regulars account · create `247:47984`; A10 Join · under 18; Sign in · check your email |
| Confirm-account email and `/a/<tok>` link | `_send_account_link`, `/a/<tok>` | New account | sent, invalid or expired | Partial | Email page has only "Sign-in link"; no "Confirm your Regulars account" email. Expired link reuses A10 Sign in · link expired |
| Visitor thread: sent/waiting, "X picked this up", answered, Mark resolved, reply | `/messages/<rid>`, `_vreq_items` | Visitor | waiting, answered | Present | A14 Group page · message thread `247:47973` |
| Visitor thread resolved ("Resolved" divider, no resolve action) | same | Visitor | resolved | Missing | Not drawn |
| Messages list for a Regulars account with no club (Me › Chat › Requests) | `/messages`, `_no_club_nav` | Visitor, no club | list | Present | A14 Messages · Regulars account (no group) `247:47999` |
| Messages list empty ("No messages yet · Message a club from its team page") | `/messages` | Visitor, no club | empty | Missing | Not drawn |
| Visitor who is in a club: messages show in Me › Chat Requests | `/messages` → `/inbox?place=me` | Member of another club | — | Present | A5 23 Personal messages, 24 Your requests |
| Club side: visitor request thread (Visitor tag, Who answers, reply, resolve) | `/manage/visitor/<rid>` | Who answers (D-092), admin | open, resolved | Present | A5 37 Visitor request `247:275898` |
| Alerts: notice and push "New message from X" plus email to who answers; push and email "<club> replied" to the visitor | `_vreq_tell_club`, `_vreq_tell_visitor` | Who answers, visitor | — | Missing | Neither email is on the Email page. Push wording not checked |
| Team page link (View page / Copy link) and Share | `T["website"]` `team_page` toggle, "Team page link" row | Admin | on, off | Present | A9 Website & sharing · Page on: View page, Copy link |
| Discover › Teams near you opens the team page when on, else Join; your own club opens its Schedule (D-096) | `/discover` app.py:1787 | Anyone (Discover is off on live, `SHOW_DISCOVER=False`) | — | Present | A14 Discover · List; W2 Rules · Where a group appears `248:292225` |
| Public coach pages `/coaches/<slug>`, `/leaders` | **Not in code.** Only `/manage/club/coaches/<slug>`, admin only, which redirects to Leaders | — | — | n/a (not live) | `docs/flows-map.md` row 32 is out of date: these routes no longer exist |

##### Gaps in W2, ranked
1. **Alerts for visitor messages: Missing.** No new-visitor-message email for who answers, no "<club> replied" email for the visitor, no account-confirmation email. These emails are the only way a visitor in no club hears back. Code: `_vreq_tell_club`, `_vreq_tell_visitor`, `_send_account_link` (app.py:2036–2105, `/account/new`).
2. **In-app Lineup tab: Partial; Lineup and Schedule empty states: Missing.** Visitors to a new group most often see an empty week. Code: `team_page_events` app.py:2224.
3. **Resolved visitor thread and empty Messages list: Missing.** Both are the visitor's end state and first-run state. Code: `/messages/<rid>`, `/messages`.
4. **Custom-thread "Message <thread>" rows: Partial.** Clubs that open requests on other threads (D-092) have no drawn row. Code: `_visitor_threads` via `_askable`.
5. **Member viewing their own club's team page: Missing.** This is the routing rule that sends the rows to Ask the club instead of the visitor sheet. Code: `_team_about` `member` branch.

**Figma conflict (not a gap):** the W2 Event cards and the Lineup row draw going-avatars with athletes' initials ("AK MR JT", "SL DP NW"). This is in Compact 390 and Expanded 1280, in "Group page · schedule" `247:47931`, and in the A9 desktop preview. D-091 says counts only, never names, and the code shows counts without initials (flows-map row 57). The W2 note itself says "Counts only."

---

#### W3 · Event & competition pages (merged page: W3, plus A9, A11, A14 for linked flows)
Code:
- Public event pages: `/e/<ref>` (`public_event_page` app.py:13187, reusing the practice and Lineup pages with `g.public_view`, `_anon_people` and `_PUBLIC_SHELL`) and `/register` (`register_for_event` app.py:12140, `publicfeed.REGISTER_PAGE`).
- Widget and feed: `/widget` (`publicfeed.widget_document`), `/api/public/feed`, `/manage/widget` (`T["website"]`), `/public-image/<kind>/<id>`.
- Competitions: `/competitions/<cid>`, `/competitions/<cid>/schedule` and `/competitions/<cid>/standings` (public, no login).
- Networks: `/n/<tid>` (GET and POST).
- Calendar files `/practices/<pid>/event.ics` and `/lineup/<eid>/shifts/<sid>.ics` need sign-in. **There is no public iCal or subscription feed.**

Flows captures: per the index, Competitions Signed out `71:2636`, `71:2872`, `71:3091`, `71:3300`; host view `71:1372`; "Public widget preview: No". 2.0: not checked.

| Feature | Code | Who | States | Merged file | Evidence / what's missing |
|---|---|---|---|---|---|
| Public practice page `/e/p-<id>`: participant view, people shown as counts only, coaches named | `public_event_page`, `_anon_people` | Signed out (a signed-in person is sent to the real page) | scheduled, cancelled | Present | W3 › Public event · Signed out › Public event page `262:463`, Desktop `262:5127` |
| Public Lineup event page `/e/e-<id>`: Interested/Going → Join `?next=/lineup/<id>`; shifts, chat and Who's going hidden or gated | same, `lineup_detail` with `public_view` | Signed out | published only, else 404 | Partial | The spec frame `248:286307` names `/e/e-<id>`, but every drawn frame is a practice; no Lineup-event public frame |
| Public bar: back to the schedule, page title, Sign in, Join the team | `_PUBLIC_SHELL` `.pubbar` | Signed out | — | Present | Top bar plus "Sign in" and "Join Eastside Rec" in `262:463` |
| Every tap goes to Register (practice) or Join (Lineup) and returns to the event | `_PUBLIC_SHELL` `gate()` | Signed out | — | Present | W3 note `262:410` and spec "Going" row |
| Can be framed inside a club's site; `?g=<group>` kept on links; widget accent color applied | `_widget_can_be_framed`, `_public_group_links`, accent swap | Signed out | — | Present | Spec "Embed" row (D-086). Accent not drawn (minor) |
| Register: sign-in required ("Sign in or create an account… Joining the club is not required") | `REGISTER_PAGE` state `signin` | Signed out | signin | Missing | The Figma Register sheet `270:938` takes name and email inline, with no account step |
| Register: free-trial claim (start and end dates, governing-body number) → "Submit for verification" | state `claim` | Signed in, trial not started | claim | Missing | Not drawn. Manual check only, which fits D-098 |
| Register: pending verification ("Registration stays closed… Nothing is charged") | state `pending` | Signed in | pending | Missing | Not drawn |
| Register: eligible → "Confirm registration" (uses the free trial; no charge) | state `eligible` | Signed in, trial active, sessions left | eligible | Partial | Figma "Register for one session" is a different model: price, waiver and typed-name signature |
| Register: confirmed "You're registered" plus signup email | state `confirmed`, `send_practice_signup` | Signed in | confirmed | Present | `262:2830` Register · You're on the list |
| Register: not eligible or blocked (cancelled session, activity not covered, sessions used up) | state `blocked` | Signed in | blocked | Missing | Not drawn |
| Public website schedule document `/widget`: brand bar (Sign in, Join the team), chips, message box, Weekly schedule and Practice dues segmented box, trial banner, price chips, event rows with GOING counts, cancelled rows struck through, "Powered by Regulars"; follows the visitor's light or dark mode; resizes itself in the host page | `publicfeed.widget_document` | Visitors on a club's own website | published, or 404 when off | Missing | Not drawn on any non-archive page. Possibly dropped on purpose: D-096 says /widget "isn't designed as a separate screen". It is still live on club websites |
| Widget states: loading, empty ("Nothing coming up"), error with "Try again" | same | Visitors | loading, empty, error | Missing | Same as above |
| Widget admin preview (`?preview=1`, next 4) and "Open full preview" | `/widget?preview=1`, `T["website"]` | Admin | — | Present | A9 Website & sharing · Schedule embed `243:3036`: Preview · 3, Open full preview |
| Widget settings: Publish, Practices, Weekly schedule, Practice dues, Free-trial message, How many are going; sheets for Tabs, Opens on, Color, Message | `/manage/widget` autosave, `_widget_autosave` | Admin, Board, Owner | published, unpublished | Present | A9 frames `243:3036`, `243:3401`, `243:3539`, `243:3701`, `243:3846` (Recipe / Website · …) |
| Embed code sheet: platform steps for Squarespace, Wix, WordPress and Other; Copy; Email it | `embed_snippet`, `WIDGET_STEPS` | Admin | — | Present | A9 Schedule embed · Embed code `243:4013`. Figma draws a `<script>` snippet; code uses an iframe with postMessage |
| Schedule share link (only once published, else "Share link · Publish first") | `public_schedule_url`, `T["website"]` | Admin | published, unpublished | Partial | "Share link · Share" is drawn; the unpublished "Publish first" state was not seen |
| Join QR code and join link | `/manage/tools/qr` | Admin | — | Present | A9 Tools · QR codes `246:201980` |
| Public competition, signed out, open: When, Where, Hosted by, Teams of cap, Fee; "Sign in to register", "Join Regulars" | `competition_page` | Signed out | open | Present | W3 Public page · Open `247:216698`, Desktop `248:286227` |
| Public competition, signed out, closed: "Registration is closed · Schedule, results and standings stay public" | same | Signed out | closed | Present | `247:216821` |
| Public competition schedule (game rows, no links) | `competition_schedule` (not organizer) | Everyone | games, empty ("No games yet") | Present | `247:216768`. Empty state not drawn (minor) |
| Public competition standings: division chips; rank · team over W–L · pts · goal difference; "No standings yet" | `competition_standings` | Everyone, no sign-in | list, empty | Partial | A "Results" segment is drawn on the public frames, but no signed-out Results or Standings frame exists (A11 has only the player's Competition · Results) |
| Competition not found or draft (404) | `_cmp_not_found` | Everyone | 404 | Present | W3 Not found `247:216870` |
| Competition nav place shown signed out (code: Schedule · Standings · About) | `_competition_nav` app.py:568 | Everyone | — | Present | Segmented About · Schedule · Results (per Q-302/Q-313) |
| Signed-in visitor: Join · open (captain or player, division, cleared box), already registered, closed with "Message the organizer" | `_cmp_join`, `competition_page` | Signed in | open, registered, closed | Present | A11 › Competitions · Player: Join · Open, Already registered, Closed. "Message the organizer" button not checked in the frame text |
| Organizer's public view (`?view=public`, "Open workspace") | `competition_page` | Organizer | — | Not checked | flows-map says there is no link to it yet (Q-021); I didn't find a frame on A11 or W3 |
| Network page `/n/<id>`: About, then clubs; each opens its team page, or is not tappable when the club's page is off | `network_page` | Anyone | — | Present | A14 Network page · public `247:48006`. A club row with its page off is not distinguished |
| Network: another club's board can "Ask to join" | `network_page` POST, `xthreads.ask_to_join` | Board or admin of another club | can ask | Present | A14 Network page · another club's board `247:48017` |
| Network: already asked ("Your club asked to join · Any board in the network can let you in") | same | That board | requested | Missing | Not drawn |
| Network not found or private (404 "We can't find that network") | same | Anyone | 404 | Missing | Not drawn |
| Public feed JSON `/api/public/feed`; public images, logo and banner | routes app.py:12080, :13228, :3597 | Machines | — | n/a | No user interface |

##### Gaps in W3, ranked
1. **Register for one session: sign-in, trial claim, pending, eligible-confirm and not-eligible states are Missing or Partial.**
   - This is the only way a visitor says Going to a practice from a team page or club website.
   - Figma draws a different model (price, waiver, typed signature, no account) and only the final "on the list" matches code.
   - Code: `register_for_event` app.py:12140 and `publicfeed.REGISTER_PAGE`.
2. **Public website schedule `/widget` and its loading, empty and error states: Missing.**
   - It is live on club websites and every embed visitor sees it.
   - D-096 chose not to design it separately, and D-121 makes the team page the website. Someone should decide whether the embed is retired or drawn.
   - Code: `publicfeed.widget_document` publicfeed.py:1164.
3. **Public competition standings (signed out): Partial.** The Results tab is drawn with no screen behind it, and standings are public in code. Code: `competition_standings` app.py:3387.
4. **Public Lineup event page `/e/e-<id>`: Partial.** Only the practice version is drawn, and Lineup events (games, trips, socials) are what clubs share most. Code: `public_event_page` app.py:13187.
5. **Network "asked to join" and network 404: Missing.** These are a board's waiting state and an old-link state. Code: `network_page` app.py:1960.

**Code copy issue (not a Figma gap):** the Register page says "USA Water Polo trial", "Pending USAWP verification", "Grunions verifies them" and "Learn about USA Water Polo trial membership" (`publicfeed.REGISTER_PAGE`, publicfeed.py:1650+). The `/t/<slug>/schedule` card also falls back to the sport label "Water polo" (app.py:2246). Both conflict with D-125, which bars aquatic and club-specific default copy.

---

#### New in Figma, not in code (brief)
- **W1 marketing site:** 11 sections, each Desktop 1280 and Phone 390 with Site header and footer:
  - Home, For athletes, For organizers, Features
  - Pricing ("Free while in beta", D-124), Compare costs (D-138, Q-311)
  - Organization websites, Competitions, Resources, About, Help & support
- **W2 team page as the website (D-121):**
  - Sections: hero photo with credit, This week with sport chips, Where we play, How to start (3 steps)
  - Plans as price cards, then Join (D-123), People (captains and coaches by role), public Documents (Q-PW1), Photos, Sponsors, Contact and socials (Q-PW2)
  - Footer: Privacy, Report a problem, "Find more groups on Discover"
  - Expanded 1280 layouts, and the Rules sections (Group card, where a group appears, size classes, responsive checks)
- **A9 Website & sharing:**
  - "On the page" section visibility, Plans section, Photos, Add sponsor
  - Discover listing (Listed or Private), "Your own domain · Later", Desktop 1280 preview
- **W3 public pages:**
  - Register for one session with a price line, sport waiver, typed-name signature, and name and email without an account
  - "You're on the list" with "Join the group"
  - Public competition desktop with divisions list, Register a team, Follow, and a competition embed script
  - A11 Competition · Follow (spectator)
- **A14 Discover:** List and Map redesign (D-122). Discover is off on live.
