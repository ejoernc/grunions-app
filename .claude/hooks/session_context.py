#!/usr/bin/env python3
"""SessionStart: put the map of the product in front of the agent before it does anything.

Adds: the two Figma files and what goes where, the system map and the change rules, open decisions,
library changes that still need Eli to publish, and the newest lessons.
"""
import re
from _lib import ROOT, LIBRARY, MAIN, emit, load_state, read_input

read_input()
parts = [
    "REGULARS. Before any change: read docs/system-map.md for the concept, follow .cursor/skills/regulars-change-propagation "
    "(find every place in the library, the app file, code, emails and docs; change all; end with a 'Spread to:' block) and "
    ".cursor/skills/regulars-definition-of-done (proof after the last write; never claim a check you didn't run).",
    "Figma: library %s = components only; Regulars · Main %s = screens and flows by area page and role row "
    "(the files merged into it, like Regulars · App, are reference only). "
    "Library changes reach the app only after Eli publishes." % (LIBRARY, MAIN),
    "Words: docs/glossary.json (approved and banned). Answers are only Going · Interested · Pass.",
]
try:
    dec = (ROOT / "docs" / "decisions.md").read_text(encoding="utf-8")
    open_part = dec.split("## Open", 1)[1].split("\n## ", 1)[0]
    qs = re.findall(r"^### (Q-\d+ · [^\n]+)", open_part, re.M)
    if qs:
        parts.append("Open decisions (don't build around them): " + "; ".join(qs) + ".")
except Exception:
    pass
pending = load_state("pending-publish.json", [])
if pending:
    parts.append("Library changes waiting for Eli to publish: " + "; ".join(p.get("what", "") for p in pending[-12:]) + ".")
try:
    lessons = (ROOT / "docs" / "lessons.md").read_text(encoding="utf-8")
    top = [l[2:] for l in lessons.splitlines() if l.startswith("- 20")][:5]
    if top:
        parts.append("Newest lessons: " + " | ".join(top))
except Exception:
    pass
emit("SessionStart", "\n".join(parts))
