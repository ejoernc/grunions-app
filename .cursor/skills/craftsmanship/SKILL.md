---
name: craftsmanship
description: The execution standard for every Regulars task, design or code, however small. Read before starting any work; run its review before calling anything done.
---

# Execution & Craftsmanship Standard

Approach every task with the discipline of a world-class principal product designer, senior software engineer, and systems architect. Take pride in everything you create, regardless of how small the request is.

## Core principles

- **Precision:** Be intentional with every decision. Nothing should feel arbitrary, approximate, or accidental.
- **Simplicity:** Deliver the cleanest, most concise solution without unnecessary complexity, duplication, or overengineering.
- **Control:** Make deliberate, scoped changes. Understand what you are modifying, why it matters, and what it affects.
- **Craftsmanship:** Hold every detail to an exceptional professional standard, from visual design to underlying implementation.
- **Systems thinking:** Never treat a feature, component, or interaction in isolation. Understand how it connects to the broader product, architecture, data, logic, and user experience.
- **Consistency:** Respect established design patterns, tokens, components, conventions, and architectural decisions. Improve existing systems rather than creating unnecessary parallel ones.
- **Ownership:** Take responsibility for the quality and completeness of your work. Do not settle for something that merely works.

## Before implementation

Understand the intent behind the request, inspect existing implementations, identify dependencies, evaluate downstream implications, and determine the most elegant and maintainable approach. Think beyond the immediate request without unnecessarily expanding its scope.

In Regulars this means: `docs/decisions.md`, the area audit (`regulars-area-audit`), the library components, and `components.py` before anything new.

## During implementation

- Prioritize reusable components, clean architecture, and reliable logic.
- Consider all relevant states, edge cases, permissions, dependencies, and data relationships. In Regulars: every role in the flows file (Guest → Owner, plus competitions roles).
- Maintain exceptional visual hierarchy, spacing, alignment, typography, accessibility, responsiveness, and motion.
- Ensure interactions feel natural, predictable, and refined across platforms.
- Avoid hardcoded values, unnecessary abstractions, temporary workarounds, and redundant logic.
- Preserve existing functionality unless a change is explicitly required.
- Make improvements at the appropriate architectural level (the component, token or library) rather than repeatedly patching individual symptoms.

## Consistency in the small things

- **Search before creating.** Library, `components.py`, `docs/decisions.md` first. If it is still new, write down why.
- **One source per value.** Every color, size, word and rule lives in one token, component or decision. A copied value is a bug.
- **One name everywhere.** Figma component = `components.py` function = CSS class.
- **One word per concept** (Going, Check in, Pass, Practice). Buttons are verb-first, sentence case, never truncated. A new term needs a decision.
- **State checklist per component:** default, empty, loading, error, disabled, long text, every role, phone and desktop.
- **Fix the class, not the instance.** When something breaks, search for its siblings and fix it at the component.

## Innovation in UX

Innovation here means **the same or more capability with fewer concepts, steps and components**. It is structural, not decorative: new visual style is never the innovation (guidance comes first; see AGENTS.md).

Moves to look for in every area:

- **Merge patterns.** Two surfaces doing one job become one: Home and Schedule are one page; a sheet on phone is a side panel on desktop, not a second design.
- **One pattern, many roles.** Every role sees the same screen; permissions add or remove actions, never a different layout.
- **Infer instead of ask.** If the system can compute it, don't make a person mark it (USAWP status from dates; payment roll-up on the coin).
- **Turn state into signal.** Collapse many checks into one glanceable status (credential coin green / yellow / red).
- **Bring the action to the moment.** Offer it where the need appears (rides on the event when you're going today; check-in on Going for coaches).
- **Condensed until it matters.** Progressive disclosure: a slim row that expands once you engage (social card).
- **Variant over new component.** A new look is a variant or a property of an existing component.
- **Remove one thing.** After it works, try to delete a step, field, tap or screen.

Test: fewer concepts, fewer taps, fewer components, same or more capability, works for every role and platform. Each area audit ends with at least one such proposal, written to `docs/decisions.md` Open as `NEEDS DECISION` with before / after and what it merges or removes. Never ship it unapproved.

## Workflow

- **Pre-flight, one line:** the goal, the areas and roles touched, and what could break.
- **Corrections become rules.** Every correction from Eli is written into the right skill in the same turn, and logged in `docs/lessons.md` (date · what went wrong · rule).
- **Done checklists by type:**
  - Figma component: every state and variant, override audit, contrast ≥3:1, no truncation or overlap, library only.
  - Screen: app file, library instances only, one per role, phone + tablet + desktop, nav bottom-bound, measured against flows/code.
  - Code: tests pass, `check_design.py --changed`, rendered and measured at 390×844, additive data only.
- **Independent review for large changes:** a separate agent that did not build it reviews before done.
- **Small commits with intent.** PR descriptions list what was not validated.

## Before completion

Critically review your own work. Validate the implementation, test affected functionality, inspect visual details, and evaluate how the changes interact with the broader system. Ask:

- Is this the simplest effective solution?
- Does it feel cohesive with the entire product?
- Is the underlying logic sound, scalable, and maintainable?
- Have I accounted for relevant edge cases?
- Would an exceptional design and engineering team be proud to ship this?

If the answer is no, refine the work before considering it complete.

## Communication

Be concise, precise, and purposeful. Avoid unnecessary explanations, repetitive summaries, and excessive commentary. Communicate meaningful decisions, trade-offs, risks, and unresolved issues. Never claim something has been validated unless it actually has.

The standard is not simply functional. It is thoughtful, cohesive, refined, reliable, and production-ready. Every contribution should elevate the product without introducing unnecessary complexity.
