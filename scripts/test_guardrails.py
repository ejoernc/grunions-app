"""Tests for the design check and the Cursor hooks. Run: python3 -m pytest -q scripts/test_guardrails.py"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOKS = os.path.join(ROOT, ".cursor", "hooks")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import check_design as C  # noqa: E402


def hook(name, payload):
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    out = subprocess.run([sys.executable, os.path.join(HOOKS, name)], input=raw, capture_output=True, text=True, cwd=ROOT)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout or "{}")


def shell(cmd):
    return hook("guard_shell.py", {"command": cmd})["permission"]


def write(path, new, old=None, tool="Write"):
    ti = {"file_path": path, "new_string": new}
    if old is not None:
        ti["old_string"] = old
    return hook("guard_write.py", {"tool_name": tool, "tool_input": ti})["permission"]


def test_repo_has_no_new_drift():
    assert [f for f in C.check_files(C.all_ui_files()) if f["severity"] == "error"] == []


def test_raw_colors_are_flagged_outside_foundation():
    found = C.scan_text("components.py", 'x = "color:#123456; background: rgba(0,0,0,.4)"')
    assert ("color-literal", "#123456") in found and ("color-literal", "rgba()") in found


def test_email_files_may_use_raw_colors():
    assert not C.scan_text("mailhtml.py", 'x = "color:#123456"')


def test_css_ids_and_entities_are_not_colors():
    assert not C.scan_text("ui.py", 'x = "<a href=\'#add\'>&#123;</a>"')


def test_new_color_in_ui_code_is_blocked_but_tokens_pass():
    assert write("components.py", "color:#123456", old="a") == "deny"
    assert write("components.py", "color:var(--lime)", old="a") == "allow"
    assert write("components.py", "color:#123456;x", old="color:#123456") == "allow"  # already there


def test_new_palette_color_needs_eli():
    assert write("regulars/foundation.css", "--new: #ABCDEF;", old="x") == "deny"
    assert write("regulars/foundation.css", "--y: #C8FF3C;", old="x") == "allow"


def test_protected_files():
    assert write(".cursor/hooks.json", "{}") == "deny"
    assert write("scripts/design_baseline.json", "{}") == "deny"
    assert write("render.yaml", "x") == "deny"
    assert write("AGENTS.md", "", tool="Delete") == "deny"
    assert write("docs/decisions.md", "### New question") == "allow"


def test_shell_guards():
    assert shell("python reset_real.py --yes") == "deny"
    assert shell("git push origin main") == "deny"
    assert shell("git push --force origin feature") == "deny"
    assert shell("rm -f grunions.db") == "deny"
    assert shell("sqlite3 x.db 'DROP TABLE members'") == "deny"
    assert shell("sed -i s/a/b/ .cursor/hooks/guard_config.json") == "deny"
    assert shell("python3 scripts/check_design.py --update-baseline") == "deny"
    assert shell("git reset --hard") == "ask"
    assert shell("python seed_demo.py") == "ask"
    for ok in ("git push -u origin feature-main-fix", "grep -n 'DROP TABLE' app.py", "cat .cursor/hooks.json", "ls"):
        assert shell(ok) == "allow", ok


def test_hooks_fail_open_on_bad_input():
    assert hook("guard_write.py", "not json")["permission"] == "allow"
    assert hook("guard_shell.py", "not json")["permission"] == "allow"
    assert hook("stop_review.py", "not json") == {}


def test_stop_does_nothing_on_follow_up_turns():
    assert hook("stop_review.py", {"status": "completed", "loop_count": 1}) == {}
    assert hook("stop_review.py", {"status": "aborted", "loop_count": 0}) == {}


def test_session_start_states_the_rule():
    ctx = hook("session_start.py", {})["additional_context"]
    assert "NEEDS DECISION" in ctx and "docs/decisions.md" in ctx
