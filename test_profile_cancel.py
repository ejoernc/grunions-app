"""D-113: the profile edit header cancels with a × left of the name. Run: .venv/bin/python -m pytest -q test_profile_cancel.py"""
import os, tempfile
os.environ.update(DATA_DIR=tempfile.mkdtemp(), ADMIN_EMAIL="boss@example.com", DEV_SHOW_LINKS="0")
import app as A


def test_profile_headers_cancel_with_an_x():
    src = A.ui.BASE if hasattr(A.ui, "BASE") else ""
    allsrc = "".join(v for v in vars(A.ui).values() if isinstance(v, str))
    assert allsrc.count('id=profileCancel aria-label="Cancel editing">{{ rg_icon(\'close\') }}</button>') == 2
    assert "id=profileCancel>Cancel</button>" not in allsrc
    assert "header.profilebar .profileact.profilex{width:44px;min-width:44px;padding:0;justify-content:center}" in A.ui.APP_CSS
