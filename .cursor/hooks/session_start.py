#!/usr/bin/env python3
"""sessionStart: put the guidance rule in front of the agent before it does anything."""
from _common import emit, open_decisions, read_input

read_input()
n = open_decisions()
pending = f" There are {n} open decisions waiting on Eli in docs/decisions.md; don't build around them." if n else ""

emit({"additional_context": (
    "REGULARS GUARDRAILS. You build from Eli's guidance, never your own taste. Sources, in order: "
    "(1) what Eli asked in this chat, (2) docs/decisions.md, (3) Figma Regulars 2.0 (X1hA7Tpq3qoRN9fKMPEw3R: "
    "00 Read me decisions, 01 Foundations, 02 Components, the area page, 12-14 Workflows), (4) AGENTS.md and "
    ".cursor/skills, (5) existing components and code. If none of them covers a visual or behavior choice, do not "
    "invent one: use the closest existing pattern, add the question to docs/decisions.md under Open with 1-3 options "
    "and your recommendation, and tell Eli 'NEEDS DECISION'. For any new feature or screen, follow "
    ".cursor/skills/regulars-feature-pipeline. Never touch live data, main, deploy files or the guardrail files."
    + pending
)})
