#!/usr/bin/env python3
"""PostToolUse on use_figma: placing instances on app role rows needs that role's differences applied.

A linked copy that only swaps the nav bar is wrong (Dec 6, 2026: Uncleared showed "Cleared sports").
Adds context pointing at .cursor/skills/regulars-role-rows; never blocks (stop_gate.py enforces).
"""
import json
import re
from _lib import APP, read_input

data = read_input()
inp = data.get("tool_input") or {}
code = inp.get("code") or ""
if inp.get("fileKey") == APP and "createInstance" in code and re.search(r"Pending|Uncleared|Trial|Expired|Practice coach|Coach|Board|Admin|Owner|Linked copies", code):
    msg = ("You placed screens on role rows. A copy is only right once that role's differences are applied "
           "(.cursor/skills/regulars-role-rows): write the difference list per row (identity line, clearance, badges, "
           "banners, buttons, nav, what they can't see), apply it as overrides or hidden slots, check the source is true "
           "for its own role, then screenshot each row and read every line against the list. Run that pass as a "
           "use_figma whose description says 'role differences'.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}))
