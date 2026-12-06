---
name: regulars-glossary
description: Use when writing any words people see in Regulars (Figma text, templates, toasts, emails, notifications) and whenever Eli corrects wording. The approved words and the banned ones live in docs/glossary.json, which hooks scan.
---

# Glossary

`docs/glossary.json` is the single list of words Regulars shows people.

- `approved`: the word and what it means, with the decision behind it. One word per concept: if two words could name the same thing, only one is approved.
- `banned`: a regex `pattern`, the word to `use` instead, a `scope` (`ui` = anything a person sees; `all` = also code comments and docs), and `why` (usually a decision ID).

## Use it

1. Before writing UI text, check `approved` for the concept. Copy the exact word and casing (buttons are verb-first, sentence case).
2. Old code and old screens are not a source for words. If they use something not in `approved`, flag it and use the approved word.
3. The hooks scan every Figma write and every edit to UI files against `banned` and warn you in the same turn. A warning means: fix it now and search for other places (`regulars-change-propagation`).

## When Eli corrects a word

In the same turn:
1. Add the wrong word to `banned` with `use` and `why`.
2. Add or update the right word in `approved`.
3. Search both Figma files, the code and the emails for the wrong word and fix every hit.
4. Add a line to `docs/lessons.md`.

## Scope notes

- Skills, decisions, specs and `docs/lessons.md` quote banned words on purpose; hooks skip them.
- Data values (e.g. `rsvps.going`, `state = 'notgoing'`) aren't UI text; keep them as they are and translate at the edge.
