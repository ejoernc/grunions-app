#!/usr/bin/env python3
"""UserPromptSubmit: when Eli corrects something, require the learning loop in the same turn.

Heuristic: phrases that usually mean "that's wrong / do it differently". A false positive only adds a reminder.
"""
import re
from _lib import emit, read_input

data = read_input()
prompt = (data.get("prompt") or "").lower()
signals = [
    r"\bwhy (is|are|did|does)\b", r"\bthat'?s (wrong|not)\b", r"\bshould (say|be|not)\b", r"\bnot what\b",
    r"\binstead\b", r"\bstill (missing|broken|wrong|not)\b", r"\byou (missed|forgot|didn'?t)\b",
    r"\bfrustrat", r"\bagain\b", r"\bwhat'?s this\b", r"^no\b", r"\bnever\b", r"\bmissing\b",
]
if any(re.search(s, prompt) for s in signals):
    emit("UserPromptSubmit",
         "This may be a correction. In the same turn as the fix: (1) find and fix every copy (regulars-change-propagation), "
         "(2) put the rule where it'll be read next time (skill, docs/glossary.json, docs/system-map.concepts.json or a decision), "
         "(3) add a line to docs/lessons.md (date · what went wrong · rule · where it lives).")
