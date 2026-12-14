#!/usr/bin/env python3
"""Claude Code PreToolUse hook for Figma tools: say which Regulars file this is and what belongs in it.

Wired in .claude/settings.json for mcp__Figma__ tools. Map: .cursor/skills/regulars-figma-files/SKILL.md.
Adding a page to the library asks Eli first, because the library holds components, never screens or features.
"""
import json
import sys

LIBRARY = "UawfbpdpVhsGuLY9yUlVsg"
APP = "1EEHL6aiLXSrCofvBryMqm"  # Regulars · Main (merged Dec 13, 2026); the old Regulars · App is 0SoNyF1LIJdCmYOVA58T2N
OLD = "X1hA7Tpq3qoRN9fKMPEw3R"

MAP = (
    "Regulars Figma files (.cursor/skills/regulars-figma-files): "
    "LIBRARY Regulars Design System " + LIBRARY + " = tokens and reusable parts only (foundations, icons, controls, "
    "building blocks, domain components, overlay bones/bodies/recipes, navigation); never screens, flows or feature pages. "
    "APP Regulars · Main " + APP + " = every screen and flow by area page (A1 Event page ... A14 Discover & networks, "
    "Refusals, Email, W1-W3 web pages) with one row per role; built only from library instances; never build from a 99 Archive page. "
    "Regulars 2.0 " + OLD + " and the old Regulars · App 0SoNyF1LIJdCmYOVA58T2N are reference only."
)

try:
    data = json.load(sys.stdin)
except Exception:
    data = {}
tool_input = data.get("tool_input") or {}
key = tool_input.get("fileKey") or ""
code = tool_input.get("code") or ""

out = {"hookEventName": "PreToolUse", "additionalContext": MAP}
if key == OLD and data.get("tool_name", "").endswith("use_figma"):
    out["additionalContext"] = MAP + " This call targets Regulars 2.0, which is reference only. Build in the library or the app file."
if key == LIBRARY and "createPage(" in code:
    out["permissionDecision"] = "ask"
    out["permissionDecisionReason"] = (
        "This adds a page to the Regulars Design System library. The library holds components only; "
        "screens, flows and feature pages go in Regulars · Main (" + APP + ")."
    )
print(json.dumps({"hookSpecificOutput": out}))
