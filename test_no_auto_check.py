"""D-098: a requirement is never "Checked automatically". The rule forms offer admin review or self-confirmation only;
a rule saved earlier as 'auto' shows as admin review and is not rewritten until an admin saves it.
Run: .venv/bin/python -m pytest -q test_no_auto_check.py"""
import os, re, sqlite3, tempfile
D = tempfile.mkdtemp()
os.environ.update(DATA_DIR=D, ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
os.environ.pop("GRUNIONS_DB", None); os.environ.pop("GRUNIONS_UPLOADS", None)
import app as A


def csrf(c, p):
    return re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get(p).get_data(as_text=True)).group(1)


def join(first, last, email):
    c = A.app.test_client()
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(c, "/join"), first=first, last=last, email=email, phone="1"))
    return c


def sql(q, args=()):
    con = sqlite3.connect(A.DB); cur = con.execute(q, args); con.commit(); rows = cur.fetchall(); con.close(); return rows


boss = join("Boss", "One", "boss@example.com")
NEW = "/manage/club/programs/water-polo/rules/new"


def _selected(html, name):
    sel = re.search(r'<select[^>]*name="?%s"?[^>]*>(.*?)</select>' % name, html, re.S).group(1)
    return re.findall(r'<option value="?([a-z]+)"?[^>]*\bselected', sel), re.findall(r'<option value="?([a-z]+)"?', sel)


def test_new_rule_forms_offer_no_automatic_check():
    for path in (NEW, NEW + "?classic=1"):
        html = boss.get(path).get_data(as_text=True)
        chosen, values = _selected(html, "verification")
        assert values == ["review", "attest"] and chosen == ["review"], path
        assert "Checked automatically" not in html and "Automatic check" not in html, path


def test_a_new_group_seeds_its_membership_rule_as_admin_review():
    assert sql("""SELECT r.verification FROM program_rules r JOIN requirements q ON q.id=r.requirement_id
        WHERE q.name='USA Water Polo membership'""") == [("review",)]


def test_an_old_auto_rule_shows_as_review_and_is_not_rewritten_until_saved():
    rid = sql("""SELECT r.id FROM program_rules r JOIN requirements q ON q.id=r.requirement_id
        WHERE q.name='USA Water Polo membership'""")[0][0]
    sql("UPDATE program_rules SET verification='auto' WHERE id=?", (rid,))
    edit = "/manage/club/programs/water-polo/rules/%d" % rid
    for path in (edit, edit + "?classic=1"):
        html = boss.get(path).get_data(as_text=True)
        assert _selected(html, "verification")[0] == ["review"], path
        assert "Checked automatically" not in html and "Automatic check" not in html, path
    assert sql("SELECT verification FROM program_rules WHERE id=?", (rid,)) == [("auto",)]  # reading changes nothing


def test_saving_auto_stores_admin_review():
    r = boss.post(NEW, data={"csrf": csrf(boss, NEW), "new_name": "Auto try", "kind": "custom", "who": "athlete",
                             "when": "going", "within_days": "30", "verification": "auto"})
    assert r.status_code == 302
    assert sql("""SELECT r.verification FROM program_rules r JOIN requirements q ON q.id=r.requirement_id
        WHERE q.name='Auto try'""") == [("review",)]
