# Flows map

## Inventory · A9 Manage merge (main file 1EEHL6aiLXSrCofvBryMqm, Dec 13, 2026)

A9 is rebuilt in four parts, each reviewed before the next: **A9.1 Manage home** · A9.2 People (list, filter, person sheet, roles D-127, charges, import and invite from 34 People, merge duplicate) · A9.3 Club settings (D-118 groups; Sports & venues with insurance and requirements D-126; Membership & payments with plans, documents D-117, people over time D-116, joining; Roles & staff; Communication; General with Website & sharing Q-310 merged with 60·08) · A9.4 Activities (incl. competitions we host and enter, Q-303) and Tools. Sources: 28 A9 (approved, incl. the D-118/D-120/D-126 proposals now decided), 31 Groups 2.5–2.6, 34 People, 35 Insurance, 60·08.

### A9.1 Manage home

| Feature | Lives in code | Who | States | Source frame | Built? |
|---|---|---|---|---|---|
| Club app head (team · Manage) | shell, D-119 | all staff | — | 169:2019 | ✅ Dec 13 (A9 · Manage page 223:12) |
| Search, live results, empty | `/manage?q=` `_manage_search` | Admin lite, Board, Admin, Owner | results, no matches | 169:1008 | ✅ Dec 13 (A9 · Manage page 223:12) |
| Needs you (Q-309, replaces Reviews needed) | `manage_hub_html` notice; `/manage/join-requests`; `sport_clearance_now`; invitations (A13); merge a duplicate listing (Q-203) | Admin, Board, Owner; Admin lite and coaches see only what they can act on | items, nothing waiting (hidden) | 169:2019 callout, 31·15:269 | ✅ Dec 13 (A9 · Manage page 223:12) |
| Finish setup checklist (new group, first visits) | `clubstart.setup_done`; items check off when done anywhere | Owner, Admin | 1 of 4 … done (hidden) | 31·15:269 | ✅ Dec 13 (A9 · Manage page 223:12) |
| Check-in tiles (Wide one sport; Square per sport) | `manage_checkin_tiles` | coaches, admins | one sport, several, none | 169:1853, 169:2019 | ✅ Dec 13 (A9 · Manage page 223:12) |
| Area tiles (Activities sun, People sky, Club settings tangerine, Tools lavender) | `_manage_catalog`, `_AREA_COPY` | per role (D-025) | counts | 169:2019, coach 169:272, admin lite 169:387 | ✅ Dec 13 (A9 · Manage page 223:12) |
| Insights (Avg checked in, Participants by main sport or Clearance, Members) + Filter (Sport) | `manage_insights_html` | admins | all sports, one sport filtered, one sport on (no Filter) | 169:2019, 169:2195, 169:1853 | ✅ Dec 13 (A9 · Manage page 223:12) |

A9.1 notes (Dec 13): Needs you adds Events to approve for anyone who approves member events (coaches, Admin lite, admins); Regulars admin's new-group queue stays in Regulars admin (A12), not a group's Needs you. Search shows for every role that opens Manage (code), coaches included. Not drawn yet: Insights filter sheet (same sheet as People, comes with A9.2), tablet and desktop (31 · 2.6 desktop to rework).

### A9.2 People (Q-314 statuses, Q-315 duplicates)

| Feature | Lives in code | Who | States | Source frame | Built? |
|---|---|---|---|---|---|
| People list (clearance, or Account until they join · plan · role), Export | `/members` `people_html`, `/members.csv` | Admin, Board, Owner | default, filtered, no matches | 169:534, 169:880 | ✅ Dec 13 |
| Filter sheet: Role · Sport · Clearance · Membership · Status · Account | `peopleFilter` sheet | same | — | 169:896 + library Body / Filters (Status, Account) | ✅ Dec 13 |
| Not invited + Invite N people + Send invites? | 34 · 5.4 spec (D-029, D-070) | same | not invited, invited | 29:236 | ✅ Dec 13 |
| Inactive · Removed · Banned lists | `people_time` (D-116), Q-314 | same | each status | new | ✅ Dec 13 |
| Person sheet · Manage (Membership, Roles D-127, Season) | `person_manage_groups`, `person_role_rows` | admins (coaches see it without Roles) | active, removed or banned (status callout) | 169:548 + Body / Person | ✅ Dec 13 (removed and banned sheets too) |
| Sport roles (pushed) | `/members/<id>/sports/<slug>` | admins | — | 169:1696 | ✅ Dec 13 |
| Change role (pushed) | `roleSheet`, `/members/<id>/roles` | admins | — | 169:1268 | ✅ Dec 13 |
| Edit (admin): details, Merge duplicate, Remove, Ban | `/admin/member/<id>`, `personMenu` (D-113 header) | admins | — | 165:226 reworked | ✅ Dec 13 |
| Remove and Ban confirms | `removeSheet`; Ban new (Q-314) | admins | — | Recipe / Remove person, Recipe / Ban person | ✅ Dec 13 |
| Possible duplicates (Needs you › list › merge) | `mergeSheet` (pick, keep which details); detection new (Q-315) | admins | pairs, Not the same, merged | 169:1669 → Recipe / Merge duplicate | ✅ Dec 13 (pick-the-other-account step from Edit not drawn) |
| Charges, Review request, Change plan, Mark payment | `/members/<id>/charges`, `/plan-requests/<id>` (D-025) | Admin, Board, Owner | owed, paid | 169:291, 169:296, 169:301, 169:306 | ✅ Dec 13 |

A9.2 not drawn yet: Lift the ban on a banned person's Edit; the pick-the-other-account step when merging from Edit; tablet and desktop.

### A9.3 Group settings (Q-316; D-118 groups) · General

| Feature | Lives in code | Who | States | Source frame | Built? |
|---|---|---|---|---|---|
| Group settings home (5 groups) | `/manage/area/club`, `/manage/club/g/<key>` | Admin, Board, Owner (Admin lite: no Membership & payments) | — | 169:1719 | ✅ Dec 13 |
| General | `/manage/club/g/general` | same | — | 169:1728 | ✅ Dec 13 |
| Group profile (name, city, color, banner, about, sports) | `/manage/club/profile` (D-117) | same | — | 169:1841 | ✅ Dec 13 |
| Website & sharing: page on/off, sections, sharing | `/manage/widget`, `/manage/club/group-search` (Q-310, D-121) | Admin, Board, Owner | on, off (new group) | 60·08 133:337, 133:353, 133:363 | ✅ Dec 13 |
| Section sheets: Plans, Photos, Add sponsor | new (D-121) | same | — | 133:369, 133:380, 133:390 | ✅ Dec 13 (other sections' sheets not drawn) |
| Schedule embed: published, preview, what visitors see, add to your site + Message, Tabs, Opens on, Color, Embed code | `/manage/widget` | same | — | 169:680 reworked, 169:1037–1053 | ✅ Dec 13 |
| Discover listing, Join code, QR codes, Your own domain sheets | `/manage/club/group-search`, `/manage/tools/qr` | same | — | — | not drawn |

### A9.3 Group settings · Sports & venues (D-118, D-126, D-127)

| Feature | Lives in code | Who | States | Source frame | Built? |
|---|---|---|---|---|---|
| Sports & venues list | `/manage/club/programs`, `/manage/club/venues` | Admin, Board, Owner | on, off | 169:1759 | ✅ Dec 13 |
| Sport page (who can join: insurance, roles, requirements; practices; people) | `/manage/club/programs/<slug>` | same | on, off | 169:1773 (+ Roles row) | ✅ Dec 13 |
| Insurance pick (association · self-insured · none) | `…/insurance` | same | each | 169:1791 | ✅ Dec 13 |
| Requirements by insurance pick | `…/requirements` | same | association (locked + own), self-insured (own), none (nothing asked) | 169:2539, 169:2573, 169:2432 | ✅ Dec 13 |
| Add a requirement: type, make your own, certification, own certification, a suggestion added, add a field | `…/requirements/new` | same | — | 169:2443, 2559, 2460, 2475, 2499, 2518 | ✅ Dec 13 |
| Sport roles + add a role (D-127) | `…/roles/<role>`, `club_sport_roles` | same | — | 169:2586, 169:2598 (+ Referees) | ✅ Dec 13 |
| Association (group view), request a change, request an association, association requirement | D-126 review | same | pending | 169:1462, 1474, 1389, 1449 | ✅ Dec 13 |
| Venues, venue | `…/venues`, `/manage/club/venues/<id>` | same | — | 169:1803, 169:792 | ✅ Dec 13 |
| Divisions & levels | `…/divisions` | same | — | 169:853 | ✅ Dec 13 |
| Platform › Associations, Sports, field editing (Regulars only) | Platform | Regulars admin | — | 169:1404, 1422, 1436, 1481, 1493 | goes with Regulars admin, not drawn here |

### A9.3 Group settings · Membership & payments, Roles & staff, Communication · A9.4 Activities and Tools

| Feature | Lives in code | Who | Source frame | Built? |
|---|---|---|---|---|
| Membership & payments list; Pricing (plans, empty, each type, approval, application question, hidden plan, payment providers); Documents, Document; People over time | `/manage/club/g/membership`, `/manage/club/plans…`, `/manage/club/documents…`, `/manage/club/people-over-time` | Admin, Owner (D-025) | 169:1734, 169:416–502, 169:982, 169:659, 169:804, 169:1814 | ✅ Dec 13 |
| Joining (intake questions, approve new members) | `/manage/club/intake` | Admin, Board, Owner | — | not drawn (no approved design) |
| Roles & staff list; Roles & permissions, role, board role; Permissions, person permissions; Board & leadership, board title; Sport leads; Coaches & referees | `/manage/club/roles…`, `/manage/club/permissions…`, `/manage/club/leaders?view=` | Admin, Board, Owner | 169:1742, 169:1057, 1066, 1079, 824, 832, 667 (three views), 814 | ✅ Dec 13 |
| Communication list; Chat threads, coaches and board chat, new thread, networks, invite a group; reminders; automated communications; Announcements (email home → report, roundup, repeat) | `/manage/club/threads…`, `/manage/club/reminders`, `/manage/club/automated`, `/manage/email…` | Admin, Board, Owner; Admin lite sends Announcements | 169:1750, 169:1090–1281, 169:712, 169:1826, 169:604–1251 | ✅ Dec 13 |
| Contact permissions (D-119) | `/manage/club/contact` | Admin, Board, Owner | — | not drawn (no approved design) |
| Activities list (Email out per D-118; Competitions in per D-130); Schedule; Weekly schedule (+ sport, day); Requests (+ detail); Events to approve (+ event) | `/manage/area/activities`, `/manage/schedule`, `/manage/usual-schedule…`, `/manage/requests…`, `/approvals` | staff per role | 169:524, 581, 753, 760, 974, 591, 767, 989, 997; coach 169:279 | ✅ Dec 13 (Competitions list comes with A11) |
| Tools; QR codes; Data transfer; Import → Preview → Imported · invite now or later; Usage; Weather tracking | `/manage/tools/…` | Admin, Board, Owner, Admin lite | 169:573, 720, 726; 34 · 29:180, 29:196, 29:215; 169:741, 748 | ✅ Dec 13 |

## Main-file rework · other areas (Dec 13, 2026)

Main Figma file `1EEHL6aiLXSrCofvBryMqm`. Every page: one SECTION per role (roles with identical screens share one row named for all of them), frames copied from approved sources and reworked, audited (no local components, tokens bound, styled text, sport-neutral copy, no overlaps).

| Page | Rows | Sources | Merged in | Not drawn / later |
|---|---|---|---|---|
| A12 · Start a group | Signed in · New group's owner · Regulars admin | 31, 39, A10, Onboarding | D-134 one flow; Send invites, Decline group | tablet |
| A13 · Invitations & claims | Owner/Admin/Board · Coach · Signed out · Group that listed · Host claiming · Host that runs it · Group someone named | 32, 33, 39 | D-142, D-143 (auto checks, claim from Discover, merge) | Regulars review of a claim; claim emails |
| A9 · Manage | Manage home · People · Person · Duplicates · Charges · Group settings (General, Sports & venues, Membership & payments, Roles & staff, Communication) · Activities · Tools | 28 A9 and its approved proposals, 31, 34, 35, 60·08, A10 (Intake questions, Discover listing) | D-136, D-144, D-145, D-146; Lift the ban (Q-318) and the merge pick step (Q-319) built with the recommended answer | Contact permissions (D-119), some sharing sheets, tablet/desktop beyond the three existing desktop frames (Q-317) |
| A3 · Schedule | Cleared/Trial/Practice coach · Pending · Uncleared · Expired · Staff | 22 A3, 32·3.6, 39·10.9 | competition games, changed after publishing | — |
| A4 · Lineup | Every member · Organizers | 23 A4, 40, 36·7.4, 37·8.2–8.3 | interest results by group, Share with groups (replaces Share to teams); creating moved to A8 (D-153) | Set up now or later (superseded by D-128) |
| A11 · Competitions | Player · Captain · Spectator | 99 A11, 50, 47·10.3, 42·5.4, 53·16.1, 52·15.5 | D-129, D-140 Results | — |
| A11.1 · Setup & leagues | Director · Leagues · Hosts and co-host staff | 99 A11, 41, 42, 44, 46, 43·6.5, 52 | D-128 readiness overview | — |
| A11.2 · Registration & teams | Player · Captain · Director | 43, 44, 45, 53 | charges ledger (D-132) | online payment (LATER) |
| A11.3 · Schedule & game day | Director · Director and Staff | 99 A11, 47, 48, 53·16.6 | library Venue grid, Score pad | — |
| A11.4 · Results & standings | Director and Staff · Close-out · Everyone | 99 A11, 49, 54, 56 | library Bracket, Heat sheet, Result label | flights, judged panels, refunds, reconciliation (LATER, D-132); 55, 57, 58 not carried |
| A14 · Discover & networks | Everyone · Visitor with a Regulars account · Signed out and Board | 60·04, A10 | D-122, D-135 | 51 Discover variants superseded by D-122 |
| W3 · Event & competition pages | Public competition · Signed out · Public event · Signed out · Spec | 99 A11 Signed out, 51·14.2, 60·07 tables, A1 event page | D-140 tabs; public event page and Register for one session from the 60·07 spec (Q-320) | drop-in price on Register (Q-320); signed-out competition nav (Q-321) |
| A1 · Event page | Members (Pending … Cleared) · Practice coach · Coach and Admin lite · Admin, Board and Owner | 20 A1 | — | — |
| A2 · Member flow | Pending · Uncleared · Trial · Expired and Cleared member | 21 A2 | — | — |
| A5 · Chat | Members and Practice coach · Coach and Admin lite · Admin, Board and Owner · Board (Networks, LATER) | 24 A5 | — | — |
| A6 · Me | one row per role (identity, Calendar and Profile differ) | 25 A6 | Profile proposal declined (D-115) | — |
| A8 · Create (D-153) | Coach, Board, Admin lite, Admin and Owner | 27 A8, A4's create frames | one list from either + (Scheduled · Lineup), practice steps, competition and league quick start then hub, Lineup event form | — |
| A7 · Check-in, A8 · Create, A10 · Access, Refusals, Email | per role as in the sources | 26, 27, 29, 29.1, 29.2 | A10's Discover, visitor messages and network pages → A14; group pages → W2 | — |
| W1 · Marketing site | Home · For athletes · For organizers · Features · Pricing · Compare costs · Organization websites · Competitions · Resources · About · Help | 60·03, 38 | D-133 Start a group; D-138 Pricing links to Compare costs | — |
| W2 · Team page | Established group · New group · States · In the app (Visiting) · Rules | 60·05, 60·06, 60·10, A10 group pages | D-121, D-123, D-096 | — |

Source pages (Dec 14, after Eli's review: "It's good to go"): the 54 pages the main pages replaced (20–29.2 App, 30–39 Groups, 40–58 Competitions, 60·00–12 Website) are renamed "99 Archive · …" and sit at the end of the main file; 55, 57 and 58 are "99 Archive (LATER) · …" (D-132). Foundations 10–14 and 70 Components · Proposed for library stay in place as reference.

Tablet and desktop (D-150): each area's main screens have a desktop frame (1280, library Sidebar) and a tablet frame (834 portrait, library Nav rail), placed at the end of their role row. Lists open their item beside them from 840 (Schedule, Lineup, Calendar, Group settings › Group profile), sheets become side panels (Check-in person, First Going), signed-out pages center a 400 column. Drawn: A1 Event page, A2 First Going, A3 Schedule (member, staff), A4 Lineup (member, organizer), A5 Chat (tablet 834; desktop existed), A6 Calendar and Profile, A7 Check-in, A8 New event, A9 Manage home, Group settings with Group profile, People (tablet; desktop existed), A10 Sign in, A11 a player's competition, A11.3 staff tablets for game day (Live, Check-in, Score entry, Timing, Scorekeeper) and the venue grid and matchups, A12 and A13 (tablet; desktop existed), A14 Discover (tablet; desktop existed). Every other state follows D-090.

One sample world on every page: Eastside Rec Club (volleyball · kickball · running, Huntington Beach, Bixby Park, Tue/Thu 6:30 PM), Northgate Rec Club (new group), Harbor Rec Club, Bay Club Volleyball (Oakland), Surf City Volleyball, the SoCal Volleyball network; crests show each group's initials.

Copy rework on the competition pages: water polo → volleyball (pools → groups, goalies → setters, pool venues → courts or a gym), swim meet → track meet (heats, lanes and relays kept as track terms, layers marked sport-specific), USA Water Polo → USA Volleyball.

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

Figma App file page A6 · Me (Cleared member row `1:115`, 13 screens; other rows are linked copies with role overrides: Profile/Settings say the role per club, Calendar marks Coaching; Pending/Uncleared/Trial/Expired change clearance lines). Code: `/calendar` (app.py ~1491, `when=upcoming|past|availability`), `flows2.AVAIL_WEEK`, `/availability*`, `/profile` (`T["profile"]`), `/settings` (`T["settings"]`), `/notifications`, `/privacy`, `/appearance` (`ui.APPEARANCE_PAGE`), `/rides/settings`, `/leave-by/settings`, `/profile/delete`.

| # | Screen (Figma) | Code | Who | v3 component / recipe | Built? |
|---|---|---|---|---|---|
| 1 | Me · Calendar | `/calendar?week=&day=` · `me_calendar_html` · `_me_week_items` · `your_week_line` | all | Top bar Large (ME) · Week strip (`components.week_strip`, new) · Empty · Section header + Event rows · Your week (Section header Edit + List row) | ✅ Dec 8 (one week at a time; swipe the strip for the next/previous week, which replaces Upcoming/Past and the type filters; the Hosting filter is gone, hosted events stay on Lineup; every row says Going/Coaching/Interested — the frame leaves it off one Thursday row; Figma has no Your week empty line, so it reuses "Set the days you can usually play") |
| 2 | Me · Your week | `/calendar?when=availability` · `me_week_html` · POST `/availability/days`, `/availability/auto` | all | Top bar Compact · Section header · Chips (save as you tap) · Option row Checkbox · Section header + Add · List rows | ✅ Dec 8 (bar reads ‹ Calendar, the parent; time windows, How your teams fit and Max travel are no longer on this page — the routes stay; unpicking a day removes its windows) |
| 3 | Me · Away dates | `#awaySheet` · POST `/availability/away` (id edits in place, keeps the note) | all | Sheet · Body / Calendar · Range (`components.calendar_range`, new, with Month and Year views) · Cancel · Save | ✅ Dec 8 (editing: Remove takes the secondary button, D-056) |
| 4 | Me · Profile | `/profile` · `me_profile_html` · `profile_sports` · `_sport_requirement_rows` · POST action=usawp | all, role per club (`club_role_word`) | Top bar Large (ME) · Credential Expanded + Clearance line (new components) · List row · Metric row · Section headers · Sheets (sport requirements, USA Water Polo) | ✅ Dec 8 (coins use status tones per D-028, the frame shows team tones; only active sports, gray until asked; Member badge = an active club membership plan, D-055; This season from Sep 1 until Q-033; Finish setup (Pending row) not built yet); This season hidden until seasons exist, D-061 |
| 5 | Me · Edit profile | `/profile/edit` · `me_edit_profile_html` (saves via `/profile` identity / photo) | all | Top bar Compact (nav) · Avatar L + Change photo · Section headers · Inputs · selects · Save | ✅ Dec 8 (Change photo opens the device picker and saves; the old crop step is gone; In your words appears only for Self-describe) |
| 6 | Me · Settings | `/settings` · `me_settings_html` | all | List rows with values · Button secondary (Log out) · Button destructive | ✅ Dec 8 (Log out kept above Delete account and lands on Sign in, D-059; the club row opens the Schedule until a club page exists) |
| 7 | Settings · Notifications | `/notifications` · `me_notifications_html` · POST `a6` (practice_reminder, team_chat, lineup, expiry) | all | Option rows Checkbox (save as you tap) · Callout | ✅ Dec 8 (Practice reminders reads the club's real lead time, "About N hours before"; Push on this phone row kept for device permission) |
| 8 | Settings · Privacy | `/privacy` · `me_privacy_html` · POST `/privacy/location/forget` | all | Section headers · List row · Option rows Checkbox · Button secondary · Callout | ✅ Dec 8 (Profile visible to is read-only "Your teams"; the pronouns row has no subtitle when none are set) |
| 9 | Settings · Appearance | `/appearance` · `me_appearance_html` | all | Option rows Radio | ✅ Dec 8 |
| 10 | Settings · Rides | `/rides/settings` · `me_rides_html` · new column `ride_ask` | all | Option row · Inputs · Option row | ✅ Dec 8 (Women & non-binary only row stays for eligible members) |
| 11 | Settings · Leave-by | `/settings/leave-by` · `me_leave_by_html` · POST `/leave-by/settings` `a6` | all | Option row · Input (select) | ✅ Dec 8 (matches Figma after D-060 removed Usually leave from and Drive / Transit) |
| 12 | Settings · Delete account | `#deleteAccount` (`components.confirm`) · POST `/profile/delete` | all | Dialog · Input (type DELETE) · Keep my account · Delete account (enabled once DELETE is typed) | ✅ Dec 8 |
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
