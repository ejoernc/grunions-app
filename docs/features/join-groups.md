# Feature: Join one or more groups

**Status:** Built on v3-app (Dec 10); see Verification
**Branch / PR:** `v3-app` · #244 (preview #247)

## Eli's request (his words)

> Sooo I am thinking about scale.. I think New here should say Join a group instead of team and then if I head to sign up. We should rethink this screen to be able to search for teams and select multiple screens and then the next step is join grunions or join multiple groups.. which custom questions from teams get added to another page. But if it's one team then it's display like it is currently as that second step. The other thing is... The qr code of the teams would skip to the second step of the page with their team already selected

Answers (Dec 9): a group is a club like Grunions · build it into v3 now · search lists only groups that choose to be listed.

> I think for private groups there should be a like 6 digit special code they can type in... And we really should encourage groups to not be private and that their data is private and secure.. this helps with discoveryability and connectivity..

## Goal and scope

- **Goal:** one Regulars account can join several groups (clubs) in one sign-up. Each group keeps its own admins, pricing, schedule and members.
- **Roles:** Visitor (signing up), Member (already signed in, joining another group), Admin (lists the group, writes its Intake questions, prints its QR).
- **In scope:**
  - The platform: many groups on one app, one account across them, switching groups from the crest menu.
  - Join step 1, Pick groups: search the listed groups and pick one or more.
  - Join step 2: one group → today's create-account screen with that group's name; several → create account once, "Join N groups".
  - Step 3, Questions: each group's own Intake questions, one page per group, only when a group has some.
  - QR and group links open step 2 with that group already picked.
  - Admin: "List this group in search" (Website & sharing) and Manage › Intake questions.
- **Out of scope:** Stripe; start-a-group self-serve (Figma A10 LATER).

## Requirements and their sources

| # | Requirement | Source |
|---|---|---|
| 1 | "New here? · Join a group" on Sign in | Eli, Dec 9 |
| 2 | A group is a club like Grunions; one person can belong to several | Eli, Dec 9 · Figma Crest menu `81:81770` (Your teams: Member / Coach / Admin in three clubs) |
| 3 | Step 1 searches groups and picks several | Eli, Dec 9 |
| 4 | Search lists only groups that opt in; others are reachable by QR or link | Eli, Dec 9 |
| 5 | One group picked → step 2 looks like today's Join (`58:568`) for that group | Eli, Dec 9 · Figma `58:568` |
| 6 | Several picked → create the account once, then "Join N groups" | Eli, Dec 9 |
| 7 | Each group's custom questions get their own page after the account step | Eli, Dec 9 |
| 8 | A group's QR or link skips step 1 with that group picked | Eli, Dec 9 |
| 9 | Under 18 stops sign-up and stores nothing | Figma `58:818` · current `/join` |
| 10 | Check your email never confirms an address exists | Q-027 |
| 11 | Live Grunions data is never rewritten | AGENTS.md |
| 12 | Switch groups from the crest menu (Your teams → Your groups, Q-045) | Figma `81:81770` |
| 13 | Discover lists groups near you | Figma `58:1012` |
| 14 | A private group has a 6-digit code; typing it on Pick groups finds and picks that group | Eli, Dec 9 (D-069) |
| 16 | "Group" everywhere a club is meant; lineup teams stay "team" | D-070 |
| 19 | Signed in + another group's QR → its intake questions page, or its group page with a Join sheet when it has none | Eli, Dec 9 (D-072) |
| 20 | A record checked by any group counts at every group and competition; all see who checked it and when; any can confirm it again | Eli, Dec 9 (D-073) |
| 21 | A group can require approval for new members (public or private). Until approved: no chats, no Going, and a waiting notice. Admins review in Manage › Reviews needed. The annual club fee can be part of approval: approving adds the charge | Eli, Dec 9 (D-074) |
| 18 | Manage › Intake questions is its own page; it says sport-specific questions (insurance, governing body, requirements) are asked at the first practice of that sport and are defined in Sports, with a link | Eli, Dec 9 (D-071) |
| 17 | The player owns their profile and records (governing-body memberships, SafeSport, screening, insurance); every group they join reads them and sees they're clear to play | Eli, Dec 9 (D-070) |
| 15 | Groups are listed by default; the setting explains that only the group's name, sport and city are public, and members, schedules and chat stay private | Eli, Dec 9 (D-069) |

## Open questions (also in docs/decisions.md › Open)

- None open.

## Workflow

**Visitor, several groups:** Sign in › New here? · Join a group → **Pick groups** (search field, listed groups as Option rows with crest, sport · city; picks show as chips; Next · 2) → **Create account** (name, preferred name, email, phone, birth date, gender identity; button "Join 2 groups") → **Questions · Grunions** (only if Grunions has questions) → **Questions · Surf City Masters** → week setup for the first group → Schedule. The crest menu lists both groups.

**Visitor, one group:** Pick groups with one picked → Create account titled "Join Grunions" (today's screen) → that group's questions if any → as today.

**Visitor with a private group's code (D-076):** Pick groups › "Have a code?" → type 6 digits → → (add) → a sheet shows the group (banner card: tone, crest, name, sport · city, Private; description; its sports) → Add → the group joins the list below, checked. Wrong code: "No group with that code" under the field. Then as above.

**Visitor from a QR or link (`/join/<group>`):** opens Create account for that group; a "Change" or "Add groups" link returns to Pick groups with it picked.

**Member already signed in (D-072):** a group's QR or link → if the group has intake questions, its questions page (step 3), and finishing it joins; if not, the group's page with a Join sheet over it → Join. Either way the group is added to the crest menu and becomes the current group.

**Admin:** Website & sharing › "List in group search" (on by default; turning it off says what people will miss and shows the group's 6-digit code to share; New code makes a fresh one and the old stops working) and the group's QR code. Manage › Intake questions: add, edit, reorder, required; a note that sport-specific questions are asked at the first practice and defined in Sports (link).

**Approval (D-074):** when the group requires it, finishing Join sends a request; the member sees the schedule and group page read only (no Going, Interested or chat), with "Waiting for approval" on Schedule and where Going would be (D-075); admins see it in Reviews needed (with the club fee if it's part of approval) and Approve or Decline; approving notifies the member, opens chats and Going, and adds the club fee charge.

**States:** no listed groups match ("No groups by that name · Ask the group for its QR code"); a group has no questions (skip the page); email already has an account (Check your email, same as today); under 18 (stop, store nothing); waiting for approval; declined.

## Impact list

| Screen / component | Figma node | Code | Change |
|---|---|---|---|
| Sign in | `58:2` | `T["login"]` | New here? · Join a group |
| Join · create account | `58:568` | `/join`, `T["join"]` | Becomes step 2; title per group or "Join N groups" |
| Join · under 18 | `58:818` | POST `/join` | Unchanged rules |
| Crest menu | `81:81770` | `ui.TABS #crestMenu` | Lists your groups from the platform; switching changes the current group |
| Discover | `58:1012` | `/discover` | Groups near you come from listed groups |
| Website & sharing | `81:33217` | `/manage/club/website` | List in group search; QR code |
| Tools · QR codes | `81:33219` | `/manage/club/qr` | Join QR points to `/join/<group>` |
| Every email | Email page | `send_email`, `org_name()` | Group name per group, not one ORG_NAME |
| Check your email wording | `58:387` | `T["login"]` | "If that email is on the team" → group (Q-045) |

## Platform (technical design)

- **One database per group, plus one small platform database.** Grunions keeps its own database file exactly as it is, which is what keeps live data safe. Each new group gets its own file with the same tables. The platform database (`regulars.db`) holds `groups` (slug, name, sport line, city, crest, listed, its database file) and `group_people` (email → group, member id, role), so sign-in knows which groups an email belongs to.
- **Current group:** stored in the session. `db()` opens the current group's file, so nearly all existing code runs unchanged. The crest menu switches it.
- **Sign-in:** one link per email. After it, the person lands in their last group; the crest menu lists the rest.
- **What the player owns (D-070):** the platform database also holds the person (`people`: name, preferred name, email, phone, birth date, gender identity, photo) and their records (`person_records`: kind, body, number, expiry, file, checked by group and when). Each group's members row links to the person; reads of profile fields and records go through the person, so one edit shows in every group and a USAWP membership checked once shows each group they're clear to play. A check by any group or competition host counts everywhere, shows who checked it and when, and any of them can confirm it again after a renewal (D-073).
- **Join several:** one account form creates the person once and a members row in each picked group.
- **Private groups:** `groups.listed` (default 1) and `groups.join_code` (6 digits, unique, made when a group goes private; New code replaces it). A wrong-code limit (e.g. 10 tries per hour per address) so codes can't be guessed.
- **Intake questions:** a `join_questions` / `join_answers` pair in each group's database, built like `plan_questions`.
- **Migration:** additive only. On first boot the platform database is created and Grunions is registered as the first group pointing at the existing file; members are indexed into `group_people` by email. Nothing in Grunions' file changes.
- **Per-group settings that are global today:** `ORG_NAME`, `ADMIN_EMAIL`, the Google Sheet, `PUBLIC_URL` paths. These move into each group's `club_meta`, with today's values as Grunions' defaults.

## Figma

- Frames: A10 · Join a group (Pick groups: empty, searching, two picked; Create account: one group, several; Questions; From a QR; Signed in · group page with Join sheet), Sign in with the new row, Crest menu with groups, Website & sharing listing toggle, Intake questions builder.
- Built (Dec 9, App A10 › section "Join a group" `191:5652`): Pick groups `191:5655` · Pick groups with a code `191:6591` (the code is an Input under the search, not a sheet: no new component) · Create account · 2 groups `191:5685` · Intake questions `191:5700` · Signed in · group page · Join sheet `191:5715`. One group uses Join · create account `58:568`. Sign in `58:2` now says "Join a group".
- Added Dec 9 (same section): Schedule · waiting for approval `192:15070` (Callout replaces Finish setup; the event card hides Going) · Manage · Intake questions `192:6166` (Section header + Add, List rows with kind · required, Callout with ↗ to Sports) · Website & sharing · Group search listed `192:6269` / private `192:6385` (checkbox Option row like Reminders; private adds Join code row with New code and Copy code) · Manage · Reviews needed · join request `192:15429` (Sheet + Body / Form Review application: answers, note, Approve adds the club fee; Decline).
- Wording: Discover "Groups near you" and the Groups chip; Team page frames renamed Group page; library Body / Places "Your groups" and "Other groups, open events and the map" (library `143:3781`; needs publishing to reach the app file).
- Entry points still to add on existing frames: Website & sharing row "Group search · Listed" (opens Group search); Manage › Club row "Intake questions".
- Join code (D-076, Dec 10): Join · code · typed `203:6411` (Group code + Primary icon button →) · found `208:6554` (Sheet: eyebrow CODE 482 107, "Is this your group?", Body / Group, Cancel · Add) · added `191:6591` (field empty, Bay Club Polo checked, Next · 3) · no match `203:6464` (Input Error: "No group with that code. Check it with the group."). Library: Section · Groups on 06 · Regulars with Group card `393:1531` (Name, Detail, Private) and Body / Group `393:1569` (card, description, sports as List rows).
- Eli approved on:

## Built (Dec 10)

| Piece | Where |
|---|---|
| Groups platform: regulars.db beside DB, Grunions = default group on its own file, db() per current group | `platform_groups.py`, `app.py` pf(), init_db, group_db_path |
| Pick groups, search, code check (sheet), added, no match; private only by code; 10 checks an hour | `/join` (join_pick_page, join_pick_post) |
| Account for one group or several (each crest) | `/join?step=account`, `_join_page` |
| Group link / QR (private needs ?code=) | `/join/<slug>` |
| Intake questions: Manage page, editor (shared with plan questions), Join step 3 | `/manage/club/intake`, `/join/questions` |
| Group search: listed / private, join code, New code, Copy code; row in Website & sharing | `/manage/club/group-search` |
| Approve new members (switch on Intake questions, Q-052), waiting read only, join requests + review sheet, club fee on approval | `/manage/join-requests`, `_waiting_is_read_only` |
| Crest menu Your groups, switching | `my_groups`, `/groups/<slug>/switch` |
| Signed in + QR: Join sheet over the group, or its questions | `/groups/<slug>` |
| One profile and records across groups; email changes follow; checks show the group | `sync_person`, `rename_person_email` |

Background jobs (reminders, chat emails, weather, sign-up confirmations) run once per group on its own database; threads keep the group that started them; the Google Sheet stays Grunions' only.

Not yet: each group's public website and QR page; a group's own profile page (Q-053); tablet and desktop layouts.

## Verification

- [ ] `check_design.py --changed` clean
- [ ] Tests: join one, join several, QR entry, questions, under 18, existing email, switching groups, Grunions data unchanged
- [ ] Measured against Figma at 390×844
- [ ] Accessibility basics
