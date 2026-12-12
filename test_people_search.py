"""Participants search (D-106): the server matches ?q=, rows carry data-find for the live filter, and every search
field has a clear (×). Run: .venv/bin/python -m pytest -q test_people_search.py"""
import os, re, tempfile
D = tempfile.mkdtemp()
os.environ.update(DATA_DIR=D, ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
os.environ.pop("GRUNIONS_DB", None)
import app as A
import components


def csrf(c, p):
    return re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get(p).get_data(as_text=True)).group(1)


def join(first, last, email):
    c = A.app.test_client()
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(c, "/join"), first=first, last=last, email=email, phone="1"))
    return c


def test_search_narrows_people_and_rows_carry_find_text():
    boss = join("Boss", "One", "boss@example.com")
    join("Sara", "Lin", "sara@example.com"); join("Tom", "Park", "tom@example.com")
    all_ = boss.get("/members").get_data(as_text=True)
    assert "3 people" in all_ and 'data-find="sara lin"' in all_ and "sara@example.com" not in all_
    assert "data-live-search" in all_
    one = boss.get("/members?q=sara").get_data(as_text=True)
    assert "1 person" in one and "Sara Lin" in one and "Tom Park" not in one
    assert "1 person" in boss.get("/members?q=SARA+lin").get_data(as_text=True)
    assert "No one matches." in boss.get("/members?q=tom%40example").get_data(as_text=True)  # email isn't shown, so isn't matched
    assert "No one matches." in boss.get("/members?q=zzz").get_data(as_text=True)


def test_search_fields_get_a_clear_button():
    empty = str(components.text_field("q", "Search", "", "Search people", type="search"))
    typed = str(components.text_field("q", "Search", "sara", "Search people", type="search", lead_icon="search"))
    plain = str(components.text_field("name", "Name", "x"))
    assert 'class=rg-fieldclear aria-label="Clear search" hidden>' in empty
    assert 'class=rg-fieldclear aria-label="Clear search">' in typed and 'class="rg-field lead"' in typed
    assert "rg-fieldclear" not in plain


def test_clear_and_live_filter_script_and_styles():
    js = A.ui.TABS
    assert "function rgLiveSearch(q)" in js and "q.hasAttribute('data-live-search')" in js and ".rg-fieldclear" in js
    css = A.ui.APP_CSS
    assert ".rg-input .rg-field>.rg-fieldclear{position:absolute;top:2px;right:2px" in css
    assert ".rg-input input[type=search]::-webkit-search-cancel-button{display:none}" in css
