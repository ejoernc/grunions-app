"""Shared helpers for the Regulars Claude Code hooks. Standard library only."""
import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(os.environ.get("CLAUDE_PROJECT_DIR") or pathlib.Path(__file__).resolve().parents[2])
STATE = ROOT / ".claude" / "state"
LIBRARY = "UawfbpdpVhsGuLY9yUlVsg"
APP = "1EEHL6aiLXSrCofvBryMqm"  # Regulars · Main (merged Dec 13, 2026); the old Regulars · App is 0SoNyF1LIJdCmYOVA58T2N
OLD = "X1hA7Tpq3qoRN9fKMPEw3R"

# Files whose text is UI (a person sees it). Docs and skills quote banned words on purpose.
UI_FILES = re.compile(r"(^|/)(ui|components|mailhtml|app|clubadmin|sportspay|publicfeed|flows2|lineupfeed|leaders|polls|clubemail|clubdocs)\.py$|\.(html|jinja|js)$")
FIGMA_WRITE = re.compile(r"\.(characters|setProperties|appendChild|insertChild|remove|resize|swapComponent|createInstance|createComponent|createPage|createText|createFrame|createAutoLayout|clone)\s*[=(]|\bname\s*=")


def read_input():
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def emit(event, context=None, **extra):
    out = {"hookEventName": event}
    if context:
        out["additionalContext"] = context
    out.update(extra)
    print(json.dumps({"hookSpecificOutput": out}))


def glossary():
    try:
        return json.loads((ROOT / "docs" / "glossary.json").read_text(encoding="utf-8"))
    except Exception:
        return {"banned": []}


def banned_hits(text):
    """Return [(match, use, why)] for UI-scope banned words found in text."""
    hits = []
    for row in glossary().get("banned", []):
        try:
            rx = re.compile(row["pattern"], re.I | re.M)
        except re.error:
            continue
        for m in rx.finditer(text or ""):
            hits.append((m.group(0).strip(), row.get("use", ""), row.get("why", "")))
            break
    return hits


def string_literals(code):
    """Quoted strings in JS/Python source: what would become visible text."""
    return [m.group(2) for m in re.finditer(r"(['\"`])((?:\\.|(?!\1).){2,300})\1", code or "")]


def load_state(name, default):
    try:
        return json.loads((STATE / name).read_text(encoding="utf-8"))
    except Exception:
        return default


def save_state(name, data):
    STATE.mkdir(parents=True, exist_ok=True)
    (STATE / name).write_text(json.dumps(data, indent=2), encoding="utf-8")
