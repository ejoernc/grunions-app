---
name: web-design-guidelines
description: Use to review Regulars UI code (templates, components.py, ui.py, CSS, JS) against general web interface rules (accessibility, focus, forms, motion, touch, safe areas) before calling a screen done, or when Eli asks to review or audit the UI. Review only; Figma, decisions and the Regulars skills win.
---

# Web interface review (review only)

Vercel's Web Interface Guidelines: general rules for accessibility, focus states, forms, animation, typography, content, images, performance, navigation, touch, safe areas, theming and locale. Use them to **find problems in code**, never as design input.

## Regulars rules win

The guidelines are generic. Where they disagree with Regulars, Regulars wins and the finding is dropped:

- **Design comes from Figma and `docs/decisions.md`** (AGENTS.md › sources). A rule that would change how a screen looks or reads (layout, type, color, copy) is not applied on its own: if it points at a real problem, add it to `docs/decisions.md` under Open and tell Eli `NEEDS DECISION`.
- **Copy:** sentence case and verb-first buttons, words from `docs/glossary.json` (`regulars-glossary`). Ignore the guidelines' Title Case and `&` rules.
- **Tokens and components:** fixes use `regulars/foundation.css` tokens and `components.py` (`regulars-design-system`), never new values.
- Flask, Jinja and vanilla JS: skip React-only rules (hydration, `.map()` virtualization) unless the same problem shows up in plain JS.

## How to review

1. Read [references/command.md](references/command.md) (bundled; don't fetch rules from the network).
2. Read the files you changed (or the ones Eli named).
3. Report findings in the `file:line` format the guidelines describe, grouped as **Fix now** (accessibility, focus, forms, touch targets, anything that breaks for a user) and **Needs decision** (anything visual or copy).
4. Pair it with `python3 scripts/check_layout.py <routes>`, which runs axe on the rendered pages at the four sizes; this review covers what a scan can't see.

## Source

From [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) › `skills/web-design-guidelines` v1.1.0 (MIT, per that repository's README), adapted for Regulars. Rules snapshot pinned to vercel-labs/web-interface-guidelines `434b7f91364665f2f733b310ec54809bf8f37937` `command.md`, SHA-256 `d246b026f4f29b5823a9cc857f9edf3d2507002e055e32040cadeaf3b38e0234`. To update: fetch that file at a newer commit, review the diff, and update the commit and hash here.
