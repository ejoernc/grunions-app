#!/usr/bin/env python3
"""preToolUse (Write|Delete): block edits that break an explicit rule. Deterministic checks only."""
import os
from collections import Counter

from _common import ROOT, config, emit, matches, read_input, rel, tool_parts

ALLOW = {"permission": "allow"}


def deny(msg):
    emit({"permission": "deny", "user_message": msg, "agent_message": msg})


try:
    data = read_input()
    cfg = config()
    tool = str(data.get("tool_name", ""))
    path, new_text, old_text = tool_parts(data.get("tool_input"))
    p = rel(path)
    if not p or p.startswith(".."):
        emit(ALLOW)

    if matches(p, cfg.get("protected_from_agent_edits", [])):
        deny(f"Blocked: {p} is part of Eli's guardrails. Agents don't change it. "
             "If a rule is wrong, tell Eli what and why; he edits it.")

    if tool.lower().startswith("delete"):
        if matches(p, cfg.get("never_delete", [])):
            deny(f"Blocked: {p} is a source of truth and can't be deleted. Propose the change to Eli instead.")
        emit(ALLOW)

    if matches(p, cfg.get("deploy_files_need_eli", [])):
        deny(f"Blocked: {p} controls the live deploy on Render. Describe the change you need and why; Eli makes it.")

    import check_design as C  # noqa: E402  (scripts/ is on sys.path via _common)
    full = os.path.join(ROOT, p)
    if new_text and C.is_ui_file(full):
        added = C.scan_text(full, new_text)
        if old_text:
            before = C.scan_text(full, old_text)
        elif os.path.isfile(full):  # whole-file write: compare with what's on disk
            before = C.scan_text(full, open(full, encoding="utf-8", errors="replace").read())
        else:
            before = Counter()
        bad = []
        for (rule, k), n in added.items():
            if C.SEVERITY[rule] == "error" and n > before.get((rule, k), 0):
                bad.append(f"{rule} {k}".strip())
        if bad:
            rules = sorted({b.split()[0] for b in bad})
            deny(f"Blocked edit to {p}: {', '.join(sorted(set(bad)))}. "
                 + " ".join(C.FIX[r] for r in rules)
                 + " If the design truly needs something new, add it to docs/decisions.md under Open and ask Eli.")
    emit(ALLOW)
except SystemExit:
    raise
except Exception:  # a bug in this hook must never block real work
    emit(ALLOW)
