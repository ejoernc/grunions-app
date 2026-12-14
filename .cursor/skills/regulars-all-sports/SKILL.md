---
name: regulars-all-sports
description: Use whenever writing copy, examples, component defaults or screens for Regulars (Figma or code). Regulars is for every adult sport and recreation group, not aquatics; defaults must fit a run club as well as a water polo team.
---

# Regulars is for every sport and recreation

Regulars serves adult (18+) groups of any sport or recreation: team sports, racquet sports, running and cycling clubs,
hiking, climbing, social leagues and aquatics. Aquatics stays fully supported; it is one sport family among many.
Eli, Dec 13 2026: "Like it will be for aquatics.. but the marketing and all in the app and marketing site cannot use
aquatic language.. but it can use teams like volleyball or aquatics or dodgeball or multisport."

Two rules:
1. **No aquatic language in general copy.** App UI, marketing site, emails, onboarding, help text and component defaults.
2. **Aquatic teams are welcome in examples,** next to volleyball, dodgeball, multisport and others.

## Default copy
Anything a group didn't type itself (empty states, onboarding, marketing, help text, component defaults, examples)
must read right for any sport.

| Don't default to | Use |
|---|---|
| practice (as the only word) | session; the group's own word when it set one (practice, game, meetup) |
| pool, pool deck, lane | venue; the field, court or front desk |
| swim, in the water | play, show up, come out |
| a water sport as the only example | the sport from Club › Sport; in examples, a mix that can include one aquatic team |
| USA Water Polo, USAWP, USMS | the sport's Association, only when that sport needs one ("Add your {association} number") |
| get wet, dive in, make a splash | plain words that fit any sport |
| aquatics club / community | sports and recreation group |

## Sport-specific is fine when it comes from data
Credential lines, clearance, insurance steps and governing-body fields show only for a sport that has them, with that
sport's names. A screen about Grunions shows Grunions. Mark such strings or layers `sport-specific` so the checks skip them.

## Examples and mocks
- Any set of three or more groups, events or sports mixes sports. An aquatic team is welcome as one of them.
- Example groups: Eastside Rec Club (multisport: volleyball · kickball · running), Sunset Volleyball, Night Owls
  Dodgeball, Grunions (water polo), Westside Pickup Soccer (free games).
- Event tones come from the sport (event_tone), never "aquatic blue" by default.
- Venues are parks, gyms, courts, fields and trailheads as often as pools.

## Checks
- Hooks: `.claude/hooks/sport_neutral_check.py` (Figma writes, edits) and `.cursor/hooks/after_write.py` flag hits.
- By hand: `python3 scripts/sport_neutral.py <files>`.
- Figma read-only audit, per page:
```js
const RX=/\bswim(s|mer|mers)?\b|\bpools?\b|pool deck|\blanes?\b|lifeguard|in the water|get wet|dive in|aquatics? (club|group|community)|usa ?water ?polo|usawp|usms/i;
return figma.currentPage.findAll(n=>n.type==='TEXT'&&RX.test(n.characters)&&!/sport-specific/.test(n.parent?.name||'')).map(t=>t.characters.slice(0,80));
```

## Status (Dec 13 2026)
Library and Regulars · Main screens (app and website pages) use the all-sports example set (Eastside Rec Club,
volleyball as the default sport, Bixby Park, USA Volleyball as the example association). Kept on purpose:
`Recipe / USA Water Polo · Athlete | Coach | Referee` (that association's own forms) and one water polo group in the
crest menu's group mix. App-file role notes and decision notes still name USAWP where they describe real code.
Code still has USAWP-specific fields and copy (members.usawp_*); generalizing them to Associations is D-0xx work, not copy.
