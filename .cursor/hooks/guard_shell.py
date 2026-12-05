#!/usr/bin/env python3
"""beforeShellExecution: deny commands that can lose live data or bypass the guardrails; ask for risky ones."""
import re
import subprocess

from _common import ROOT, config, emit, read_input

try:
    data = read_input()
    cmd = str(data.get("command", ""))
    cfg = config()
    for pattern, why in cfg.get("shell_deny", []):
        if re.search(pattern, cmd, re.I):
            msg = f"Blocked: {why}"
            emit({"permission": "deny", "user_message": msg, "agent_message": msg + " Find another way or ask Eli."})
    # A bare `git push` while on main also pushes main.
    if re.search(r"\bgit\s+push\b", cmd) and not re.search(r"\bgit\s+push\s+\S+\s+\S+", cmd):
        branch = subprocess.run(["git", "-C", ROOT, "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
        if branch in ("main", "master"):
            msg = "Blocked: you're on main. Create a branch, push that, and open a pull request for Eli."
            emit({"permission": "deny", "user_message": msg, "agent_message": msg})
    for pattern, why in cfg.get("shell_ask", []):
        if re.search(pattern, cmd, re.I):
            emit({"permission": "ask", "user_message": f"Check before running: {why}",
                  "agent_message": f"This command needs Eli's OK: {why}"})
    emit({"permission": "allow"})
except SystemExit:
    raise
except Exception:
    emit({"permission": "allow"})
