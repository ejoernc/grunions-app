"""Slice 1: insurance is checked by hand in the association's typed fields (Regulars · Main 315:38692, 315:39270).
An admin opens Check <association> from a person's Manage tab and records what the association's own site shows;
a member adds their number once from Profile. Behind the hand_check_records switch, off until a group turns it on."""
import os
import re
import tempfile

os.environ["GRUNIONS_DB"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_EMAIL"] = "checkadmin@example.com"
os.environ["GRUNIONS_SCHEDULER"] = "0"
os.environ["GRUNIONS_SHEET_SYNC"] = "0"
os.environ["DEV_SHOW_LINKS"] = "1"

import pytest

import app as A
import clubadmin
import records


def _setup():
    with A.app.app_context():
        d = A.db()
        clubadmin.ensure(d)
        fam = d.execute("SELECT id FROM sport_families LIMIT 1").fetchone()
        if not fam:
            d.execute("INSERT INTO sport_families(slug, name) VALUES('team','Team sports')")
            fam = d.execute("SELECT id FROM sport_families LIMIT 1").fetchone()
        d.execute("UPDATE programs SET active=0")
        for slug, name, body in (("polo", "Water polo", "usawp"), ("masters", "Masters", "usms"), ("running", "Running", "self")):
            d.execute("INSERT OR IGNORE INTO programs(family_id, slug, name, public_name, governing_body, active) VALUES(?,?,?,?,?,1)",
                      (fam[0], slug, name, name, body))
        d.execute("INSERT INTO members(first, last, email, role, joined, is_admin) VALUES('Ad','Min','checkadmin@example.com','athlete',1,1)")
        d.execute("""INSERT INTO members(first, last, email, role, joined, usawp_number, usawp_valid_until, usawp_status, membership_type)
            VALUES('Jane','Doe','jane.check@example.com','athlete',1,'0012345','2027-08-31','pending','Coach Membership')""")
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Cy','Coach','cy.check@example.com','coach',1)")
        d.execute("INSERT INTO members(first, last, email, role, joined) VALUES('Max','Member','max.check@example.com','athlete',1)")
        d.commit()
        return {r["email"]: r["id"] for r in d.execute("SELECT id, email FROM members")}


IDS = _setup()
ADMIN, JANE, CY, MAX = (IDS[e] for e in ("checkadmin@example.com", "jane.check@example.com", "cy.check@example.com", "max.check@example.com"))


@pytest.fixture
def on():
    old = A.HAND_CHECK_RECORDS; A.HAND_CHECK_RECORDS = True
    yield
    A.HAND_CHECK_RECORDS = old


def _as(mid):
    c = A.app.test_client()
    with c.session_transaction() as s:
        s["mid"] = mid
    return c


def _csrf(c):
    return re.search(r'name=csrf value="([^"]+)"', c.get("/notifications").get_data(as_text=True)).group(1)


def _row(mid):
    with A.app.app_context():
        return A.db().execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone()


def test_switch_off_keeps_todays_member_page_link():
    html = _as(ADMIN).get("/chat/person/%d?sheet=1" % JANE).get_data(as_text=True)
    assert html.count("/admin/member/%d?edit=1" % JANE) == 2  # the USA Water Polo row and the sheet's Edit
    assert _as(ADMIN).get("/members/%d/records/usawp?sheet=1" % JANE).status_code == 404


def test_manage_lists_each_association_the_groups_sports_use(on):
    html = _as(ADMIN).get("/chat/person/%d?sheet=1" % JANE).get_data(as_text=True)
    assert "/members/%d/records/usawp" % JANE in html and "/members/%d/records/usms" % JANE in html
    assert "#0012345 · Coach Membership · valid until" in html  # the number reads back with its leading zeros
    assert html.count("/admin/member/%d?edit=1" % JANE) == 1  # only the sheet's Edit; the rows open the records
    coach = _as(CY).get("/chat/person/%d?sheet=1" % JANE).get_data(as_text=True)
    assert "/members/%d/records/" % JANE not in coach  # only admins check


def test_check_sheet_follows_the_frame(on):
    html = _as(ADMIN).get("/members/%d/records/usawp?sheet=1" % JANE).get_data(as_text=True)
    for words in ("Check USA Water Polo", "Jane Doe · Water polo", "Member number", "Look it up on USA Water Polo’s site, then fix anything that differs",
                  "Valid until", "Current through Aug 31, 2027", "Legal first name", "Legal last name", "Legal sex",
                  "Saving marks it checked by you today", "Save check", ">Back<"):
        assert words in html, words
    assert 'value="0012345"' in html
    assert re.search(r'value="Coach" checked', html)  # the older free-text type opens on Coach
    assert html.index("Legal last name") < html.index("Legal sex")


def test_saving_a_check_records_it_by_hand_in_the_old_columns_and_typed_fields(on):
    with A.app.test_request_context():
        d = A.db()
        A.create_verify_request(d, JANE)
        d.commit()
    c = _as(ADMIN)
    r = c.post("/members/%d/records/usawp" % JANE, data=dict(csrf=_csrf(c), back="/members", action="check", f_number="0012345",
                                                         f_type="Athlete", f_expires="2027-09-30", f_sex="female", first="Jane", last="Doe"))
    assert r.status_code == 302
    m = _row(JANE)
    assert (m["usawp_number"], m["usawp_valid_until"], m["usawp_status"], m["membership_type"], m["legal_gender"]) == \
        ("0012345", "2027-09-30", "verified", "Athlete", "female")
    assert m["usawp_verified_by"] == "Ad Min" and m["usawp_verified_at"]
    with A.app.app_context():
        d = A.db()
        rec = records.record(d, JANE, "usawp")
        assert rec["status"] == "verified" and rec["checked_by"] == "Ad Min"
        assert rec["values"]["number"] == "0012345" and rec["values"]["expires"] == "2027-09-30"
        assert not d.execute("SELECT 1 FROM verify_requests WHERE member_id=? AND status='pending'", (JANE,)).fetchone()


def test_a_blank_field_keeps_what_is_on_file_and_a_past_date_is_expired(on):
    c = _as(ADMIN)
    c.post("/members/%d/records/usawp" % JANE, data=dict(csrf=_csrf(c), action="check", f_number="", f_expires="", first="Jane", last="Doe"))
    m = _row(JANE)
    assert m["usawp_number"] == "0012345" and m["usawp_valid_until"]
    c.post("/members/%d/records/usawp" % JANE, data=dict(csrf=_csrf(c), action="check", f_expires="2020-01-31", first="Jane", last="Doe"))
    assert _row(JANE)["usawp_status"] == "expired"
    html = c.get("/members/%d/records/usawp?sheet=1" % JANE).get_data(as_text=True)
    assert "Expired Jan 31, 2020" in html


def test_other_associations_save_to_their_own_record_and_keep_other_fields(on):
    c = _as(ADMIN)
    c.post("/members/%d/records/usms" % JANE, data=dict(csrf=_csrf(c), action="check", f_number="ABC12", f_expires="2027-12-31",
                                                       first="Jane", last="Doe"))
    c.post("/members/%d/records/usms" % JANE, data=dict(csrf=_csrf(c), action="check", f_number="ABC12", first="Jane", last="Doe"))
    with A.app.app_context():
        rec = records.record(A.db(), JANE, "usms")
    assert rec["status"] == "verified" and rec["values"]["number"] == "ABC12" and rec["values"]["expires"] == "2027-12-31"


def test_only_admins_check_and_unknown_associations_are_not_found(on):
    c = _as(CY)
    assert c.get("/members/%d/records/usawp?sheet=1" % JANE).status_code == 403
    assert _as(ADMIN).get("/members/%d/records/nope?sheet=1" % JANE).status_code == 404


def test_profile_offers_add_your_number_for_the_associations_it_asks_for(on):
    with A.app.app_context():
        A.db().execute("INSERT OR IGNORE INTO program_coaches(program_id, member_id) SELECT id, ? FROM programs WHERE slug IN ('polo','masters')", (CY,))
        A.db().commit()
    c = _as(CY)
    html = c.get("/profile").get_data(as_text=True)
    assert "Missing · add your number" in html and "data-open-dialog=record-usms" in html
    assert "Add your number once. An admin checks it on US Masters Swimming’s site, then you’re cleared." in html
    assert "US Masters Swimming member #" in html and "On your card or the association’s site" in html
    r = c.post("/profile", data=dict(csrf=_csrf(c), action="association", association="usms", number="XY123"))
    assert r.status_code == 302
    with A.app.app_context():
        rec = records.record(A.db(), CY, "usms")
    assert rec["status"] == "pending" and rec["values"]["number"] == "XY123" and not rec["checked_by"]
    c.post("/profile", data=dict(csrf=_csrf(c), action="association", association="usawp", number="7654321", legal_gender="male"))
    m = _row(CY)
    assert m["usawp_number"] == "7654321" and m["legal_gender"] == "male"
    with A.app.app_context():
        assert A.db().execute("SELECT 1 FROM verify_requests WHERE member_id=? AND status='pending'", (CY,)).fetchone()


def test_profile_refuses_an_association_the_group_does_not_use(on):
    c = _as(MAX)
    c.post("/profile", data=dict(csrf=_csrf(c), action="association", association="nope", number="12345"))
    with A.app.app_context():
        assert records.record(A.db(), MAX, "nope") is None
