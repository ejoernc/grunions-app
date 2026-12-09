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
