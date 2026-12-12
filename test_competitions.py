"""A11 · Competitions: setup, publish, join, fit, results, standings, charges. Run: .venv/bin/python -m pytest -q test_competitions.py"""
import os, re, sqlite3, tempfile, datetime as dt
D = tempfile.mkdtemp()
os.environ.update(DATA_DIR=D, ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
os.environ.pop("GRUNIONS_DB", None); os.environ.pop("GRUNIONS_UPLOADS", None)
import app as A


import pytest as _pytest
@_pytest.fixture
def everything_on():
    """Everything and Discover are off on live (D-101); these tests cover those pages, so switch them on."""
    old = (A.SHOW_EVERYTHING, A.SHOW_DISCOVER); A.SHOW_EVERYTHING = A.SHOW_DISCOVER = True
    yield
    A.SHOW_EVERYTHING, A.SHOW_DISCOVER = old

import competitions as cm


def csrf(c, p):
    return re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get(p).get_data(as_text=True)).group(1)


def join(first, last, email):
    c = A.app.test_client()
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(c, "/join"), first=first, last=last, email=email, phone="1"))
    return c


def sql(q, args=()):
    con = sqlite3.connect(A.DB); cur = con.execute(q, args); con.commit(); rows = cur.fetchall(); con.close(); return rows


org = join("Alex", "Rivera", "alex@example.com")
cap = join("Cleo", "Kim", "cleo@example.com")
ply = join("Dana", "Park", "dana@example.com")
CAP = sql("SELECT id FROM members WHERE email='cleo@example.com'")[0][0]
org.get("/competitions")  # creates the tables (additive, on first use)
TODAY = A.today_pt()
day = lambda n: (TODAY + dt.timedelta(days=n)).isoformat()


def post(c, path, **data):
    data.setdefault("csrf", csrf(c, "/competitions/new"))
    return c.post(path, data=data)


def make_live(name="Harbor Invitational"):
    """Walks the five setup steps the way the screens post them, then publishes."""
    r = post(org, "/competitions/new", name=name, kind="tournament", host_mode="self", venue="Oakland Aquatic Center", starts=day(20), ends=day(21), go="next")
    cid = int(re.search(r"/competitions/(\d+)/setup/sports", r.headers["Location"]).group(1))
    post(org, "/competitions/%d/setup/sports" % cid, sports_form="1", sport="water-polo", go="sports")
    did = sql("SELECT id FROM competition_divisions WHERE competition_id=?", (cid,))[0][0]
    post(org, "/competitions/%d/setup/sports" % cid, go="division", division_id=str(did), name="Open", spots="6")
    post(org, "/competitions/%d/setup/format" % cid, format="rr", game_length="4x7", break_min="10", scoring="simple", go="next")
    post(org, "/competitions/%d/setup/registration" % cid, go="window", name="Early", until=day(5), fee="$350")
    post(org, "/competitions/%d/setup/registration" % cid, fee_mode="team", base_fee="$400 per team", require_insurance="1", go="next")
    r = post(org, "/competitions/%d/setup/review" % cid, go="publish")
    assert r.headers["Location"].endswith("/competitions/%d" % cid)
    return cid


def test_basics_errors_show_the_critical_callout_and_keep_nothing():
    n = sql("SELECT COUNT(*) FROM competitions")[0][0]
    html = post(org, "/competitions/new", name="", starts="", go="next").get_data(as_text=True)
    assert "Add a name and dates" in html and "Give it a name" in html and "Pick a start date" in html and "rg-input error" in html
    assert sql("SELECT COUNT(*) FROM competitions")[0][0] == n


def test_save_keeps_a_draft_that_resumes_at_its_step():
    r = post(org, "/competitions/new", name="Spring league", kind="league", starts=day(40), go="next")
    cid = int(re.search(r"/(\d+)/setup", r.headers["Location"]).group(1))
    post(org, "/competitions/%d/setup/sports" % cid, sports_form="1", sport="water-polo", go="save")
    page = org.get("/competitions").get_data(as_text=True)
    assert "Spring league" in page and "Draft · setup 2 of 5" in page and "/competitions/%d/setup/sports" % cid in page
    # A draft isn't public.
    assert A.app.test_client().get("/competitions/%d" % cid).status_code == 404


def test_review_lists_what_to_fix_and_refuses_to_publish():
    r = post(org, "/competitions/new", name="Swim meet", starts=day(30), go="next")
    cid = int(re.search(r"/(\d+)/setup", r.headers["Location"]).group(1))
    post(org, "/competitions/%d/setup/sports" % cid, sports_form="1", sport="swimming", go="sports")
    org.post("/competitions/%d/setup/swimming" % cid, data=dict(csrf=csrf(org, "/competitions/new")))  # nothing picked
    html = org.get("/competitions/%d/setup/review" % cid).get_data(as_text=True)
    assert "1 thing to fix" in html and "Swimming has no events." in html and "Swimming · no events" in html and ">Fix<" in html
    post(org, "/competitions/%d/setup/review" % cid, go="publish")
    assert sql("SELECT status FROM competitions WHERE id=?", (cid,))[0][0] == "draft"


def test_swimming_events_save_and_count():
    r = post(org, "/competitions/new", name="Masters meet", starts=day(30), go="next")
    cid = int(re.search(r"/(\d+)/setup", r.headers["Location"]).group(1))
    post(org, "/competitions/%d/setup/sports" % cid, sports_form="1", sport="swimming", go="sports")
    html = org.get("/competitions/%d/setup/swimming" % cid).get_data(as_text=True)
    assert "1 · Events" in html and "Done · 18 events, 0 relays" in html
    org.post("/competitions/%d/setup/swimming" % cid, data={"csrf": csrf(org, "/competitions/new"), "event": ["50 free", "100 back"],
                                                          "gender": ["Women", "Men"], "relay": ["200 medley relay", "Mixed 200 free relay"]})
    html = org.get("/competitions/%d/setup/sports" % cid).get_data(as_text=True)
    assert "2 selected · free, back" in html and "2 selected · free and medley, plus mixed" in html


def test_publish_join_charge_and_mark_paid():
    cid = make_live()
    assert "Ready to publish" not in org.get("/competitions/%d" % cid).get_data(as_text=True)
    guest = A.app.test_client().get("/competitions/%d" % cid).get_data(as_text=True)
    assert "Sign in to register" in guest and "Join Regulars" in guest and 'data-place="competition"' in guest
    page = cap.get("/competitions/%d" % cid).get_data(as_text=True)
    assert "Join Harbor Invitational" in page and "Register · $350" in page and "early until" in page
    # The clearance check box is required.
    assert cap.post("/competitions/%d/join" % cid, data=dict(csrf=csrf(cap, "/competitions/new"), **{"as": "captain"})).status_code == 400
    cap.post("/competitions/%d/join" % cid, data=dict(csrf=csrf(cap, "/competitions/new"), cleared="1", **{"as": "captain"}))
    tid, fee = sql("SELECT id, fee_cents FROM competition_teams WHERE competition_id=? AND captain_id=?", (cid, CAP))[0]
    assert fee == 35000
    assert sql("SELECT amount_cents, status, reason FROM charges WHERE event_ref=?", ("competition:%d:team:%d" % (cid, tid),)) == [(35000, "owed", "competition")]
    assert "is registered" in cap.get("/competitions/%d" % cid).get_data(as_text=True)
    sql("INSERT INTO competition_teams(competition_id, division_id, name, captain_id) VALUES(?,NULL,'Squid',?)", (cid, CAP))
    other = sql("SELECT id FROM competition_teams WHERE competition_id=? AND name='Squid'", (cid,))[0][0]
    sql("INSERT INTO competition_games(competition_id, home_id, away_id, pool, day, start) VALUES(?,?,?,?,?,?)", (cid, tid, other, "Pool A", day(20), "11:00"))
    week = cap.get("/calendar?week=%s" % day(20)).get_data(as_text=True)  # "Your games show on your Calendar" (A6 · 1, a week at a time)
    assert "Grunions vs. Squid" in week and "11:00 AM · Harbor Invitational" in week
    # A player joins that team; the captain's team fee covers them (team fee mode).
    ply.post("/competitions/%d/join" % cid, data=dict(csrf=csrf(ply, "/competitions/new"), team_id=str(tid), cleared="1", **{"as": "player"}))
    assert sql("SELECT COUNT(*) FROM competition_players WHERE team_id=?", (tid,))[0][0] == 2
    reg = org.get("/competitions/%d/registration" % cid).get_data(as_text=True)
    assert "$350 · early · owed" in reg and "Mark paid" in reg
    org.post("/competitions/%d/registration" % cid, data=dict(csrf=csrf(org, "/competitions/new"), team_id=str(tid)))
    assert sql("SELECT status, paid_how FROM charges WHERE event_ref=?", ("competition:%d:team:%d" % (cid, tid),)) == [("paid", "by hand")]
    assert "$350 · early · paid" in org.get("/competitions/%d/registration" % cid).get_data(as_text=True)


def test_players_get_organizers_only_on_the_workspace():
    cid = make_live("Players only cup")
    for path in ("teams", "registration", "fit"):
        html = cap.get("/competitions/%d/%s" % (cid, path)).get_data(as_text=True)
        assert "Organizers only" in html and "Back to the competition" in html
    assert cap.post("/competitions/%d/registration" % cid, data=dict(csrf=csrf(cap, "/competitions/new"), team_id="1")).status_code == 200
    assert cap.get("/competitions/%d/setup/basics" % cid).status_code == 403


def test_fit_places_a_round_robin_without_back_to_back_and_results_drive_standings():
    cid = make_live("Fit cup")
    did = sql("SELECT id FROM competition_divisions WHERE competition_id=?", (cid,))[0][0]
    for i, name in enumerate(("Grunions", "Squid", "Bay Club", "Harbor", "Riptide", "Tide Pool")):
        sql("INSERT INTO competition_teams(competition_id, division_id, name, captain_id) VALUES(?,?,?,?)", (cid, did, name, CAP))
    html = org.get("/competitions/%d/fit?division_id=%d&start=09:00&end=17:00&pools=Pool A, Pool B" % (cid, did)).get_data(as_text=True)
    assert "15 games fit in 2 pools" in html and "Every team plays 5; nobody plays back to back." in html
    org.post("/competitions/%d/fit" % cid, data=dict(csrf=csrf(org, "/competitions/new"), division_id=str(did), start="09:00", end="17:00", pools="Pool A, Pool B"))
    games = sql("SELECT home_id, away_id, start FROM competition_games WHERE competition_id=?", (cid,))
    assert len(games) == 15 and len({frozenset(g[:2]) for g in games}) == 15
    by_slot = {}
    for h, a, s in games:
        by_slot.setdefault(s, set()).update((h, a))
    slots = sorted(by_slot)
    mins = lambda hm: int(hm[:2]) * 60 + int(hm[3:5])
    assert all(not (by_slot[x] & by_slot[y]) for x, y in zip(slots, slots[1:]) if mins(y) - mins(x) == 38)  # 28 min play + 10 break
    # A second Fit doesn't add more games.
    org.post("/competitions/%d/fit" % cid, data=dict(csrf=csrf(org, "/competitions/new"), division_id=str(did), start="09:00", end="17:00", pools="Pool A"))
    assert sql("SELECT COUNT(*) FROM competition_games WHERE competition_id=?", (cid,))[0][0] == 15
    gid, home, away = sql("SELECT id, home_id, away_id FROM competition_games WHERE competition_id=? ORDER BY id LIMIT 1", (cid,))[0]
    org.post("/competitions/%d/games/%d" % (cid, gid), data=dict(csrf=csrf(org, "/competitions/new"), home="7", away="5", final="1"))
    names = dict(sql("SELECT id, name FROM competition_teams WHERE competition_id=?", (cid,)))
    st = A.app.test_client().get("/competitions/%d/standings" % cid).get_data(as_text=True)
    assert "1 · %s" % names[home] in st and "1–0 · 3 pts · +2" in st and "0–1 · 0 pts · −2" in st


def test_not_found_and_existing_rows_untouched_on_boot():
    r = A.app.test_client().get("/competitions/99999")
    assert r.status_code == 404 and "We can’t find that competition" in r.get_data(as_text=True)
    before = sql("SELECT COUNT(*) FROM competitions")[0][0]
    con = sqlite3.connect(A.DB); cm.ensure(con); con.close()
    assert sql("SELECT COUNT(*) FROM competitions")[0][0] == before


def test_titles_have_no_full_stop_and_answers_words_stay_out():
    cid = make_live("Words cup")
    for c, p in ((org, "/competitions"), (org, "/competitions/%d" % cid), (cap, "/competitions/%d" % cid), (org, "/competitions/new")):
        html = c.get(p).get_data(as_text=True)
        assert not re.search(r"<h1 class=rg-tbtitle>[^<]*\.</h1>", html)
        assert not re.search(r">\s*(In|Maybe|Out)\s*<", html)


@_pytest.mark.usefixtures("everything_on")
def test_discover_lists_open_competitions_and_the_crest_menu_lists_yours():
    cid = make_live("Discover cup")
    html = A.app.test_client().get("/discover?view=competitions").get_data(as_text=True)  # visitors too (A10 Guest)
    assert ">Discover</h1>" in html and "Open for registration" in html and "Discover cup" in html and "TOURNAMENT" in html
    full = org.get("/discover").get_data(as_text=True)
    assert "Teams near you" in full and "Open to visitors" in full and "Open for registration" in full
    assert "Teams near you" not in org.get("/discover?view=competitions").get_data(as_text=True)
    menu = org.get("/practices").get_data(as_text=True).split('id="crestMenu"', 1)[1]
    assert "COMPETITIONS" in menu and 'href="/competitions/%d"' % cid in menu and "Hosting" in menu
