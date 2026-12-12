---
name: regulars-signups
description: Use for anything that shows, asks for or counts someone's answer to an event (RSVP buttons, who's going, check-in, Lineup interest checks, organizer results, notifications). Defines the only answer words and how answers change.
---

# Sign-ups: Going, Interested, Pass

Source: D-019 (RSVP on the card), D-024/D-026/D-027 for the payment gates. If a screen or the old code says something else, this file wins; flag the old wording, don't copy it.

## The words (the only ones)

| Answer | Where | Meaning | Data |
|---|---|---|---|
| **Going** | every event | I'll be there. Counts toward capacity. | `rsvps.going = 1` · `lineup_rsvps.state = 'going'` |
| **Interested** | Lineup events only | Put me in / I'd like to; not committed. Not counted toward capacity. | `lineup_rsvps.state = 'interested'` |
| **Pass** | every event (accessible name "Pass, not going") | Not this one. | `rsvps.going = 0` · `state = 'notgoing'` |
| **Waitlist** | when full | Going label reads "Waitlist" | `state = 'waitlist'` |
| **Here** | check-in only | Checked in at the event. Checking in also sets Going. | `checkins` |

**Never use:** In, Out, Maybe, I'm in, Not this time, Not going (in UI), Attending, RSVP (as a button), Yes/No for event answers. Counts and headers use the same words: "12 going", "8 interested", "Going · 3", "Interested · 8", "Pass · 2". Organizer actions follow: "Nudge interested", never "Nudge maybes".

## Which buttons show

- **Scheduled events** (practice, scrimmage, game) — card: ✓ Going · ✕ Pass. Event page: Going · Pass.
- **Lineup events** — card: ✋ Interested · ✓ Going (no Pass on the card). Event page: Interested · Going · Pass.
- **Interest check** (a Lineup event that isn't official yet) uses the same three answers, plus which dates work. Nobody is signed up or charged until it's official; then Interested and Going are asked to confirm (and pay, if it costs anything).
- Icons always shown: check (Going), close (Pass), raised hand (Interested). An icon is the color of its label.

## How answers change

- Tap **Going** → the card shows "✓ You're going" and no buttons. Undo only on the event page (tap Going again).
- Tap **Interested** or **Pass** → that pill stays highlighted, Going stays available. Tap the highlighted one again → cleared.
- Going can be blocked by a gate (in this order): finish setup → insurance for that sport (or the club's insurance free trial, D-026) → club documents → payment (see `regulars-pricing`). A gate never writes the RSVP until it passes.
- **Check-in** marks the person Going (even from Pass or blank) and Here. Undoing a check-in leaves Going.
- Pass or undo before an event voids an unpaid charge for it (`regulars-pricing`).

## Counts and lists

- Attendance line: solid faces = Going, dashed = Interested. "12 going", "4 going · 9 interested", "12 / 14 going · 3 waitlist".
- Who's going sheet tabs: Scheduled = Going · Pass. Lineup = Interested · Going.
- Organizer results for an interest check: metrics GOING · INTERESTED · PASS, then lists in that order, then Make it official · Nudge interested · Call it off.
- Check-in filters: Going · Here · Pass.

## Before you ship a screen

Search the screen for the banned words above. Every count, header, filter, button, toast and notification uses Going / Interested / Pass / Waitlist / Here.
