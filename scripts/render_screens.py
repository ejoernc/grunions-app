#!/usr/bin/env python3
"""Render app pages as a signed-in member and screenshot them at 390x844, for matching Figma.

    python3 scripts/render_screens.py /practices?view=list /lineup --selector ".rg-month,.rg-mapmiss"

Seeds a temporary database (nothing touches real data), signs up a member, adds three practices across
two months, saves each page's HTML and a PNG to /tmp/screens, and prints the bounding box, font and color
of every element matching --selector. Needs: pip install playwright && playwright install chromium.
"""
import argparse, asyncio, datetime as dt, http.server, json, os, pathlib, re, sqlite3, sys, tempfile, threading

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = pathlib.Path("/tmp/screens-comp")


def render(paths, admin=False, going=False, as_email="", guest=False, poll=False, xb=False, email=False, series=False, team=False, visitor=False, typing=False, sql=()):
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
    names = ["Ana Kim", "Marco Ruiz", "Sam Lee", "Dana Park", "Nia Wells", "Jordan Tate", "Priya Shah", "Leo Grant", "Mia Chen",
             "Owen Ford", "Rosa Diaz", "Theo Banks", "Kai Moore", "Eva Lund", "Raj Patel", "Lena Fox", "Omar Said", "Ivy Cole"]
    people = [con.execute("INSERT INTO members(first,last,email,joined) VALUES(?,?,?,1)", (n.split()[0], n.split()[1], "p%d@example.com" % i)).lastrowid
              for i, n in enumerate(names)]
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
    # A practice that ended ten days ago, for the read-only practice chat (Figma A5 · 10). It is practice 6.
    old_ = con.execute("INSERT INTO practices(date,start,end,location,sport,title,activity_type) VALUES(?,?,?,?,?,?,?)",
                       ((t - dt.timedelta(days=10)).isoformat(), "19:00", "20:30", "Westminster HS", "Water Polo", "Tuesday practice", "practice")).lastrowid
    con.execute("INSERT INTO rsvps(practice_id,member_id,going) VALUES(?,?,1)", (old_, people[0]))
    for who, body, hm in [(people[1], "Lane lines are in. See everyone at 7.", "18:40"), (people[0], "Great practice tonight.", "20:45")]:
        con.execute("INSERT INTO messages(member_id, body, channel, at) VALUES(?,?,?,?)", (who, body, "practice:%d" % old_, (t - dt.timedelta(days=10)).isoformat() + " " + hm + ":00"))
    # Cleo is a cleared member who finished setup, so Schedule home opens at Half (Figma 81:127265).
    con.execute("UPDATE members SET setup_dismissed=1, usawp_number='1234567', usawp_status='verified', usawp_valid_until=? WHERE email='cleo@example.com'",
                ((t + dt.timedelta(days=300)).isoformat(),))
    # An announcement and a notice, for the Callout and Announcement components (Figma 81:127272 / 81:127273).
    cleo = con.execute("SELECT id FROM members WHERE email='cleo@example.com'").fetchone()[0]
    con.execute("INSERT INTO messages(member_id, body, announcement, channel) VALUES(?,?,1,'team')", (people[0], "Pool is 25 yards Thursday. Bring fins for the swim set."))
    con.execute("INSERT INTO notices(member_id, body) VALUES(?,?)", (cleo, "Saturday swim is cancelled: pool closed for maintenance."))
    # #everyone thread (Figma A5 · 2): theirs, a reaction, mine with Seen by, theirs again.
    today_iso = t.isoformat()
    for who, body, hm in [(people[1], "Caps at the pool tonight.", "16:16"), (people[2], "I can bring an extra cap.", "16:17"),
                          (people[3], "See you at Preview Pool.", "16:20"), (cleo, "Anyone bringing an extra cap?", "16:31"),
                          (people[4], "Caps are in the bin by lane 3.", "16:33")]:
        mid_ = con.execute("INSERT INTO messages(member_id, body, channel, at) VALUES(?,?,'team',?)", (who, body, today_iso + " " + hm + ":00")).lastrowid
        if body.startswith("See you"):
            for r_ in people[5:7]: con.execute("INSERT INTO reactions(message_id, member_id, emoji) VALUES(?,?,?)", (mid_, r_, "👍"))
    # Seen by (A5 · 5): when each teammate read up to the end of the thread, a few minutes apart.
    top_ = con.execute("SELECT MAX(id) FROM messages WHERE channel='team'").fetchone()[0]
    for i_, who in enumerate(people):
        con.execute("INSERT OR IGNORE INTO chat_read_marks(member_id, channel, upto, at) VALUES(?,?,?,?)",
                    (who, "team", top_, "%s 16:%02d:00" % (today_iso, 40 + 3 * i_ if 40 + 3 * i_ < 60 else 59)))
    # Lineup (Figma A4 81:1606): pinned interest-check tournament, then a social, a tournament and a volunteer day.
    for days, title, etype, sport, start, venue, city, intent, featured, going_n, int_n in [
            (12, "Long Beach Masters Water Polo Classic", "Tournament", "Water Polo", "08:00", "Belmont Plaza", "Long Beach", "considering", 1, 3, 9),
            (16, "Pizza night after practice", "Social", "", "20:45", "The Harp", "Huntington Beach", "", 0, 11, 0),
            (40, "Southwest Zone Championships", "Tournament", "Water Polo", "09:00", "Woollett Aquatics", "Irvine", "", 0, 8, 0),
            (44, "Beach cleanup", "Volunteer", "", "09:00", "Bolsa Chica", "Huntington Beach", "", 0, 6, 0)]:
        day_ = (t + dt.timedelta(days=days)).isoformat()
        eid = con.execute("""INSERT INTO lineup_events(kind,title,date,end_date,city,venue,start_time,event_type,sport,team_intent,featured,status,official)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,'published',1)""", (etype.lower(), title, day_, day_, city, venue, start, etype, sport, intent, featured)).lastrowid
        for i, mid in enumerate(people[:going_n + int_n]):
            con.execute("INSERT INTO lineup_rsvps(event_id,member_id,going,state) VALUES(?,?,?,?)", (eid, mid, int(i < going_n), "going" if i < going_n else "interested"))
    # Official event page (Figma 81:1610): registration + volunteer shifts on the Championships.
    con.execute("""UPDATE lineup_events SET end_time='17:00', cost='$40', capacity=24, reg_deadline=?, link='https://example.com/register'
        WHERE title='Southwest Zone Championships'""", ((t + dt.timedelta(days=27)).isoformat(),))
    champ = con.execute("SELECT id FROM lineup_events WHERE title='Southwest Zone Championships'").fetchone()[0]
    # Banner=Image (library 63:206): a synthetic pool photo on the Championships (no people in it).
    import shutil
    up = os.path.join(os.environ["DATA_DIR"], "uploads"); os.makedirs(up, exist_ok=True)
    shutil.copy(os.path.join(os.path.dirname(__file__), "fixtures", "banner-pool.webp"), os.path.join(up, "bannerpool0000000000000.webp"))
    con.execute("UPDATE lineup_events SET banner='bannerpool0000000000000.webp' WHERE id=?", (champ,))
    for st, en, ttl, cap in [("08:00", "11:00", "Timing table", 4), ("11:00", "14:00", "Hospitality", 3)]:
        con.execute("INSERT INTO lineup_shifts(event_id,start,end,title,capacity) VALUES(?,?,?,?,?)", (champ, st, en, ttl, cap))
    # Official channels for Channels (A5 · 31): by sport, by role (members can leave), picked people (coaches post).
    con.execute("""CREATE TABLE IF NOT EXISTS chat_channels(slug TEXT PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'official',
        created_by INTEGER, created_at TEXT, rules TEXT)""")
    for slug, rules in [("water-polo", '{"audience": "sport", "sport": "water-polo", "can_leave": false}'),
                        ("womens-open", '{"audience": "role", "role": "athlete", "can_leave": true}'),
                        ("carpool-fv", '{"audience": "people", "can_leave": true, "who_posts": "staff"}')]:
        con.execute("INSERT OR IGNORE INTO chat_channels(slug,title,kind,rules) VALUES(?,?,'official',?)", (slug, slug, rules))
    # Your week (A6 · 2): Ana comes Tue and Thu evenings and is away over the holidays.
    ana_ = con.execute("SELECT id FROM members WHERE first='Ana' AND last='Kim'").fetchone()
    if ana_:
        con.execute("UPDATE members SET avail_days='Tue,Thu' WHERE id=?", (ana_[0],))
        for wd_ in (1, 3):
            con.execute("INSERT INTO avail_windows(member_id, weekday, start, end) VALUES(?,?,?,?)", (ana_[0], wd_, "18:00", "21:00"))
        y_ = dt.date.today().year
        con.execute("INSERT INTO away_dates(member_id, start_date, end_date, note) VALUES(?,?,?,?)",
                    (ana_[0], "%d-12-20" % y_, "%d-01-02" % (y_ + 1), "Holidays"))
    if admin:  # --admin: Cleo is a club admin (coach and admin tools)
        con.execute("UPDATE members SET is_admin=1 WHERE id=?", (cleo,))
    if going:  # --going: Cleo said Going to the first practice
        con.execute("INSERT INTO rsvps(practice_id, member_id, going) VALUES((SELECT MIN(id) FROM practices), ?, 1)", (cleo,))
    seed_competitions(con, cleo, people, t)
    seed_checkin(con, cleo, people, t)
    # Personal messages (A5 · 23): two 1:1s with Cleo.
    for other_, body_, hm_ in [(people[1], "See you at 7.", "18:12"), (people[2], "Thanks for the ride!", "02:00")]:
        lo_, hi_ = sorted((cleo, other_))
        con.execute("INSERT INTO messages(member_id, body, channel, at) VALUES(?,?,?,?)", (other_, body_, "dm:%d:%d" % (lo_, hi_), t.isoformat() + " " + hm_ + ":00"))
    # Requests (A5 · 24): Cleo's open question to the coaches and a resolved one to the board.
    try:
        rq_ = con.execute("""INSERT INTO club_requests(member_id, audience, topic, subject, status, created_at, updated_at, last_side, staff_replied, sport)
            VALUES(?,?,?,?,?,?,?,?,?,?)""", (cleo, "coaches", "other", "Spare cap for Tuesday?", "open", t.isoformat() + " 16:00:00", t.isoformat() + " 16:00:00", "member", 0, "water-polo")).lastrowid
        con.execute("INSERT INTO messages(member_id, body, channel, at) VALUES(?,?,?,?)", (cleo, "Do we have a spare dark cap? Mine split.", "req:%d" % rq_, t.isoformat() + " 17:02:00"))
        # Assign (A5 · 36): Ana (head coach) and Marco (coach) picked it up; Jordan coaches too; Sam is on the board.
        names_ = {r_[1] + " " + r_[2]: r_[0] for r_ in con.execute("SELECT id, first, last FROM members")}
        for nm_ in ("Ana Kim", "Marco Ruiz", "Jordan Tate"):
            con.execute("UPDATE members SET role='coach' WHERE id=?", (names_.get(nm_),))
        con.execute("UPDATE members SET board_member=1 WHERE id=?", (names_.get("Sam Lee"),))
        con.execute("INSERT OR IGNORE INTO series_coaches(series_id, member_id, is_lead) VALUES(1, ?, 1)", (names_.get("Ana Kim"),))
        con.execute("INSERT OR IGNORE INTO practice_coaches(practice_id, member_id, is_lead) VALUES((SELECT MIN(id) FROM practices), ?, 1)", (names_.get("Ana Kim"),))
        con.execute("UPDATE club_requests SET assignees=?, assignee_id=? WHERE id=?",
                    (json.dumps([names_.get("Ana Kim"), names_.get("Marco Ruiz")]), names_.get("Ana Kim"), rq_))
        rid_ = con.execute("""INSERT INTO club_requests(member_id, audience, topic, subject, status, created_at, updated_at, last_side, staff_replied, resolved_by, resolved_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)""", (cleo, "board", "other", "Locker room code", "resolved", "2026-11-01 16:00:00", "2026-11-02 16:00:00", "staff", 1, people[0], "2026-11-02T18:00:00")).lastrowid
    except Exception as exc_:
        print("requests seed skipped:", exc_)
    if poll:  # --poll: Cleo's poll in #everyone, 7 voted (Figma A5 · 14)
        import polls as P
        P.ensure(con)
        ends = (t + dt.timedelta(days=(4 - t.weekday()) % 7 or 7)).isoformat() + "T21:00"
        pid_ = P.create(con, "team", cleo, "Which night works for the social?", False, ends,
                        [{"text": "Which night works for the social?", "multi": False, "options": ["Thursday", "Friday", "Saturday"]}], t.isoformat() + "T08:39")
        mid_ = con.execute("INSERT INTO messages(member_id, body, channel, at, poll_id) VALUES(?,?,?,?,?)", (cleo, "Vote by Wednesday!", "team", t.isoformat() + " 16:40:00", pid_)).lastrowid
        con.execute("UPDATE polls SET message_id=? WHERE id=?", (mid_, pid_))
        qid_ = con.execute("SELECT id FROM poll_questions WHERE poll_id=?", (pid_,)).fetchone()[0]
        opts_ = [r[0] for r in con.execute("SELECT id FROM poll_options WHERE question_id=? ORDER BY ord", (qid_,))]
        for i_, who in enumerate(people[:7]):
            con.execute("INSERT INTO poll_votes(question_id, option_id, member_id, at) VALUES(?,?,?,?)", (qid_, opts_[0 if i_ < 4 else (1 if i_ < 6 else 2)], who, t.isoformat()))
    con.commit(); con.close()
    if series:  # --series: a Tuesday series (1) with two posted dates, people going, and one skipped date (Figma A8 Manage series)
        sc = sqlite3.connect(A.DB)
        tue = t + dt.timedelta(days=(1 - t.weekday()) % 7 or 7)
        sc.execute("INSERT OR REPLACE INTO practice_series(id, weekdays, start, end, location, start_date) VALUES(1,'1','19:00','20:30','Westminster HS',?)", (tue.isoformat(),))
        for k_ in range(2):
            day_ = (tue + dt.timedelta(days=7 * k_)).isoformat()
            pid_ = sc.execute("INSERT OR IGNORE INTO practices(date, start, end, location, series_id) VALUES(?,?,?,?,1)", (day_, "19:00", "20:30", "Westminster HS")).lastrowid
            for mid_ in range(1, 13 - 8 * k_):
                sc.execute("INSERT OR IGNORE INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (pid_, mid_))
        sc.execute("INSERT OR IGNORE INTO series_skips(series_id, date) VALUES(1,?)", ((tue + dt.timedelta(days=14)).isoformat(),))
        sc.commit(); sc.close()
    if team:  # --team: the public team page on (D-091), Figma A10 Guest Group page: About text, a board member, practice days
        with A.app.test_request_context():
            xp = A.pf(); xp.execute("UPDATE groups SET public_page=1, city='Huntington Beach', description='Adults 18+, every level' WHERE slug='grunions'"); xp.commit()
        tc = sqlite3.connect(A.DB)
        tc.execute("UPDATE members SET board_member=1 WHERE email IN ('p0@example.com','p1@example.com')")
        tc.commit(); tc.close()
    if email:  # --email: a draft (Header · Text · Practice, id 1) and a sent email with opens and a bounce (id 2), Figma A9 Email
        import clubemail as CE, json as _j
        ec = sqlite3.connect(A.DB); ec.row_factory = sqlite3.Row; CE.ensure(ec)
        e1 = CE.create(ec, 1, "")
        CE.save(ec, e1, subject="December newsletter", blocks=_j.dumps([{"kind": "header", "tone": "lime", "kicker": "NEWS", "title": "Happy holidays, Grunions"},
                {"kind": "text", "body": "Thanks for a great season. Here's what's coming."}, {"kind": "practice", "practice_id": 1}]))
        e2 = CE.create(ec, 1, "")
        CE.save(ec, e2, subject="Holiday party", status="sent", sent_at=(t - dt.timedelta(days=10)).isoformat() + "T18:00:00+00:00",
                blocks=_j.dumps([{"kind": "text", "body": "See you there."}]))
        ec.execute("UPDATE club_emails SET sent_at=? WHERE id=?", ((t - dt.timedelta(days=10)).isoformat() + "T18:00:00+00:00", e2))
        mem = ec.execute("SELECT * FROM members WHERE email LIKE 'p%@example.com' ORDER BY id").fetchall()
        CE.stage_recipients(ec, e2, mem)
        rec = ec.execute("SELECT id FROM club_email_recipients WHERE email_id=? ORDER BY id", (e2,)).fetchall()
        for i_, r_ in enumerate(rec):
            ec.execute("UPDATE club_email_recipients SET sent_at='2026-12-01T18:00:00', opened_at=?, clicked_at=?, bounced=? WHERE id=?",
                       ("2026-12-01T19:00:00" if i_ < 12 else None, "2026-12-01T19:05:00" if i_ < 5 else None, "mailbox full" if i_ == 17 else "", r_[0]))
        e3 = CE.create(ec, 1, "weekly")  # Weekly roundup (3): two birthdays this week
        CE.save(ec, e3, subject="This week at Grunions", repeat_on=1, repeat_day=0, repeat_time="08:00")
        for off_, em_ in ((2, "p0@example.com"), (5, "p2@example.com")):
            bd_ = t + dt.timedelta(days=off_)
            ec.execute("UPDATE members SET birth_date=? WHERE email=?", ("1988-%02d-%02d" % (bd_.month, bd_.day), em_))
        ec.commit(); ec.close()
    if xb:  # --xb: a board-to-board thread (D-083) Grunions started with Surf City Masters joined and Harbor Seals invited
        os.environ["REGULARS_DEMO_GROUPS"] = "1"
        import xthreads, platform_groups as PG
        with A.app.test_request_context():
            A.pf()
            xp = PG.connect(A.PLATFORM_DB); xthreads.ensure(xp)
            tid = xthreads.create(xp, "Bay Area boards", "League dates, pool time and shared refs", "grunions")
            xthreads.invite(xp, tid, "surf-city-masters", "grunions"); xthreads.answer(xp, tid, "surf-city-masters", True)
            xthreads.invite(xp, tid, "harbor-seals", "grunions")
            xthreads.post(xp, tid, "surf-city-masters", 1, "Dana R. · Surf City Masters", "DR", "Pool time Saturday 7–9 works for us.")
            xp.commit(); xp.close()
        sqlite3.connect(A.DB).execute("UPDATE members SET board_member=1 WHERE email='cleo@example.com'").connection.commit()
    if as_email:  # --as EMAIL: the same pages as another seeded member (p0@example.com is Ana Kim)
        with c.session_transaction() as s_:
            s_["mid"] = sqlite3.connect(A.DB).execute("SELECT id FROM members WHERE email=?", (as_email,)).fetchone()[0]
    if guest:  # --guest: signed out
        c = A.app.test_client()
    if visitor:  # --visitor: a Regulars account with no club (D-093) wrote to the board; the board answered (vreq 1)
        import visitors as V
        with A.app.test_request_context():
            xp = A.pf(); V.ensure(xp)
            xp.execute("INSERT OR IGNORE INTO accounts(email, first, last) VALUES('jamie.visitor@example.com','Jamie','Rivera')")
            rid = V.create(xp, "grunions", "board", "jamie.visitor@example.com", "Jamie Rivera", "Trying a practice first?",
                           "I played in college. Can I come to a practice before I join?")
            V.reply(xp, rid, "club", "Marcus Ruiz", "Of course! Come Tuesday at 6:30. Bring a dark and a light cap.")
        if guest:
            with c.session_transaction() as s_:
                s_["acct"] = "jamie.visitor@example.com"
    for stmt in sql:  # --sql: extra setup for one render (e.g. make someone a coach)
        sc_ = sqlite3.connect(A.DB); sc_.execute(stmt); sc_.commit(); sc_.close()
    if typing:  # --typing: Ana K. is typing in the team chat (A5 · 6b), held for 10 minutes
        A._typing[("grunions", "team")] = {people[0]: ("Ana K.", "AK", __import__("time").time() + 600)}
    OUT.mkdir(exist_ok=True)
    (OUT / "static").unlink(missing_ok=True); (OUT / "static").symlink_to(ROOT / "static")
    names = []
    for p in paths:
        name = re.sub(r"[^a-z0-9]+", "-", p.lower()).strip("-") or "home"
        html = c.get(p).get_data(as_text=True)
        # Logged-in images (banners) don't load from the static copy: save each one next to the page and point at it.
        for src in sorted(set(re.findall(r"/lineup-image/\d+", html))):
            img = c.get(src)
            if img.status_code == 200:
                local = "img-" + src.strip("/").replace("/", "-") + ".webp"
                (OUT / local).write_bytes(img.get_data())
                html = html.replace(src, "/" + local)
        (OUT / (name + ".html")).write_text(html, encoding="utf-8")
        names.append(name)
    global CLIENT
    CLIENT = c  # pages that load data with fetch (chat messages, polls) are answered by the signed-in test client
    return names


CLIENT = None


def seed_checkin(con, cleo, people, t):
    """A7 Check-in states on tomorrow's practice: most going are cleared (SafeSport done), one expiring, one not
    cleared, three checked in (a drop-in, a guest, a member), one Pass, and a staff note."""
    ss = con.execute("SELECT id FROM requirements WHERE lower(name) LIKE '%safesport%'").fetchone()
    if ss:
        for i, mid in enumerate(people[:11]):
            exp = (t + dt.timedelta(days=5 if i == 3 else 300)).isoformat()
            con.execute("INSERT OR REPLACE INTO member_reqs(member_id, req_id, completed_on, expires_on, source) VALUES(?,?,?,?,'manual')",
                        (mid, ss[0], (t - dt.timedelta(days=60)).isoformat(), exp))
    day1 = (t + dt.timedelta(days=1)).isoformat()
    for mid, visit, hm in ((people[2], "drop_in", "02:24"), (people[5], "guest", "02:20"), (people[6], None, "02:18")):
        con.execute("INSERT OR IGNORE INTO checkins(member_id, practice_date, location, at, visit, by_id) VALUES(?,?,?,?,?,?)",
                    (mid, day1, "Westminster HS", "%s %s:00" % ((t + dt.timedelta(days=2)).isoformat(), hm), visit, cleo))
    pid = con.execute("SELECT id FROM practices WHERE date=? ORDER BY id LIMIT 1", (day1,)).fetchone()[0]
    con.execute("INSERT OR REPLACE INTO rsvps(practice_id, member_id, going) VALUES(?,?,0)", (pid, people[13]))
    con.execute("UPDATE members SET staff_notes='Working on eggbeater · prefers left side', pronouns='she/her', show_pronouns=1 WHERE id=?", (people[0],))
    # A9 pricing: an approval plan with a pending request (people[1]) and owed charges for people[0]
    aid_plan = con.execute("""INSERT INTO payment_plans(name, kind, active, audience, approvers, approval_lasts, activities)
        VALUES('Financial aid membership','monthly',1,'approved','admins_coaches','1y','practice')""").lastrowid
    q1 = con.execute("INSERT INTO plan_questions(plan_id, prompt, kind, sort) VALUES(?,?,?,1)", (aid_plan, "Do you need help paying dues?", "yesno")).lastrowid
    q2 = con.execute("INSERT INTO plan_questions(plan_id, prompt, kind, sort, required) VALUES(?,?,?,2,0)", (aid_plan, "About their situation", "short")).lastrowid
    import json as _json
    con.execute("INSERT INTO plan_applications(plan_id, member_id, answers, status) VALUES(?,?,?,'pending')",
                (aid_plan, people[1], _json.dumps({str(q1): "Yes", str(q2): "Between jobs since October. I can pay $20 a month."})))
    cat = con.execute("SELECT id FROM lineup_categories ORDER BY id LIMIT 1").fetchone()
    if cat:
        con.execute("""INSERT INTO lineup_events(title, kind, category_id, status, date, start, venue, description, created_by, submitted_at)
            VALUES('Beach BBQ','social',?,'pending',?,'16:00','Golden Gardens','Bring a side; grills at shelter 2',?,?)""",
                    (cat[0], (t + dt.timedelta(days=20)).isoformat(), people[4], t.isoformat()))
    for amt, label, st in ((6000, "Annual club fee", "owed"), (2000, "Drop-in", "owed"), (4500, "Monthly Membership", "paid")):
        con.execute("INSERT INTO charges(member_id, amount_cents, reason, label, due_date, status, paid_how, at) VALUES(?,?,?,?,?,?,?,?)",
                    (people[0], amt, "plan" if st == "paid" else "session", label, day1, st, "by hand" if st == "paid" else None, day1 + " 10:00:00"))


def seed_competitions(con, cleo, people, t):
    """A11 demo (Figma 70:2 … 71:3300): Cleo organizes the Harbor Regulars Invitational (live, Open + Women's) and a
    Spring league draft; Ana organizes the Bay Club Scrimmage Series, hosted by an organization, where Cleo's team plays."""
    import competitions as cm
    cm.ensure(con)
    day = lambda n: (t + dt.timedelta(days=n)).isoformat()
    now = t.isoformat() + "T09:00:00"
    hid = con.execute("""INSERT INTO competitions(name, kind, venue, city, starts, ends, status, step, format, base_fee_cents, created_by, created_at, tone)
        VALUES('Harbor Regulars Invitational','tournament','Oakland Aquatic Center','Oakland',?,?,'live',5,'both',40000,?,?,'mango')""",
                      (day(20), day(21), cleo, now)).lastrowid
    for sp, nm, ev, gd, rl in (("water-polo", "Water polo", "[]", "[]", "[]"), ("swimming", "Swimming", json.dumps(list(cm.SWIM_EVENTS)),
                                json.dumps(list(cm.SWIM_GENDERS)), json.dumps(["200 free relay", "200 medley relay", "Mixed 200 free relay", "Mixed 200 medley relay"]))):
        con.execute("INSERT INTO competition_sports(competition_id, sport, name, events, genders, relays) VALUES(?,?,?,?,?,?)", (hid, sp, nm, ev, gd, rl))
    op = con.execute("INSERT INTO competition_divisions(competition_id, sport, name, spots, ord) VALUES(?,?,?,?,0)", (hid, "water-polo", "Open", 6)).lastrowid
    wo = con.execute("INSERT INTO competition_divisions(competition_id, sport, name, spots, ord) VALUES(?,?,?,?,1)", (hid, "water-polo", "Women’s", 6)).lastrowid
    con.execute("INSERT INTO competition_windows(competition_id, name, until, fee_cents) VALUES(?,?,?,35000)", (hid, "Early", day(5)))
    con.execute("INSERT INTO competition_windows(competition_id, name, until, fee_cents) VALUES(?,?,?,40000)", (hid, "Regular", day(15)))
    con.execute("INSERT INTO competition_addons(competition_id, name, fee_cents) VALUES(?,?,2500)", (hid, "Team dinner"))
    ids = {}
    for name, div, cap, host, status, fee, window, roster in (("Grunions", op, people[3], 0, "paid", 35000, "Early", people[3:8]),
                                                            ("Squid", op, people[8], 0, "paid", 40000, "", people[8:11]),
                                                            ("Bay Club", op, people[11], 0, "owed", 40000, "", people[11:13]),
                                                            ("Harbor Regulars", op, cleo, 1, "", 0, "", [cleo]),
                                                            ("Riptide", wo, people[13], 0, "paid", 40000, "", people[13:15]),
                                                            ("Tide Pool", wo, people[15], 0, "paid", 40000, "", people[15:17])):
        tid = con.execute("INSERT INTO competition_teams(competition_id, division_id, name, captain_id, is_host, fee_cents, window, created_at) VALUES(?,?,?,?,?,?,?,?)",
                          (hid, div, name, cap, host, fee, window, now)).lastrowid
        ids[name] = tid
        for mid in roster:
            con.execute("INSERT OR IGNORE INTO competition_players(team_id, member_id, joined_at) VALUES(?,?,?)", (tid, mid, now))
        if fee:
            con.execute("INSERT INTO charges(member_id, event_ref, amount_cents, reason, label, status, at) VALUES(?,?,?,'competition',?,?,?)",
                        (cap, "competition:%d:team:%d" % (hid, tid), fee, name + " team fee", status, now))
    # Cleared players everywhere except two on Squid (Needs you › 2 players not cleared).
    con.execute("UPDATE members SET usawp_status='verified', usawp_number='1000000', usawp_valid_until=? WHERE id IN (%s)" % ",".join("?" * len(people)),
                [day(300)] + people)
    con.execute("UPDATE members SET usawp_status='unknown', usawp_valid_until=NULL WHERE id IN (?,?)", (people[9], people[10]))
    for home, away, pool, start, hs, as_, fin in (("Harbor Regulars", "Bay Club", "Pool B", "09:00", 8, 6, 1), ("Grunions", "Harbor Regulars", "Pool A", "09:45", 5, 7, 1),
                                                  ("Squid", "Bay Club", "Pool B", "10:15", None, None, 0), ("Grunions", "Squid", "Pool A", "11:00", None, None, 0),
                                                  ("Harbor Regulars", "Bay Club", "Pool B", "11:00", None, None, 0)):
        con.execute("INSERT INTO competition_games(competition_id, division_id, home_id, away_id, pool, day, start, home_score, away_score, final) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (hid, op, ids[home], ids[away], pool, day(20), start, hs, as_, fin))
    con.execute("INSERT INTO competitions(name, kind, status, step, created_by, created_at, tone) VALUES('Spring league','league','draft',3,?,?,'sky')", (cleo, now))
    bid = con.execute("""INSERT INTO competitions(name, kind, host_mode, host_org, venue, city, starts, ends, status, step, format, base_fee_cents, created_by, created_at, tone)
        VALUES('Bay Club Scrimmages','tournament','org','Bay Club Water Polo','Bay Club Pool','Oakland',?,?,'live',5,'rr',0,?,?,'aqua')""",
                      (day(9), day(9), people[0], now)).lastrowid
    con.execute("INSERT INTO competition_sports(competition_id, sport, name) VALUES(?,?,?)", (bid, "water-polo", "Water polo"))
    bd = con.execute("INSERT INTO competition_divisions(competition_id, sport, name, spots) VALUES(?,?,?,4)", (bid, "water-polo", "Open")).lastrowid
    bids = {}
    for name, cap in (("Bay Club", people[0]), ("Grunions", cleo), ("Squid", people[8]), ("Harbor Regulars", people[2])):
        bids[name] = con.execute("INSERT INTO competition_teams(competition_id, division_id, name, captain_id, is_host, created_at) VALUES(?,?,?,?,?,?)",
                                 (bid, bd, name, cap, int(name == "Bay Club"), now)).lastrowid
        con.execute("INSERT INTO competition_players(team_id, member_id, joined_at) VALUES(?,?,?)", (bids[name], cap, now))
    con.execute("INSERT INTO competition_games(competition_id, division_id, home_id, away_id, pool, day, start) VALUES(?,?,?,?,'',?,'10:00')",
                (bid, bd, bids["Bay Club"], bids["Grunions"], day(9)))




async def _api(route):
    """Answer /api/* and other app GETs the page fetches from the signed-in Flask test client."""
    from urllib.parse import urlsplit
    u = urlsplit(route.request.url)
    r = CLIENT.open(u.path + (("?" + u.query) if u.query else ""), method=route.request.method,
                    data=route.request.post_data_buffer, headers={"Content-Type": route.request.headers.get("content-type", ""), "X-CSRF": route.request.headers.get("x-csrf", "")})
    keep = {k: v for k, v in r.headers.items() if k.lower() in ("content-type", "x-chat-seen", "x-chat-typing")}
    await route.fulfill(status=r.status_code, body=r.get_data(), headers=keep or {"Content-Type": "text/plain"})


# Requests the static page makes back to the app, answered by the signed-in test client.
APP_ROUTES = [
    "**/api/**",
    "**/app.css*",  # D-100: the shared stylesheet comes from the app
    "**/manage/area/**",  # desktop list pane loads its list with fetch (D-090)
    "**/practices/*?panel=1",  # desktop event panel (D-090)
    "**/lineup/*?panel=1",
    "**/chat/person/**",  # person sheets load with fetch (data-push)
    "**/members/*/notes**",
    "**/members/*/charges**",
    "**/plan-requests/**",
    "**/me/owe**",
]


def serve():
    """Serve the rendered pages from OUT on a free local port; returns the server (call .shutdown())."""
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):  # one line per static file drowns the measurements
            pass
    handler = lambda *a, **k: Quiet(*a, directory=str(OUT), **k)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


async def new_page(browser, size):
    pg = await browser.new_page(viewport={"width": size[0], "height": size[1]}, device_scale_factor=1 if size[0] > 600 else 2)
    if CLIENT is not None:
        for pattern in APP_ROUTES:
            await pg.route(pattern, _api)
    return pg


async def shoot(names, selector, wait, full=False, open_id="", size=(390, 844), click=""):
    from playwright.async_api import async_playwright
    srv = serve()
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await new_page(b, size)
        for n in names:
            await pg.goto("http://127.0.0.1:%d/%s.html" % (srv.server_port, n))
            await pg.wait_for_timeout(wait)  # the launch splash
            if click:  # --click: tap this element (e.g. a row that opens a sheet), then wait
                await pg.click(click); await pg.wait_for_timeout(900)
            if open_id:  # --open: show a sheet (dialog id) before the screenshot
                await pg.evaluate("""id => { const d = document.getElementById(id); if (!d) return;
                    const t = document.querySelector('[data-open-dialog="' + id + '"]'); if (t) { t.click(); return; }
                    if (window.grunionsOpenSheet && d.classList.contains('botsheet')) grunionsOpenSheet(d); else d.showModal(); }""", open_id)
                await pg.wait_for_timeout(400)
                await pg.wait_for_timeout(600)
            await pg.screenshot(path=str(OUT / (n + ".png")), full_page=full)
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
    ap.add_argument("--full", action="store_true", help="full-page screenshot")
    ap.add_argument("--admin", action="store_true", help="sign in as a club admin")
    ap.add_argument("--going", action="store_true", help="answer Going to the first practice")
    ap.add_argument("--open", default="", help="dialog id to open before the screenshot")
    ap.add_argument("--as", dest="who", default="", help="render as this seeded member's email (p0@example.com = Ana Kim)")
    ap.add_argument("--guest", action="store_true", help="render signed out")
    ap.add_argument("--poll", action="store_true", help="add a poll to #everyone (7 voted)")
    ap.add_argument("--xb", action="store_true", help="add a board-to-board thread (xb:1)")
    ap.add_argument("--email", action="store_true", help="add a draft (1) and a sent email (2)")
    ap.add_argument("--series", action="store_true", help="add a Tuesday series (1) with a skipped date")
    ap.add_argument("--team", action="store_true", help="turn the public team page on (/t/grunions)")
    ap.add_argument("--sql", action="append", default=[], help="SQL to run on the club database before rendering")
    ap.add_argument("--typing", action="store_true", help="someone typing in the team chat")
    ap.add_argument("--visitor", action="store_true", help="a visitor message to the board (1); with --guest, signed in as that visitor")
    ap.add_argument("--click", default="", help="CSS selector to click before the screenshot")
    ap.add_argument("--size", default="390x844", help="viewport, e.g. 1280x800 (desktop) or 1112x834 (tablet)")
    a = ap.parse_args()
    asyncio.run(shoot(render(a.paths, a.admin, a.going, a.who, a.guest, a.poll, a.xb, a.email, a.series, a.team, a.visitor, a.typing, tuple(a.sql)), a.selector, a.wait, a.full, a.open, tuple(int(x) for x in a.size.split("x")), a.click))
