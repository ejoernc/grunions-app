#!/usr/bin/env python3
"""stop: before the agent finishes, make it fix new drift and trace every design choice to a source.

Runs once per distinct set of changes (fingerprinted), so it can't loop.
"""
import hashlib
import os
import subprocess

from _common import ROOT, STATE, emit, read_input

try:
    data = read_input()
    if data.get("status") != "completed" or int(data.get("loop_count") or 0) > 0:
        emit({})
    import check_design as C

    def git(*a):
        return subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True).stdout

    # Only what's uncommitted right now: the work of this session, not the whole branch.
    files = sorted({f for f in (git("diff", "--name-only", "HEAD") + git("ls-files", "--others", "--exclude-standard")).split("\n")
                    if f and C.is_ui_file(os.path.join(ROOT, f))})
    if not files:
        emit({})
    h = hashlib.sha256()
    for f in files:
        full = os.path.join(ROOT, f)
        h.update(f.encode())
        if os.path.isfile(full):
            h.update(open(full, "rb").read())
    fp = h.hexdigest()
    os.makedirs(STATE, exist_ok=True)
    mark = os.path.join(STATE, "last_review")
    if os.path.isfile(mark) and open(mark).read().strip() == fp:
        emit({})
    open(mark, "w").write(fp)

    found = C.check_files(files)
    parts = ["Guardrail review before you finish (UI files changed: " + ", ".join(files) + ")."]
    if found:
        parts.append("1. Fix these new findings from scripts/check_design.py:\n" + "\n".join(
            f"   - {f['file']}: {f['rule']} {f['value']} x{f['count']}. {f['fix']}" for f in found))
    parts.append(
        f"{2 if found else 1}. Source check. In your reply to Eli, add a short 'Sources' list: for each visual or "
        "behavior choice you made, name where it came from (Eli's request, a docs/decisions.md entry, a Figma node id, "
        "an AGENTS.md or skill rule, or an existing component). Anything with no source: change it back to the closest "
        "established pattern, add the question to docs/decisions.md under Open with options and your recommendation, "
        "and mark it NEEDS DECISION. Don't ship invented design.")
    parts.append(f"{3 if found else 2}. If a screen changed, say whether you measured it against its Figma frame "
                 "(AGENTS.md › Matching Figma) and list remaining differences with reasons.")
    emit({"followup_message": "\n".join(parts)})
except SystemExit:
    raise
except Exception:
    emit({})
