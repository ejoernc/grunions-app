# Feature: Club settings

**Status:** In Figma — Proposal · Club settings (A9 · Manage, 276:28183), 390 dark, waiting on Eli
**Branch / PR:** club-settings-spec

## Eli's request (his words)

> Can you please please update these screens for an individual sport.. I almost thing the sex on the sport should be under insurance etc... Design in figma and make this easier both on the main screen and sub pages for the sports to understand.

> I feel like this needs to be redesigned with the sports listed regardless active or inactive. And you can add your locations to per sports here

> Please update this so we can add an image banner too · I should be able to see the sports on there that are turned on (Group profile)

> Can we rethink club area like this: Roles & staff (Roles & permissions, Board & leadership, Sport leads, Coaches & referees) · Communication (Chat threads, Contact permissions, Practice & event reminders, Announcements, Automated communications) · rename Club to Club settings (General · Sports & venues · Membership & payments · Roles & staff · Communication)

> We want emails from activities to be pushed into that area

> Actually let's not let sports define inactive and all.. it should be at the club level · All in Figma, then build · Also design the new ones (Communication)

## Goal and scope

- Goal: one Club settings hub with five groups, so configuration is separate from day-to-day Activities; each sport reads as one clear page.
- Roles: Admin (all), Admin lite (D: no pricing or charges), Sport admin (their sport's page only).
- In scope: hub and five group pages; Sports & venues list (every sport, On/Off); sport page and its sub pages; venues per sport; Sex on a membership moved into the sport's Insurance; Group profile banner image and the sports that are on; Communication incl. Announcements (was Activities › Email) and a new Automated communications page; club-level "People over time" (inactive).
- Out of scope: new payment providers; changing what a requirement checks; per-sport inactive (removed).

## Requirements and their sources

| # | Requirement | Source |
|---|---|---|
| 1 | Manage tile "Club" becomes **Club settings**; its page has five groups: General · Sports & venues · Membership & payments · Roles & staff · Communication | Eli (Dec 13) |
| 2 | General: Group profile, Website & sharing | Eli's screenshot ("Club profile, branding, website and sharing") |
| 3 | Sports & venues: every sport, on or off, each with its state; Add a sport; the club's venues below | Eli ("listed regardless active or inactive") |
| 4 | Sport page groups its rows: **Who can join** (Insurance, Requirements) · **Practices** (Weekly schedule, Venues, Divisions & levels) · **People** (Leads, Coaches & referees) · Sport is on | Eli ("easier to understand"); proposal 256:26905 rows |
| 5 | Sex on a membership moves into the sport's **Insurance** page (the governing body records it) | Eli; D-011, D-067 |
| 6 | Venues on the sport page: pick an existing venue or add one; a venue can serve several sports | Eli ("add your locations per sport here"); club_venue_edit sports chips |
| 7 | Membership & payments: Plans & payments, Joining (Intake questions, approve new members, D-089), Documents, People over time | Eli's screenshot ("Plans, pricing, joining and membership rules") |
| 8 | People over time is **club-level only**: inactive after N days, removed after N; sports don't set it | Eli (Dec 13 answer); replaces 269:93692 per-sport |
| 9 | Roles & staff: Roles & permissions · Board & leadership · Sport leads · Coaches & referees | Eli |
| 10 | Communication: Chat threads · Contact permissions · Practice & event reminders · Announcements · Automated communications | Eli |
| 11 | Announcements = today's Activities › Email (templates, sent emails; D-084); removed from Activities | Eli ("emails from activities pushed into that area") |
| 12 | Automated communications lists what the club sends on its own, each with On/Off and when it goes: practice reminders, weekly roundup (D-084), dues reminders, expiring memberships & certifications, request nudges, weather alerts, chat email digest, sign-up confirmation | code: run_notify_jobs, run_signup_confirm_job, run_weather_job, run_chat_email_job |
| 13 | Group profile: banner image (optional, over the card's color) and the sports that are on, as tags on the card | Eli |
| 14 | Build only from library components; palette tokens only | AGENTS.md |

## Open questions (also in docs/decisions.md › Open)

- Q-059 · Where club-level People over time lives: Membership & payments (recommended, "membership rules") or Roles & staff.
- Q-060 · What inactive does: recommended = leaves sport and team chats and drops off rosters and Who's going lists; history and messages stay; comes back active on their next Going.
- Q-061 · Contact permissions: recommended = the "Members can ask …" / Allow requests switches now on Threads and Staff (D-092), gathered on one page.
- Q-062 · Documents: Membership & payments (recommended) or Sports & venues ("eligibility").

## Workflow (Admin)

Manage → Club settings → group → row → page. Every row shows its state (On/Off, count, "Not set"). Sport admins land on their sport's page only. Empty: Sports & venues with no sports shows "Add a sport". No permission: rows hidden, not disabled.

## Impact list

| Screen / component | Code | Change |
|---|---|---|
| Manage home tile "Club" | `_manage_catalog`, manage_home | Title Club settings; area page grouped |
| Activities › Email | `_manage_catalog` add("activities","Email") | Moves to Communication › Announcements |
| Club › Sports / sport page | club_programs, club_program | Every sport listed; grouped rows; no per-sport Active/People over time |
| Sex on a membership | sport hub row (D-067) | Moves into Insurance |
| Venues | club_venues, club_venue_edit | Also reachable per sport |
| Staff, Roles, Permissions | club_leaders, club_roles, club_permissions | Regrouped under Roles & staff |
| Threads, Reminders | club_threads, club_reminders | Under Communication |
| Group profile | club_profile (D-088) | Banner image + sports tags |
