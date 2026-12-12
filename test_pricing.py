"""Pricing structure (docs/features/pricing-and-payments.md): Track charges is off by default; when on, Going and
check-in write session charges to one ledger using the cheapest plan (D-045)."""
import os
import tempfile
import itertools
import datetime as dt

_n = itertools.count()

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"

import app as A
import pricing


def _setup():
    with A.app.app_context():
        d = A.db()
        n = next(_n)
        day = (A.today_pt() + dt.timedelta(days=2)).isoformat()
        mid = d.execute("INSERT INTO members(first,last,email,joined) VALUES('Pat','Price',?,1)", ("pat%d@example.com" % n,)).lastrowid
        pid = d.execute("INSERT INTO practices(date,start,end,location,sport,title,activity_type) VALUES(?,?,?,?,?,?,?)",
                        (day, "19:00", "20:30", "Pool %d" % n, "Water Polo", "Price test", "practice")).lastrowid
        d.commit()
        return mid, pid, day


def _plan(d, name, kind, cents, **cols):
    pid = d.execute("INSERT INTO payment_plans(name, kind, sports, activities, active) VALUES(?,?,'water-polo','practice',1)", (name, kind)).lastrowid
    d.execute("INSERT INTO payment_prices(plan_id, amount_cents, effective_on) VALUES(?,?,'2000-01-01')", (pid, cents))
    for k, v in cols.items():
        d.execute("UPDATE payment_plans SET %s=? WHERE id=?" % k, (v, pid))
    return pid


def test_nothing_is_charged_until_track_charges_is_on():
    mid, pid, _ = _setup()
    with A.app.app_context():
        d = A.db()
        assert not pricing.tracking(d)
        assert A.price_session(d, mid, pid, "going") is None
        assert not pricing.member_charges(d, mid)


def test_going_charges_the_drop_in_and_a_membership_covers_it():
    mid, pid, day = _setup()
    with A.app.app_context():
        d = A.db()
        pricing.set_tracking(d, True)
        d.execute("UPDATE payment_plans SET active=0 WHERE kind='drop_in'")
        _plan(d, "Test drop-in", "drop_in", 2000)
        cid = A.price_session(d, mid, pid, "going")
        row = d.execute("SELECT * FROM charges WHERE id=?", (cid,)).fetchone()
        assert row["amount_cents"] == 2000 and row["status"] == "owed" and row["due_date"] == day
        assert A.price_session(d, mid, pid, "going") is None  # once per event
        pricing.void_session(d, mid, pid)
        assert d.execute("SELECT status FROM charges WHERE id=?", (cid,)).fetchone()[0] == "void"
        # a 20% membership: the cheapest plan pays
        mem = _plan(d, "Part membership", "monthly", 4000, discount_kind="percent", discount_value=20)
        d.execute("INSERT INTO access_entitlements(member_id, plan_id, status) VALUES(?,?,'active')", (mid, mem))
        cid = A.price_session(d, mid, pid, "going")
        assert d.execute("SELECT amount_cents, plan_id FROM charges WHERE id=?", (cid,)).fetchone()[:] == (1600, mem)
        pricing.set_tracking(d, False); d.commit()


def test_custom_price_free_and_check_in_timing():
    mid, pid, _ = _setup()
    with A.app.app_context():
        d = A.db()
        pricing.set_tracking(d, True)
        d.execute("UPDATE practices SET price_mode='free' WHERE id=?", (pid,))
        cid = A.price_session(d, mid, pid, "going")
        assert d.execute("SELECT amount_cents FROM charges WHERE id=?", (cid,)).fetchone()[0] == 0
        pricing.void_session(d, mid, pid)
        d.execute("UPDATE practices SET price_mode='custom', price_cents=1500, members_covered=0, charge_on='checkin' WHERE id=?", (pid,))
        assert A.price_session(d, mid, pid, "going") is None  # charged at check-in instead
        cid = A.price_session(d, mid, pid, "checkin", by_id=mid)
        assert d.execute("SELECT amount_cents FROM charges WHERE id=?", (cid,)).fetchone()[0] == 1500
        pricing.settle(d, cid, "paid", mid)
        assert d.execute("SELECT status, paid_how FROM charges WHERE id=?", (cid,)).fetchone()[:] == ("paid", "by hand")
        assert pricing.balance(d, mid)["owed"] == 0
        pricing.set_tracking(d, False); d.commit()


def test_end_of_period_charges_are_upcoming_until_the_period_ends():
    mid, pid, _ = _setup()
    with A.app.app_context():
        d = A.db()
        pricing.set_tracking(d, True)
        mem = _plan(d, "Pay monthly", "monthly", 0, discount_kind="dollar", discount_value=500, charge_on="period", charge_period="month")
        d.execute("UPDATE payment_plans SET active=0 WHERE kind='drop_in'")
        _plan(d, "Drop-in 20", "drop_in", 2000)
        d.execute("INSERT INTO access_entitlements(member_id, plan_id, status) VALUES(?,?,'active')", (mid, mem))
        cid = A.price_session(d, mid, pid, "going")
        row = d.execute("SELECT amount_cents, due_date FROM charges WHERE id=?", (cid,)).fetchone()
        assert row["amount_cents"] == 1500 and row["due_date"] >= A.today_pt().isoformat()
        pricing.set_tracking(d, False); d.commit()


def test_schema_is_additive_and_the_merge_runs_once():
    with A.app.app_context():
        d = A.db()
        cols = {r[1] for r in d.execute("PRAGMA table_info(practices)")}
        assert {"price_mode", "price_cents", "members_covered", "charge_on"} <= cols
        assert d.execute("SELECT 1 FROM club_meta WHERE key='charges_merge_v1'").fetchone()
        n = d.execute("SELECT COUNT(*) FROM charges").fetchone()[0]
        pricing.ensure_schema(d)
        assert d.execute("SELECT COUNT(*) FROM charges").fetchone()[0] == n


def _admin():
    import re
    c = A.app.test_client()
    with A.app.app_context():
        d = A.db()
        mid = d.execute("INSERT INTO members(first,last,email,joined,is_admin) VALUES('Ada','Admin',?,1,1)", ("ada%d@example.com" % next(_n),)).lastrowid
        d.commit()
    with c.session_transaction() as s:
        s["mid"] = mid
    tok = re.search(r'name=csrf value="([^"]+)"', c.get("/manage/club/plans").get_data(as_text=True)).group(1)
    return c, tok


def test_a9_pricing_saves_each_plan_type_and_its_rules():
    c, tok = _admin()
    with A.app.app_context():
        prog = str(A.db().execute("SELECT id FROM programs ORDER BY id LIMIT 1").fetchone()[0])
    page = c.get("/manage/club/plans").get_data(as_text=True)
    assert "Add a plan" in page and "Track charges" in page and "What kind of plan?" not in page and "Session pack" in page
    base = dict(csrf=tok, section="v3", active="1", program=prog)
    c.post("/manage/club/plans/new", data=dict(base, kind="monthly", name="Quarter aid membership", price="45", frequency="quarter", activity_practice="1",
                                              covers="part", discount_kind="dollar", discount_value="5", charge_on="period", charge_period="week",
                                              rules_default="1", is_default="1", audience="approved", approval_lasts="1y", approvers="admins_coaches"))
    c.post("/manage/club/plans/new", data=dict(base, kind="fee", name="Annual club fee", price="60", frequency="year", rules_fee="1",
                                              required="1", due="date", due_date="2027-01-01", audience="everyone"))
    c.post("/manage/club/plans/new", data=dict(base, kind="pass", name="Ten pass", price="150", length_sessions="10", within="time", months="3", audience="everyone"))
    with A.app.app_context():
        d = A.db()
        m = d.execute("SELECT * FROM payment_plans WHERE name='Quarter aid membership'").fetchone()
        assert (m["frequency"], m["discount_kind"], m["discount_value"], m["charge_on"], m["charge_period"]) == ("quarter", "dollar", 500, "period", "week")
        assert m["is_default"] == 1 and m["audience"] == "approved" and m["approvers"] == "admins_coaches" and m["approval_lasts"] == "1y"
        f = d.execute("SELECT * FROM payment_plans WHERE name='Annual club fee'").fetchone()
        assert f["kind"] == "fee" and f["required"] == 1 and f["due_rule"] == "2027-01-01"
        p = d.execute("SELECT * FROM payment_plans WHERE name='Ten pass'").fetchone()
        assert p["length_sessions"] == 10 and p["length_days"] == 90
        mid_plan = m["id"]
    c.post("/manage/club/plans/%d/questions/new" % mid_plan, data=dict(csrf=tok, prompt="Do you need help paying dues?", kind="yesno", required="1"))
    editor = c.get("/manage/club/plans/%d" % mid_plan).get_data(as_text=True)
    assert "Do you need help paying dues?" in editor and "Yes or no · required" in editor and "Who approves" in editor
    listing = c.get("/manage/club/plans").get_data(as_text=True)
    assert "needs approval · admins and coaches approve" in listing and "default" in listing and "$60/yr" in listing
    c.post("/manage/club/plans/tracking", data=dict(csrf=tok, track="1"))
    with A.app.app_context():
        assert pricing.tracking(A.db())
        pricing.set_tracking(A.db(), False); A.db().commit()


def test_requests_review_and_change_plan_and_charges_settle():
    c, tok = _admin()
    mid, pid, day = _setup()
    with A.app.app_context():
        d = A.db()
        aid_plan = d.execute("INSERT INTO payment_plans(name, kind, active, audience, approvers, approval_lasts) VALUES('Aid plan','monthly',1,'approved','admins','1y')").lastrowid
        q = d.execute("INSERT INTO plan_questions(plan_id, prompt, kind) VALUES(?,?,'yesno')", (aid_plan, "Need help?")).lastrowid
        aid = d.execute("INSERT INTO plan_applications(plan_id, member_id, answers, status) VALUES(?,?,?, 'pending')", (aid_plan, mid, '{"%d": "Yes"}' % q)).lastrowid
        other = d.execute("INSERT INTO plan_applications(plan_id, member_id, status) VALUES(?,?,'pending')", (aid_plan, mid)).lastrowid
        ch = pricing.add_charge(d, mid, 2000, "session", "Drop-in", "practice:%d" % pid, due_date=day)
        d.commit()
    sheet = c.get("/plan-requests/%d?sheet=1" % aid).get_data(as_text=True)
    assert "Review request" in sheet and "Yes" in sheet and ">Approve<" in sheet and "data-push" in sheet
    assert "Put Pat on" in c.get("/plan-requests/%d?sheet=1&change=1" % aid).get_data(as_text=True)
    c.post("/plan-requests/%d" % aid, data=dict(csrf=tok, action="approve", note="Welcome aboard"))
    with A.app.app_context():
        d = A.db()
        r = d.execute("SELECT status, expires FROM plan_applications WHERE id=?", (aid,)).fetchone()
        assert r["status"] == "approved" and r["expires"]
        assert d.execute("SELECT 1 FROM plan_people WHERE plan_id=? AND member_id=?", (aid_plan, mid)).fetchone()
        new = d.execute("SELECT id FROM payment_plans WHERE COALESCE(archived,0)=0 AND id!=? ORDER BY id LIMIT 1", (aid_plan,)).fetchone()[0]
    c.post("/plan-requests/%d" % other, data=dict(csrf=tok, action="change", new_plan=new))
    with A.app.app_context():
        assert A.db().execute("SELECT status, new_plan_id FROM plan_applications WHERE id=?", (other,)).fetchone()[:] == ("changed", new)
    charges = c.get("/members/%d/charges?sheet=1" % mid).get_data(as_text=True)
    assert "$20" in charges and "Mark paid" in charges and "Waive" in charges
    c.post("/members/%d/charges" % mid, data=dict(csrf=tok, action="paid", charge=ch))
    with A.app.app_context():
        assert A.db().execute("SELECT status FROM charges WHERE id=?", (ch,)).fetchone()[0] == "paid"


def test_the_merge_does_not_turn_pending_payment_checks_into_debts():
    """Live data (Dec 11): 22 'says already registered' checks became $0 Owed charges. They stay in their queue."""
    import sqlite3, tempfile, os
    d = sqlite3.connect(os.path.join(tempfile.mkdtemp(), "m.db")); d.row_factory = sqlite3.Row
    d.execute("CREATE TABLE payment_records(id INTEGER PRIMARY KEY, member_id INT, plan_id INT, practice_id INT, amount_cents INT, note TEXT, at TEXT)")
    d.execute("CREATE TABLE payment_checks(id INTEGER PRIMARY KEY, member_id INT, practice_id INT, plan_id INT, status TEXT, note TEXT, at TEXT)")
    d.execute("CREATE TABLE practices(id INTEGER PRIMARY KEY, date TEXT)")
    d.execute("INSERT INTO payment_records(member_id, plan_id, practice_id, amount_cents, note, at) VALUES(1, 1, NULL, 1500, 'Paid', '2026-11-01')")
    d.execute("INSERT INTO payment_checks(member_id, practice_id, plan_id, status, note, at) VALUES(2, 1, 1, 'pending', 'Says already registered', '2026-11-17')")
    d.execute("""CREATE TABLE charges(id INTEGER PRIMARY KEY, member_id INT, plan_id INT, event_ref TEXT, amount_cents INT, reason TEXT,
        label TEXT, due_date TEXT, status TEXT, paid_how TEXT, by_id INT, at TEXT, settled_at TEXT)""")
    d.execute("CREATE TABLE club_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    pricing._merge_once(d)
    rows = [tuple(r) for r in d.execute("SELECT member_id, status, amount_cents FROM charges")]
    assert rows == [(1, "paid", 1500)]
    assert d.execute("SELECT status FROM payment_checks").fetchone()[0] == "pending"
