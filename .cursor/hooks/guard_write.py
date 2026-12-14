#!/usr/bin/env python3
"""preToolUse (Write|Delete): block edits that break an explicit rule. Rules: scripts/guardrails.py › decide_write."""
from _common import emit, read_input

try:
    import guardrails as G
    data = read_input()
    path, new_text, old_text = G.tool_parts(data.get("tool_input"))
    decision, msg = G.decide_write(str(data.get("tool_name", "")), path, new_text, old_text)
    if decision == G.DENY:
        emit({"permission": "deny", "user_message": msg, "agent_message": msg})
    emit({"permission": "allow"})
except SystemExit:
    raise
except Exception:  # a bug in a hook must never block real work
    emit({"permission": "allow"})
