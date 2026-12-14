"""Shared helpers for the Regulars Cursor hooks. Stdlib only; every hook fails open on its own bugs.

The rules themselves live in scripts/guardrails.py, shared with the Claude Code hooks.
"""
import json
import os
import re
import sys

HOOKS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HOOKS))
STATE = os.path.join(HOOKS, ".state")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from guardrails import config, matches, rel, tool_parts  # noqa: E402,F401  (re-exported for the hooks)


def read_input():
    try:
        return json.load(sys.stdin)
    except ValueError:
        return {}


def emit(obj):
    sys.stdout.write(json.dumps(obj))
    sys.stdout.flush()
    sys.exit(0)


def open_decisions():
    """Count items under '## Open' in docs/decisions.md."""
    try:
        text = open(os.path.join(ROOT, "docs", "decisions.md"), encoding="utf-8").read()
    except OSError:
        return 0
    m = re.search(r"^## Open.*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return len(re.findall(r"^### ", m.group(1), re.M)) if m else 0
