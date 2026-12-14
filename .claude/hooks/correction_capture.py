#!/usr/bin/env python3
"""UserPromptSubmit: when Eli corrects something, require the learning loop in the same turn.

Signals live in scripts/guardrails.py (shared with Cursor). stop_gate.py checks the lesson was written.
"""
from _lib import emit, read_input

import guardrails as G

data = read_input()
if G.is_correction(data.get("prompt")):
    emit("UserPromptSubmit", G.LEARNING_LOOP)
