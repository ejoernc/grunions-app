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
    assert "1EEHL6aiLXSrCofvBryMqm" in ctx and "docs/system-map.md" in ctx and "Newest lessons" in ctx


# ── Design scale (off-scale errors, raw-size warnings) ──

def test_sizes_off_the_scale_are_errors():
    found = C.scan_text("ui.py", 'x = "padding:15px; border-radius:22px; font-size:22px"')
    assert ("off-scale", "space 15px") in found and ("off-scale", "radius 22px") in found and ("off-scale", "font 22px") in found
    assert C.SEVERITY["off-scale"] == "error"


def test_sizes_on_the_scale_should_use_the_token():
    found = C.scan_text("ui.py", 'x = "padding:16px 12px; border-radius:20px"')
    assert found[("raw-size", "space 16px")] == 1 and found[("raw-size", "space 12px")] == 1
    assert ("raw-size", "radius 20px") in found and not any(r == "off-scale" for r, _ in found)
    assert "var(--space-4)" in C.hint("raw-size", "space 16px")


def test_tokens_math_hairlines_and_zero_pass():
    text = 'x = "padding:var(--space-4); gap:calc(100% - 24px); margin:0 1px; font-size:clamp(28px, 4vw, 56px)"'
    assert not [k for k in C.scan_text("ui.py", text) if k[0] in ("off-scale", "raw-size")]


def test_email_html_keeps_raw_steps_but_still_snaps():
    found = C.scan_text("mailhtml.py", 'x = "padding:16px; font-size:10px"')
    assert ("raw-size", "space 16px") not in found and ("off-scale", "font 10px") in found


def test_off_scale_message_names_the_nearest_tokens():
    msg = C.hint("off-scale", "radius 22px")
    assert "--radius-" in msg and "20px" in msg and "24px" in msg


def test_new_off_scale_value_is_blocked_on_write():
    assert write("components.py", "padding:15px", old="a") == "deny"
    assert write("components.py", "padding:var(--space-4)", old="a") == "allow"


# ── Claude Code hooks (same rules as Cursor, via scripts/guardrails.py) ──

CLAUDE = os.path.join(ROOT, ".claude", "hooks")


def claude(name, payload):
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    out = subprocess.run([sys.executable, os.path.join(CLAUDE, name)], input=raw, capture_output=True, text=True,
                         cwd=ROOT, env={**os.environ, "CLAUDE_PROJECT_DIR": ROOT})
    assert out.returncode == 0, out.stderr
    return (json.loads(out.stdout).get("hookSpecificOutput") or {}) if out.stdout.strip() else {}


def c_shell(cmd):
    return claude("guard_shell.py", {"tool_name": "Bash", "tool_input": {"command": cmd}}).get("permissionDecision", "allow")


def c_write(path, new, old=None, tool="Edit"):
    ti = {"file_path": os.path.join(ROOT, path), "new_string": new}
    if old is not None:
        ti["old_string"] = old
    return claude("guard_write.py", {"tool_name": tool, "tool_input": ti}).get("permissionDecision", "allow")


def test_claude_shell_guards_match_cursor():
    for cmd in ("python reset_real.py --yes", "git push origin main", "rm -f grunions.db",
                "python3 scripts/check_design.py --update-baseline", "sed -i s/a/b/ .claude/settings.json"):
        assert c_shell(cmd) == "deny", cmd
    assert c_shell("git reset --hard") == "ask"
    for ok in ("git push -u origin feature-main-fix", "cat .claude/settings.json", "python3 -m pytest -q"):
        assert c_shell(ok) == "allow", ok


def test_claude_write_guards_match_cursor():
    assert c_write("render.yaml", "x", tool="Write") == "deny"
    assert c_write(".claude/settings.json", "{}", tool="Write") == "deny"
    assert c_write("scripts/guardrails.py", "x", old="y") == "deny"
    assert c_write("components.py", "color:#123456", old="a") == "deny"
    assert c_write("components.py", "color:var(--lime)", old="a") == "allow"
    assert c_write("docs/decisions.md", "### New question", old="x") == "allow"


def test_claude_multiedit_is_checked():
    ti = {"file_path": os.path.join(ROOT, "components.py"), "edits": [{"old_string": "a", "new_string": "padding:15px"}]}
    assert claude("guard_write.py", {"tool_name": "MultiEdit", "tool_input": ti}).get("permissionDecision") == "deny"


def test_claude_hooks_fail_open():
    assert claude("guard_write.py", "not json") == {} and claude("guard_shell.py", "not json") == {}


def test_figma_source_files_are_reference_only():
    import guardrails  # noqa: F401  (scripts/ on path)
    write_code = "node.characters = 'x'"
    src = claude("figma_files_reminder.py", {"tool_name": "mcp__Figma__use_figma",
                                             "tool_input": {"fileKey": "0SoNyF1LIJdCmYOVA58T2N", "code": write_code}})
    assert src.get("permissionDecision") == "ask" and "Regulars · Main" in src["permissionDecisionReason"]
    main = claude("figma_files_reminder.py", {"tool_name": "mcp__Figma__use_figma",
                                              "tool_input": {"fileKey": "1EEHL6aiLXSrCofvBryMqm", "code": write_code}})
    assert "permissionDecision" not in main and "Regulars · Main" in main["additionalContext"]


def test_correction_prompts_get_the_learning_loop():
    out = claude("correction_capture.py", {"prompt": "That's wrong, the filter should be the People pattern"})
    assert "docs/lessons.md" in out["additionalContext"]
    assert claude("correction_capture.py", {"prompt": "Build the league setup screens"}) == {}


def test_cursor_prompt_hook_never_blocks():
    assert hook("before_prompt.py", {"prompt": "why is this still broken"}) == {"continue": True}
    assert hook("before_prompt.py", "not json") == {"continue": True}
    assert hook("before_prompt.py", {"prompt": "add a tournament page"}) == {"continue": True}


def test_python_errors_only_report_new_lines(tmp_path):
    import shutil
    import guardrails as G
    if not shutil.which("ruff"):
        import pytest
        pytest.skip("ruff not installed")
    f = tmp_path / "x.py"
    f.write_text("old = missing_one()\nnew = missing_two()\n")
    assert [e for e in G.python_errors(str(f), "new = missing_two()") if "missing_two" in e]
    assert not [e for e in G.python_errors(str(f), "new = missing_two()") if "missing_one" in e]


# ── Lessons log ──

def test_lessons_log_is_valid():
    import check_lessons as L
    assert [f for f in L.check() if f["severity"] == "error"] == []


def test_lessons_check_catches_a_lost_rule():
    import check_lessons as L
    text = ("# Lessons\n\n## Lessons\n\n"
            "- 2026-12-01 · Old · Rule · `regulars-figma`\n"
            "- 2026-12-05 · Newer below older · Rule · D-001\n"
            "- 2026-12-04 · No home · The rule only\n"
            "- 2026-12-03 · Nowhere · Rule · somewhere vague\n\n"
            "## Hook ideas\n\n- 2026-12-06 · Misplaced · Rule · `regulars-figma`\n")
    rules = {f["rule"] for f in L.check(text) if f["severity"] == "error"}
    assert rules == {"order", "format", "no-home", "misplaced"}
