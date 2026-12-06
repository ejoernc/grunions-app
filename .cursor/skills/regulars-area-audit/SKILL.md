---
name: regulars-area-audit
description: Use before designing or rebuilding any Regulars area or screen (chat, schedule, lineup, manage…) in Figma or code. Builds a complete feature inventory from the live code, the flows captures and the 2.0 components, so nothing the live app does gets dropped.
---

# Area audit — inventory every feature before building

## Why this exists
A5 · Chat was rebuilt from the flows screenshots alone and missed the **+ attach sheet (photo / poll)**, **photo messages**, **poll cards, the sticky poll bar, New poll, the poll page and the Polls list** — even though `components.py` has `poll_card` and `poll_bar` and `ui.py` has `attachSheet` and `T["poll_new"]`. The captures only show each screen's resting ("-ready") state; anything behind a button, a long-press or a second state is invisible there. **The code is the source of truth for what exists; captures show how it looks today; the 2.0 file shows intent.**

## Step 1 — Inventory from all three sources (before any Figma call)

1. **Code (required, first):**
   - Routes: `grep -n "@app.route" app.py` for the area's paths (e.g. `/chat`, `/polls`, `/practices`). List every GET page and every POST action.
   - Templates: `grep -n 'T\["' ui.py` for the area's templates; read each one's visible text (`>text<`) and its `rg_*` component calls.
   - Dialogs: every `<dialog id=…>` the area's templates include, and every `data-open` / `showModal` / `grunionsOpenSheet` that opens one.
   - Buttons and states in JS: each `id=` button's handler (what it opens, what it posts, what state it toggles — e.g. the composer's + becomes Send when there's text).
   - Components: every `components.py` function the area calls, plus any whose name matches the area (`poll_*`, `chat_*`, `ride_*`).
   - Feature flags / roles: `if staff`, `is_admin`, `polls_enabled(ch)`, `chat_locked`… → these are states/variants.
2. **Flows captures** (`za2gIOHLfOZyYCWqp6rc4Z`): every `role/area/NN-state` frame for the area (see `docs/flows-map.md`), all roles.
3. **2.0 components** (page 23 · App components) and the 2.0 workflow steps that touch the area.

## Step 2 — Write the checklist
Add a section to `docs/flows-map.md` (or the area's own doc) titled `Inventory · <area>` with one row per feature:

| Feature | Where it lives (route / template / dialog / function) | Who sees it | States | v3 component / recipe | Built? |

Every **entry point** gets a row (each button, +, ⋯, long-press, swipe, link), and so does **what it opens** and **each state it can be in** (empty, typing, attached, answered, closed, error, locked, forbidden). If you can't say what a button opens, read its handler before moving on.

## Step 3 — Build from the checklist
Build components first (bones → components → recipes), then screens. A screen page shows each state that changes what the person sees. Re-use existing components; follow the core spec (see regulars-figma).

## Step 4 — Verify against the checklist
Before reporting, tick every row. Anything not built gets listed in the reply as "still missing" with its code location. Never report an area as built while a row is open; say "phone built, N features missing".

## Quick commands
```bash
# routes for an area
grep -n '@app.route("/chat\|@app.route("/polls' app.py
# templates and their visible text
python3 - <<'EOF'
import re; s=open('ui.py').read()
for m in re.finditer(r'T\["(chat[^"]*|poll[^"]*)"\] = """(.*?)"""', s, re.S):
    print(m.group(1), '|', ' | '.join(t.strip() for t in re.findall(r'>([^<>{}]{2,80})<', m.group(2)))[:400])
EOF
# dialogs and what opens them
grep -on '<dialog[^>]*id=[a-zA-Z]*' ui.py | sort -u
grep -on "data-open=[a-zA-Z]*\|getElementById('[a-zA-Z]*')\.showModal" ui.py | sort -u
```

## Two rules learned on Schedule

- Read the area's template top to bottom in render order and list every block it can render, including macros it calls. Grepping for names you already expect misses things (the Drive card was missed this way).
- When a flows capture and the code disagree, the code wins and the capture is stale (the drawer "peek" capture vs `metrics()` where peek = half).
