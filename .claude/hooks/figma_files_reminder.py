#!/usr/bin/env python3
"""Claude Code PreToolUse hook for Figma tools: say which Regulars file this is and what belongs in it.

Wired in .claude/settings.json for mcp__Figma__ tools. Map: .cursor/skills/regulars-figma-files/SKILL.md.
Adding a page to the library asks Eli first, because the library holds components, never screens or features.
Writing to a source file that was merged into Regulars · Main asks too: those files are reference only.
"""
import json
import sys

from _lib import FIGMA_MAP, FIGMA_WRITE, LIBRARY, MAIN, OLD, SOURCES

try:
    data = json.load(sys.stdin)
except Exception:
    data = {}
tool_input = data.get("tool_input") or {}
key = tool_input.get("fileKey") or ""
code = tool_input.get("code") or ""
writes = data.get("tool_name", "").endswith("use_figma") and FIGMA_WRITE.search(code)

out = {"hookEventName": "PreToolUse", "additionalContext": FIGMA_MAP}
if key == OLD and data.get("tool_name", "").endswith("use_figma"):
    out["additionalContext"] = FIGMA_MAP + " This call targets Regulars 2.0, which is reference only. Build in the library or Regulars · Main."
if key in SOURCES and writes:
    out["permissionDecision"] = "ask"
    out["permissionDecisionReason"] = (
        "This writes to " + SOURCES[key] + ", a source file merged into Regulars · Main (" + MAIN + ") on Dec 13, 2026. "
        "Sources are reference only: build screens and flows in Regulars · Main."
    )
if key == LIBRARY and "createPage(" in code:
    out["permissionDecision"] = "ask"
    out["permissionDecisionReason"] = (
        "This adds a page to the Regulars Design System library. The library holds components only; "
        "screens, flows and feature pages go in Regulars · Main (" + MAIN + ")."
    )
print(json.dumps({"hookSpecificOutput": out}))
