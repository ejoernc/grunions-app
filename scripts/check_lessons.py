#!/usr/bin/env python3
"""Check docs/lessons.md, so every correction from Eli actually became a rule somewhere an agent will read it.

  error  misplaced   a dated lesson outside the Lessons list (e.g. under Hook ideas); the session hooks only read
                     the top of the list, so a misplaced lesson is never seen again
  error  order       the list isn't newest first
  error  format      not `- YYYY-MM-DD · what went wrong · the rule · where it lives now`
  error  no-home     the last part doesn't name a place (skill, file, decision D-…, glossary, hook, Figma page):
                     the rule wasn't put anywhere
  warn   missing     a skill, file or decision it names doesn't exist in this repo

Usage: python3 scripts/check_lessons.py [--json]      exit 1 when there are errors
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LESSONS = os.path.join(ROOT, "docs", "lessons.md")
SKILLS = os.path.join(ROOT, ".cursor", "skills")

DATED = re.compile(r"^- (\d{4}-\d{2}-\d{2}) · ")
# Places a rule can live: a decision, a backticked name, a skill, a repo file, or a named Figma/hook/glossary place.
HOME = re.compile(r"D-\d+|`[^`]+`|\bregulars-[a-z-]+\b|craftsmanship-standard|(?<![\w/-])\.?[\w/-][\w./-]*\.(?:py|md|json|css|js|html)\b|"
                  r"\b(?:library|Library|Regulars · Main|app file|App file|A\d{1,2}|glossary|stop gate|[Hh]ook|"
                  r"PreToolUse|PostToolUse|Email page)\b")


def check(text=None):
    text = open(LESSONS, encoding="utf-8").read() if text is None else text
    decisions = open(os.path.join(ROOT, "docs", "decisions.md"), encoding="utf-8").read()
    skills = set(os.listdir(SKILLS)) if os.path.isdir(SKILLS) else set()
    out = []
    section, prev = "intro", None

    def add(sev, rule, n, line, msg):
        out.append({"severity": sev, "rule": rule, "line": n, "text": line[:90], "message": msg})

    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            section = "lessons" if line.strip() == "## Lessons" else "other"
            continue
        m = DATED.match(line)
        if not m:
            continue
        if section != "lessons":
            add("error", "misplaced", n, line, "Dated lessons go in the list under '## Lessons', newest first.")
            continue
        date = m.group(1)
        if prev and date > prev:
            add("error", "order", n, line, f"Newest first: {date} sits below {prev}.")
        prev = date
        parts = line[2:].split(" · ")
        if len(parts) < 4:
            add("error", "format", n, line, "Write `date · what went wrong · the rule · where it lives now`.")
            continue
        where = parts[-1]
        if not HOME.search(where):
            add("error", "no-home", n, line, "Name where the rule now lives (a skill, file, decision, glossary or "
                                              "hook) after the last ' · ', and put the rule there.")
            continue
        for d in re.findall(r"D-\d+", where):
            if not re.search(r"\b%s\b" % d, decisions):
                add("warn", "missing", n, line, f"{d} isn't in docs/decisions.md.")
        for s in set(re.findall(r"\bregulars-[a-z-]+\b", where)):
            if s not in skills:
                add("warn", "missing", n, line, f"{s} isn't a skill in .cursor/skills (Cursor can't read it).")
        for f in set(re.findall(r"(?<![\w/-])\.?[\w/-][\w./-]*\.(?:py|md|json|css|js|html)\b", where)):
            hit = os.path.exists(os.path.join(ROOT, f)) or any(
                os.path.exists(os.path.join(ROOT, d, f)) for d in ("docs", "scripts", ".claude/hooks", ".cursor/hooks"))
            if not hit:
                add("warn", "missing", n, line, f"{f} doesn't exist in the repo.")
    if section == "intro" and not any(r["rule"] == "misplaced" for r in out) and "## Lessons" not in text:
        add("error", "format", 0, "", "docs/lessons.md needs a '## Lessons' heading above the list.")
    return out


def main(argv):
    found = check()
    if "--json" in argv:
        print(json.dumps(found))
    else:
        for f in found:
            print(f"{f['severity'].upper():5} line {f['line']} {f['rule']}: {f['message']}  [{f['text']}]")
        errors = sum(f["severity"] == "error" for f in found)
        print(f"docs/lessons.md: {errors} errors, {len(found) - errors} warnings.")
    return 1 if any(f["severity"] == "error" for f in found) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
