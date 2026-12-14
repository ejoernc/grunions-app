#!/usr/bin/env python3
"""Stop: don't let a turn that changed things end without proof and a Spread to report.

Reads the session transcript (JSONL) and looks only at the current turn (after Eli's last message):
- If the turn wrote to Figma or edited files, the final message must contain a "Spread to" block
  (regulars-change-propagation).
- If the turn wrote to Figma or edited code, a check must have run AFTER the last write:
  a use_figma call whose description mentions audit/screenshot/verify, a get_screenshot call, a node.screenshot()
  in the script, or a shell command running tests, check_design or the system-map check.
Blocks once with the reason; if the agent stops again right after (stop_hook_active), it lets it through so a
genuinely blocked turn can still end and explain itself.
"""
import json
import re
from _lib import FIGMA_WRITE, read_input

import guardrails as G

data = read_input()
if data.get("stop_hook_active"):
    raise SystemExit(0)
path = data.get("transcript_path")
if not path:
    raise SystemExit(0)
try:
    entries = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
except Exception:
    raise SystemExit(0)


def blocks(entry):
    msg = entry.get("message") or {}
    c = msg.get("content")
    if isinstance(c, str):
        return [{"type": "text", "text": c}]
    return c or []


# Start of the current turn = the last user entry that isn't only tool results.
start = 0
for i, e in enumerate(entries):
    if e.get("type") == "user":
        bs = blocks(e)
        if any(b.get("type") == "text" for b in bs) and not all(b.get("type") == "tool_result" for b in bs):
            start = i
turn = entries[start + 1:]
prompt = " ".join(b.get("text") or "" for b in blocks(entries[start]) if b.get("type") == "text") if entries else ""

CODE = re.compile(r"\.(py|css|js|html|jinja)$")
VERIFY_SHELL = re.compile(r"pytest|run_tests|test_\w+\.py|check_design|check_layout|check_lessons|"
                          r"build_system_map\.py --check|playwright", re.I)
lessons_written = False
last_write = -1
code_or_figma = False
last_verify = -1
last_copies = -1
last_icon = -1
last_figma_write = -1
last_role_pass = -1
last_shot = -1
final_text = ""
for i, e in enumerate(turn):
    if e.get("type") != "assistant":
        continue
    for b in blocks(e):
        if b.get("type") == "text":
            final_text = b.get("text") or final_text
        if b.get("type") != "tool_use":
            continue
        name, inp = b.get("name", ""), b.get("input") or {}
        if name.endswith("use_figma"):
            code, desc = inp.get("code") or "", (inp.get("description") or "").lower()
            if "ICON_AUDIT" in code:
                last_icon = i
            if FIGMA_WRITE.search(code):
                last_write, code_or_figma = i, True
                last_figma_write = i
            if "createInstance" in code and re.search(r"Pending|Uncleared|Trial|Expired|Practice coach|Linked copies", code):
                last_copies = i
            if "role differences" in desc:
                last_role_pass = i
            if re.search(r"audit|screenshot|verify", desc) or ".screenshot(" in code:
                last_verify = i
        elif name.endswith("get_screenshot"):
            last_verify = last_shot = i
        elif name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
            last_write = i
            if CODE.search(inp.get("file_path") or ""):
                code_or_figma = True
            if (inp.get("file_path") or "").replace("\\", "/").endswith("docs/lessons.md"):
                lessons_written = True
        elif name == "Bash" and VERIFY_SHELL.search(inp.get("command") or ""):
            last_verify = i

if last_write < 0:
    raise SystemExit(0)  # nothing changed this turn
problems = []
if "spread to" not in final_text.lower():
    problems.append("end your final message with a 'Spread to:' block (regulars-change-propagation): every place updated, "
                    "what's waiting (publish, review), and the search-after result")
if code_or_figma and last_verify < last_write:
    problems.append("run a check after your last write (app/library audit with 'audit' in the description, screenshots of what "
                    "changed, or the tests / check_design / build_system_map --check) and report the result")
if last_copies >= 0 and (last_role_pass < last_copies or last_shot < max(last_role_pass, last_copies)):
    problems.append("you placed copies on role rows: apply each role's differences in a use_figma described as 'role "
                    "differences', then get_screenshot each changed row and read it against the list "
                    "(.cursor/skills/regulars-role-rows)")
if G.is_correction(prompt) and not lessons_written:
    problems.append("Eli's message read as a correction: add the lesson at the top of docs/lessons.md › Lessons "
                    "(date · what went wrong · rule · where it lives), put the rule in that place, and run "
                    "python3 scripts/check_lessons.py. If it wasn't a correction, say so in one line")
if last_figma_write >= 0 and last_icon < last_figma_write:
    problems.append("run the ICON_AUDIT snippet (regulars-definition-of-done) after your last Figma write: every icon must be "
                    "the color of its label; fix hits at the component or by giving the icon the label's paint")
if problems:
    print(json.dumps({"decision": "block", "reason": "Before stopping: " + "; ".join(problems) +
                      ". See .cursor/skills/regulars-definition-of-done. If something truly can't be checked, say so in "
                      "'Not checked' and stop again."}))
