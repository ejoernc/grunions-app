"""Shared helpers for the Regulars Cursor hooks. Stdlib only; every hook fails open on its own bugs."""
import json
import os
import re
import sys

HOOKS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HOOKS))
STATE = os.path.join(HOOKS, ".state")
sys.path.insert(0, os.path.join(ROOT, "scripts"))


def read_input():
    try:
        return json.load(sys.stdin)
    except ValueError:
        return {}


def emit(obj):
    sys.stdout.write(json.dumps(obj))
    sys.stdout.flush()
    sys.exit(0)


def config():
    try:
        return json.load(open(os.path.join(HOOKS, "guard_config.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def rel(path):
    if not path:
        return ""
    p = path if os.path.isabs(path) else os.path.join(ROOT, path)
    return os.path.relpath(os.path.normpath(p), ROOT).replace(os.sep, "/")


def matches(path, prefixes):
    return any(path == p or (p.endswith("/") and path.startswith(p)) for p in prefixes)


PATH_KEYS = ("file_path", "filePath", "path", "target_file", "targetFile", "file", "filename")
NEW_KEYS = ("contents", "content", "new_string", "newString", "new_str", "code_edit", "text", "replacement")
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


def open_decisions():
    """Count items under '## Open' in docs/decisions.md."""
    try:
        text = open(os.path.join(ROOT, "docs", "decisions.md"), encoding="utf-8").read()
    except OSError:
        return 0
    m = re.search(r"^## Open.*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return len(re.findall(r"^### ", m.group(1), re.M)) if m else 0
