#!/usr/bin/env python3
"""postToolUse (Write): run the design check on the file just edited and hand findings back to the agent."""
import os

from _common import ROOT, emit, read_input, rel, tool_parts

try:
    data = read_input()
    path, new_text, _ = tool_parts(data.get("tool_input"))
    p = rel(path)
    import check_design as C
    if not p or p.startswith("..") or not C.is_ui_file(os.path.join(ROOT, p)):
        emit({})
    found = C.check_files([p])
    import sport_neutral as SN
    sport = [] if SN.ALLOW_PATHS.search(p) else SN.hits(new_text or "", code=p.endswith((".py", ".js")))
    if not found and not sport:
        emit({})
    if not found:
        emit({"additional_context": SN.report(sport, p)})
    lines = [f"- {f['severity']}: {f['rule']} {f['value']} x{f['count']}. {f['fix']}".replace("  ", " ") for f in found]
    emit({"additional_context": f"Design check on {p} found new drift from the Regulars system. Fix it now:\n"
          + "\n".join(lines) + (("\n\n" + SN.report(sport, p)) if sport else "")})
except SystemExit:
    raise
except Exception:
    emit({})
