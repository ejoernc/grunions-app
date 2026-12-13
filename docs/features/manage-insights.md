# Manage by sport + Insights (D-120)

Figma: Regulars · App › A9 · Manage › "Proposal · Manage by sport + Insights" (288:28576). Approved 2026-12-13.

## What changes
- **Reviews needed:** join requests first (D-074), then one line per sport: "Water Polo 40 not cleared · Swim 6 not cleared". One sport: "N not cleared". Counts come from per-sport clearance (D-028): only people a sport applies to (said Going to it, coach it, or hold its record). Opens Join requests when there are any; else People filtered to that sport and Not cleared (all sports when several have someone not cleared).
- **Check-in:** one sport: the Wide tile as before. Two or more sports: one Square Neutral tile per sport with a practice today or coming up ("CHECK-IN · WATER POLO", "12 going", "Tue · 7:00 PM"). If only one sport has one: its Wide tile, named for the sport.
- **Club tiles:** Activities · People · Club settings · Tools. Club level, never filtered.
- **Insights** (admins), under the tiles:
  - Filter (2+ sports only), the People pattern: Section header "Insights" with Filter / Filter · 1, the picked sport as a removable chip, Filter sheet with Sport only (All · each sport that's on), Clear all · Show insights. `?sport=<slug>` on /manage.
  - All sports: Avg checked in · Participants by main sport · Members.
  - One sport (picked, or the club's only sport): Avg checked in · Clearance · Members.
- The Attendance tile and page are gone; /manage/attendance redirects to /manage#insights.

## Definitions
- Practice sport: the practice's sport label matched to an active sport (name, public name, slug, legacy slug). With one active sport, every practice is that sport.
- A check-in's practice: the practice at that place that day, else the only practice that day.
- Avg checked in: check-ins per practice this year (today counts once someone is checked in); bars = the latest 8 practices.
- Participants (one sport): people the sport applies to, from their first Going or check-in to it (never later than first seen or today). All sports: the roster from first seen.
- Clearance: last bar = live (Cleared incl. Attention: expiring, trial, waiting for a check; Not cleared). Earlier bars use the recorded record dates (USA Water Polo: verified day → valid until; other bodies: valid from → valid until; no body: cleared from the start).
- Main sport: most check-ins this year to a sport, then most Goings, then the first sport that applies; else "No sport yet" (smoke). Colors: cobalt · mango · aqua · bubblegum in club sport order; a 5th sport and on fold into Other.
- Members: members only (monthly membership or an automatic pass on that day), shared rule `membership_checker`.
- Inactive and removed people don't count (D-116).

## Not done / next
- A review list grouped by sport (Reviews needed opens People filtered instead).
- Chart card into the library; tablet/desktop frames.
- Light theme: sport tones are under 3:1 on white; the legend with counts and the hidden table carry the numbers.
