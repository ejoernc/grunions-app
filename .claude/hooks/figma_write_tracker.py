#!/usr/bin/env python3
"""PostToolUse for mcp__Figma__use_figma.

1. Library writes are recorded in .claude/state/pending-publish.json (Eli must publish before the app file sees them).
2. Strings the script writes are scanned against docs/glossary.json; banned words come back as a warning to fix now.
3. Reminds the agent to keep the row note, the restack and the audit in step with the change.
"""
import datetime as dt
from _lib import LIBRARY, APP, FIGMA_WRITE, banned_hits, emit, load_state, read_input, save_state, string_literals

data = read_input()
ti = data.get("tool_input") or {}
key, code, desc = ti.get("fileKey") or "", ti.get("code") or "", ti.get("description") or ""
if not FIGMA_WRITE.search(code):
    raise SystemExit(0)  # read-only call: nothing to say
notes = []
if key == LIBRARY:
    pending = load_state("pending-publish.json", [])
    pending.append({"at": dt.datetime.now().isoformat(timespec="minutes"), "what": desc[:160]})
    save_state("pending-publish.json", pending[-200:])
    notes.append("Library changed: list it under 'Needs publish' in your report; app screens using it stay old until Eli publishes. "
                 "Then check the app-file screens that use it (docs/system-map.md).")
if key == APP:
    notes.append("App file changed: update the row Note, restack rows, and run the app audit (description containing 'audit') before you finish.")
hits = []
for s in string_literals(code):
    for h in banned_hits(s):
        hits.append('"%s" → use %s (%s)' % h)
if hits:
    notes.append("BANNED WORDS written to Figma: " + "; ".join(sorted(set(hits))[:8]) +
                 ". Fix them now and search both files for other copies (regulars-change-propagation).")
if notes:
    emit("PostToolUse", " ".join(notes))
