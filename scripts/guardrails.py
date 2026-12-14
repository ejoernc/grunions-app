"""Guardrail decisions shared by the Cursor hooks (.cursor/hooks) and the Claude Code hooks (.claude/hooks).

One source for every rule: each hook only translates its tool's input and output format. Settings live in
.cursor/hooks/guard_config.json (Eli edits it; agents are blocked from changing it). Stdlib only; the
hooks fail open on a bug here, so a broken rule never blocks real work.
"""
import json
import os
import re
import shutil
import subprocess
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, ".cursor", "hooks", "guard_config.json")

ALLOW, ASK, DENY = "allow", "ask", "deny"


def config():
    try:
        return json.load(open(CONFIG, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def rel(path):
    if not path:
        return ""
    p = path if os.path.isabs(path) else os.path.join(ROOT, path)
    return os.path.relpath(os.path.normpath(p), ROOT).replace(os.sep, "/")


def matches(path, prefixes):
    return any(path == p or (p.endswith("/") and path.startswith(p)) for p in prefixes)


PATH_KEYS = ("file_path", "filePath", "path", "target_file", "targetFile", "file", "filename", "notebook_path")
NEW_KEYS = ("contents", "content", "new_string", "newString", "new_str", "code_edit", "text", "replacement", "new_source")
OLD_KEYS = ("old_string", "oldString", "old_str")


def tool_parts(tool_input):
    """Best-effort: (path, new_text, old_text) from a write/edit tool's input, whatever its shape."""
    if isinstance(tool_input, str):
        try:
            tool_input = json.loads(tool_input)
        except ValueError:
            return "", tool_input, ""
    path, new, old = "", [], []

    def walk(o):
        nonlocal path
        if isinstance(o, dict):
            for k, v in o.items():
                if k in PATH_KEYS and isinstance(v, str) and not path:
                    path = v
                elif k in NEW_KEYS and isinstance(v, str):
                    new.append(v)
                elif k in OLD_KEYS and isinstance(v, str):
                    old.append(v)
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(tool_input or {})
    return path, "\n".join(new), "\n".join(old)


def decide_write(tool, path, new_text, old_text):
    """(decision, message) for an edit, write or delete of `path`."""
    cfg = config()
    p = rel(path)
    if not p or p.startswith(".."):
        return ALLOW, ""
    if matches(p, cfg.get("protected_from_agent_edits", [])):
        return DENY, (f"Blocked: {p} is part of Eli's guardrails. Agents don't change it. "
                      "If a rule is wrong, tell Eli what and why; he edits it.")
    if str(tool).lower().startswith("delete"):
        if matches(p, cfg.get("never_delete", [])):
            return DENY, f"Blocked: {p} is a source of truth and can't be deleted. Propose the change to Eli instead."
        return ALLOW, ""
    if matches(p, cfg.get("deploy_files_need_eli", [])):
        return DENY, f"Blocked: {p} controls the live deploy on Render. Describe the change you need and why; Eli makes it."

    import check_design as C  # scripts/ is on sys.path for every hook
    full = os.path.join(ROOT, p)
    if new_text and C.is_ui_file(full):
        added = C.scan_text(full, new_text)
        if old_text:
            before = C.scan_text(full, old_text)
        elif os.path.isfile(full):  # whole-file write: compare with what's on disk
            before = C.scan_text(full, open(full, encoding="utf-8", errors="replace").read())
        else:
            before = Counter()
        bad = sorted({f"{rule} {k}".strip() for (rule, k), n in added.items()
                      if C.SEVERITY[rule] == "error" and n > before.get((rule, k), 0)})
        if bad:
            rules = sorted({b.split()[0] for b in bad})
            hints = "".join(C.hint(*b.split(" ", 1)) for b in bad if " " in b)
            return DENY, (f"Blocked edit to {p}: {', '.join(bad)}. " + hints + " ".join(C.FIX[r] for r in rules)
                          + " If the design truly needs something new, add it to docs/decisions.md under Open and ask Eli.")
    return ALLOW, ""


def decide_shell(cmd):
    """(decision, message) for a shell command."""
    cfg = config()
    cmd = str(cmd or "")
    for pattern, why in cfg.get("shell_deny", []):
        if re.search(pattern, cmd, re.I):
            return DENY, f"Blocked: {why}"
    # A bare `git push` while on main also pushes main.
    if re.search(r"\bgit\s+push\b", cmd) and not re.search(r"\bgit\s+push\s+\S+\s+\S+", cmd):
        branch = subprocess.run(["git", "-C", ROOT, "branch", "--show-current"], capture_output=True, text=True).stdout.strip()
        if branch in ("main", "master"):
            return DENY, "Blocked: you're on main. Create a branch, push that, and open a pull request for Eli."
    for pattern, why in cfg.get("shell_ask", []):
        if re.search(pattern, cmd, re.I):
            return ASK, why
    return ALLOW, ""


# Ruff's "this will crash" rules only: syntax errors, undefined names, invalid comparisons and misplaced
# statements. Style is not checked here.
PY_RULES = "E9,F63,F7,F82"


def python_errors(path, new_text=""):
    """Ruff errors on the lines this edit added (or the whole file for a new write). [] when ruff is missing."""
    p = rel(path)
    full = os.path.join(ROOT, p)
    if not p.endswith(".py") or not os.path.isfile(full) or not shutil.which("ruff"):
        return []
    r = subprocess.run(["ruff", "check", "--select", PY_RULES, "--output-format", "json", "--no-cache", full],
                       capture_output=True, text=True, cwd=ROOT)
    try:
        found = json.loads(r.stdout or "[]")
    except ValueError:
        return []
    lines = open(full, encoding="utf-8", errors="replace").read().splitlines()
    out = []
    for f in found:
        row = (f.get("location") or {}).get("row") or 0
        text = lines[row - 1].strip() if 0 < row <= len(lines) else ""
        if new_text and text and text not in new_text:
            continue  # existing problem on a line this edit didn't touch
        out.append(f"{p}:{row} {f.get('code')} {f.get('message')}")
    return out


# Phrases that usually mean Eli is correcting something. A false positive only adds a reminder.
CORRECTION = [
    r"\bwhy (is|are|did|does)\b", r"\bthat'?s (wrong|not)\b", r"\bshould (say|be|not)\b", r"\bnot what\b",
    r"\binstead\b", r"\bstill (missing|broken|wrong|not)\b", r"\byou (missed|forgot|didn'?t)\b",
    r"\bfrustrat", r"\bagain\b", r"\bwhat'?s this\b", r"^no\b", r"\bnever\b", r"\bmissing\b",
]


def is_correction(prompt):
    text = (prompt or "").lower()
    return any(re.search(s, text) for s in CORRECTION)


LEARNING_LOOP = ("This may be a correction. In the same turn as the fix: (1) find and fix every copy "
                 "(regulars-change-propagation), (2) put the rule where it'll be read next time (skill, "
                 "docs/glossary.json, docs/system-map.concepts.json or a decision), (3) add a line at the top of "
                 "docs/lessons.md › Lessons (date · what went wrong · rule · where it lives). "
                 "python3 scripts/check_lessons.py checks the line.")
