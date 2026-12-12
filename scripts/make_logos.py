#!/usr/bin/env python3
"""Regenerate every Regulars logo asset from the Figma Brand/Mark (library 39:30) and Brand/App icon (39:40/39:43)."""
import re, subprocess, sys, os, tempfile
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = lambda n: os.path.join(tempfile.gettempdir(), n)
S = lambda p: os.path.join(ROOT, "static", p)
LIME, INK, PAPER = "#C8FF3C", "#0B0B0C", None
# Figma Brand/Mark › R (VECTOR 39:30), EVENODD, frame 62.5535 x 61.8698, vector bounds 62.7244 wide.
R = ("M 2.0508999824523926 0 L 37.942298889160156 0 C 51.44429874420166 0 62.55350112915039 11.109199523925781 62.55350112915039 24.269399642944336 "
     "C 62.55350112915039 33.66949939727783 57.08430004119873 40.84780025482178 48.88059997558594 45.291500091552734 L 62.04069900512695 59.64799880981445 "
     "C 63.18016564846039 61.12919878959656 62.89533257484436 61.86980056762695 61.18619918823242 61.86980056762695 L 25.807600021362305 61.86980056762695 "
     "C 11.621999740600586 61.86980056762695 0 50.07700061798096 0 35.891300201416016 L 0 2.0508999824523926 C 0 0.6836333274841309 0.6836333274841309 0 2.0508999824523926 0 Z "
     "M 22.902099609375 17.94569969177246 L 36.06230163574219 17.94569969177246 C 40.50590181350708 17.94569969177246 43.924198150634766 21.876599311828613 43.924198150634766 26.491199493408203 "
     "C 43.924198150634766 31.105799674987793 40.847800493240356 34.69499969482422 37.429500579833984 34.69499969482422 C 35.891300559043884 34.69499969482422 34.69500005245209 34.01129949092865 33.498600006103516 32.81489944458008 "
     "L 21.534799575805664 21.19300079345703 C 20.851132929325104 20.50933414697647 20.794165909290314 19.768699824810028 21.36389923095703 18.971099853515625 "
     "C 21.705699235200882 18.287499845027924 22.21843296289444 17.94569969177246 22.902099609375 17.94569969177246 Z")
W, H, VW = 62.5535, 61.8698, 62.7244   # frame size; VW = true right edge (tail curve)

def xform(d, s, tx, ty, nd=3):
    toks = re.findall(r"[MLCZ]|-?\d+(?:\.\d+)?(?:e-?\d+)?", d)
    out, i, xy = [], 0, 0
    for t in toks:
        if t in "MLCZ": out.append(t); xy = 0; continue
        v = float(t); v = v * s + (tx if xy % 2 == 0 else ty); xy += 1
        out.append(("%.*f" % (nd, v)).rstrip("0").rstrip("."))
    return re.sub(r" ?([MLCZ]) ?", r"\1", " ".join(out)).strip()
RD = xform(R, 1, 0, 0, 4)

def mark_svg(fill, w=None, h=None):
    size = ' width="%s" height="%s"' % (w, h) if w else ""
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %s %s"%s><path fill="%s" fill-rule="evenodd" d="%s"/></svg>\n' % (VW, H, size, fill, RD)

def icon_svg(tile, mark, size=360, rx=82, r_w=234, full=False):
    s = r_w / W
    tx, ty = (size - W * s) / 2, (size - H * s) / 2
    if size == 360 and r_w == 234: tx, ty = 63, 64          # Figma placement
    rect = '<rect width="%d" height="%d"%s fill="%s"/>' % (size, size, "" if full else ' rx="%s"' % rx, tile)
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">%s<path fill="%s" fill-rule="evenodd" d="%s"/></svg>\n'
            % (size, size, size, size, rect, mark, xform(R, s, tx, ty)))

def write(p, txt): open(S(p), "w").write(txt)
def png(svg_path, out, w, h=None):
    subprocess.check_call(["rsvg-convert", "-w", str(w), "-h", str(h or w), S(svg_path), "-o", S(out)])

# 1. Marks
write("nav/mark-ink.svg", mark_svg(INK)); write("nav/mark-lime.svg", mark_svg(LIME))
write("regulars-logo.svg", mark_svg(LIME))
write("brand/mark.svg", mark_svg("#000")); write("brand/mark-lime.svg", mark_svg(LIME))
# 2. App icons: Figma Lime tile (default home-screen icon)
write("icons/app-icon.svg", icon_svg(LIME, INK))
for n, px in (("icon-1024.png", 1024), ("icon-512.png", 512), ("icon-192.png", 192), ("favicon-32.png", 32), ("favicon-16.png", 16)):
    png("icons/app-icon.svg", "icons/" + n, px)
# iOS and Android mask the tile themselves: full-bleed square. Maskable keeps the R inside the 80% safe circle.
open(T("full.svg"), "w").write(icon_svg(LIME, INK, full=True))
subprocess.check_call(["rsvg-convert", "-w", "180", "-h", "180", T("full.svg"), "-o", S("icons/apple-touch-icon-180.png")])
open(T("mask.svg"), "w").write(icon_svg(LIME, INK, r_w=200, full=True))
subprocess.check_call(["rsvg-convert", "-w", "512", "-h", "512", T("mask.svg"), "-o", S("icons/maskable-512.png")])
# Notification badge: white R silhouette on transparent (Android tints it).
open(T("badge.svg"), "w").write('<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96"><path fill="#FFFFFF" fill-rule="evenodd" d="%s"/></svg>' % xform(R, 72 / W, (96 - 72) / 2, (96 - H * 72 / W) / 2))
subprocess.check_call(["rsvg-convert", "-w", "96", "-h", "96", T("badge.svg"), "-o", S("icons/badge-96.png")])
# 3. iOS splash: ink with the lime R at the boot loader's size (168 css px wide).
for f in sorted(os.listdir(S("splash"))):
    m = re.match(r"splash-(\d+)x(\d+)\.png", f)
    if not m: continue
    pw, ph = int(m.group(1)), int(m.group(2)); dpr = 2 if pw <= 828 else 3
    rw = 168 * dpr * W / 63
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d"><rect width="100%%" height="100%%" fill="%s"/><path fill="%s" fill-rule="evenodd" d="%s"/></svg>' % (
        pw, ph, INK, LIME, xform(R, rw / W, (pw - rw) / 2, (ph - H * rw / W) / 2))
    open(T("sp.svg"), "w").write(svg)
    subprocess.check_call(["rsvg-convert", "-w", str(pw), "-h", str(ph), T("sp.svg"), "-o", S("splash/" + f)])
# 4. Email hero mark: ink R, 16 css px (brand minimum), 3x PNG.
write("email-mark.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %s %s" width="16" height="16"><path fill="%s" fill-rule="evenodd" d="%s"/></svg>\n' % (VW, VW, INK, xform(R, 1, 0, (VW - H) / 2, 4)))
png("email-mark.svg", "email-mark.png", 48, 48)
# 5. Lockups (Figma Brand/Lockup 39:31): R 47.88 x 47.36 at y .32, wordmark Space Grotesk Bold 48, -5%, at x 58.88; 232.88 x 48.
font = TTFont(S("fonts/space-grotesk-700.woff2")); gs = font.getGlyphSet(); cmap = font.getBestCmap()
upm = font["head"].unitsPerEm; asc = font["hhea"].ascent; desc = font["hhea"].descent
k = 48 / upm; line = (asc - desc) * k; base = (48 - line) / 2 + asc * k
def wordmark(x0):
    x, parts = x0, []
    for ch in "regulars":
        g = cmap[ord(ch)]; pen = SVGPathPen(gs)
        gs[g].draw(TransformPen(pen, (k, 0, 0, -k, x, base)))
        parts.append(pen.getCommands()); x += gs[g].width * k - 0.05 * 48
    return " ".join(parts), x
def lockup(mark_fill, text_fill):
    d, end = wordmark(58.88)
    rs = 47.883358 / W
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 232.88 48" width="232.88" height="48">'
            '<path fill="%s" fill-rule="evenodd" d="%s"/><path fill="%s" d="%s"/></svg>\n' % (mark_fill, xform(R, rs, 0, 0.32), text_fill, d)), end
txt, end = lockup(LIME, "#F6F4EF"); write("regulars-lockup.svg", txt)
txt, _ = lockup(INK, INK); write("email-lockup.svg", txt)
png("email-lockup.svg", "email-lockup.png", 880, 181)
print("wordmark right edge", round(end, 2), "(Figma 232.88)")
