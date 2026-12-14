---
name: regulars-role-rows
description: Use whenever placing or editing screens on a role row in Regulars · Main's app pages (Pending, Uncleared, Trial, Expired, Cleared member, Practice coach, Coach, Board, Admin lite, Admin, Owner). A copy is only right once that role's differences are applied.
---

# Role rows: every row shows what that role actually sees

## Why
On Dec 6, 2026, rows were filled with linked copies of Cleared member that changed nothing but the nav bar. Uncleared showed "Cleared sports" and cleared badges; the member Profile said "Coach · Grunions". Eli: "you just copied the screens and didn't actually create them to the correct things." A copy saves work only on the parts that are truly the same. The role's differences are the design.

## The rule
A screen on a role row is done only when **everything on it is true for that role**: name and role label, badges, status, counts, banners, lists, buttons, nav tabs, empty states. If a single line would be false for that person, it's wrong.

## Steps (for every row you touch)
1. **List the differences first.** Read the row Note, the role table below, `docs/decisions.md` and the code (`ui.py` conditions on `staff`, `is_admin`, `cleared`, `trial`, `expired`, `pending`). Write the list down before any Figma call: screen › element › what this role sees.
2. **Pick the build.**
   - Same layout, different content → linked instance of the source component, with **overrides** (text, visibility, instance swap, variant property). Overrides keep the link for everything else.
   - Different layout or extra parts (a banner, a checklist, a missing section) → put the slot in the source component as a hidden layer or a property, then turn it on per row. If that's not possible, build a separate screen.
   - Screens the role can't reach → leave them out of the row. Don't copy them.
3. **Check the source is right too.** The Cleared member source must itself be true for a cleared member (e.g. "Member · Grunions", not "Coach").
4. **Screenshot every row you changed** (`get_screenshot` on the section) and read each screen against the list from step 1. Any line that's false for that role is a failure.
5. **Update the Note** so it states the differences ("Profile: no cleared sports; Compliance lists the missing number"). Don't write "same as Cleared member" when it isn't.

## Plugin notes
- Start every role-row script with `figma.skipInvisibleInstanceChildren = false`, or hidden slots won't show up in instances.
- Override with `setProperties` on nested instances, and with `characters` on text layers. Re-query a node after you change a sibling's visibility.
- After Eli publishes the library, an instance whose variant was overridden keeps the old version. Import the latest version by key (`importComponentByKeyAsync`), `swapComponent` to it, then re-apply that row's overrides.
- Review: clone the changed screens into one temporary frame, screenshot it, then delete it.

## Clearance colors (D-028)
Each sport line has its own status: Cleared = lime, Attention = amber (expiring, trial, waiting for a check), Not cleared = orange-red (Going blocked), None = gray with no label (never asked for that sport). Red only when Going is actually blocked. Never write "haven't signed up".

## What each role sees (defaults; decisions and the code win)

| Role | Identity line | Sports / clearance | Banners & extras | Nav | Can't see |
|---|---|---|---|---|---|
| Pending | Member · Grunions | Every sport None (gray, no label) | Finish setup checklist (first 2 weeks) | Member | Staff tabs, coach tools |
| Uncleared | Member · Grunions | Sport they tried to say Going to = Not cleared (red); every other sport None (gray); 0 practices | Compliance lists what's missing (insurance number, waiver); first Going asks for insurance | Member | Cleared sports list |
| Trial | Member · Grunions | Trial sport Attention "Trial · expires in N days"; other sports None (gray) | Trial reminder; after it ends, first Going asks for insurance | Member | Cleared until dates |
| Expired | Member · Grunions | Expired sport Not cleared (red, Going blocked) with Renew; other sports keep their own status | Compliance shows expired item + Renew | Member | Valid-until dates |
| Cleared member | Member · Grunions | Cleared · <date> | What you owe only for end-of-period billing | Member | Staff tools |
| Practice coach | Practice coach · Grunions | Cleared | Calendar marks practices they coach; practice plan and notes on those | Member | Check-in, coaches chat, + New event, Manage |
| Coach | Coach · Grunions | Cleared | Calendar marks practices they coach; coaches chat | Staff + Manage | Pricing, People admin |
| Admin lite | Admin lite · Grunions | Cleared | + New event, socials | Staff + Manage | **Pricing, charges, plan approvals** (D-025) |
| Board | Board · Grunions | Cleared | Board chat; charges | Staff + Manage | — |
| Admin | Admin · Grunions | Cleared | Pricing, approvals, people | Staff + Manage | — |
| Owner | Owner · Grunions | Cleared | Everything Admin has + delete club, transfer | Staff + Manage | — |

Answers are only Going · Interested · Pass (`regulars-signups`). Pricing rules are in `regulars-pricing`.

## Done means
- The difference list exists, and every item is applied.
- A screenshot of each changed row has been read against the list.
- The Note describes the differences.
- The hook `.claude/hooks/stop_gate.py` blocks a turn that placed copies on role rows without a later `use_figma` whose description says "role differences" and a screenshot.
