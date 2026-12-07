#!/usr/bin/env python3
"""Render app pages as a signed-in member and screenshot them at 390x844, for matching Figma.

    python3 scripts/render_screens.py /practices?view=list /lineup --selector ".rg-month,.rg-mapmiss"

Seeds a temporary database (nothing touches real data), signs up a member, adds three practices across
two months, saves each page's HTML and a PNG to /tmp/screens, and prints the bounding box, font and color
of every element matching --selector. Needs: pip install playwright && playwright install chromium.
"""
import argparse, asyncio, datetime as dt, http.server, os, pathlib, re, sqlite3, sys, tempfile, threading

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = pathlib.Path("/tmp/screens")


def render(paths):
    data = tempfile.mkdtemp()
    os.environ.update(DATA_DIR=data, ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
    os.environ.pop("GRUNIONS_DB", None); os.environ.pop("GRUNIONS_UPLOADS", None)
    sys.path.insert(0, str(ROOT)); os.chdir(ROOT)
    import app as A
    c = A.app.test_client()
    tok = re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get("/join").get_data(as_text=True)).group(1)
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=tok, first="Cleo", last="Kim", email="cleo@example.com", phone="1"))
    con = sqlite3.connect(A.DB); t = A.today_pt(); nxt = (t.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
    for d, title in [(t + dt.timedelta(days=1), "Tuesday practice"), (t + dt.timedelta(days=3), "Open scrimmage"), (nxt + dt.timedelta(days=1), "Next month practice")]:
        con.execute("INSERT INTO practices(date,start,end,location,sport,title) VALUES(?,?,?,?,?,?)", (d.isoformat(), "19:00", "20:30", "Westminster HS", "Water Polo", title))
    con.commit(); con.close()
    OUT.mkdir(exist_ok=True)
    (OUT / "static").unlink(missing_ok=True); (OUT / "static").symlink_to(ROOT / "static")
    names = []
    for p in paths:
        name = re.sub(r"[^a-z0-9]+", "-", p.lower()).strip("-") or "home"
        (OUT / (name + ".html")).write_text(c.get(p).get_data(as_text=True), encoding="utf-8")
        names.append(name)
    return names


async def shoot(names, selector, wait):
    from playwright.async_api import async_playwright
    handler = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(OUT), **k)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
        for n in names:
            await pg.goto("http://127.0.0.1:%d/%s.html" % (srv.server_port, n))
            await pg.wait_for_timeout(wait)  # the launch splash
            await pg.screenshot(path=str(OUT / (n + ".png")))
            rows = await pg.evaluate("""sel => [...document.querySelectorAll(sel)].map(el => { const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
                return [el.className, Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height), cs.fontSize, cs.fontWeight, cs.letterSpacing, cs.color, el.textContent.trim().slice(0, 30)]; })""", selector)
            print(n, "->", OUT / (n + ".png"))
            for r in rows: print("  ", r)
        await b.close()
    srv.shutdown()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--selector", default="h1")
    ap.add_argument("--wait", type=int, default=3500)
    a = ap.parse_args()
    asyncio.run(shoot(render(a.paths), a.selector, a.wait))
