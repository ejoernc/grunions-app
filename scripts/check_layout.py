#!/usr/bin/env python3
"""Check rendered pages at the four Figma sizes: no sideways overflow, and an axe-core accessibility scan.

    python3 scripts/check_layout.py /practices /lineup            as a signed-in member
    python3 scripts/check_layout.py /manage --admin                as a club admin (also --guest, --as EMAIL)
    python3 scripts/check_layout.py /practices --sizes 390x844     one size only
    python3 scripts/check_layout.py /practices --json              machine-readable

Pages come from scripts/render_screens.py (a temporary seeded database; nothing touches real data). Sizes are the
four Figma frames (regulars-feature-pipeline): fold cover 476, phone 390, tablet/foldable 1112, desktop 1280. The
height only sets the first screen; neither check depends on it.

  error  overflow    the page scrolls sideways (something is wider than the window)
  error  a11y        an axe WCAG 2.1 A/AA violation of serious or critical impact
  warn   a11y        an axe violation of moderate or minor impact

A change is done when it adds no findings: fix what your change introduced, and list findings that were already
there under "Not checked / not done". Needs: pip install playwright axe-playwright-python && playwright install chromium.
Exit code 1 when there are errors.
"""
import argparse
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_screens as R  # noqa: E402

SIZES = [(476, 844), (390, 844), (1112, 834), (1280, 800)]
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]

OVERFLOW_JS = """() => {
  const w = document.documentElement.clientWidth;
  if (document.documentElement.scrollWidth <= w + 1) return [];
  const wide = [...document.body.querySelectorAll('*')].filter(el => {
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    return r.width > 0 && r.right > w + 1 && cs.position !== 'fixed' && !el.closest('dialog:not([open])');
  });
  // Report the outermost offenders only: an element whose parent also overflows is part of the same problem.
  return wide.filter(el => !wide.includes(el.parentElement)).slice(0, 5).map(el => {
    const r = el.getBoundingClientRect();
    return (el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\\s+/).join('.') : ''))
      + ' right edge ' + Math.round(r.right) + ' > ' + w;
  });
}"""


async def check(names, sizes, wait):
    from axe_playwright_python.async_playwright import Axe
    from playwright.async_api import async_playwright
    axe, found = Axe(), []
    srv = R.serve()
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch()
            for size in sizes:
                pg = await R.new_page(b, size)
                for n in names:
                    where = {"page": n, "size": "%dx%d" % size}
                    await pg.goto("http://127.0.0.1:%d/%s.html" % (srv.server_port, n))
                    await pg.wait_for_timeout(wait)  # the launch splash
                    for msg in await pg.evaluate(OVERFLOW_JS):
                        found.append({**where, "severity": "error", "rule": "overflow", "detail": msg})
                    res = await axe.run(pg, options={"runOnly": {"type": "tag", "values": AXE_TAGS}})
                    for v in res.response.get("violations", []):
                        sev = "error" if v.get("impact") in ("serious", "critical") else "warn"
                        nodes = v.get("nodes", [])
                        target = " ".join(str(t) for t in (nodes[0].get("target") or [])) if nodes else ""
                        found.append({**where, "severity": sev, "rule": "a11y", "id": v["id"], "impact": v.get("impact"),
                                      "count": len(nodes), "detail": f"{v['id']} ({v.get('impact')}) ×{len(nodes)}: "
                                                                     f"{v.get('help')}. First: {target}"})
                await pg.close()
            await b.close()
    finally:
        srv.shutdown()
    return found


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--admin", action="store_true", help="sign in as a club admin")
    ap.add_argument("--guest", action="store_true", help="render signed out")
    ap.add_argument("--as", dest="who", default="", help="render as this seeded member's email")
    ap.add_argument("--sizes", default="", help="comma list like 390x844,1280x800 (default: the four Figma sizes)")
    ap.add_argument("--wait", type=int, default=1500, help="ms to wait after load (the launch splash)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    sizes = [tuple(int(x) for x in s.split("x")) for s in a.sizes.split(",")] if a.sizes else SIZES
    names = R.render(a.paths, admin=a.admin, as_email=a.who, guest=a.guest)
    found = asyncio.run(check(names, sizes, a.wait))
    if a.json:
        print(json.dumps(found))
    else:
        for f in found:
            print(f"{f['severity'].upper():5} {f['page']} @ {f['size']}: {f['rule']} {f['detail']}")
        errors = sum(f["severity"] == "error" for f in found)
        print(f"{len(names)} pages × {len(sizes)} sizes checked: {errors} errors, {len(found) - errors} warnings.")
    return 1 if any(f["severity"] == "error" for f in found) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
