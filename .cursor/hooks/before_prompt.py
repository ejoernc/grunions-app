#!/usr/bin/env python3
"""beforeSubmitPrompt: notice when Eli's message reads as a correction, so stop_review.py can ask for the lesson.

Cursor can't add context at this point (only allow or block), so it records a flag in .state/ and never blocks.
Signals: scripts/guardrails.py › is_correction (shared with the Claude Code hook).
"""
import os

from _common import STATE, emit, read_input

try:
    import guardrails as G
    data = read_input()
    flag = os.path.join(STATE, "correction")
    if G.is_correction(data.get("prompt")):
        os.makedirs(STATE, exist_ok=True)
        open(flag, "w", encoding="utf-8").write((data.get("prompt") or "")[:300])
    elif os.path.isfile(flag):
        os.remove(flag)
except Exception:
    pass
emit({"continue": True})
