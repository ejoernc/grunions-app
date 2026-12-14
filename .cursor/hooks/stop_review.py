#!/usr/bin/env python3
"""stop: before the agent finishes, make it report where the change spread, log a correction as a lesson, fix new
drift, and trace every design choice to a source (the same bar as the Claude Code stop gate).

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
    changed = sorted({f for f in (git("diff", "--name-only", "HEAD") + git("ls-files", "--others", "--exclude-standard")).split("\n")
                      if f and not f.startswith(".cursor/hooks/.state")})
    if not changed:
        emit({})
    ui = [f for f in changed if C.is_ui_file(os.path.join(ROOT, f))]
    flag = os.path.join(STATE, "correction")
    correction = os.path.isfile(flag) and "docs/lessons.md" not in changed
    h = hashlib.sha256(str(correction).encode())
    for f in changed:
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

    steps = ["End your reply with a 'Spread to:' block (.cursor/skills/regulars-change-propagation): every place "
             "you updated, what's waiting (publish, review), and the search-after result."]
    if correction:
        steps.append("Eli's message read as a correction: add the lesson at the top of docs/lessons.md › Lessons "
                     "(date · what went wrong · rule · where it lives), put the rule in that place, and run "
                     "python3 scripts/check_lessons.py. If it wasn't a correction, say so in one line.")
    if ui:
        found = C.check_files(ui)
        if found:
            steps.append("Fix these new findings from scripts/check_design.py:\n" + "\n".join(
                f"   - {f['file']}: {f['rule']} {f['value']} x{f['count']}. {f['fix']}" for f in found))
        steps.append(
            "Source check. In your reply to Eli, add a short 'Sources' list: for each visual or behavior choice you "
            "made, name where it came from (Eli's request, a docs/decisions.md entry, a Figma node id, an AGENTS.md or "
            "skill rule, or an existing component). Anything with no source: change it back to the closest established "
            "pattern, add the question to docs/decisions.md under Open with options and your recommendation, and mark "
            "it NEEDS DECISION. Don't ship invented design.")
        steps.append("If a screen changed, say whether you measured it against its Figma frame (AGENTS.md › Matching "
                     "Figma) and ran python3 scripts/check_layout.py on its route, and list remaining differences with reasons.")
    head = "Guardrail review before you finish (changed: " + ", ".join(changed[:12]) + (" …" if len(changed) > 12 else "") + ")."
    emit({"followup_message": head + "\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))})
except SystemExit:
    raise
except Exception:
    emit({})
