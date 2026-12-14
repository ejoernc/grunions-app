---
name: regulars-reflect
description: Use when Eli asks to reflect, review what was learned, or tighten the guardrails, and every so often after a run of corrections. Turns repeated lessons into checks and hooks, finds rules that never landed or went stale, and keeps skills, hooks and decisions in one voice.
---

# Reflect: make each correction the last one

The learning loop (`regulars-definition-of-done` › Learning loop) writes one rule per correction. Reflecting is the second half: it asks whether the system would now catch that mistake on its own, and fixes the places where it wouldn't. It never adds design taste; every rule still comes from Eli, a decision or Figma.

## 1. Gather

- `python3 scripts/check_lessons.py`: fix every error first (order, format, a rule with no home).
- The lessons since the last reflect (`git log -p docs/lessons.md`), the Open questions in `docs/decisions.md`, and the PR descriptions and review comments since then (`gh pr list --state merged`, `gh pr view N --comments`) for corrections that never reached the log.

## 2. Group and test each theme

Group the lessons by kind of mistake (layout and CSS, forms and data, Figma file use, words, roles, process). For each group, ask in order:

1. **Did the rule land?** Open the place the lesson names. If the rule isn't there, or it contradicts `AGENTS.md` or a newer decision, fix the skill (one source per rule; the newer decision wins).
2. **Is it still true?** A rule a later decision replaced gets updated where it lives. The lesson line stays as history.
3. **Would the system catch it next time?** Two or more lessons of the same kind means a reminder isn't enough. Write the check that would have caught it:
   - a value or markup pattern → a rule in `scripts/check_design.py` (with a test in `scripts/test_guardrails.py`)
   - a risky command or file → `.cursor/hooks/guard_config.json`
   - a step that gets skipped → the stop hooks (`.claude/hooks/stop_gate.py`, `.cursor/hooks/stop_review.py`)
   - a behavior → an app test
   These files are protected: write the idea under **Hook ideas** in `docs/lessons.md` with the exact check, or build it on a branch only when Eli asked for it.

## 3. Keep the guidance in one voice

- Skill descriptions say when to use them, with current file keys and names (`regulars-figma-files` is the map of Figma files).
- No rule lives in two skills; the second one points at the first.
- `AGENTS.md`, the skills, both session hooks and `docs/guardrails.md` agree on the Figma files, the sources order and the checks.

## 4. Report to Eli

- **Themes:** what kept going wrong, with the lesson dates.
- **Promoted:** each rule moved or fixed, and where it lives now.
- **New checks:** hook ideas or checks built, and what they would have caught.
- **Stale:** rules updated because a decision replaced them.
- **NEEDS DECISION:** anything that needs Eli's call, with options and a recommendation.

End with a Spread to block (`regulars-change-propagation`).
