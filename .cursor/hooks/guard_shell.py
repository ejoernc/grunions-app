#!/usr/bin/env python3
"""beforeShellExecution: deny commands that can lose live data or bypass the guardrails; ask for risky ones.

Rules: scripts/guardrails.py › decide_shell (settings in guard_config.json).
"""
from _common import emit, read_input

try:
    import guardrails as G
    data = read_input()
    decision, msg = G.decide_shell(data.get("command", ""))
    if decision == G.DENY:
        emit({"permission": "deny", "user_message": msg, "agent_message": msg + " Find another way or ask Eli."})
    if decision == G.ASK:
        emit({"permission": "ask", "user_message": "Check before running: " + msg,
              "agent_message": "This command needs Eli's OK: " + msg})
    emit({"permission": "allow"})
except SystemExit:
    raise
except Exception:
    emit({"permission": "allow"})
