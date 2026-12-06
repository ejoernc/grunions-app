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
- **Inline:** avatar in a 2px ring, up to 2 sport coins (−2px overlap, left on top), "+N", member badge.
- **Ring:** the clearance of the sport of the event in view only. No event in view (Home, roster browse, search) = no ring. Never a roll-up across sports (D-017).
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
