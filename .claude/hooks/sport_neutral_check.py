#!/usr/bin/env python3
"""PostToolUse (Figma writes, Edit/Write/MultiEdit): flag water-sports wording in default copy.

Regulars is for every adult sport and recreation group (Eli, Dec 13 2026). Never blocks; hands the hits back so the
agent fixes them in the same turn. Rules: .cursor/skills/regulars-all-sports/SKILL.md; checker: scripts/sport_neutral.py.
"""
import sys

from _lib import ROOT, UI_FILES, emit, read_input

sys.path.insert(0, str(ROOT / "scripts"))
import sport_neutral as SN  # noqa: E402

data = read_input()
tool = data.get("tool_name") or ""
ti = data.get("tool_input") or {}
if tool.startswith("mcp__") and "use_figma" in tool:
    found = SN.hits(ti.get("code") or "", code=True)
    where = "this Figma write"
else:
    path = (ti.get("file_path") or "").replace("\\", "/")
    if not path or SN.ALLOW_PATHS.search(path) or not (UI_FILES.search(path) or path.endswith(".md")):
        sys.exit(0)
    new = ti.get("new_string") or ti.get("content") or ""
    for e in ti.get("edits") or []:
        new += "\n" + (e.get("new_string") or "")
    found = SN.hits(new, code=path.endswith((".py", ".js")))
    where = path.split("/")[-1]
if found:
    emit("PostToolUse", SN.report(found, where))
