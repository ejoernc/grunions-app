#!/usr/bin/env python3
"""postToolUse (Write): run the design check on the file just edited and hand findings back to the agent."""
import os

from _common import ROOT, emit, read_input, rel, tool_parts

try:
    data = read_input()
    path, _, _ = tool_parts(data.get("tool_input"))
    p = rel(path)
    import check_design as C
    if not p or p.startswith("..") or not C.is_ui_file(os.path.join(ROOT, p)):
        emit({})
    found = C.check_files([p])
    if not found:
        emit({})
    lines = [f"- {f['severity']}: {f['rule']} {f['value']} x{f['count']}. {f['fix']}".replace("  ", " ") for f in found]
    emit({"additional_context": f"Design check on {p} found new drift from the Regulars system. Fix it now:\n"
          + "\n".join(lines)})
except SystemExit:
    raise
except Exception:
    emit({})
