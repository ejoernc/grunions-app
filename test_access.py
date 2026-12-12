"""A10 · Access: Sign in, Check your email, Join. Run: .venv/bin/python -m pytest -q test_access.py"""
import os, re, sqlite3, tempfile, datetime as dt
D = tempfile.mkdtemp()
os.environ.update(DATA_DIR=D, ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
os.environ.pop("GRUNIONS_DB", None); os.environ.pop("GRUNIONS_UPLOADS", None)
import app as A


def csrf(c, p):
    return re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get(p).get_data(as_text=True)).group(1)


def sql(q, args=()):
    con = sqlite3.connect(A.DB); cur = con.execute(q, args); con.commit(); rows = cur.fetchall(); con.close(); return rows


def test_sign_in_screen_matches_a10():
    html = A.app.test_client().get("/login").get_data(as_text=True)
    assert "WELCOME BACK" in html and ">Sign in</h1>" in html and "We’ll email you a one-time login link" in html
    assert "New here?" in html and "Join a team" in html and "rg-brandmark" in html and "/static/brand/mark.svg" in A.ui.APP_CSS


def test_check_your_email_says_the_same_for_known_and_unknown_addresses():
    c = A.app.test_client()
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(c, "/join"), first="Ana", last="Kim", email="ana@example.com", phone="1"))
    pages = []
    for email in ("ana@example.com", "nobody@example.com"):
        v = A.app.test_client()
        r = v.post("/login", data=dict(csrf=csrf(v, "/login"), email=email), follow_redirects=True).get_data(as_text=True)
        assert ">Check your email</h1>" in r and "Resend link" in r and "Use a different email" in r and "15 minutes" in r
        pages.append(r.replace(email, "X"))
    strip = lambda h: re.sub(r'value="[^"]{20,}"', "", h)
    assert strip(pages[0]).count("If that email is on the team") == strip(pages[1]).count("If that email is on the team") == 1
    # Use a different email goes back to Sign in.
    assert ">Sign in</h1>" in A.app.test_client().get("/login?again=1").get_data(as_text=True)


def test_join_under_18_keeps_the_form_and_stores_nothing():
    c = A.app.test_client()
    kid = (A.today_pt() - dt.timedelta(days=365 * 16)).isoformat()
    r = c.post("/join", data=dict(birth_date=kid, csrf=csrf(c, "/join"), first="Kid", last="Young", email="kid@example.com", phone="1"))
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "You must be 18 or older to join" in html and "rg-input error" in html and 'value="Young"' in html
    assert sql("SELECT COUNT(*) FROM members WHERE email='kid@example.com'")[0][0] == 0


def test_join_head_is_the_team_crest_and_existing_accounts_get_the_check_email_screen():
    c = A.app.test_client()
    html = c.get("/join").get_data(as_text=True)
    assert "rg-brand" in html and "ON REGULARS" in html and "Join a group" in html and "Already a member?" in html
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(c, "/join"), first="Bo", last="Lee", email="bo@example.com", phone="1"))
    again = A.app.test_client()
    r = again.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(again, "/join"), first="Bo", last="Lee", email="bo@example.com", phone="1"), follow_redirects=True)
    assert ">Check your email</h1>" in r.get_data(as_text=True)
    assert sql("SELECT COUNT(*) FROM members WHERE email='bo@example.com'")[0][0] == 1



def test_pages_link_one_cached_stylesheet_and_compress():
    """D-100: the first frame's colors stay inline (no white flash); the rest is /app.css?v=<build>, cached a year;
    text responses are gzipped for browsers that accept it."""
    import gzip
    c = A.app.test_client()
    html = c.get("/login").get_data(as_text=True)
    assert ('href="/app.css?v=%s"' % A.BUILD_ID) in html and "--ink:" in html and '[data-theme="light"]' in html
    assert html.count("<style") == 1 and len(re.findall(r"<style>.*?</style>", html, flags=re.S)[0]) < 20000  # only the first-frame colors stay inline
    css = c.get("/app.css?v=%s" % A.BUILD_ID)
    assert css.status_code == 200 and css.mimetype == "text/css" and "immutable" in css.headers["Cache-Control"]
    assert ".nav3-badge{" in css.get_data(as_text=True)
    assert "immutable" not in c.get("/app.css?v=old").headers["Cache-Control"]  # a stale address isn't cached forever
    z = c.get("/login", headers={"Accept-Encoding": "gzip"})
    assert z.headers.get("Content-Encoding") == "gzip" and "Accept-Encoding" in z.headers.get("Vary", "")
    assert gzip.decompress(z.data).decode() .startswith("<!doctype html>")
    assert c.get("/login").headers.get("Content-Encoding") is None  # only when asked
