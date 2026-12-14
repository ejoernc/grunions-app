#!/usr/bin/env python3
"""PreToolUse (Edit / Write / MultiEdit / NotebookEdit): block edits that break an explicit rule.

Same rules as the Cursor hook (scripts/guardrails.py › decide_write): guardrail and deploy files, deleting core
files, and new raw colors or off-scale sizes in UI code. Fails open on its own bugs.
"""
from _lib import emit, read_input

try:
    import guardrails as G
    data = read_input()
    path, new_text, old_text = G.tool_parts(data.get("tool_input"))
    decision, msg = G.decide_write(str(data.get("tool_name", "")), path, new_text, old_text)
    if decision == G.DENY:
        emit("PreToolUse", permissionDecision="deny", permissionDecisionReason=msg)
except Exception:
    pass
