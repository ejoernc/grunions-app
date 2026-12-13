"""Search bars (D-108): every search field has a clear (×); server searches update live (form data-live swaps the
[data-live-results] blocks); Participants' ?q= narrows the list. Run: .venv/bin/python -m pytest -q test_people_search.py"""
import os, re, tempfile
D = tempfile.mkdtemp()
os.environ.update(DATA_DIR=D, ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
os.environ.pop("GRUNIONS_DB", None)
import app as A
import components


def csrf(c, p):
    return re.search(r'(?:name=csrf value=|const CSRF=)"([^"]+)"', c.get(p).get_data(as_text=True)).group(1)


_boss = []


def boss_client():
    if not _boss: _boss.append(join("Boss", "One", "boss@example.com"))
    return _boss[0]


def join(first, last, email):
    c = A.app.test_client()
    c.post("/join", data=dict(birth_date="1990-03-04", csrf=csrf(c, "/join"), first=first, last=last, email=email, phone="1"))
    return c


def test_search_narrows_people_and_updates_live():
    boss = boss_client()
    join("Sara", "Lin", "sara@example.com"); join("Tom", "Park", "tom@example.com")
    all_ = boss.get("/members").get_data(as_text=True)
    assert "3 active people" in all_ and "sara@example.com" not in all_
    assert "class=cksearch data-live>" in all_ and all_.count("<div data-live-results") == 1
    one = boss.get("/members?q=sara").get_data(as_text=True)
    assert "1 active person" in one and "Sara Lin" in one and "Tom Park" not in one
    assert "1 active person" in boss.get("/members?q=SARA+lin").get_data(as_text=True)
    assert "No one matches." in boss.get("/members?q=tom%40example").get_data(as_text=True)  # email isn't shown, so isn't matched
    assert "No one matches." in boss.get("/members?q=zzz").get_data(as_text=True)


def test_every_server_search_is_live():
    boss = boss_client()
    for path in ("/members", "/manage", "/admin", "/chat?view=practices", "/chat?c=requests&q=x", "/members?classic=1"):
        html = boss.get(path).get_data(as_text=True)
        assert re.search(r"<form [^>]*data-live>", html), path
        assert "<div data-live-results" in html, path
    q = boss.get("/manage?q=qr").get_data(as_text=True)
    assert "QR codes" in q and "Reviews needed" not in q


def test_search_fields_get_a_clear_button():
    empty = str(components.text_field("q", "Search", "", "Search people", type="search"))
    typed = str(components.text_field("q", "Search", "sara", "Search people", type="search", lead_icon="search"))
    plain = str(components.text_field("name", "Name", "x"))
    pill = str(components.search_field("pickSearch", "Search people"))
    pill_typed = str(components.search_field("", "Search people", value="eli", name="q", attrs="data-sheetsearch"))
    assert 'class="rg-sclear rg-fieldclear" hidden aria-label="Clear search">' in pill
    assert 'class="rg-sclear rg-fieldclear" aria-label="Clear search">' in pill_typed and ' name="q"' in pill_typed and 'value="eli"' in pill_typed and "data-sheetsearch" in pill_typed
    assert 'class=rg-fieldclear aria-label="Clear search" hidden>' in empty
    assert 'class=rg-fieldclear aria-label="Clear search">' in typed and 'class="rg-field lead"' in typed
    assert "rg-fieldclear" not in plain


def test_clear_and_live_filter_script_and_styles():
    js = A.ui.TABS
    assert "function rgLiveRun(form)" in js and "querySelectorAll('[data-live-results]')" in js and ".rg-fieldclear" in js
    assert "function rgSearchInit()" in js
    css = A.ui.APP_CSS
    assert ".rg-input .rg-field>.rg-fieldclear{position:absolute;top:2px;right:2px" in css
    assert ".rg-input input[type=search]::-webkit-search-cancel-button{display:none}" in css


def test_live_block_keeps_the_stack_spacing():
    assert "html body .rg-ck>*,html body .rg-ck>[data-live-results]>*,html body .rg-ck .cksearch>*{margin:0}" in A.ui.APP_CSS


def test_regulars_admin_has_one_header():
    import nav
    assert nav.R["regulars_home"]["kind"] == "sheet" and nav.R["regulars_team"]["kind"] == "sheet"
