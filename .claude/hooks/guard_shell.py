#!/usr/bin/env python3
"""PreToolUse (Bash): deny commands that can lose live data or bypass the guardrails; ask Eli for risky ones.

Same rules as the Cursor hook (scripts/guardrails.py › decide_shell; settings in .cursor/hooks/guard_config.json).
"""
from _lib import emit, read_input

try:
    import guardrails as G
    data = read_input()
    decision, msg = G.decide_shell((data.get("tool_input") or {}).get("command", ""))
    if decision == G.DENY:
        emit("PreToolUse", permissionDecision="deny", permissionDecisionReason=msg + " Find another way or ask Eli.")
    elif decision == G.ASK:
        emit("PreToolUse", permissionDecision="ask", permissionDecisionReason="This command needs Eli's OK: " + msg)
except Exception:
    pass
