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
    # Mirrors the Figma A3 list: practice (12 going), scrimmage (18 going), cancelled, next month (nobody yet).
    people = [con.execute("INSERT INTO members(first,last,email) VALUES(?,?,?)", ("P%d" % i, "Test", "p%d@example.com" % i)).lastrowid for i in range(18)]
    for d, title, kind, place, cancelled, n in [
            (t + dt.timedelta(days=1), "Tuesday practice", "practice", "Westminster HS", 0, 12),
            (t + dt.timedelta(days=3), "Open scrimmage", "scrimmage", "Marina HS", 0, 18),
            (t + dt.timedelta(days=5), "Saturday swim", "practice", "Marina HS", 1, 0),
            (t + dt.timedelta(days=8), "Tuesday practice", "practice", "Westminster HS", 0, 4),
            (nxt + dt.timedelta(days=1), "Tuesday practice", "practice", "Westminster HS", 0, 0)]:
        pid = con.execute("INSERT INTO practices(date,start,end,location,sport,title,activity_type,cancelled) VALUES(?,?,?,?,?,?,?,?)",
                          (d.isoformat(), "19:00", "20:30", place, "Water Polo", title, kind, cancelled)).lastrowid
        if title == "Tuesday practice" and n:
            con.execute("UPDATE practices SET social_when='after', social_kind='Dinner,Drinks', social_place='The Harp', social_time='20:45' WHERE id=?", (pid,))
        for mid in people[:n]:
            con.execute("INSERT INTO rsvps(practice_id,member_id,going) VALUES(?,?,1)", (pid, mid))
    # Cleo is a cleared member who finished setup, so Schedule home opens at Half (Figma 81:127265).
    con.execute("UPDATE members SET setup_dismissed=1, usawp_number='1234567', usawp_status='verified', usawp_valid_until=? WHERE email='cleo@example.com'",
                ((t + dt.timedelta(days=300)).isoformat(),))
    # An announcement and a notice, for the Callout and Announcement components (Figma 81:127272 / 81:127273).
    cleo = con.execute("SELECT id FROM members WHERE email='cleo@example.com'").fetchone()[0]
    con.execute("INSERT INTO messages(member_id, body, announcement, channel) VALUES(?,?,1,'team')", (people[0], "Pool is 25 yards Thursday. Bring fins for the swim set."))
    con.execute("INSERT INTO notices(member_id, body) VALUES(?,?)", (cleo, "Saturday swim is cancelled: pool closed for maintenance."))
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
