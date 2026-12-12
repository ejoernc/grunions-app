"""Calendar week strip: swiping follows the finger and swaps the prefetched week in place; dates line up.
Run: .venv/bin/python -m pytest -q test_week_swipe.py"""
import os, tempfile
os.environ.update(DATA_DIR=tempfile.mkdtemp(), ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
import app as A
import components, inspect


def test_days_without_events_keep_the_dot_space():
    html = str(components.week_strip([("MON", "7", "/c", "", ""), ("TUE", "8", "/c", "sun", "")], "/p", "/n"))
    assert html.count("<i ") == 2 and "<i class=nodot aria-hidden=true></i>" in html
    assert ".rg-wday i.nodot{visibility:hidden}" in A.ui.APP_CSS


def test_swipe_swaps_without_a_reload():
    src = inspect.getsource(A)
    assert "grunionsApply(h,abs,false,true)" in src and 'pre(nx);pre(pv);' in src and "location.href=s.getAttribute" not in src
