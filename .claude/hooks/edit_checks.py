#!/usr/bin/env python3
"""PostToolUse for Edit / Write / MultiEdit.

- UI files: scan the new text for banned words (docs/glossary.json) and warn.
- docs/decisions.md: remind to spread the decision (Figma, roles matrix, spec, skills, glossary, system map).
- docs/system-map.concepts.json: remind to regenerate docs/system-map.md.
- Any app code edit: remind that tests, check_design and the map check are part of done.
- Python: ruff's crash-level rules on the lines just written (scripts/guardrails.py › python_errors).
- UI code: remind to run scripts/check_layout.py (four sizes, overflow, accessibility).
"""
from _lib import UI_FILES, banned_hits, emit, read_input

data = read_input()
ti = data.get("tool_input") or {}
path = (ti.get("file_path") or "").replace("\\", "/")
new = ti.get("new_string") or ti.get("content") or ""
for e in ti.get("edits") or []:
    new += "\n" + (e.get("new_string") or "")
notes = []
if UI_FILES.search(path):
    hits = banned_hits(new)
    if hits:
        notes.append("BANNED WORDS in %s: %s. Use the approved words (docs/glossary.json) and search for other copies." % (
            path.split("/")[-1], "; ".join('"%s" → %s (%s)' % h for h in hits[:8])))
if path.endswith("docs/decisions.md"):
    notes.append("Decision changed: spread it (regulars-change-propagation): the Figma screens and row notes it affects, the roles matrix "
                 "(app 01) if access changed, the spec, the skills that quote it, docs/glossary.json if words changed, and docs/system-map.concepts.json.")
if path.endswith("docs/system-map.concepts.json"):
    notes.append("Map source changed: run python3 scripts/build_system_map.py.")
if path.endswith(".py"):
    try:
        import guardrails as G
        errs = G.python_errors(path, new)
    except Exception:
        errs = []
    if errs:
        notes.append("PYTHON ERRORS (ruff %s) on lines you just wrote; fix them now: %s." % (G.PY_RULES, "; ".join(errs[:8])))
if path.endswith(".py") and "/.claude/" not in path and "/scripts/" not in path:
    notes.append("Code changed: done needs the affected tests run, python3 scripts/check_design.py --changed, and python3 scripts/build_system_map.py --check.")
if UI_FILES.search(path) or path.endswith(".css"):
    notes.append("UI changed: run python3 scripts/check_layout.py on the routes it affects (four sizes, overflow and accessibility).")
if notes:
    emit("PostToolUse", " ".join(notes))
