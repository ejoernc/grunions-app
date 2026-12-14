#!/usr/bin/env python3
"""postToolUse (Write): run the design check, the sport-neutral check and ruff's crash-level rules on the file
just edited, and hand findings back to the agent."""
import os

from _common import ROOT, emit, read_input, rel, tool_parts

try:
    data = read_input()
    path, new_text, _ = tool_parts(data.get("tool_input"))
    p = rel(path)
    if not p or p.startswith(".."):
        emit({})
    import check_design as C
    import guardrails as G
    parts = []
    py = G.python_errors(p, new_text)
    if py:
        parts.append(f"Python errors (ruff {G.PY_RULES}) on lines you just wrote. Fix them now:\n- " + "\n- ".join(py[:8]))
    if C.is_ui_file(os.path.join(ROOT, p)):
        found = C.check_files([p])
        if found:
            lines = [f"- {f['severity']}: {f['rule']} {f['value']} x{f['count']}. {f['fix']}".replace("  ", " ") for f in found]
            parts.append(f"Design check on {p} found new drift from the Regulars system. Fix it now:\n" + "\n".join(lines))
        import sport_neutral as SN
        sport = [] if SN.ALLOW_PATHS.search(p) else SN.hits(new_text or "", code=p.endswith((".py", ".js")))
        if sport:
            parts.append(SN.report(sport, p))
    emit({"additional_context": "\n\n".join(parts)} if parts else {})
except SystemExit:
    raise
except Exception:
    emit({})
