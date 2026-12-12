"""D-110: on a practice's Info tab, hosts tap a name to open that person's check-in sheet (the same one Check-in opens).
Run: .venv/bin/python -m pytest -q test_practice_checkin.py"""
import os, tempfile
os.environ.update(DATA_DIR=tempfile.mkdtemp(), ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
import app as A


def test_going_rows_open_the_check_in_sheet_for_hosts_only():
    src = A.ui.T["practice"]
    going = src[src.index("<div class=rg-plist id=pqGoing>"):src.index("{% if x.notgoing %}")]
    assert "('/chat/person/' ~ r.id ~ '?ck=' ~ p.date ~ '&ev=p-' ~ p.id) if host else ''" in going
    assert "'data-push' if host else ''" in going
