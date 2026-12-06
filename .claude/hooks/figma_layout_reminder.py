#!/usr/bin/env python3
"""Claude Code PostToolUse hook: after any Figma write, re-inject the file layout rules.

Wired in .claude/settings.json for mcp__Figma__use_figma. It never blocks; it adds context so the
agent keeps the Regulars Figma file tidy (see .cursor/skills/regulars-figma/layout.md).
"""
import json
import sys

try:
    data = json.load(sys.stdin)
except Exception:
    data = {}
code = ((data.get("tool_input") or {}).get("code") or "")
writes = any(k in code for k in ("create", "appendChild", "insertChild", "combineAsVariants", ".x =", ".y =", "remove()", "resize("))
if writes:
    msg = (
        "Regulars Figma layout rules (.cursor/skills/regulars-figma/layout.md): black canvas; one 'Page · <name>' "
        "auto-layout frame per page; every component/doc/demo inside a titled Section's Content row (gap 80, no hand "
        "positioning, no overlaps); search all pages before creating a component (no duplicates); icons are one vector, "
        "one color = their label's color; tokens only. Before handing off, run the layout audit in layout.md and the "
        "color/style audit, and report anything left. Check against the component: never restyle an instance "
        "(fills, strokes, dash, radius, text style, spacing); a new look is a variant on the main. Run the override "
        "audit in regulars-figma/SKILL.md and compare each screen element with its component before handing off. "
        "If a pattern exists in a core component (e.g. stacks = Credential Sport stack), copy that spec; never fork it."
    )
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}))
