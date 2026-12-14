#!/usr/bin/env python3
"""Regulars design guardrail check.

Flags code that drifts from the established system:
  error   color-literal   a raw color (hex, rgb(), hsl()) outside regulars/foundation.css
  error   new-palette     a raw color in foundation.css that isn't a declared palette token
  error   schema-drop     DROP TABLE / DROP COLUMN in app code (schema changes are additive only)
  error   off-scale       a raw px spacing (padding, margin, gap), border-radius or font-size that no token in
                          foundation.css has: snap it to the scale
  warn    font-family     a font-family outside foundation.css (use --font-sans / --font-display)
  warn    rg-markup       hand-written `rg-` component markup outside components.py (call a component)
  warn    raw-size        a raw px size that a token already has: use the token (var(--space-3)), not the number

Existing debt is recorded in scripts/design_baseline.json. Only NEW findings fail, so old
code doesn't block work, but nothing new gets added.

Usage:
  python3 scripts/check_design.py                 check every UI file
  python3 scripts/check_design.py FILE ...        check these files
  python3 scripts/check_design.py --changed       check files changed vs origin/main (plus uncommitted)
  python3 scripts/check_design.py --json          machine-readable output (used by hooks)
  python3 scripts/check_design.py --update-baseline   record current findings as accepted debt
                                                  (only when Eli has agreed to accept them)
Exit code 1 when there are new errors.
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE = os.path.join(ROOT, "scripts", "design_baseline.json")
FOUNDATION = "regulars/foundation.css"
COMPONENTS = "components.py"

# Email HTML can't use CSS variables, so raw colors are allowed there.
COLOR_EXEMPT = {"mailhtml.py", "clubemail.py"}
SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", "shots", "uploads", "docs", "scripts"}
SKIP_PREFIXES = ("test_", "seed_")
SKIP_FILES = {"reset_real.py"}
UI_EXT = (".py", ".css", ".html", ".js", ".jinja", ".j2")

HEX6 = re.compile(r"(?<![&\w])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6})\b")
HEX3 = re.compile(r"(?<=[:\s,(])#[0-9a-fA-F]{3,4}\b")
FUNC = re.compile(r"\b(?:rgba?|hsla?)\(\s*\d")
DECL = re.compile(r"--[\w-]+\s*:\s*(#[0-9a-fA-F]{3,8})\b")
FONT = re.compile(r"font-family\s*:")
RG = re.compile(r"""class=\\?["']?rg-""")
DROP = re.compile(r"\bDROP\s+(?:TABLE|COLUMN)\b", re.I)
# A spacing, radius or font-size declaration (also inside style="" attributes). Values built with calc(), clamp(),
# min(), max() or var() are responsive math or tokens already, so they're left alone.
SIZE_PROP = re.compile(r"(?<![\w-])(padding|margin|gap|row-gap|column-gap|border-radius|font-size)(?:-[a-z-]+)?\s*:\s*([^;}\"'{]+)")
FONT_SHORT = re.compile(r"(?<![\w-])font\s*:\s*(?:\d{3}\s+|italic\s+|normal\s+)*(\d*\.?\d+)px\b")
PX = re.compile(r"-?\d*\.?\d+px\b")
MATH = re.compile(r"\b(?:calc|clamp|min|max|var)\(")
FAMILY = {"padding": "space", "margin": "space", "gap": "space", "row-gap": "space", "column-gap": "space",
          "border-radius": "radius", "font-size": "font"}


def rel(path):
    return os.path.relpath(os.path.abspath(path), ROOT).replace(os.sep, "/")


def is_ui_file(path):
    p = rel(path)
    parts = p.split("/")
    if any(d in SKIP_DIRS or d.startswith(".") for d in parts[:-1]) or p.startswith(".."):
        return False
    name = parts[-1]
    if name in SKIP_FILES or name.startswith(SKIP_PREFIXES):
        return False
    return name.endswith(UI_EXT)


def all_ui_files():
    out = []
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith(".")]
        for f in files:
            p = os.path.join(d, f)
            if is_ui_file(p):
                out.append(rel(p))
    return sorted(out)


def palette():
    """Hex values declared as tokens in foundation.css (normalized lowercase)."""
    try:
        text = open(os.path.join(ROOT, FOUNDATION), encoding="utf-8").read()
    except OSError:
        return set()
    return {m.group(1).lower() for m in DECL.finditer(text)}


_SCALES = {}


def scales():
    """The size tokens declared in foundation.css, as {"space"|"radius"|"font": {px: [token names]}}.

    The scale is whatever the token file declares (it mirrors Figma 01 Foundations), so adding a token there is
    the one way to add a step. 0, and 1-2px hairlines in spacing, are always allowed.
    """
    if _SCALES:
        return _SCALES
    try:
        css = open(os.path.join(ROOT, FOUNDATION), encoding="utf-8").read()
    except OSError:
        css = ""
    decl = dict(re.findall(r"^\s*(--[\w-]+)\s*:\s*([^;]+);", css, re.M))
    try:
        styles = {s["scale"] for s in json.load(open(os.path.join(ROOT, "docs", "tokens.json"), encoding="utf-8"))["TextStyles"].values()}
    except (OSError, ValueError, KeyError, TypeError):
        styles = set()

    def resolve(v, depth=0):
        m = re.fullmatch(r"\s*var\((--[\w-]+)\)\s*", v)
        return resolve(decl[m.group(1)], depth + 1) if m and depth < 6 and m.group(1) in decl else v.strip()

    def px(v):
        m = re.fullmatch(r"(-?\d*\.?\d+)(px|rem)", resolve(v))
        return round(float(m.group(1)) * (16 if m.group(2) == "rem" else 1), 2) if m else None

    out = {"space": {}, "radius": {}, "font": {}}
    for name, v in decl.items():
        fam = ("space" if re.match(r"--(r2-)?(space|gap|inset)-", name) else
               "radius" if re.match(r"--(r2-)?radius-", name) else
               "font" if re.match(r"--type-.*-size$", name) or name[len("--size-"):] in styles else None)
        n = px(v)
        if fam and n is not None:
            out[fam].setdefault(n, []).append(name)
        m = re.match(r"\s*\d{3}\s+(\d+)px/", v)  # font shorthand tokens (--r2-body: 500 15px/1.45 …)
        if m and name.startswith("--r2-"):
            out["font"].setdefault(float(m.group(1)), []).append(name)
    for fam in out.values():  # suggest the current tokens first, the 2.0 (--r2-*) and older --type-* ones last
        for names in fam.values():
            names.sort(key=lambda t: (t.startswith("--r2-"), t.startswith("--type-")))
    _SCALES.update(out)
    return _SCALES


def _fmt(n):
    return ("%g" % n) + "px"


def nearest(fam, n):
    """The token step(s) closest to n, for the fix message: '14px → --space-3 (12px) or --space-4 (16px)'."""
    steps = sorted(scales()[fam])
    if not steps:
        return ""
    lo = max([s for s in steps if s < n], default=None)
    hi = min([s for s in steps if s > n], default=None)
    opts = [f"{scales()[fam][s][0]} ({_fmt(s)})" for s in (lo, hi) if s is not None]
    return " or ".join(opts)


def size_values(line):
    """(family, px) for each raw px size in a spacing/radius/font-size declaration on this line."""
    for m in SIZE_PROP.finditer(line):
        if MATH.search(m.group(2)):
            continue
        for t in PX.findall(m.group(2)):
            yield FAMILY[m.group(1)], abs(float(t[:-2]))
    for m in FONT_SHORT.finditer(line):
        yield "font", float(m.group(1))


def scan_text(path, text, pal=None):
    """Return a Counter of (rule, key) -> count for one file's text."""
    p = rel(path)
    found = Counter()
    if pal is None:
        pal = palette()
    sc = scales()
    for line in text.splitlines():
        stripped = line.strip()
        if p == FOUNDATION:
            # `pal` is what foundation.css declares on disk, so a value only in new text is a new color.
            for m in list(HEX6.finditer(line)) + list(HEX3.finditer(line)):
                v = m.group(0).lower()
                if v not in pal:
                    found[("new-palette", v)] += 1
            continue
        if p.split("/")[-1] not in COLOR_EXEMPT:
            for m in list(HEX6.finditer(line)) + list(HEX3.finditer(line)):
                found[("color-literal", m.group(0).lower())] += 1
            for m in FUNC.finditer(line):
                found[("color-literal", m.group(0).split("(")[0].lower() + "()")] += 1
            if FONT.search(line) and "var(--font" not in line:
                found[("font-family", "")] += 1
        for fam, n in size_values(line):
            if n == 0 or (fam == "space" and n in (1, 2)):
                continue
            if n not in sc[fam]:
                found[("off-scale", f"{fam} {_fmt(n)}")] += 1
            elif p.split("/")[-1] not in COLOR_EXEMPT:  # email HTML can't use var(), so its raw steps are fine
                found[("raw-size", f"{fam} {_fmt(n)}")] += 1
        if p != COMPONENTS and p.endswith(".py") and RG.search(line):
            found[("rg-markup", "")] += len(RG.findall(line))
        if p.endswith(".py") and DROP.search(line) and not stripped.startswith("#"):
            found[("schema-drop", "")] += 1
    return found


SEVERITY = {"color-literal": "error", "new-palette": "error", "schema-drop": "error", "off-scale": "error",
            "font-family": "warn", "rg-markup": "warn", "raw-size": "warn"}
FIX = {
    "off-scale": "Snap it to the scale: use the nearest token from regulars/foundation.css (spacing --space-*/--gap-*/"
                 "--inset-*, radius --radius-*, type the text-style tokens). If Figma truly has a value off the scale, "
                 "that's drift in Figma: add it to docs/decisions.md under Open and ask Eli.",
    "raw-size": "A token already has this value: write var(--…) instead of the number, so the scale can change in one place.",
    "color-literal": "Use a token from regulars/foundation.css (or components.event_tone(kind)). No raw colors.",
    "new-palette": "New raw colors come only from Figma 01 Foundations, with Eli's approval logged in docs/decisions.md.",
    "schema-drop": "Schema changes are additive only (CREATE TABLE IF NOT EXISTS / ADD COLUMN). Live data is on the Render disk.",
    "font-family": "Use var(--font-sans) or var(--font-display).",
    "rg-markup": "Call the matching function in components.py (rg_* in Jinja). If none fits, add a component first.",
}


def load_baseline():
    try:
        return json.load(open(BASELINE, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def key(rule, k):
    return f"{rule}|{k}"


def hint(rule, value):
    """The specific fix for a size finding: the nearest steps, or the token to write."""
    try:
        fam, v = value.split()
        n = float(v[:-2])
    except ValueError:
        return ""
    if rule == "off-scale":
        return f"{value} → {nearest(fam, n)}. "
    if rule == "raw-size":
        return f"{value} → var({scales()[fam][n][0]}). "
    return ""


def new_findings(path, found, baseline):
    base = baseline.get(rel(path), {})
    out = []
    for (rule, k), n in sorted(found.items()):
        extra = n - base.get(key(rule, k), 0)
        if extra > 0:
            out.append({"file": rel(path), "rule": rule, "value": k, "count": extra,
                        "severity": SEVERITY[rule], "fix": hint(rule, k) + FIX[rule]})
    return out


def check_files(paths, baseline=None):
    baseline = load_baseline() if baseline is None else baseline
    pal = palette()
    results = []
    for p in paths:
        full = os.path.join(ROOT, p) if not os.path.isabs(p) else p
        if not os.path.isfile(full) or not is_ui_file(full):
            continue
        text = open(full, encoding="utf-8", errors="replace").read()
        results += new_findings(full, scan_text(full, text, pal), baseline)
    return results


def changed_files():
    def git(*a):
        r = subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True)
        return r.stdout.split("\n") if r.returncode == 0 else []
    base = (git("merge-base", "HEAD", "origin/main") or [""])[0].strip() or "HEAD"
    files = set(git("diff", "--name-only", base)) | set(git("diff", "--name-only")) \
        | set(git("ls-files", "--others", "--exclude-standard"))
    return sorted(f for f in files if f and is_ui_file(os.path.join(ROOT, f)))


def update_baseline():
    pal = palette()
    data = {}
    for p in all_ui_files():
        found = scan_text(p, open(os.path.join(ROOT, p), encoding="utf-8", errors="replace").read(), pal)
        if found:
            data[p] = {key(r, k): n for (r, k), n in sorted(found.items())}
    with open(BASELINE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True)
        f.write("\n")
    return data


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if "--update-baseline" in argv:
        data = update_baseline()
        print(f"Baseline written: {sum(sum(v.values()) for v in data.values())} accepted findings in {len(data)} files.")
        return 0
    files = changed_files() if "--changed" in argv else ([rel(a) for a in args] or all_ui_files())
    results = check_files(files)
    if "--json" in argv:
        print(json.dumps(results))
    else:
        for r in results:
            v = f" {r['value']}" if r["value"] else ""
            print(f"{r['severity'].upper():5} {r['file']}: {r['rule']}{v} x{r['count']} -> {r['fix']}")
        errors = sum(r["severity"] == "error" for r in results)
        print(f"{len(files)} files checked, {errors} new errors, {len(results) - errors} new warnings.")
    return 1 if any(r["severity"] == "error" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
