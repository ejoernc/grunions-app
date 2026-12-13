"""D-117: a club fee is charged at Going once per period, except for people holding a plan that covers it.
Run: python3 -m pytest -q test_fee_exempt.py"""
import datetime as dt
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "eli@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import app as A
import clubadmin
import pricing


def _plan(d, name, kind, sports, cents, **extra):
    cols = dict(name=name, kind=kind, active=1, archived=0, sports=sports, activities="practice", frequency="year" if kind == "fee" else "month")
    cols.update(extra)
    pid = d.execute("INSERT INTO payment_plans(%s) VALUES(%s)" % (",".join(cols), ",".join("?" * len(cols))), tuple(cols.values())).lastrowid
    d.execute("INSERT INTO payment_prices(plan_id, amount_cents, effective_on) VALUES(?,?,?)", (pid, cents, "2020-01-01"))
    return pid


def _member(d, email):
    return d.execute("INSERT INTO members(first,last,email,phone,joined) VALUES('T','T',?, '555-0100', 1)", (email,)).lastrowid


def _meetup(d, day):
    return d.execute("INSERT INTO practices(date,start,end,location,activity_type,sport) VALUES(?,?,?,?,?,?)",
                     (day, "07:00", "08:00", "Mothers Beach", "practice", "Open Water Swimming")).lastrowid


def _fees(d, mid):
    return [r["amount_cents"] for r in d.execute("SELECT amount_cents FROM charges WHERE member_id=? AND reason='club_fee' AND status!='void'", (mid,))]


def test_fee_skips_covered_members_and_charges_once_a_year():
    with A.app.test_request_context("/"):
        d = A.db()
        clubadmin.ensure(d)
        pricing.ensure_schema(d)
        pricing.set_tracking(d, True)
        polo = _plan(d, "Water Polo · Monthly Membership", "monthly", "water-polo", 8000)
        fee = _plan(d, "Annual club fee", "fee", "open-water", 6000, required=1, due_rule="first_going", exempt_plans=str(polo))
        today = A.today_pt()
        covered, lapsed, plain = _member(d, "cov@example.com"), _member(d, "lap@example.com"), _member(d, "plain@example.com")
        d.execute("INSERT INTO access_entitlements(member_id, plan_id, status, paid_through) VALUES(?,?, 'active', ?)", (covered, polo, (today + dt.timedelta(days=20)).isoformat()))
        d.execute("INSERT INTO access_entitlements(member_id, plan_id, status, paid_through) VALUES(?,?, 'active', ?)", (lapsed, polo, (today - dt.timedelta(days=1)).isoformat()))
        one = _meetup(d, today.isoformat())
        two = _meetup(d, (today + dt.timedelta(days=7)).isoformat())
        for mid in (covered, lapsed, plain):
            A.price_session(d, mid, one, "going")
            A.price_session(d, mid, two, "going")
        assert _fees(d, covered) == []          # a Water Polo membership covers it
        assert _fees(d, lapsed) == [6000]       # it lapsed, so the fee is due at their next Going
        assert _fees(d, plain) == [6000]        # once, not once per meetup
        nxt = _meetup(d, (today + dt.timedelta(days=366)).isoformat())
        A.price_session(d, plain, nxt, "going")
        assert _fees(d, plain) == [6000, 6000]  # a new year, a new fee
        pricing.set_tracking(d, False)
        d.commit()


def test_set_date_periods_renew_together():
    plan = {"frequency": "year", "due_rule": "2026-01-01"}
    assert pricing.fee_period_start(plan, "2026-12-13").isoformat() == "2026-01-01"
    assert pricing.fee_period_start(plan, "2027-01-01").isoformat() == "2027-01-01"
    assert pricing.fee_period_start(plan, "2025-06-30").isoformat() == "2025-01-01"
    assert pricing.fee_period_start({"frequency": "year", "due_rule": "first_going"}, "2026-12-13").isoformat() == "2025-12-14"


def test_editor_lists_who_doesnt_pay_it():
    with A.app.test_request_context("/"):
        d = A.db()
        fee = d.execute("SELECT * FROM payment_plans WHERE kind='fee' ORDER BY id DESC LIMIT 1").fetchone()
        html = str(A.plan_editor_html(d, fee, "fee"))
    assert "Who doesn’t pay it" in html and "Water Polo · Monthly Membership" in html and "While it’s active" in html
    assert re.search(r'name="?exempt_plan"? value="?\d+"? checked', html)
    assert "Checked at each Going" in html


def test_saving_keeps_the_picks():
    from werkzeug.datastructures import MultiDict
    with A.app.test_request_context("/"):
        d = A.db()
        fee = d.execute("SELECT id FROM payment_plans WHERE kind='fee' ORDER BY id DESC LIMIT 1").fetchone()[0]
        polo = d.execute("SELECT id FROM payment_plans WHERE kind='monthly' ORDER BY id DESC LIMIT 1").fetchone()[0]
        pricing.save_rules(d, fee, MultiDict([("rules_fee", "1"), ("required", "1"), ("exempt_plan", str(polo)), ("exempt_plan", str(fee))]))
        assert d.execute("SELECT exempt_plans FROM payment_plans WHERE id=?", (fee,)).fetchone()[0] == str(polo)  # never itself
        pricing.save_rules(d, fee, MultiDict([("rules_fee", "1"), ("required", "1")]))
        assert d.execute("SELECT exempt_plans FROM payment_plans WHERE id=?", (fee,)).fetchone()[0] == ""


def test_first_going_through_the_sign_up_sheet_is_priced():
    with A.app.app_context():
        d = A.db()
        pricing.set_tracking(d, True)
        d.execute("UPDATE payment_plans SET exempt_plans='' WHERE kind='fee'")
        A.flows2.save_waiver(d, True, "Club liability waiver", "I accept the risks.", "", False, "test")
        day = (A.today_pt() + dt.timedelta(days=2)).isoformat()
        pid = _meetup(d, day)
        d.commit()
    b = A.app.test_client()
    page = b.get("/join").get_data(as_text=True)
    t = re.search(r'name=csrf value="([^"]+)"', page).group(1)
    b.post("/join", data=dict(birth_date="1990-03-04", csrf=t, first="Sia", last="Signup", email="sia@example.com", phone="555-0100"))
    t = re.search(r'name=csrf value="([^"]+)"', b.get("/profile").get_data(as_text=True)).group(1)
    r = b.post("/practices", data={"csrf": t, "action": "going", "pid": pid})
    assert "/signup" in r.headers["Location"]
    b.post(r.headers["Location"], data={"csrf": t, "agree": "1", "typed_name": "Sia Signup"})
    with A.app.app_context():
        d = A.db()
        mid = d.execute("SELECT id FROM members WHERE email='sia@example.com'").fetchone()[0]
        assert d.execute("SELECT going FROM rsvps WHERE practice_id=? AND member_id=?", (pid, mid)).fetchone()[0] == 1
        assert _fees(d, mid) == [6000]
        pricing.set_tracking(d, False)
        d.commit()
