#!/usr/bin/env python3
"""Claude Code PostToolUse hook: icons are 16, 20 or 24 (Figma 02 G set, `rg_icon` sm/md/lg) and never larger.

Wired in .claude/settings.json for mcp__Figma__use_figma. Eli, Dec 13, 2026: "Make a skill or hook that you don't
make the icons this large.. too large" (Regulars · Website, 06 — Organization Websites: 40+ px icons in list rows).
It reads the plugin code: a resize/rescale of something icon-like past 24, or an icon size written as a number over
24, gets a warning with the audit to run. A write that touches icons at all gets the one-line rule.
"""
import json
import re
import sys

try:
    data = json.load(sys.stdin)
except Exception:
    data = {}
code = ((data.get("tool_input") or {}).get("code") or "")
if not re.search(r"icon|glyph|Slot/|Leading#", code, re.I):
    sys.exit(0)
big = []
# resize(w, h) / resizeWithoutConstraints(w, h) on a line that mentions an icon
for line in code.splitlines():
    if not re.search(r"icon|glyph", line, re.I):
        continue
    for m in re.finditer(r"resize(?:WithoutConstraints)?\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)", line):
        if max(float(m.group(1)), float(m.group(2))) > 24:
            big.append(line.strip()[:120])
    for m in re.finditer(r"rescale\(\s*(\d+(?:\.\d+)?)", line):
        if float(m.group(1)) > 1:
            big.append(line.strip()[:120])
    for m in re.finditer(r"(?:iconSize|icon_size|ICON|size)\s*[:=]\s*(\d+)", line):
        if int(m.group(1)) > 24:
            big.append(line.strip()[:120])
# A bare Icon swapped into a List row's Leading slot renders at the slot's 48 (Dec 13: the + on "Add a requirement").
if re.search(r'"Leading#[0-9:]+"\s*:\s*[A-Za-z_.]*(plus|icon|search|glyph)', code, re.I) and "ef90ea35" not in code and "Slot/Icon" not in code:
    big.append("Leading slot set to a bare icon: put Slot/Icon (key ef90ea35...) in Leading, then swap its Icon#171:0")
rule = ("Icons are 16, 20 or 24 only (Figma 02 G, rg_icon sm/md/lg). Use the library's size: List row leading icon 20 "
        "in its 32 Slot/Icon, Button 20, Callout 20, Chip 16; 24 only in top bars and the nav. Never scale an icon "
        "instance up to fill space: use the component's slot; a List row's Leading takes Slot/Icon, never a bare Icon (it renders 48). Run ICON_SIZE_AUDIT (regulars-definition-of-done) on the "
        "frames you touched before handing off.")
if big:
    msg = "ICON TOO LARGE (Eli, Dec 13: \"don't make the icons this large\"). Lines: " + " | ".join(big[:4]) + ". " + rule
else:
    msg = rule
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}))
