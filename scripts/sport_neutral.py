#!/usr/bin/env python3
"""Find water-sports wording in general copy. Regulars is for every adult sport and recreation group.

Aquatic teams are welcome as examples next to volleyball, dodgeball or multisport groups ("Grunions · Water polo" is
fine). What's flagged is aquatic *language* in app, marketing and default copy: pools, lanes, swim, in the water.

Used by the Claude Code hook (.claude/hooks/sport_neutral_check.py), the Cursor hook (.cursor/hooks/after_write.py)
and by hand:  python3 scripts/sport_neutral.py <file> [...]
Rules and alternatives: .cursor/skills/regulars-all-sports/SKILL.md. A line is allowed when it is about one named
sport on purpose: put "sport-specific" in a comment on that line (or in the Figma layer name).
"""
import re
import sys

# word pattern -> what to use instead in default copy
TERMS = [
    (r"\bpool ?deck\b", "the field, court or front desk"),
    (r"\bpools?\b", "venue"),
    (r"\blanes?\b", "spot / court / field (or drop it)"),
    (r"\blifeguards?\b", "staff / host"),
    (r"\bswim(s|mer|mers)?\b", "play / show up / come out"),
    (r"\bin the water\b", "showing up / on the field"),
    (r"\bget wet\b|\bmake a splash\b|\bdive in\b|\bmakes? waves\b", "plain words that fit any sport"),
    (r"\baquatics? (club|group|app|community)\b", "sports and recreation group"),
    (r"\bUSA ?Water ?Polo\b|\bUSAWP\b|\bUSMS\b", "the sport's Association, read from the sport (\"Add your {association} number\")"),
]
RX = [(re.compile(p, re.I), alt) for p, alt in TERMS]
ALLOW_PATHS = re.compile(r"(^|/)(sport_catalog|sports|seed_[a-z_]+|reset_real|daily_expiry)\.py$|(^|/)test_[^/]+\.py$|(^|/)docs/(decisions|lessons)\.md$|"
                         r"(^|/)\.cursor/skills/|(^|/)\.claude/|\.csv$|(^|/)scripts/sport_neutral\.py$")
MARK = "sport-specific"


def string_literals(code):
    """Quoted strings in JS/Python source (what a person would read)."""
    return re.findall(r"'((?:[^'\\\n]|\\.){3,})'|\"((?:[^\"\\\n]|\\.){3,})\"|`([^`]{3,})`", code)


def hits(text, code=False):
    """[(phrase, alternative)] for lines/strings that aren't marked sport-specific."""
    out, seen = [], set()
    chunks = []
    for line in text.splitlines():
        if MARK in line:
            continue
        if code:
            chunks += ["".join(g) for g in string_literals(line)]
        else:
            chunks.append(line)
    for chunk in chunks:
        for rx, alt in RX:
            m = rx.search(chunk)
            if m and m.group(0).lower() not in seen:
                seen.add(m.group(0).lower())
                out.append((m.group(0), alt, chunk.strip()[:70]))
    return out


def report(found, where):
    lines = ['"%s" in “%s” → %s' % (w, ctx, alt) for w, alt, ctx in found[:10]]
    return ("WATER-SPORTS DEFAULTS in %s. Regulars is for every adult sport and recreation group: default copy, "
            "examples and component defaults must not assume a pool or water polo (skill regulars-all-sports). "
            "Fix now, or mark the line/layer \"sport-specific\" if it is about one named sport on purpose:\n- " % where) + "\n- ".join(lines)


if __name__ == "__main__":
    bad = 0
    for p in sys.argv[1:]:
        if ALLOW_PATHS.search(p):
            continue
        f = hits(open(p, encoding="utf-8").read(), code=p.endswith((".py", ".js")))
        if f:
            bad += 1
            print(report(f, p))
    sys.exit(1 if bad else 0)
