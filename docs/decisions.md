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

### D-164 · Practice Chat is a messaging screen (Dec 18)
- **Decision:** On a practice's Chat tab the practice card, RSVP and map step aside, so the tabs sit right under the top bar; the month and week strip and the day line stay under them; the messages fill the rest of the screen and scroll on their own (oldest at the top, newest by the composer); the composer stays at the bottom above the nav. The page itself doesn't scroll, and there is no way back up to the card on Chat: it shows again on Overview, People and Rides. Links into Chat stay without the jump (D-163). Replaces D-163's "Chat opens at the top with the card".
- **Figma:** Regulars · Main › A1 · Event page: 365:16081 and 369:26538 (the order of the blocks under the tabs). The frames still show the card above the tabs on Chat; Eli's words below decide.
- **Eli:** "It should auto go to the top and not let me scroll past and that chat input should be on the bttm btw" · "No, keep tabs up" · **Decided:** 2026-12-18

### D-163 · The practice Chat tab opens in place (Dec 18)
- **Decision:** Tapping Chat on a practice (and every link into a practice's Chat: home tiles, chat rows, the week strip) opens the page at the top, as the frame shows: the practice card and RSVP, the tabs, the month and week strip, the day line, the messages and the composer right under them, with no empty space. The other tabs keep D-101 (they come up under the top bar).
- **Figma:** Regulars · Main › A1 · Event page: 365:16081 (Member · Practice · Chat), 369:26538 (another date picked).
- **Eli:** "it should looks like the screens in figma.. also when I'm on the chat page. I cannot scroll up. The tabs are persistent up top" · "Chat only" · **Decided:** 2026-12-18

### D-162 · People: Going until check-in starts, coaches set by any coach, per practice (Dec 18)
- **Decision:** On a practice's People tab, whoever can check in sees **N coaching** (with **Add**, which opens Assign coaches), then **N going** with Check in on each covered row and Add someone who's here, until someone is checked in; then Checked in (Trial · Cleared · Not cleared) and Not checked in. Tapping a coach opens their menu: Make <name> head coach · Message <name> · See <name>'s profile · Remove <name> from this practice. Any coach (anyone who can check in) or admin adds coaches, picks the head coach and removes one. Coaches are set per practice; Assign coaches no longer offers "Use for every <weekday> practice". A coach on a practice counts as Going (People, Who's going, check-in) until they tap Pass; it saves no RSVP. Members see names only on People (no role, status or badge), except that the head coach reads Head coach ("Regular athletes can see if a coach is a head coach"); admins and coaches see the status line.
- **Figma:** Regulars · Main › A1 · Event page: 376:10484, 376:11039, 376:11246 (Coach row), 376:11665, 376:11687, 376:11726 (Admin row), 376:11750, 376:11950, 377:11811 (Practice coach row), 365:15507 (Member, names only).
- **Eli:** "maybe we don't show checked in and not checked in and it's only going until a coach checks in people" · "Any coach can add coaches or make them the head coach of a practice" · "Coaches should be counted as going to the practice" · "Yes to any coach can remove a coach from the practice" · "the coaches should be defined per practice not considered repeating" · "Remove it" · "only admin and coaches see that.. regular members just see someone's name" · **Decided:** 2026-12-18

### D-161 · Check-in asks only for the event's sport's Rules (Dec 18)
- **Decision:** At check-in (People, Manage practice › Check in, the admin check-in list) an event asks only for the rules its sport's Rules list (Manage › Sports › the sport), and only while that sport is on. A rule on no sport, which no sport's Rules shows, asks nothing at check-in; a rule on a sport that's off asks nothing. The association insurance for the event's sport is unchanged. Once, Open-water insurance is moved onto Open Water Swimming alone (on the live group it sat on no sport, so it counted everywhere); an admin's later choice stays.
- **Eli:** "This practice is attached to water polo not open water. Why is that showing still" · "It's not listed there" · "And open water as a sport is turned off" · **Decided:** 2026-12-18

### D-160 · Event page: Overview · People · Rides · Chat, Manage practice (Dec 18)
- **Decision:** A practice's page is the event card (Going · Pass on it until you answer; no attendance on it, Who's going says it), then your answer as one row (You're going · Change your RSVP) that opens the Your answer sheet (Going · Pass · Done), then tabs **Overview · People · Rides · Chat** (replaces D-105's Info · Coaches · Rides · Chat; old `?tab=info` opens Overview, `?tab=going` and `?tab=coaches` open People). Overview: Who's going and Getting there rows, Practice details (Skill level, Division, Notes). People: see D-162 (Going until check-in starts, coaches managed there, names only for members). Whoever can check in gets **Manage practice** on Overview (`?view=manage`): Check in (`?view=checkin`, the PR 310 two-section check-in, moved off practice details), Eligibility (`?view=eligibility`), Coaches, Practice plan, Practice settings (Edit practice). A practice's chat lives on its Chat tab: the same thread and composer as Chat, under the practice dates (Month · week strip); picking another date opens that practice; practice chats in Chat open there. ⋯ is unchanged (D-158).
- **Figma:** Regulars · Main › A1 · Event page: 368:15246, 365:14871, 367:15497, 365:15507, 365:15911, 365:16081, 369:26538, 365:15277, 365:16268, 365:16433.
- **Judgment (not drawn):** "You passed" (✕) is the answer row after Pass. Eligibility is a page listing everyone going with the People frame's rows (role or what's missing, sport dot in its clearance color). Rides rows show area and round trip only (no leave or pickup time is recorded). Manage practice rows follow today's permissions: Coaches and Practice plan for coach access and admins, Practice settings for whoever can edit the practice (D-158).
- **Eli:** "Build it in the app" · "I want these changes with the practice chat too btw" · **Decided:** 2026-12-18

### D-159 · Sport leads chats and the no-board state (Dec 14)
- **Decision:** Each sport's leadership has its own chat, **<Sport> leads** (channel `lead:<slug>`), apart from that sport's coaches chat. Holding one of the sport's leadership roles that's ticked under Roles in it puts someone in it; admins and the board can read it without being in it (like the coaches chats); Admin lite can't unless they hold a role. It shows under **Leadership** in Chat, with **<Sport> requests** for the roles ticked under Who answers. Settings: Manage › Chat threads › <Sport> leads (Roles in it, Allow requests, Who answers); it can't be renamed or deleted. Requests start off; when on, Ask the group offers **Sport leads** (To) with Which sport, and a <Sport> leads row. Who answers lists the roles in it but Sport admin, which is a title (D-157), all ticked to start; Sport admin never answers. **No board yet:** while nobody is on the board, the board chat is off (messages kept), Ask the group doesn't offer The board and board requests are refused; Board & leadership says so.
- **Figma:** Chat threads · Sport leads chats 328:24811, · Volleyball leads 328:24861; Board & leadership · No board yet 328:24966; 1b · chat/list · Sport lead · no board yet 328:24999; 25b · Ask the group · Sport leads · no board yet 328:25169.
- **Data:** club_flags only, additive: `lead_chat:<role_id>`, `lead_asked:<role_id>`, `lead_requests:<slug>`; requests use audience `lead:<slug>`.
- **Judgment (not drawn):** with a board and sport leads both taking requests, To shows Coaches · The board · Sport leads. Admins see every sport's leads chat under Leadership with "you can view it", as they do coaches chats.
- **Label:** the requests sheet, its Chat section, the Requests eyebrow and every "Shows … in" line say **Ask the group**, as Figma does (was "Ask the club"). Eli, Dec 15: "Match Figma".
- **Eli:** roadmap decision 10, "Per-sport leadership chat — Yes, one channel per sport lead group"; on the five frames, "Build from them" · **Decided:** 2026-12-14

### D-158 · Who may edit an event (Dec 14)
- **Decision:** The host and admins edit any event. A coach edits only the practices they coach (Edit practice, when & where with This event · Following · All, skill level, division, Cancel and Undo cancel); on anyone else's practice the ⋯ menu says "Ask an admin to change it". Delete, Duplicate and Assign coaches stay with admins. Past dates never change. Code: `can_edit_practice` and `PRACTICE_EDIT_ACTIONS` in app.py.
- **⋯ menu (approved Dec 14):** Copy link · Share · Edit practice (or Ask an admin to change it) · Add to calendar, then Duplicate for admins; after the divider Cancel practice (Undo cancel once cancelled) and, for admins, Delete practice. Check-in stays on Info and Coaches. Cancel and delete on a repeating practice ask Apply to: This event · Following · All (`rg_apply_to`), like when & where.
- **Eli:** "Host and admins. Coaches edit only practices they coach." (roadmap decision 2; Figma 00 Read me §7) · **Decided:** 2026-12-14

### D-157 · Owner, Admin lite and Sport admin (Dec 14)
- **Decision:** Access levels, highest first: Owner · Admin · Board · Admin lite · Coach · Member, per group (D-001), in one check (`access.can`, Slice 3). **Owner:** one per group (`group_owner`), has everything, can't lose Admin or be removed, and alone hands ownership on, to another Admin, who confirms "Make {name} the owner?"; the old owner stays an Admin. Whoever starts a group owns it; existing groups start with their first admin still on the roster (migration 0003_group_owner). **Admin lite:** Activities, Group settings and Tools; never People, Pricing & charges (D-025) or the staff chats. People pages and the coaches and board chats show Refusals · Admin lite. An admin can switch Activities, Group settings or Tools off for one Admin lite person (Permissions · Admin lite). **Sport admin** is a title for one sport and adds no access, so Permissions doesn't list it.
- **Figma:** Read me pick 1 (313:40421); Permissions 310:26, · Admin lite 310:85, · Owner 310:180, Transfer ownership 310:290; Manage · Admin lite 223:3329; Refusals · Admin lite 247:190601.
- **Judgment (not drawn):** Transfer ownership opens a sheet listing the group's other Admins; each opens the confirm dialog.
- **Eli:** roadmap decision 1, "Admin lite = settings and tools, no money and no staff chat. Add Owner (one per group, can transfer). Sport admin shows on the role rows of every sport area." · **Decided:** 2026-12-14

### D-156 · One Postgres database before leagues (Dec 14)
- **Decision:** Regulars moves from one SQLite file per group to one Postgres database (a schema per group, ids unchanged) before leagues are built, so leagues and later payments can read across groups. Payments are not started. The plan doc "Regulars: move to one Postgres database" has the steps; code lands one PR at a time behind `REGULARS_DB`, and the app opens databases only through `store.py`. Creating the database (it costs money) and switching the live app each need Eli's own yes.
- **Eli:** "Let's move to the postgres if that's your recommendation for leagues and then payments. Which we won't touch payments yet" · "Start building it" · **Decided:** 2026-12-14

### D-155 · Settings says Leave {group}, not Delete account (Dec 14)
- **Decision:** Settings' red button is "Leave {group}". Its dialog says what happens: you come off the group's roster, chats and schedule; your account, your history there and your other groups stay; you can rejoin when you sign in again. Leaving uses the D-116 removal (`removed_at`, with `removed_why='left'` so `/rejoin` says "You left {group}" instead of "You were away a while"). Nothing is deleted. The old dialog promised "Your RSVPs, messages and documents are deleted" and leaving every club, but only set `members.joined=0`, which `migrate_members` sets back to 1 on the next request. A real account delete waits for the roadmap's decision 7.
- **Eli:** "Make the screen true now" · **Decided:** 2026-12-14

### D-154 · Who is in a By sport channel (Dec 14)
- **Decision:** A By sport channel's Who's in is attendance, the test Me › Profile uses for a sport (D-054): someone who coaches the sport, or has said Going to or checked in at one of its practices. Admins read every channel (D-053) and the person who made a channel is always in it. This holds until the club has a sport roster.
- **Known gaps:** a new member isn't in until they've been once; nobody drops out (Auto-remove when inactive isn't applied yet); check-ins match by date, so a check-in at another sport's practice that day counts.
- **Eli:** picked "Keep attendance" over everyone in the club or a roster people join · **Decided:** 2026-12-14 (was Q-063)

### D-128 · Group profile: logo, banner rows, searched city (Dec 13)
- **Decision:** The Group card stays on top as the live preview; its crest shows the group's logo (center-cropped square, 512 max, public at /group-logo/<slug>) or the initials. Logo and Banner are two List rows that open their upload sheets (Body / Upload, Replace · Remove); the second big banner preview is gone. City is searched (Mapbox places, else Nominatim cities) and picked from List rows; it saves the label ("Long Beach, CA"; "Toronto, Canada" outside the US) plus region and country (additive columns) for Discover and the requirement catalog's country. Figma 369:29974.
- **Eli:** "Fix this please.. I want to be able to add the logo in there too" · "And the location should be searchable too" · "Approved" · **Decided:** 2026-12-13
- **Not yet:** the logo in emails (they still use the Regulars mark).

### D-127 · Sport roles tie to club roles (Dec 13)
- **Decision:** Each sport has roles: Regulars sets the defaults per sport on Platform › Sports (volleyball: Players · Coaches · Referees), and a club can add its own just for itself (Open Water: Kayak escorts); clubs' additions show on Platform where Eli can make one a default. They map to club roles (D-078), not a second system: Coaches = members with coach access; Athletes/Players = everyone else; any other role is given to a person per sport in People. Requirements' "Who needs it" lists the sport's roles, and coach requirements keep working as the code checks them today. Referee is the existing per-sport referee (program_referees + the club referee list), not a copy.
- **Built (Dec 13):** People › person sheet › Manage › Roles (admins): Club role, then each sport with the person's roles; a sport pushes its roles view (`/members/<id>/sports/<slug>`): Player from the club role, Coach = coach access plus coaching that sport, other roles as checkboxes. `sportroles.py` holds the per-sport defaults (Platform editing comes later), `club_sport_roles` (a club's own; no Add a role screen yet) and `member_sport_roles`.
- **Eli:** "the roles should be defined by sports" · picked "Option 1" (link them) · **Decided:** 2026-12-13

### D-126 · Requirements follow the insurance pick (Dec 13)
- **Decision:** No insurance: the sport asks members for nothing. Self-insured: the club adds its own requirements. Association: its requirements come preset and locked, and the club can add its own on top. A club's own requirements (suggested types or made from scratch) are just for that club and never reviewed. Review is only for a new association or a change to an association's requirements or fields (D-114 Request an association / Request a change). When nothing is required, the sport page shows one empty state, and roles with nothing required aren't listed.
- **Eli:** "if there is no insurance . Then there are no requirements ... If there is self insurance.. then a group can add their own requirements ... The individual requirements don't need to be reviewed unless someone wants to add a requirement to it for review" · **Decided:** 2026-12-13

### D-125 · No aquatic language; every sport welcome (Dec 13)
- **Decision:** App UI, the marketing site, emails, onboarding and component defaults never use aquatic language (pool, lane, swim, in the water, USA Water Polo as a default). Words default to session, venue and the group's sport; a group's own word (practice, game, meetup) when it set one; governing-body steps only for sports that have one. Aquatics stays fully supported, and aquatic teams are welcome in examples next to volleyball, dodgeball and multisport groups. Rules: `.cursor/skills/regulars-all-sports`; checked by `scripts/sport_neutral.py` from the Claude and Cursor hooks.
- **Eli:** "this is for all recreations not just aquatic sports" · "Like it will be for aquatics.. but the marketing and all in the app and marketing site cannot use aquatic language.. but it can use teams like volleyball or aquatics or dodgeball or multisport" · **Decided:** 2026-12-13
- **Dec 14, 2026:** copy every group sees names that group, never Grunions: the sign-in email, the Remove person sheet and its message, Report, chat labels ("{group} · team", "{group} · official team chat", the person count line was "Grunions Aquatics"), Sent for verification, the official-event notice, email sign-offs and event Who can sign up. `org_short()` is "Grunions" in Grunions and the group's full name elsewhere.

### D-124 · Free in beta, then a small payment fee (Dec 13)
- **Decision:** The marketing site leads with "Free while in beta". When online payments launch: free core (groups, schedule, Going, chat, team page), 1.5% per payment capped at $3 plus card processing (the club absorbs it or passes it on), and optional Club Pro at $19 a year (own domain, advanced roster tools, reports). Nothing is charged during the beta.
- **Eli:** picked "Free while in beta", then, after his marketing Rebuild, "Free in beta, then that model" · **Decided:** 2026-12-13

### D-123 · Public pages show prices, then Join (Dec 13)
- **Decision:** A team page's Plans section shows each plan as information (library `Plan card`: name, price + period, what it covers, one detail line). The only action is Join; the plan is still picked at the first Going. Hidden plans and plans that need approval never show publicly.
- **Eli:** picked "Prices, then Join" · **Decided:** 2026-12-13

### D-122 · Discover is redesigned, with a map (Dec 13)
- **Decision:** Discover (still off on live per D-106 until Eli approves the new design) is one surface with List and Map; the same search and kind chips (Groups · Events · Competitions · Networks) drive both. One pin per group at its main venue (library `Map pin` Type=Group / Group selected / Cluster). Tapping a pin opens a preview (Group card, next session, Open page, Directions). Start a club is the top bar's +. Figma: public web file › 04 Discover.
- **Eli:** "Redesign it like your 1.. but I also need you to reimagine the map view for it too" · **Decided:** 2026-12-13 (design)

### D-121 · The team page is the website (Dec 13)
- **Decision:** /t/<group> is a group's public website at every size (extends D-091/D-096). Sections show only when their source has data, in a fixed order: hero, This week, Where we play, How to start, Plans, Lineup & competitions, People, Documents (public ones), Photos, Sponsors, Contact, Networks. Phone keeps the A10 layout; tablet/desktop add the library `Site header` / `Site footer`. Website & sharing turns the page on, hides sections, and holds the only website-only content (photos, sponsors, contact). No layout templates, no builder. The three layout concepts in the public-web file are archived.
- **Eli:** picked "One team page" · **Decided:** 2026-12-13

### D-120 · Manage by sport: Needs you, the club grid, then Insights (Figma 288:28576)
- **Decision:** (1) Manage reads top down: Reviews needed (join requests, then one "<sport> N not cleared" line per sport, D-028), Check-in (Wide with one sport; one Square Neutral tile per sport with a practice coming up; Wide named for the sport when only one has one), the four club tiles (club level, never filtered), then **Insights**. (2) Insights uses the People filter pattern: Section header with Filter (· N), the active sport as a removable chip, and the Filter sheet with Sport only (library Body / Filters, Show clearance off). Sport is one choice. The Filter shows only with 2+ sports. (3) Charts (Chart card): All sports = Avg checked in · Participants by main sport (the sport each person checks in to most this year; else Going; else the first sport that applies; cobalt · mango · aqua · bubblegum in club order) · Members. One sport = Avg checked in · **Clearance** (Cleared lime, incl. expiring; Not cleared grey; expiring named in the caption) · Members. Members show members only. Inactive and removed people don't count (D-116). (4) The Attendance tile and page are gone; /manage/attendance redirects to Insights.
- **Eli:** "Can you redesign these visualization and put them to the bottom of the main Manage page below the grid.. and it should become sport specific" · "Noo I want it like the pattern for filtering people" · "We shouldn't show non members on the members one.. but I do think if we narrow per sport we should show if someone is good like insured" · "Approved" · **Decided:** 2026-12-13
- **Note:** Reviews needed now counts per-sport clearance (people a sport applies to), so a one-sport club's number can be lower than before: people who never said Going aren't "not cleared" (D-028 None). People › Filter with a sport now uses that sport's clearance and matches by sport (it matched a 2-letter code before, so it never matched).

### D-119 · Contact permissions gathers the "members can ask" switches (was Q-061); Manage gets the club head
- **Decision:** (1) Club settings › Communication › Contact permissions: Members can ask the board, then Members can ask <sport> leads for each sport that's on; the same flags Chat threads (Allow requests, D-092) and Staff use. (2) Manage's top is the club's app head (team eyebrow · Manage), like Lineup and Chat.
- **Eli:** "Let's do your suggestion" · "Can we please have the grunions Manage head here.. like the Lineup and the Chat header" · **Decided:** 2026-12-13

### D-118 · Club settings approved (Figma 276:28183)
- **Decision:** Build the Club settings proposal as designed: Manage › Club becomes Club settings with General · Sports & venues · Membership & payments · Roles & staff · Communication; every sport listed with On/Off; the grouped sport page; Insurance holds Sex on a membership and the free trial; venues picked per sport; Email moves from Activities to Communication › Announcements; Automated communications lists each automatic message with a switch. Spec: docs/features/club-settings.md.
- **Eli:** "I approve them" · **Decided:** 2026-12-13

### D-117 · Documents live in Membership & payments; the Group card gets a banner (was Q-062)
- **Decision:** (1) Club settings › Membership & payments holds Documents (waiver and agreements). (2) Group profile takes an optional banner image (Body / Upload). The library Group card gets a banner variant so the banner shows wherever the card does (Group profile preview, Join, Discover, the crest menu); without a banner the card keeps its color. The card's detail line lists the sports that are on, then the city.
- **Eli:** "Documents should live in membership and payment. And sounds good about the banner" · **Decided:** 2026-12-13

### D-116 · People over time is club-level, in Membership & payments (was Q-059, Q-060)
- **Decision:** One club setting: inactive after N days without a Going, removed after N more. Sports don't set it. **Inactive** people don't count in Needs attention or the People stats and get their own stat, Inactive; they stay in their chats and lists. **Removed** people drop off every chat and roster; history, messages and payments stay. Lives in Club settings › Membership & payments › People over time.
- **Eli:** "let's not let sports define inactive.. it should be at the club level" · "Membership & payments. i like inactive just doesn't count at the needs attention or the stats and is a new stat of inactive. And then removed at a set point with dropping off chat and all.." · **Decided:** 2026-12-13

### D-115 · Me › Profile stays as it is
- **Decision:** The Profile redesign proposals (one place per fact; one card plus Settings) are declined. Me › Profile keeps its current layout: Edit profile row, metrics, Cleared sports, Compliance. Figma section 263:11995 is marked declined.
- **Eli:** "The first one" (circled the current screen) · picked Keep current · **Decided:** 2026-12-12

### D-114 · A free trial can start on its own at the first Going
- **Decision:** A Free trial plan with a Days or Insurance length has the switch **Start at their first Going**. When it's on, a new member (no Going on a past practice, no trial before) who taps Going on a practice nothing else covers gets the trial right away: no plan list, and no insurance number until it ends (the waiver and club documents are still signed first). Toast: "Going · 2-week free trial started, through Dec 26". Me › Profile shows "Trial · expires in N days" on the sport until it ends. After it ends, Going asks for the number and shows the plans as usual. Session-count trials don't get the switch (nothing counts them at Going yet). Column `payment_plans.auto_start` (additive).
- **Eli:** "automatically allow 2 weeks to start once someone hits going to their first practice and we don't show plans and say you have two weeks applied" · picked Waiver only, Toast + Me line · **Decided:** 2026-12-12

### D-113 · Editing a profile cancels with × left of the name
- **Decision:** The profile edit header (your profile and an admin editing a member) uses a × (Cancel editing) left of the name instead of the word Cancel, like × New email, so a long name never runs under it. Save stays on the right.
- **Eli:** "Fix that..." · "Maybe it's an x to the left of the name" · **Decided:** 2026-12-12

### D-112 · Tap a name on the practice to check them in
- **Decision:** On a practice's Info tab, coaches and admins (hosts) tap anyone in Who's going to open that person's sheet with its check-in context (Manage: Check in / Undo, membership, paying), the same sheet Check-in opens. Members' rows stay plain.
- **Eli:** "I should be able to tap their name and their slide up info for check-in should appear" · **Decided:** 2026-12-12

### D-111 · Sport insurance marks only where the event needs it
- **Decision:** Lineup events show the clearance coins (WP…) in Who's going only when the event needs sport insurance (a governing-body membership like USA Water Polo). Tournaments and competitions do by default; socials, trips, clinics and the rest don't. The event form has a "Needs sport insurance" toggle that follows the type until the organizer changes it (`lineup_events.needs_membership`, NULL = by type). Scheduled practices are unchanged.
- **Eli:** "no need to display the water polo marks for lineup events unless it requires USAWP.. which tournaments do. Some events may" · **Decided:** 2026-12-12

### D-110 · Interest checks answer with the card pills
- **Decision:** A Lineup event at an open interest check is answered with the same Interested · Going · Pass pills in the card as every Lineup event (posting to the interest check, keeping the dates you picked). The "Your answer" radio list is gone; "Which work for you?" date picks stay below.
- **Eli:** "Why do some have the pills in the title block and then it's a list.. I like the pills which is correct and the lineup event should be the same for tournaments" · **Decided:** 2026-12-12

### D-109 · You in the count: "You + 2 going"
- **Decision:** Once you've answered, your group's count says You, with your face first: "You + 2 going", "You + 3 interested", "You’re going" when it's only you. On cards (Schedule, Lineup) this replaces the separate ✓ You're going line. On the Lineup event page the pills stay (to change or undo) and the count still says You. Past events keep "You went". Figma: Regulars Design System › 06 · Regulars › Events & RSVP › "You in the count · D-109".
- **Eli:** "Can you design in figma.. maybe like you and 2 others going or you + 2 going.. Like consolidate" · "Let's go A and implement it" · "For the lineup events. Can it say you + 3 going and/or you + 3 interested.. to match the scheduled events" · **Decided:** 2026-12-12

### D-106 · Everything and Discover off on live (Dec 12)
Eli, after the v3 merge: "Turn off everything for now.. it's not correct." `SHOW_EVERYTHING` and `SHOW_DISCOVER` are False.
The crest menu has no Everything row; /discover goes to Schedule; /inbox (personal) goes to team Chat; /home stays
(membership form, notices) with the team tabs and Schedule on. Tests of those pages switch them on with the `everything_on` fixture.
### D-107 · The R mark everywhere (Dec 12)
Eli: "Anywhere with the logo.. even the email templates and the embeds." Every logo asset is regenerated from Figma library
Brand/Mark (39:30) and Brand/App icon (39:40 Lime, 39:43 Ink) by `scripts/make_logos.py`: app icons and favicons (lime tile,
ink R at 63,64, 234 wide), maskable (R 200 wide for the safe circle), notification badge (white R), iOS splash (lime R at the boot
size, 168 css px), crest menu and Everything nav (R at 50% of the coin, as Figma's crest icon), `regulars-logo.svg`, lockups
(Brand/Lockup: R 47.9 + Space Grotesk Bold 48, −5%), email header mark (ink R, 16px, the brand minimum), the schedule embed
(Ink app icon). Boot loader is #248's R fold.

## Open

### Q-058 · The after-practice social's note
- **Context:** Admins and coaches can type a Note on a social ("Grab a table on the patio"), but the v3 Social card (library 30:261 / 30:263) has no slot for it, so members never see it. Found while updating the old tests (Dec 11).
- **Options:** A) add a one-line note under the place on the open card; B) drop the Note field from the editor.
- **Recommendation:** A, a Body/Small line under the place, only on the open card.
- **Blocks:** nothing; the note is saved, just not shown.
- **Raised:** 2026-12-11 by Claude (old test file)

### Q-057 · Showing which practice changed
- **Context:** When a practice's time, place or note changes, or it's cancelled, members get a push and the app counts it as unread (schedule count), but the v3 Schedule rows and nav have no marker for it. v1 had a red bubble on that practice and on the Schedule tab. Found while updating the old tests (Dec 11).
- **Options:** A) a small dot on the event row until they open it, plus a count on the Schedule tab like Chat; B) only the row dot; C) push only (today).
- **Recommendation:** A, using the nav badge the Chat tab already has.
- **Blocks:** nothing; changes and cancellations still push and show "Cancelled" on the row.
- **Raised:** 2026-12-11 by Claude (old test file)

### Q-056 · Who counts as a coach for background screening
- **Context:** Found on the live data (Dec 11). Coach clearance (check-in, "Not cleared to coach") treats anyone with the Coach role as a coach, so it needs background screening. Profile and the sport rules treat someone as a coach only when they coach a sport (Manage › Sports › coaches). On live, Elliott and Sara have the Coach role but coach no sport: their profile shows Cleared with no background screening row, while coach clearance says they need one.
- **Options:** A) a coach is whoever coaches a sport: drop the role check from coach clearance; B) the Coach role counts too: the profile adds the background screening row for role coaches; C) when someone gets the Coach role, ask which sport and add them to it.
- **Recommendation:** C, so there is one meaning (coaches belong to a sport, D-076) and nobody falls between the two.
- **Blocks:** nothing urgent; the two views disagree only for role-only coaches.
- **Raised:** 2026-12-11 by Claude (live-data test)

### Q-020 · Chat in the Competition nav bar
- **Context:** A11 · library Nav bar Place=Competition is Schedule · Standings · Chat · About. There's no competition chat yet (no Figma frame, no channel), and Chat is being rebuilt in parallel.
- **Options:** A) a channel per competition (`comp:<id>`: organizer + captains + players) opened by the Chat tab; B) leave Chat out of the Competition place.
- **Recommendation:** A, built with the Chat rebuild. Until then the tab is left out rather than pointing at a screen that does nothing.
- **Blocks:** the fourth tab of the Competition nav.
- **Raised:** 2026-12-07 by Claude (A11 build)

### Q-021 · Where My competitions opens from
- **Context:** A11 70:2 "My competitions" has the eyebrow ME, but Me has no Competitions tab or row, and the crest menu doesn't list competitions. Built at `/competitions` with no link in from the app yet.
- **Options:** A) a "Competitions" row on Me › Profile; B) competitions you play in or run listed in the crest menu as places (the Nav bar description calls Competition a place); C) both.
- **Recommendation:** C: B for the places you're in, A for the list and New competition.
- **Blocks:** reaching A11 without a link.
- **Raised:** 2026-12-07 by Claude (A11 build)

### Q-022 · Who sees + on My competitions
- **Context:** 01 Roles & permissions says every signed-in role can organize a competition; A11 › Participant › My competitions · playing hides the +.
- **Options:** A) everyone signed in (the matrix); B) only people already organizing one.
- **Recommendation:** A (built), and show + on the Participant frame.
- **Raised:** 2026-12-07 by Claude (A11 build)

### Q-024 · Players' way to Schedule and Standings
- **Context:** A11 Join · already registered and Join · open have no nav bar, but Workspace · not for players says players see games, results and standings "on the competition page". Today a registered player reaches the schedule through their game row only.
- **Options:** A) registered players get the Competition nav bar (Schedule · Standings · About) on these screens; B) keep the frames as drawn.
- **Recommendation:** A.
- **Raised:** 2026-12-07 by Claude (A11 build)

### Q-025 · Callout icons and date fields in A11
- **Context:** (1) every A11 Callout shows the component default Icon/Calendar, including "2 things to fix" and "Same charges as club pricing"; built as drawn. (2) Date fields show "Sat, Mar 14" in Figma; the code's date inputs show the browser's date format (mm/dd/yyyy), like every other form in the app. (3) Join's "Every player cleared…" box is drawn checked; built unchecked and required, since it's the captain's statement.
- **Recommendation:** (1) a per-tone icon (alert for Critical, info for Neutral); (2) one Date field component that shows the formatted date app-wide; (3) keep it unchecked.
- **Raised:** 2026-12-07 by Claude (A11 build)

### Q-PW1 · Public flag on club documents
- **Context:** D-121's Documents section needs a Public switch per club document (club_docs today are for member acceptance only).
- **Options:** A) add `club_docs.public` (additive, off by default) with a switch in Club › Documents; B) no public documents.
- **Recommendation:** A. **Raised:** 2026-12-13 by Claude (public web rebuild)

### Q-PW2 · Website-only content storage
- **Context:** Photos (with credit, first is the hero), sponsors (name, link, logo) and socials have no tables.
- **Options:** A) `site_photos`, `site_sponsors`, `site_links` per group (additive); B) one JSON blob in publicfeed settings.
- **Recommendation:** A (queryable, ordered, per-row images). **Raised:** 2026-12-13 by Claude

### Q-PW3 · Group search moves into Website & sharing
- **Context:** The public-web design puts listed/private, join code, embed, QR and the team page switch in one Website & sharing list.
- **Options:** A) merge Group search into Website & sharing; B) keep two screens.
- **Recommendation:** A. **Raised:** 2026-12-13 by Claude

### Q-PW4 · Setup step 4 gets "Turn on your team page"
- **Context:** Start a team · 3 invite gains one row, on by default when "Use Regulars for our website" was checked (D-030).
- **Recommendation:** add it. **Raised:** 2026-12-13 by Claude

### Q-026 · Discover chips
- **Context:** A10 Guest › Discover (58:1012) shows chips Upcoming · Past · Availability (Calendar's) over Teams near you + Open to visitors; Discover · competitions (74:7107) shows Teams · Events · Competitions with Competitions picked.
- **Built:** one chip row Teams · Events · Competitions. Nothing picked shows all three sections; a chip shows only its section; tapping the picked chip clears it. "Shared with your network" isn't built (networks are LATER).
- **Options:** A) as built; B) Teams picked by default.
- **Recommendation:** A, and fix 58:1012's chips in Figma.
- **Raised:** 2026-12-07 by Claude (A10 build)

### Q-027 · Sign in and Join details
- **Context:** (1) Continue with Google is drawn without the Google "G"; Google's branding rules expect the G on Google sign-in buttons. Built as drawn (no G). (2) "Sign in · email not found" says there's no account for that email; the code never confirms whether an address has an account (account enumeration), so the email path shows Check your email either way ("If that email is on the team, we sent a login link to …"). (3) The Join frame has no practice-times-and-price card; the code had one (`_join_card`); built as drawn, so the card is gone from Join. (4) Pending onboarding (A10 Pending) is linked from A2 and wasn't rebuilt here.
- **Recommendation:** (1) put the G back on the button (Figma + code); (2) keep the privacy wording and change the frame's copy; (3) confirm the card can go; (4) rebuild with A2.
- **Raised:** 2026-12-07 by Claude (A10 build)

### Q-001 · Short question
- **Context:** feature / screen, and what's unclear
- **Options:** A) … B) … C) …
- **Recommendation:** … because …
- **Blocks:** what can't ship until this is answered
- **Raised:** YYYY-MM-DD by <agent>
-->

---

## Decided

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
Shown only to people not marked paid. Choices: **Become a member** ($45/mo, finish on Club Assistant) or **Drop-in** (the club's drop-in fee via its payment link). No "I've already registered" option: paid members never see the sheet. The pick is recorded; the board tracks payment. The primary button follows the choice. (Eli, Dec 5; supersedes "drop-in hidden for now".) **Dec 14, 2026:** the code's "I've already registered" (Going drawer) and "I've completed payment" (participate page) are removed; neither lets a member pass on their own word. People who already answered "registered" keep their answer (stored rows unchanged).

### D-022 · Sheet states and completed body blocks (Dec 5, 2026)
Every sheet can show Loading, Empty, Error, Success, Keyboard-open and Typed confirm (overlay-map.md). Built bodies: Form (picker fields push), Stepper row (wraps the one Stepper control), Upload, Place (club pools first, verified ✓), Map, Team color (graphite excluded), Code, Calendar Range (away dates) and Multi (skip dates). Coaches and head coach are one list. One Toast (05) and one Stepper control (04): duplicates removed.

### D-023 · Team colors (Dec 5, 2026)
Teams can pick any tone **except lime** (brand, Selected and Cleared) **and graphite** (Cancelled). Eli, Dec 5 (was Q-002).
Eli also approved a design-check rule flagging new hand-written `<dialog>` markup outside `components.py` (existing ~115 recorded as accepted debt). Pending: `scripts/check_design.py` and the baseline are protected files, so Eli applies that change.

### D-024 · Plans that need approval (Dec 6, 2026)
Any plan can require approval (financial aid, military…). Admins build the application questions. **Who approves is set per plan:** Admins, or Admins and coaches (Eli, Dec 6). Only approvers see the answers. The approver approves, or changes the person's plan to another one, with a note; there's no plain decline. Coaches can decide at practice from the check-in row. Spec: `docs/features/pricing-and-payments.md`.

### D-025 · Who handles pricing and charges (Dec 6, 2026)
Admin lite doesn't touch pricing or settle charges (Eli, Dec 6). Pricing setup (plans, club fees, applications, hidden plans) is Admin and Owner. Settling charges (Mark paid, Waive) and Review request are Board, Admin and Owner. "Admins" in a plan's Who approves means Admin and Owner, never Admin lite.

### D-026 · Insurance "No number yet" is the club's free trial (Dec 6, 2026)
The "No number yet" choice at the first Going's insurance step is the club's **Free trial plan**, not a separate free week. It shows only when a Free trial plan covering that sport is on and set to "Offer it at the insurance step". A Free trial's length can be days, sessions, or **Insurance**: it then matches the sport's governing-body trial, which is set on the sport (USA Water Polo trial: 2 weeks, editable). Copy says "2-week free trial", never "free week". Today's `offer_code = usawp_trial` and `length_days = 14` carry over as Insurance length. (Eli, Dec 6)

### D-037 · Pass on every Lineup event (Dec 7, 2026)
Eli: "allow for pass on an official event still". The Lineup RSVP bar is Interested · Going · Pass on cards and on the event page, at the interest stage and once official. Pass writes lineup_rsvps.state = notgoing; tapping it again clears it. Library RSVP bar (68:450) got Pass in every Lineup variant plus Answer=Pass variants; pills Fill with a min width of their label (Interested 122 · Going 92 · Pass 82).

### D-039 · + on Lineup for members (Dec 7, 2026)
Eli kept it (was Q-009). Members get the + in the Lineup top bar to suggest an event; coaches and admins get Create.

### D-040 · Lineup event page leaves out the progress line, tiles and map (Dec 7, 2026)
Eli: leave them out. Members don't see the interest check's "N in · N needed" line (organizers still see it on the answers page). No Going / Interested / Days-to-go tiles and no map on the event page; Where opens directions.

### D-041 · Pricing in Manage: no new screen type (Dec 7, 2026)
Eli picked A (was Q-003). Club › Pricing is a list of List rows (name · price · scope). Charges is the People list filtered to "Owes"; each row opens that person's Charges.

### D-042 · No full stop on titles (Dec 7, 2026)
Eli: drop it. Page titles, top bar titles, sheet and display headings never end in a full stop ("Lineup", "Hi, Cleo", "Settings"). Removed from `components.page_title / head / event_hero / auth_head`, the `h1::after` rules and every hard-coded display title.

### D-043 · Clearance coins: coaches and admins only (Dec 7, 2026)
Eli picked coaches and admins (was Q-007): "coaches should be able to see if they are paying members". Sport coins (cleared · attention · not cleared, which includes paying) show on Going rows and in Who's going for coaches and admins; members see names only.

### D-044 · Prorating: charge the full price (Dec 7, 2026)
Eli picked A (was Q-004). A membership or club fee that starts mid-period is charged in full.

### D-048 · Who voted is a sheet, not names under the bars (Dec 7, 2026)
Eli picked B for Q-028. Poll results show counts only, as the A5 · 16 frame draws them. On a poll that isn't anonymous, a results row with votes is a button that opens a Who voted sheet (the option's people, raised Person rows; tap one to push their profile). The "· You" tag is gone from result rows; the page kicker says what you voted.

### D-049 · Poll pages go back to their chat (Dec 7, 2026)
Eli: "Back to chat" (Q-029). New poll, the poll page and Polls go back to the chat the poll lives in ("‹ #everyone"); Edit poll goes back to its poll.

### D-050 · Mic while dictating (Dec 7, 2026)
Eli confirmed the lime ring on the mic while it listens ("sure, draw it"): drawn as Chat composer State=Listening in the library (380:13190).

### D-051 · Competition workspace stand-ins (Dec 7, 2026)
Eli said yes to Q-023's stand-ins: the overview + opens Fit the schedule, a team row opens a sheet of its players, no ⋯ on Teams, Custom points shows Win · Tie · Loss. The team screen, bracket screen and Fit day picker still need design. Eli: the rest of Competitions waits for him.

### D-052 · New channel: the sport, role or people pick is a pushed view
- **Decision:** Choosing By sport, By role or Pick people in New / Edit channel pushes a view inside the same sheet (push, don't stack) listing the sports, roles or people; Back returns, and the row's subtitle shows what was picked. Drawn Dec 8 in the library (07 · Overlays & pickers › Recipes): Recipe / New channel · By sport `381:13413`, · By role `381:13497`, · Pick people `381:13576`. Published and built Dec 8 (`_CHANNEL_VIEWS_JS`, `sheet(views=)`, `sheet_footer(pushed=True)`).
- **Decided:** 2026-12-08 by Eli ("the third makes sense with your suggestion"; was Q-031)

### D-053 · Channels: second line is the chat, the way in is ⋯, following comes later
- **Decision:** A channel row's second line is the chat itself, like every Chat row: the last message or poll, or "You're a member" before the first message. Who's in and its rules don't go there. Coaches and admins reach Channels from the chat ⋯ menu (Channels). Rows open the channel; admins edit from its ⋯.
- **Later (not built):** following a channel. Some channels add people by rule (sport, role); admins can make a channel required (can't leave); a channel you follow gets notifications and pins to the top.
- **Decided:** 2026-12-08 by Eli (was Q-030)

### D-054 · Clearance is per sport, built from requirements each sport defines
- **Decision:** Every sport has its own clearance fields and requirements. SafeSport and background screening are part of USA Water Polo's reporting requirements (they come with the USAWP record), not club-wide. Swimming, Open water and any other sport define their own. A requirement can be a choice from a list, a short answer, a membership number, or a date (with or without an expiry).
- **Build:** additive fields on requirements (type, options) and member answers; the builder lives in Manage › Sports (A9) and needs a Figma design first. Profile shows each sport's status from these.
- **Built (2026-12-11):** Sport › Requirements (Figma 81:33245) and Requirement · edit (151:24918) on the existing program_rules: Who (one role, or the roles it already has), When (Before saying Going = enforced · Asked at first Going · Within the days below), Days, Verification, Tracks expiration. The rule page goes back to the sport (nav keeps Manage 4 deep); Save returns to Requirements.
- **Still open:** answer types for a requirement (a choice from a list, a short answer, a number, a date) aren't in the Figma frames yet; Kind covers membership, waiver, SafeSport and the rest.
- **Decided:** 2026-12-08 by Eli

### D-055 · The Membership badge on Profile is the club membership
- **Decision:** The Member badge on the Profile credential is the club's membership and fees (an active club membership plan). A separate Regulars membership with perks comes later.
- **Decided:** 2026-12-08 by Eli

### D-056 · Away dates: Remove is the secondary button when editing
- **Decision:** Editing an away range, the sheet's secondary button is Remove and Cancel moves to ✕ (like Delete message). Adding shows Cancel · Save. (Was Q-032.)
- **Decided:** 2026-12-08 by Eli

### D-063 · Check-in: a second chip row when a day has more than one event
- **Decision:** Event chips (time · title) show under the date chips only when a day has more than one event.
- **Eli:** "keep it" · **Decided:** 2026-12-08 (answers Q-037)

### D-064 · Check-in sheet for non-members; emergency contact in Edit profile
- **Decision:** The short Check in? sheet (Drop-in · Guest, plus what's missing) stays until plans replace it. Members enter an emergency contact (name, phone) in Edit profile; only admins see it, on the person sheet.
- **Eli:** "38 - ok · 39 - edit profile" · **Decided:** 2026-12-08 (answers Q-038, Q-039)

### D-065 · What people owe shows on their Profile and on the plan list
- **Decision:** Track charges is the club switch that makes Going and check-in add charges; it stays under the plan list. What someone owes shows to them on Profile (What you owe: due now and at the end of the period) and to admins on the plan list (Charges · total owed · people, opening People filtered to Owes, D-041) and on the person sheet.
- **Eli:** "If that is the tracker of what they owe. That should be in their profile and the plan list" · **Decided:** 2026-12-08 (answers Q-040)

### D-070 · A player owns their data; their groups read it
- **Decision:** (1) "Group" everywhere a club is meant (crest menu Your groups, Discover Groups near you, Sign in and Join copy); teams inside a group, like lineup teams, stay "team". (2) A person's profile and records belong to them, not to a group: name, contact, birth date, gender identity, governing-body memberships (e.g. USA Water Polo with its number and expiry), SafeSport, background screening and insurance. Every group they join reads them, so a USAWP membership approved once shows a new group that they're clear to play. Editing the profile updates every group (Eli confirmed: "Someone edits their name or phone. It gets edited across"). Group things stay per group: memberships and charges, attendance, roles, answers to that group's join questions. (3) Join questions are written with the same builder and kinds as plan questions (assumed; Eli didn't pick); where: D-071. (4) Signed in and scanning another group's QR: D-072.
- **Eli:** "it's meant to be cross data in a way that a player owns their data and groups can read it. Like if I have an approved USAWP membership and I go to another group to practice with them. Then it displays to them that I am good to play with them" · **Decided:** 2026-12-09

### D-090 · Tablet and desktop: size classes, side panels, popover menus
- **Decision:** The app now follows the window size classes already decided (Compact < 600 · Medium 600–839 · Expanded 840–1199 · Large ≥ 1200): the bottom bar becomes the rail at 600 (was 768) and the sidebar at 840 (was 1280); the 4-column team grid waits for 1200. From Medium, every v3 sheet opens as a side panel on the right (400; 440 from Expanded), floating 12 from the edges, full height, footer pinned, no backdrop, page still usable; one panel at a time; Esc closes. ⋯ menus are a 256 popover under their button, closing on an outside tap. Confirm stays a centered dialog.
- **Built (Dec 11):** list-detail from Expanded (840): a page under a Manage area, People, or a Club list (Sports, Plans, Venues, Documents, Roles, Threads, Email, Requests) shows that list in a 360 pane after the sidebar, loaded from the list's own page; the open item gets the lime ring. Chat already had its pane. From Medium (600), an event card or row opens the event in the side panel (the event page inside it, without the app's nav or back; Open page goes to the full page); phones open the page.
- **Decided:** 2026-12-11 (Eli: "Go" on tablet/desktop)

### D-087 · Attendance tile on Manage (was Q-043)
- **Decision:** A wide Stat tile "Attendance" (avg checked in per practice this year) under Check-in on Manage opens Manage › Attendance with the attendance and member charts from the old Manage home. Admins only. Figma: Manage 81:33202 (Attendance 236:150352).
- **Eli:** picked "Attendance tile" · **Decided:** 2026-12-11

### D-088 · Group profile in Manage › Club (was Q-053)
- **Decision:** Club › Group profile: the Group card as a live preview, then Name, City, Color and About; saved on the platform so Join, Discover and the join code check use it. Color uses Body / Team color (library 405:82: the 13 team tones, no lime, with a live tag preview of the group name; Dec 11). Figma: Club · Group profile 236:150216.
- **Eli:** picked "Group profile page" · **Decided:** 2026-12-11

### D-089 · "Approve new members" stays on Intake questions (was Q-052)
- **Decision:** The approval switch stays at the top of Manage › Intake questions; rename the page "Joining" if it grows.
- **Eli:** picked "Intake questions page" · **Decided:** 2026-12-11

### D-091 · Public team page: on/off per group; custom domains later
- **Decision:** Each group turns its public team page (A10 Guest · Group page about / schedule, 58:1294 · 58:1576) on or off in Manage › Website & sharing; off by default. When on, it lives at a Regulars link (/t/<group>). **LATER:** "Use your own domain" (the club points a subdomain such as team.club.org at Regulars with a CNAME; we add it on Render, which issues the certificate; the app picks the group from the domain). With it, the team's own domain would still carry Regulars navigation, so visitors can discover other teams in the network (e.g. other masters teams) and see stats or engage with other teams. Not designed or built now.
- **Eli:** "A team should be able to turn that on or not.. but idk how custom domains work tbh with that" · "Let's log it as something for later then" · "it would be so cool that have regulars navigation in a custom domain URL to allow teams to discover other teams in network or even other masters teams etc.. but not for now" · "And even have stats or engagement with other teams etc" · **Decided:** 2026-12-11

### D-092 · Threads: Allow requests
- **Decision:** Every thread (Coaches, Board, new threads) has an **Allow requests** toggle under Roles in it. Off: nobody can send it a request and it doesn't show in Ask the club. On: it shows "Ask …" in Ask the club, and **Who answers** appears (the roles in it that get the requests; with nobody ticked, everyone in it answers). New threads start with requests off. Board-to-board threads have no requests. Replaces the always-visible "Who members can ask" list.
- **Eli:** "When you create a new thread area like coaches or board. You should be able to enable a setting to allow for those to request this group.. and that's the requests" · **Decided:** 2026-12-11

### D-093 · Visitors message a club without joining
- **Decision:** On a team page, anyone with a Regulars account can message a thread that allows requests (D-092): no club membership needed, and no new setting. A Regulars account no longer needs a club: someone in no club makes one with name, email and date of birth (18+), confirmed by an email link; people already in a club use their account. Their message lands in that club's Requests tagged Visitor, answered by Who answers; replies show in the visitor's Messages (and in Me › Chat for people who are in a club). Stored on the platform (like board-to-board threads, D-083), never as a member of that club. **Follow-up (Dec 11):** Me › Chat has a **Requests** section (your requests to your club and your messages to other clubs, newest first, last line · time · unread); unread is tracked per person for visitor threads and counts on the Chat tab; who answers gets a notice and an app notification, the visitor gets an app notification on each club they're in, email as backup; a Regulars account with no club gets Me with just Chat (crest + Chat, pill hugs). Figma: A5 · 23 Requests section, A10 Messages · Regulars account (no club) 244:48470. Eli: "They should be able to see their message or requests in their personal chats" · "Yes go ahead with all four".
- **Eli:** "I think we should allow visitors to message without joining. They'd need an account with Regulars regardless of being apart of the club" · picked "Regulars-wide account" and "Follows Allow requests" · **Decided:** 2026-12-11

### D-094 · Someone typing in chat
- **Decision:** Every chat shows who is typing, last in the thread, laid out like a message from them: avatar, "Ana K. is typing", a … bubble (A5 · 6b Someone typing, 245:41491). Two people: "Ana and Sam are typing"; three or more: "Several people are typing". The composer says you're typing at most every 3 seconds; it shows for 6 seconds after the last keystroke and ends when the message is sent. Only people who can read the chat see it; held in memory, never stored. No switch to hide your own typing (Claude's suggestion, not asked yet).
- **Eli:** "Is there also a way to show live typing in chat and who it is.." · "Yes keep going down the list" · **Decided:** 2026-12-11

### D-095 · Networks (board-to-board threads grow into networks)
- **Decision:** A board-to-board thread (D-083) becomes a **Network**: a set of clubs whose boards share one thread. Every club in it has equal privileges: any member club's board can invite more clubs (no owner club). Each network is **Private** (only the member boards see it; it's their thread) or **Public** (listed: people can find the network and its clubs in search and visit their team pages). Choosing Public shows what it gives the clubs (being discovered through the network, team pages linked to each other). A club's board can ask to join a public network; any member board approves (the first yes lets them in). No club can remove another: each club can only leave. Replaces the invite-scope assumptions in D-083. Needs Figma before building.
- **Eli:** "if a board creates a network then when they invite another organization they can every organization and that it's equal privileges to add to them and you can decide whether it's a public or private thread and we can list out like the benefits of displaying and Network and applying for people to discover this teams in the search and visit those teams.." · picked "Yes, any member board approves" and "Only leave themselves" · **Decided:** 2026-12-11

### D-096 · A club's public page lives in Explore
- **Decision:** The public face of a club is its team page (D-091), reached from Explore: Discover's Teams near you opens each club's team page (Visiting) when it's on, else Join; your own club opens its Schedule. Public networks (D-095) list under Networks and open their page of clubs. The website schedule (/widget) stays the embed for a club's own site; it isn't designed as a separate screen.
- From Explore, a club's team page is the way into that club as a visitor: its Schedule and Lineup tabs, and Message the coaches / board (visitor requests, D-093), all in the Visiting place.
- **Eli:** "The public website should be surfaced in the explore page area." · "That's how you can access the schedule and request chats is that takes you to the grunions areas for that" · **Decided:** 2026-12-11

### D-108 · Every search bar: clear with ×, results as you type
- **Decision:** Every search bar (Input type search, and the Search field pill) shows a × at the right once something is typed (44 tap target, 20 close icon); tapping it empties the field and keeps the keyboard up. Every search bar updates as you type: lists already on the page filter in place (pickers, coaches, join groups, card views), and server searches (Participants, Manage, Check-in, Practice chats, Requests, classic People) refetch the page and swap only the block under the field (`form data-live` + `[data-live-results]`), so nothing above it moves. Participants matches the shown name (the first name they go by + last); email and legal first name stay off the page, so they aren't matched. Manage search shows People and Settings in place of the dashboard (it used to submit to a JSON endpoint). Check-in keeps Going · Here · Pass above the field while you search. Address and "Search sports or type your own" fields are pickers, not search bars, and are unchanged.
- **Eli:** "Live search updating is not working and I'd like to add a x icon to the right to clear a typed search" · "It's all search bars though" · **Decided:** 2026-12-12

### D-105 · Practice tabs: Info · Coaches · Rides · Chat (replaced by D-160, Dec 18)
- **Decision:** The practice page's first tab is **Info** (was Going, which repeated the Going answer button above it). Info holds Check in (hosts), who's going, Pass, and, for admins, Details (Skill level, Division, Cover image). Details shows only on Info, no longer under every tab. Old `?tab=going` links open Info.
- **Eli:** "Maybe that should be called Attendees?" · "Make that actually 'Info'" · "And have the Details fields only on that tab" · "With the who's going" · **Decided:** 2026-12-12

### D-104 · Manage tiles fill the width; Check-in leads
- **Decision:** Manage's Stat tiles are a two-column grid that fills the content width (Wide tiles span both), not fixed 168px tiles, so wider phones and foldables have no empty strip on the right. Check-in (Wide) comes first, above Activities · People · Club · Tools; Attendance stays last.
- **Eli:** "Can we make those tiles full width or like the grid of them full width and then move check in above them" · **Decided:** 2026-12-12

### D-103 · Birthdays this week counts 7 days out
- **Decision:** The Birthdays block covers today through 7 days from today (8 days), so a birthday "in 7 days" is listed. A weekly email sent on the same weekday can list a birthday on that weekday in two emails in a row (as "in 7 days", then as today).
- **Eli:** "I don't know if the logic is working because my birthday is definitely in 7 days" · **Decided:** 2026-12-12

### D-102 · Lineup filters: Upcoming · Past · Filter
- **Decision:** Lineup drops the All chip. Old `?when=all` links open Upcoming.
- **Eli:** "No need for the all one. Just upcoming and past and the filters" · **Decided:** 2026-12-12

### D-101 · Segmented controls slide; practice tabs come up to the top
- **Decision:** Every Segmented control's lime fill is one pill that slides to the tapped segment with the main nav's motion (`--duration-slide` 280ms, `--easing-enter`; reduced motion jumps). The pill's position is carried across the page swap so the slide finishes on the new page. On the practice page, tapping a tab scrolls the tabs up to 8px under the top bar every time, and the tab area is at least a screen tall so it can get there.
- **Eli:** "That tab component should slide like the main nav does in a way.. and it should then shift the page to have it up top every time I click it" · **Decided:** 2026-12-12

### D-100 · Pages are compressed, and styles are one cached file
- **Decision:** Text responses (pages, styles, data) are gzipped for browsers that accept it. The stylesheet (foundation + app styles, about 430 KB) is no longer inlined into every page: it ships once as `/app.css?v=<build id>`, cached for a year, with a new address each deploy so nobody keeps old styles. What paints the first frame stays inline in each page (font faces, color tokens, the light and system themes, the page background), so there's no white flash. On the live data a tap went from 570–720 KB to 40–70 KB; app.css is 80 KB once. The shared script (about 105 KB) is still inline: a follow-up.
- **Eli:** "Do you recommend the two fixes to speed it up" · "Unless you [do] both with the dark background styling that you mentioned" · **Decided:** 2026-12-11

### D-099 · App icon: lime with the black mark
- **Decision:** The app icon (home screen, browser tab, the icon shown on notifications) is the Regulars mark in --ink on a --lime background. The Android status-bar badge stays the white mark silhouette (Android colors it). Icon files are regenerated from static/icons/app-icon.svg; cache versions bumped so installed apps pick it up.
- **Eli:** "I'd like the app icon to the the lime green background and black icon" · **Decided:** 2026-12-11

### D-098 · No automatic membership lookup, ever
- **Decision:** The automatic Sport:80 lookup is deleted from the code: the verification API (/api/verify-requests and its result route), the outbound webhook and its settings, the Ask Grunions action, the bot's chat cleanup and the always-False template flag. Regulars never contacts Sport:80 or any governing body's site for a club. Verification stays by hand: a member's number or an admin opens a pending request, an admin checks Sport:80 themselves (Verify <name> on Sport:80 · Copy legal name) and records it with Recheck, which answers the request and pushes the member the result. Stored requests and their old columns stay (no data removed). /api/attendance (read-only roster for the club's own key) is unrelated and stays.
- **Eli:** "Remove the auto-lookup completely from the code. It's illegal" · **Decided:** 2026-12-11
- **Dec 14, 2026:** the requirement forms no longer offer "Checked automatically" (or "Automatic check" on the classic form). A rule saved as 'auto' shows and saves as admin review; stored rows aren't rewritten.

### D-097 · Discover is on; start a club from it, approved by Regulars
- **Decision:** Explore shows Discover (and Explore is in the crest menu), even with only Grunions listed. Discover offers **Start a club**: someone fills in the club (D-030: name, sports with a governing body each, city, organization email, website or "Use Regulars for our website") and it goes to Eli for approval before the club exists; they become its admin when approved. Approvals live in a **Regulars admin** area for support and admin across the whole app (Eli only). **LATER:** a small fee (about $5) to start a club, to stop spam (no Stripe yet).
- **Eli:** "Turn it on.. it won't have any other teams there.. but I want someone to be able to start a team/club from there.. it does need to go through an approval from us and in the future I think we'll charge like $5 to prevent spamming" · "Approval from me.. maybe there's an area for me to do support and admin functions for the entire app to approve" · **Decided:** 2026-12-11 (design first)
- **Steps 2–3 (built):** the approval email links to sign-in, then Start a team opens the new team as its owner at **/manage/setup**. Step 2 (A10 81:81772): Upload a CSV (a Sport:80 export runs the normal import; any other file with names and emails adds people) · Paste a list · Start empty; people are matched by email, nothing is changed or removed. Step 3 (81:81773): Send invites (a confirm, then one email each with /join/<slug>, only when email is set up) · Invite link (copy) · QR code (download) · You're the owner · **Open <team>** finishes setup. Judgment: the frames' header Save was dropped; the step buttons carry the flow.

### D-086 · Each group has its own public schedule and QR codes
- **Decision:** A group's website schedule is /widget?g=<slug> (Grunions keeps /widget so existing embeds don't change). The ?g= also works on its event pages (/e/…) and images, and links inside them keep it, so a visitor stays on that group without signing in. Website & sharing gives that group's embed code and share link; Tools › QR codes adds "Download schedule QR code" and "Copy schedule link" once the schedule is published, next to the join QR (which already opens /join/<slug>).
- **Decided:** 2026-12-11 (from the build list, "each group's public site / QR page")

### D-085 · Members can keep their birthday out of club emails
- **Decision:** Settings › Privacy › Club emails › **Show my birthday** ("In the weekly email: first name and the day, never a year"), on by default. Off leaves them out of Birthdays this week. Replaces Q-055 (option A). Figma: Privacy 81:9623.
- **Eli:** "Yes.. let's allow for that option" · **Decided:** 2026-12-11

### D-084 · Email templates, live blocks and a weekly roundup that can send itself
- **Decision:** New email opens **Start from** (sheet): Blank · Weekly roundup · Schedule change · Practice cancelled · Welcome a new member (Dues reminder isn't offered; dues reminders already send themselves). Three **live blocks** fill in when the email goes, then stay as sent: **Schedule** (this week or this month: practices, "Sat, Dec 12 · 7:00 PM · Westminster HS"), **Birthdays this week** (first name, last initial and the day; never a year or an age; left out when no one has one), **Lineup events** (published, next 30 days). The Weekly roundup is Header · Text · This week's schedule · Birthdays · Lineup · Button · Footer. Any draft has **Repeat** (Email · Repeat): Send every week is **off by default**; when on, a copy goes out at its day and time (Pacific) once a week and the draft stays as the template; Send… on it also sends a copy. Replaces Q-054. Figma: start from 229:26135, Weekly roundup 229:26268, Repeat 229:26354.
- **Eli:** "We will want templates.. a weekly sendout template that could be automatic, but by default manual unless set. And it has widgets like members birthdays of that week … upcoming events for the month and upcoming lineup events" · **Decided:** 2026-12-11

### D-083 · Board-to-board threads across clubs
- **Decision:** New thread › Who's in › Boards of other clubs creates a thread on the platform (regulars.db: xthreads, xthread_groups, xthread_messages, xthread_reads), not in one club's file. Flow: Create thread → its page → Invite a club (search listed clubs, or a 6-digit join code) → the invited club's board sees "Invited · your board decides" in Manage › Club › Threads (and a push) → Join or Decline. In each joined club the thread is chat xb:<id>, open only to the people in that club's board chat (Threads); members never see it. Messages name their club ("Ana K. · Harbor Seals"); text only for now. Any club can leave; only the starting club can rename or delete it. Pushes reach every joined club's board, opening that club then the thread. Figma: New thread · boards 219:25983, Threads · Bay Area boards 222:25943, · invited 222:26046, Invite a club 222:26130.
- **Assumed (Eli didn't answer):** "board" = each club's board chat roles; any listed club or a join code can be invited.
- **Eli:** "The board of other clubs all can chat in a board to board thread" · "Cool continue" · **Decided:** 2026-12-11

### D-082 · Open threads, About, and the Board role's label
- **Decision:** A new thread has an optional **About** (shown before its first message) and **Who's in**: Everyone in the club (an open topic thread anyone can read and post in) or Only some roles. Ask works either way. The Board role can't be removed but can be renamed (e.g. Leadership); its labels follow: the role word members see, "<Name> room" in Chat, "<Name> chat" and "Ask the <name>" in Threads. Figma: Threads · New thread 218:25705 (Who's in, About), Threads · New thread · open 219:25860.
- Boards of other clubs: built in D-083.
- **Eli:** "threads can be open thread to the club and be about certain topics... Or it could be a chat against other boards of other teams all in one thread" · "the board role is a role that cannot be removed or taken away but can be relabeled.. like leadership etc" · "The board of other clubs all can chat in a board to board thread" · **Decided:** 2026-12-11

### D-081 · New thread
- **Decision:** Manage › Club › Threads › ⋯ › New thread: Name, Roles in it, Who members can ask. It's a chat (`th:<slug>`, chat_channels kind 'thread') only the ticked roles can open; it shows under Threads in their Chat, pushes only reach them, and admins aren't in it unless Admin is ticked. When at least one role is ticked to answer, Ask the club offers it ("Ask the people in it", and in the To choice); requests go to those roles and show as "<Name> requests" in their Chat. New threads can be renamed and deleted; deleting takes the thread out of Chat and Threads for everyone but keeps its messages (Eli, Dec 11); Coaches chat and Board chat can't be deleted. Figma: Threads · New thread 218:25705, Threads ⋯ menu on Club · Threads.
- **Eli:** "Continue" after the NEEDS DECISION on new threads · "I think that deleting at the red does not get rid of the messages.." · **Decided:** 2026-12-11

### D-080 · Threads are set in Manage › Club › Threads, with several roles each
- **Decision:** Threads have their own page in Manage › Club: Coaches chat and Board chat. Each thread lists **Roles in it** (any number, e.g. Coach and Part-time coach) and, of those, the roles members can ask (**Ask the coaches** · **Ask the board**); asked needs being in it. Defaults: Coaches chat = Coach + Part-time coach, asked = Coach; Board chat = Board, asked = Board. Admins aren't in the board chat unless ticked. A non-coach role ticked for the coaches chat is in every sport's room and, if asked, answers every sport. Someone on the board who still coaches keeps their coach role's threads. The role page no longer has a Thread group (replaces that part of D-079). Staff's per-sport and board on/off switches stay. Figma: Club · Threads 217:149421, Threads · Coaches chat 217:149479, Threads · Board chat 217:149674.
- **Eli:** "You may want multiple roles tied to a thread.." · "Like coaches and part time coaches" · "And admin shouldn't be a part of a board thread" · "Threads area in manage" · **Decided:** 2026-12-10

### D-079 · Board is a role; a role sets its thread
- **Decision:** Board is a default role (Admin access). Giving someone Board puts them on the board; a board title in Staff (Treasurer, Secretary) also does, and they can't be moved off Board while they hold one. Members see Board. Each role with a thread shows a **Thread** group: Board → Board chat and Ask the board (the same switches Staff sets); Coach → Coaches chat and Ask the coaches for every sport; other coach roles (Part-time coach) → whether they're in the coaches chat and whether coach requests reach them (default: in the chat, not asked). Member and Admin roles, and new member/admin roles, have no thread yet. Figma: Club · Roles 214:25365, Roles · role 214:25417, Roles · Board 215:25491.
- **Eli:** "Also the board should be defined in those roles too btw" · "And that's where you can set a thread and ask the board or ask the coaches.." · **Decided:** 2026-12-10

### D-078 · Groups define their own roles
- **Decision:** Manage › Club › Roles lists the group's roles. Each has a name, an access level (Member · Coach · Admin) and, for coach access, a Coaches' pass switch. Defaults: Member, Coach (gets the pass), Part-time coach (coach access, no pass, so they pay like a member), Admin. A group can add, rename and delete roles; default roles keep their access, and a role with people in it can't be deleted. Change role lists the group's roles. Access is still stored in members.role / is_admin / coach_lite, so every existing check keeps working; members.role_id remembers which role. Outside Manage, people show by access (a Part-time coach is a Coach); only Manage shows the role's name. Admin lite stays per person in Permissions. Replaces the "Coach lite" name from D-077. Figma: A9 Club · Roles 214:25365, Roles · role 214:25417; library Body / Role 398:10207.
- **Eli:** "Allow organizations define roles.. and the access. I would like to call coaches lite like part-time coaches... But we still would want them to be seen as a coach" · picked "Roles list in Manage" and "Coach" as what members see · **Decided:** 2026-12-10

### D-077 · Coach lite: coach access without the coaches' pass
- **Decision:** A role between Member and Coach for part-time coaches. Coach lite has everything a Coach has (schedule, check-in, coaches chat, coach requirements), but the coaches' automatic pass doesn't apply, so they pay like a member. Stored as Coach plus `members.coach_lite` (additive column), so every coach check keeps working. Change role lists Member · Coach · Coach lite · Admin (library Recipe / Change role, Body / Role); the member drawer shows a Coach lite switch under Coach; Permissions reads "Coach lite · schedule and check-in, pays like a member". Turning Coach off clears Coach lite.
- **Eli:** "We need a coach light that gets access as a coach.. but doesn't get the payment plan. They are part time coaches" · **Decided:** 2026-12-10

### D-076 · A join code is checked before it's added
- **Decision:** The Group code field on Pick groups has an add (→) button. Tapping it checks the code. A match opens a sheet showing the group: its banner card (tone, crest, name, sport · city, Private), a short description and the sports it has, with Add. Add closes the sheet and puts the group in the list below, checked. No match: an inline error under the field, "No group with that code", and nothing is added.
- **Eli:** "We probably need an enter or like arrow button or a add button for it to validate there is a group and add.. maybe a popup of the group using the banner card and a description with the sports they have and saying it's private is a good way to validate this is a group if it's the right code otherwise we can say there is no group with this code" · "Then it adds the group the list below checked" · **Decided:** 2026-12-10

### D-075 · Waiting for approval: read only
- **Decision:** Someone waiting for a group's approval sees its schedule and its group page, read only: no Going, no Interested, no chat. The waiting notice shows on Schedule and in place of the Going button. Answers Q-051.
- **Eli:** "Yes to q51" · **Decided:** 2026-12-09

### D-074 · Groups can approve new members
- **Decision:** Each group chooses whether new members need approval (a group setting, off unless the group turns it on), for public and private groups alike. Until approved, a new member is in the group but can't open its chats or say Going to practices; they see a notice that they're waiting for approval. Requests go to the group's admins (Manage › Reviews needed, with a notification). The group's annual club fee can be part of approval: the request shows the fee, and approving it adds the charge (tracked as owed; no Stripe yet). Answers Q-049.
- **Eli:** "I'd like approval if the groups wants it. It could be both for public and private.. where they won't get access to chats of that group or be able to sign up on practices until their approved. With some notification that they are not approved yet.. but the clubs annual fee could be apart of that approval" · **Decided:** 2026-12-09

### D-073 · Records are checked together: one check counts everywhere
- **Decision:** A record the player owns (USA Water Polo membership, SafeSport, screening, insurance) checked by any group counts at every group the player is in, and at competitions they enter (including ones another group hosts). Every group and host sees it with who checked it and when ("Checked by Grunions · Dec 3"). Any of them can confirm it again, for example when it expired and the player renewed; the newest check is what everyone sees. Answers Q-050.
- **Eli:** "if Grunions Approves a USAWP membership it gets to see it and if another group hosts a tournament they can see it and even confirm their membership too if it gets expired. The idea is collective validation and viewing" · **Decided:** 2026-12-09

### D-072 · Signed in, scanning another group's QR
- **Decision:** A signed-in member who scans another group's QR (or opens its link) skips the account step. If the group has intake questions, they go straight to that group's questions page (Join step 3), and finishing it joins them. If it has none, they land on that group's page with a Join sheet over it; Join adds them and switches to that group.
- **Eli:** "They scan another group.. they get taken to that third page or the groups sport specific questions if they have them or they get redirected to that groups page with a pop up that says join" · **Decided:** 2026-12-09

### D-071 · Manage › Intake questions
- **Decision:** A group's own questions for new members are "Intake questions", written on their own page in Manage (replaces "join questions in Manage › Club" from D-070). The page says that sport-specific questions (insurance, governing-body membership and the other requirements) are not asked here: they're asked at a member's first practice of that sport and are defined in Sports, with a link to Manage › Club › Sports.
- **Eli:** "there needs to be a page in manage for intake questions and say that sport specific insurance questions get asked at their first practice and their defined in sports with a link" · **Decided:** 2026-12-09

### D-069 · Private groups use a 6-digit code; listed is the default
- **Decision:** Every group is listed in search by default. Turning listing off makes the group private: it gets a 6-digit join code that people type on Pick groups (as well as its QR and link). The listing setting encourages staying listed: only the group's name, sport and city are public; members, schedules and chat stay private and secure.
- **Eli:** "for private groups there should be a like 6 digit special code they can type in... we really should encourage groups to not be private and that their data is private and secure.. this helps with discoveryability and connectivity" · **Decided:** 2026-12-09

### D-068 · Regulars hosts many groups; Join picks one or more
- **Decision:** A group is a club like Grunions. One account can join several groups at once: Sign in says "New here? · Join a group"; step 1 searches groups and picks one or more; step 2 is today's Join screen for one group, or one account form for several ("Join N groups"); each group's own questions get their own page; a group's QR or link opens step 2 with it picked. Search lists only groups that choose to be listed. Built into v3 now. Spec: `docs/features/join-groups.md`.
- **Eli:** Dec 9 message and answers (group = a club like Grunions · build into v3 now · only listed groups in search) · **Decided:** 2026-12-09

### D-067 · Club: membership sex options, evening reminders, Staff links to Permissions
- **Decision:** (1) The sport hub has a row "Sex on a membership" that opens a sheet with the choices, one per line. (2) Reminders adds "The evening before at 7 PM": tomorrow's practices go out from 7 PM, and the subject says "tomorrow" whenever the practice isn't today. (3) The Staff callout links to Permissions.
- **Eli:** "1 add it · 2 sure add that option too · 3 link to permissions" · **Decided:** 2026-12-08 (answers Q-044)

### D-066 · Create has the event color; the season stays in Details
- **Decision:** Step 1 of New event has the color dots after Sport. The season picker stays in Details until A10 Leagues designs seasons.
- **Eli:** "41 - it should have the color picker · 42 - okay" · **Decided:** 2026-12-08 (answers Q-041, Q-042)

### D-062 · Coaches follow their sport onto the schedule
- **Decision:** Adding a coach to a sport puts them on every upcoming practice and series of that sport; removing them takes them off those. Past practices keep who coached. Existing gaps were filled once on deploy (inserts only). Live hotfix: PR #246 to main; same code on v3-app.
- **Eli:** "When I add a coach it doesn't get updated to existing scheduled events or practices to show all the coaches available … We will want that to be the case in the new updated app"
- **Decided:** 2026-12-08 by Eli

### D-061 · Profile hides "This season" when no season is running
- **Decision:** Profile shows "This season" only while the member has a current season (D-058); otherwise just "This month", full width. Seasons exist since A8 (Dec 8): it shows while a season the member is going to or checked in for is running. Leave-by times on practices, Home and the push are unchanged by D-060.
- **Eli:** "Yes I'd hide this season"
- **Decided:** 2026-12-08 by Eli (answers Q-036)

### D-060 · Leave-by: no "Usually leave from", no Drive / Transit
- **Decision:** Leave-by alerts work from your live location (or your last saved one) and assume driving. Settings · Leave-by is the alerts toggle and "Arrive early by" only. Both were removed from the Figma main (`81:9626`), so every role row updates.
- **Eli:** "Drop both then"
- **Decided:** 2026-12-08 by Eli (answers Q-035)

### D-059 · Log out returns to Sign in
- **Decision:** Log out ends the session (and clears the member's drive cache) and lands on the Sign in screen (`/login`). It stays a secondary button above Leave {group} in Settings (was Delete account, D-155).
- **Eli:** "Log out should go back to the sign in screen"
- **Decided:** 2026-12-08 by Eli (answers Q-034)

### D-058 · Seasons are optional, set when an event is made, and shared with leagues
- **Decision:** A season is a named date range. Practices, scrimmages and games can be added to a season when they're created; some never are. Leagues use the same seasons. Profile "This season" counts the member's events in the current season (hidden when none runs, D-061). Built with A8 Create and A10 Leagues, not before.
- **Eli:** "Sometimes practices have seasons and sometimes... when you build out a practice or a scrimmage or game you can add it to a season but season really should be with leagues too"
- **Decided:** 2026-12-08 by Eli (answers Q-033)

### D-057 · Profile rows open where the fix is
- **Decision:** A Cleared sports row opens that sport's requirements; the governing-body row (e.g. USA Water Polo) opens a sheet to enter or renew the number; a missing item (e.g. SafeSport) opens the way to add it.
- **Decided:** 2026-12-08 by Eli

### D-047 · Chat composer: two states and dictation (Dec 7, 2026)
Eli, from ChatGPT screenshots: the placeholder ("Message the team") sits left by the +, and "I do want to support voice if possible". He picked Dictation and the screenshot layout. Empty: + · placeholder · mic in one row. With something to send: the text runs full width on top; below it + on the left, mic and lime Send on the right. Radius stays 24 (D-046). The mic (library Icon/Mic 375:2) shows only where the browser offers speech recognition; tapping it fills the field with what you say and tapping again stops. While listening it takes a lime ring (the closest selected pattern; confirm in Figma). No voice messages and no AI. The library Chat composer (256:1465) has Empty, Typing and Listening, and the Reply, Edit and Poll attached states use the same field (Dec 7). Typing is 91 tall in Figma and 92 in code (1px of row gap rounding).

### D-046 · Chat composer: + and Send inside the field (Dec 7, 2026)
Eli: "the upload button and send button should go inside the message the team. With the plus on the left". The composer is one field (surface/raised, border/control, radius 24) holding + on the left (ghost 40, opens Add to chat), the text, and Send on the right (Primary 40, arrow) only once there's something to send. The field's corner radius stays 24 as it grows to more lines; chat bubbles keep radius lg at every height (announcements too). Overrides the library Chat composer (19:210), which puts + outside the field; the library needs the same change.

### D-045 · Two plans at once: the cheaper one pays (Dec 7, 2026)
Eli picked A (was Q-005). When someone has a membership and a session pack, the session is paid by the one that costs them least; if both are free, the membership goes first.

### D-038 · Photo banner Event card (Dec 7, 2026)
Eli asked to design the photo banner card. Library Event card Banner=Image (63:206 / 73:506): the uploaded banner covers the card over its tone, sport chip and ↗ on glass pills, Info + Response on a glass panel inset 8 (radius md). On glass every word is text/primary: Attendance uses Surface=Default with its count labels set to text/primary. RSVP on glass: unselected glass, Interested/Going selected lime, Pass selected text/primary. Built as `components.event_card(image=...)`; Lineup events with a banner use it on the list and the event page.

### D-036 · Lineup filters: one chip row + Filter (Dec 7, 2026)
Eli picked "One row + Filter chip" (was Q-008). Lineup has one chip row: Upcoming · Past · All · Filter. Filter opens a sheet (Option rows, radio) with All types · Competitions · Camps · Trips · Community; Show applies it. A picked type replaces Filter with a selected chip "✓ Camps ×"; × clears it, tapping the chip reopens the sheet. Component: `components.filter_chip` (`rg_filter_chip`). Old `?group=` links still work.

### D-035 · Event page answer says Pass (Dec 7, 2026)
Eli: "It should say pass". The event page's answer buttons are **Going · Pass**, the same as the Event card's RSVP bar (D-019). Pass saves the same answer Not going did (`rsvps.going = 0`); screen readers hear "Pass, not going". Lineup keeps Interested · Going.

### D-034 · Schedule list empty Past and All (Dec 7, 2026)
Eli: "Keep the empty message". Past and All use the Empty state too: "Nothing yet." + "Practices and events show up here once they’re over." (Past) / "Practices and events show up here." (All). Upcoming keeps Figma's "Nothing coming up."

### D-033 · Library tokens in the code (Dec 6, 2026)
Eli approved adding the library's remaining colors to `regulars/foundation.css` (light neutrals, steel, void, water, deep and lift text shades, olive). `docs/tokens.json` is the export; `scripts/build_tokens.py` writes a generated block at the end of foundation.css with the library's names (surface/raised → `--surface-raised`), dark in `:root`, light in `[data-theme="light"]`, type and layout stepping up at 600 / 840 / 1200. Alpha washes are `color-mix()` of existing colors, no new values. Old names stay and keep working; new code uses the library names. Exception: `--nav-clear` keeps the code's calculation (~90px) until the nav rebuild measures it (library says 120).

### D-032 · Schedule home title, map unavailable, month dividers (Dec 6, 2026)
Eli: "Where is hi name? Title", "Color is off?" (on the ghost "No map."), and "Is there a way to add the months divider line with the month and year like DEC 2026".
- "Hi, Cleo." is the page title at the top of the Schedule home (Top bar Large, membership eyebrow), over the map; the map legend sits under it; the week drawer starts at "This week" (Week drawer › Show greeting off).
- Map unavailable: no ghost display text (it failed contrast). Pin icon bubble, readable line, sub line, See the schedule.
- Month divider (library): caps "DEC 2026" + hairline. Every date-ordered list starts each month with one, the first group included; past lists count backward. Eli (Lineup): "We should have dividers with years": lists are sorted by date and the year is always in the divider, so a list that crosses into next year reads DEC 2026 → APR 2027 → JUN 2027. Pinned stays above the dated list.

### D-029 · People filters (Dec 6, 2026)
Eli: "Can we rethink the filters too? Cause I want to be able to filter if they have a membership or not too and the potential membership types." Then: "adjust the filters based on role."
- Manage › People: Search, then "48 people" with a **Filter** action (shows "Filter · 3" when filters are on), active filters as removable chips, then the list. Rows read "clearance · plan" (e.g. "Not cleared · No plan").
- Filter sheet (library `Body / Filters`, `Recipe / People filters`): Role (Everyone · Members · Coaches · Admins · Referees), Sport, Clearance (Any · Cleared · Expiring · Not cleared, D-028), Membership (Any · Has a plan · No plan, then the club's plans incl. approval and hidden ones), Payment (Paid · Due, only when the club tracks charges). Groups combine. Footer: Clear all · Show N people.
- Compliance is no longer a tab; it's Clearance = Expiring / Not cleared.
- By role: People is for Admin, Board and Owner. Membership and Payment groups are hidden from anyone who can't see pricing (Admin lite, coaches; D-025).

### D-030 · Start a team asks per sport (Dec 6, 2026)
Eli: "Governing body is per sport.. btw" and "We should ask for an organization email and a website.. unless they check we'd like to use Regulars for our website."
- Each selected sport gets its own governing body field (Water polo → USA Water Polo, Swimming → US Masters Swimming; admins can define one or pick None / Self-insured, D-004).
- Organization email is asked. Website is asked unless "Use Regulars for our website" is checked (then Regulars hosts the public page). The checkbox sits above the Website field.
- One primary action: Next. No Save in the header.

### D-031 · Swimming events in a competition (Dec 6, 2026)
Eli: "Instead of add event allow for select events. And then select genders to support and then select relays."
- Setup step 2 shows Swimming as three rows: Events · Genders · Relays. They open one page with three groups in that order: 1 Events (18 individual events, Select all), 2 Genders (from the governing body's settings), 3 Relays (free and medley, plus mixed). Done shows the count.

### D-028 · Clearance is per sport, with a neutral state (Dec 6, 2026)
Eli: "Especially if they haven't signed up for another sports practice. Maybe it's gray or has another indicator for haven't signed up.. but don't say that."
- Every sport line on a credential has its own status (library `Clearance line`, Status = Cleared · Attention · Not cleared · None). Never one status for the whole card.
- **Cleared** (lime): insurance verified and current.
- **Attention** (amber): still allowed but needs action soon: expires within 30 days, club trial running ("Trial · expires in N days"), or a number waiting for an admin check.
- **Not cleared** (orange-red): Going is blocked for that sport: expired, or missing after they tried to say Going.
- **None** (gray coin and text, no label): clearance hasn't been asked for that sport yet (they haven't said Going to it). No words; the gray is the indicator.

### D-027 · Pricing per scheduled event (Dec 6, 2026)
Creating a practice, scrimmage or game has a **Pricing** choice (Eli, Dec 6):
- **Club plans** (default): the club's memberships, packs, trials and drop-ins apply by sport and activity.
- **Free:** no one pays, members or not.
- **Custom price:** a separate fee for this event, with "Memberships still cover it" (off = members pay too) and when it's charged (Going, check-in or end of period).
The Going payment sheet is titled **"Pay for this practice"** (not "How are you coming?").
