#!/usr/bin/env python3
"""Claude Code hook: keep the craftsmanship standard (.cursor/skills/craftsmanship/SKILL.md) in front of every step.

UserPromptSubmit: inject the standard with every message.
PreToolUse: one-line reminder before each command, edit or Figma write.
Stop: block the first stop of a turn until the 'Before completion' review has been done (never loops).
Never blocks a tool; only adds context.
"""
import json
import sys

try:
    data = json.load(sys.stdin)
except Exception:
    data = {}
event = data.get("hook_event_name", "")

FULL = (
    "Craftsmanship standard (.cursor/skills/craftsmanship/SKILL.md) applies to this whole task. "
    "Before: understand intent, inspect existing code/components/decisions, find dependencies and downstream effects, "
    "pick the simplest maintainable approach; search before creating, one source per value, one name and one word per concept. Innovation = same or more capability with fewer concepts, steps and components (merge patterns, infer instead of ask, one pattern for every role); propose it as NEEDS DECISION, never ship unapproved. During: reuse components and tokens, cover every state, edge case, role "
    "and permission, no hardcoded values or workarounds, preserve existing behavior, fix at the right level. "
    "Before done: validate and test what changed, inspect visuals, check cohesion with the whole product. "
    "Communicate concisely; never claim validation you did not do."
)
STEP = ("Craftsmanship: is this change deliberate and scoped, reusing the existing component/token/pattern, "
        "and do you know what it affects?")
REVIEW = (
    "Before finishing, run the craftsmanship review: Is this the simplest effective solution? Cohesive with the whole "
    "product? Logic sound and maintainable? Edge cases, states and roles covered? Validated for real (tests, "
    "check_design.py, screenshots/measurements)? Would an exceptional team ship it? Refine anything that fails, "
    "then report only decisions, trade-offs, risks and open issues, and say plainly what was not validated."
)

if event == "UserPromptSubmit":
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": FULL}}))
elif event == "PreToolUse":
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": STEP}}))
elif event == "Stop":
    if not data.get("stop_hook_active"):
        print(json.dumps({"decision": "block", "reason": REVIEW}))
sys.exit(0)
