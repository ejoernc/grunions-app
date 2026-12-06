# Lessons

Every correction from Eli, with the rule it became. Newest first. Format: date · what went wrong · rule (and where it lives).

- 2026-12-06 · Schedule audit missed the Drive card and trusted old captures for a drawer peek the code no longer has · Read the template top to bottom in render order, not just grep for names; when a capture and the code disagree, the code wins (regulars-area-audit).

- 2026-12-06 · Swapped button icons kept their own color (14 instances), Event card used overrides on tone and lineup was aqua · Icon check after swaps; on-tone variants; event color from EVENT_TONE (regulars-figma Pitfalls).

- 2026-12-06 · Screens were built inside the library file · Library = components only; screens live in Regulars · App and use library instances, one per role (regulars-figma "Two files").
- 2026-12-06 · Chat missed uploads and polls (built from captures only) · Audit code first, then captures, then 2.0 (regulars-area-audit).
- 2026-12-06 · Avatar stacks restyled locally · Core component spec everywhere; a new look is a variant (regulars-figma "Check against the component").
- 2026-12-06 · Callout icon colors mismatched · Icon color = label color in every variant; contrast scan (regulars-figma).
- 2026-12-06 · Nav floated after content grew · Pinned nav is bottom-bound with constraints (layout.md).
