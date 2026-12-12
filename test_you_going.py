"""D-109: when you're going, the card's attendance says "You + 2 going" (your face first) instead of a separate
✓ You're going line. D-110: interest checks answer with the card pills. Run: .venv/bin/python -m pytest -q test_you_going.py"""
import os, tempfile
os.environ.update(DATA_DIR=tempfile.mkdtemp(), ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
import components


def _card(**kw):
    return str(components.event_card("/practices/1", "WATER POLO", "Tuesday Practice", "7:00", "PM", venue="Marina HS", **kw))


def test_going_card_reads_you_plus_n_with_your_face_first():
    html = _card(people=["EG", "EJ", "JP"], going_n=3, going=True, me="EJ")
    assert "<b>You + 2</b> going" in html and "You’re going" not in html and "rg-rsvpdone" not in html
    assert html.index("<i>EJ</i>") < html.index("<i>EG</i>") < html.index("<i>JP</i>") and html.count("<i>EJ</i>") == 1


def test_only_you_reads_youre_going():
    html = _card(people=["EJ"], going_n=1, going=True, me="EJ")
    assert "<b>You’re</b> going" in html and "rg-rsvpdone" not in html


def test_not_going_and_went_are_unchanged():
    assert "<b>3</b> going" in _card(people=["EG", "EJ", "JP"], going_n=3)
    went = _card(people=["EG", "EJ"], going_n=2, going=True, went=True, me="EJ")
    assert "You went" in went and "<b>2</b> went" in went


def test_interest_check_pills_post_the_answer_and_keep_picks():
    html = str(components.rsvp_bar_lineup(5, "interested", "", '<input type=hidden name=pick value="Apr 12">', page=True, interest=True))
    assert 'action="/lineup/5/interest"' in html and "name=action value=answer" in html and 'name=pick value="Apr 12"' in html
    assert 'name=choice value="interested" aria-pressed="true"' in html and 'name=choice value="pass" aria-pressed="false"' in html


def test_lineup_you_in_the_interested_group():
    html = _card(people=["AK"], going_n=1, interested=["SL", "EJ"], interested_n=4, me="EJ", mine="interested")
    assert "<b>1</b> going" in html and "<b>You + 3</b> interested" in html
    assert html.index("<i>EJ</i>") < html.index("<i>SL</i>")
    page = _card(people=["AK", "EJ"], going_n=4, me="EJ", mine="going", rsvp="<form class=rg-rsvp></form>")
    assert "<b>You + 3</b> going" in page and "<form class=rg-rsvp>" in page  # event page keeps the pills


def test_membership_coins_only_where_insurance_is_needed():
    import app as A
    row = lambda **kw: dict({"needs_membership": None, "event_type": "", "kind": ""}, **kw)
    class R(dict):
        def keys(self): return super().keys()
    assert A.lineup_needs_membership(R(row(event_type="Tournament")))
    assert not A.lineup_needs_membership(R(row(event_type="Social")))
    assert A.lineup_needs_membership(R(row(event_type="Social", needs_membership=1)))
    assert not A.lineup_needs_membership(R(row(event_type="Tournament", needs_membership=0)))
