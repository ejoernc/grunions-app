---
name: regulars-system-map
description: Use at the start of any Regulars task, and before changing anything. Finds every place a concept lives (library, app file, code, emails, data, decisions, skills) so a change lands everywhere, not in one spot.
---

# The system map

Regulars is one product in four places that must agree: the **library** (Figma `UawfbpdpVhsGuLY9yUlVsg`), the **app file** (Figma Regulars · Main `1EEHL6aiLXSrCofvBryMqm`), the **code** (this repo), and the **rules** (`docs/decisions.md`, skills, specs). Most of Eli's corrections come from a change that landed in one place and not the others. The map exists so you never rely on memory for "where else does this live?".

## Files

- `docs/system-map.md` — the map you read. Generated; never edit by hand.
- `docs/system-map.concepts.json` — the source. One entry per concept: `keywords` (find code automatically), `decisions`, `skills`, `library`, `app`, `data`, `watch`.
- `scripts/build_system_map.py` — regenerates the map. `--check` fails if it's stale.
- `docs/glossary.json` — the words (approved and banned). Hooks read it.
- `docs/lessons.md` — every correction from Eli, newest first.

## Use it, every task

1. **Find the concept(s).** Read `docs/system-map.md` for every concept your task touches (a pricing change usually touches pricing, charges, trial, roles and email). If you're unsure, search the JSON keywords.
2. **Read what governs it.** The listed decisions, then the listed skills, then the spec. Those beat old code and old screens.
3. **Plan the spread before you edit.** Write the list of places you'll touch (library parts, app pages and rows, routes, templates, sheets, emails, the roles matrix, docs). That list goes into your final message as **Spread to** (`regulars-change-propagation`).
4. **After the change:** if you created, renamed or moved something (a new recipe, a new app row, a new route, a new email), update `docs/system-map.concepts.json` and run `python3 scripts/build_system_map.py`.

## Keep it honest

- A concept missing from the map means the next agent won't see it. Add it the first time you touch it: name, keywords that match its code, the Figma places by page and name, the data tables, the decisions, and one **watch** line (the mistake most likely to happen).
- Figma places are written as `page · component` (library) or `page row (screen names)` (app file), so they can be searched with the Figma search snippet in `regulars-change-propagation`.
- When Eli corrects something, check whether the map would have caught it. If not, fix the map in the same turn (`regulars-definition-of-done` › Learning loop).
- `python3 scripts/build_system_map.py --check` should pass before you open or update a pull request.

## What the map is not

It doesn't replace reading the code or the Figma frame you're changing. It tells you where to look; you still look.
