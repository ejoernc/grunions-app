#!/usr/bin/env python3
"""sessionStart: put the guidance rule, the Figma files, the system map and the newest lessons in front of the
agent before it does anything (same content as the Claude Code session hook)."""
import os

from _common import ROOT, emit, open_decisions, read_input

read_input()
n = open_decisions()
pending = f" There are {n} open decisions waiting on Eli in docs/decisions.md; don't build around them." if n else ""
try:
    lessons = open(os.path.join(ROOT, "docs", "lessons.md"), encoding="utf-8").read().splitlines()
    top = [line[2:] for line in lessons if line.startswith("- 20")][:5]
except OSError:
    top = []

emit({"additional_context": (
    "REGULARS GUARDRAILS. You build from Eli's guidance, never your own taste. Sources, in order: "
    "(1) what Eli asked in this chat, (2) docs/decisions.md, (3) Figma: Regulars · Main (1EEHL6aiLXSrCofvBryMqm: "
    "screens and flows by area page and role row) built from the Regulars Design System library "
    "(UawfbpdpVhsGuLY9yUlVsg: components only); the files merged into Main and Regulars 2.0 are reference only "
    "(.cursor/skills/regulars-figma-files), (4) AGENTS.md and .cursor/skills, (5) existing components and code. "
    "If none of them covers a visual or behavior choice, do not invent one: use the closest existing pattern, add "
    "the question to docs/decisions.md under Open with 1-3 options and your recommendation, and tell Eli "
    "'NEEDS DECISION'. Before any change, find the concept in docs/system-map.md and spread the change to every "
    "place (.cursor/skills/regulars-change-propagation); end with a 'Spread to:' block. For any new feature or "
    "screen, follow .cursor/skills/regulars-feature-pipeline. Never touch live data, main, deploy files or the "
    "guardrail files."
    + pending
    + (" Newest lessons (docs/lessons.md): " + " | ".join(top) if top else "")
)})
