# Guardrails: how the AI stays on your system

Plain-language guide for Eli. Everything here lives in the repo, so Cursor, Claude Code (and any other agent that opens it) follow it automatically.

## The loop

1. **You ask** for a feature or change.
2. **The agent grounds it** in your sources: this repo's `docs/decisions.md`, Figma (Regulars · Main and the library), `AGENTS.md`, the skills and existing components (`regulars-feature-pipeline` skill).
3. **Gaps come to you.** Anything not covered goes into `docs/decisions.md` › Open as a question with options and a recommendation. You answer; it gets moved to Decided.
4. **Figma first.** New screens are built in Regulars · Main from the library's components and variables, in all four sizes, and every affected screen is updated. You approve.
5. **Code matches Figma,** built from `components.py` and the tokens.
6. **The hooks and the pull request check** catch drift before it merges.
7. **Corrections become rules.** Each correction you make is written into the skill it belongs to and logged at the top of `docs/lessons.md`. `regulars-reflect` turns repeated lessons into new checks.

## The hooks

The same rules run in both tools. They live in one file, `scripts/guardrails.py`; each tool's hook only translates. Settings (which files are protected, which commands are blocked) are in `.cursor/hooks/guard_config.json`.

| When | Cursor (`.cursor/hooks.json`) | Claude Code (`.claude/settings.json`) | What it does |
|---|---|---|---|
| A session starts | `session_start.py` | `session_context.py` | The rule (follow your sources; ask, don't invent), both Figma files, the system map, open decisions and the five newest lessons |
| You send a message | `before_prompt.py` | `correction_capture.py` | Notices when it reads as a correction, so the agent writes the lesson |
| Before an edit | `guard_write.py` | `guard_write.py` | **Blocks** new raw colors and off-scale sizes in UI code, new palette colors without your approval, edits to deploy files (`render.yaml`, `Dockerfile`, `run.sh`) and to the guardrails themselves, and deleting core files |
| After an edit | `after_write.py` | `edit_checks.py` | Design check, banned words, sport-neutral words, and ruff's crash-level Python errors on the lines just written, sent straight back to fix |
| Before a command | `guard_shell.py` | `guard_shell.py` | **Blocks** `reset_real.py`, anything pointing at the live database, deleting `.db` files, pushing to `main`, force pushes, dropping tables, touching the guardrail files. **Asks you** before `git reset --hard`, seed scripts, direct database edits and Render deploys |
| Figma calls | — | `figma_files_reminder.py`, `figma_write_tracker.py`, `role_rows_reminder.py` | Says which file is which; **asks you** before a page is added to the library or anything is written to a source file merged into Main |
| When it says it's done | `stop_review.py` | `stop_gate.py` | Requires the Spread to block, the lesson when you corrected something, fixes for new findings, sources for every design choice, and a check run after the last change |

Agents can't edit the guardrail files (the hooks, `guard_config.json`, `scripts/guardrails.py`, `check_design.py`, `check_lessons.py`, the baseline, the workflows). To change a rule, edit the file yourself or tell the agent what to change and make the edit. To turn a hook off, remove its line from `.cursor/hooks.json` or `.claude/settings.json`.

## The checks

- **Design check** (`scripts/check_design.py`):
  - **Errors** (block the edit and fail the pull request): raw colors outside `foundation.css`, new palette colors, `DROP TABLE` / `DROP COLUMN`, and **off-scale sizes**: a padding, margin, gap, radius or font size that no token in `foundation.css` has. The message names the nearest tokens (`22px → --radius-lg (20px) or --radius-overlay (24px)`).
  - **Warnings** (sent back to the agent): `font-family` outside the token file, hand-written `rg-` component markup outside `components.py`, and **raw sizes** a token already has (write `var(--space-4)`, not `16px`). Email HTML keeps raw numbers, because email can't use variables.
  - Existing code is recorded in `scripts/design_baseline.json`. Old code doesn't fail; **new** drift does. To accept findings on purpose, run `python3 scripts/check_design.py --update-baseline` yourself (agents are blocked from doing it).
- **Lessons check** (`scripts/check_lessons.py`): the log is newest first, every line is `date · what went wrong · rule · where it lives`, and the place it names exists. A lesson with no home means the rule was never written where an agent reads it.
- **Layout and accessibility** (`scripts/check_layout.py /route …`): renders pages at the four Figma sizes (476, 390, 1112, 1280) with demo data and reports sideways overflow and axe-core WCAG 2.1 AA violations. Agents run it on the routes they change.
- **Python** (`ruff --select E9,F63,F7,F82`): syntax errors and undefined names only, not style.

## The pull request check (`.github/workflows/guardrails.yml`)

- **Design system check:** blocking. Runs the design check, the lessons check, ruff and the hook tests.
- **App tests:** advisory for now, because a few existing tests already fail (a missing `.env.local`, tests that need the network, and one legacy check-in test). Fix those, then remove `continue-on-error` to make tests blocking too.
- To make the design check required before merging: GitHub › repo Settings › Branches › add a rule for `main` › require the "Design system check" status.

## Plugins and outside skills

- `.claude/settings.json` turns on three official Claude Code plugins for this repo: **Figma** (the Figma MCP server plus Figma's skills), **security-guidance** (warns on risky code as it's written, reviews each turn's changes and each commit; the threat model it reviews against is `.claude/claude-security-guidance.md`) and **Render** (deploy, debug and monitor skills, and a `render.yaml` check). On each machine, install them once per clone: `claude plugin install figma@claude-plugins-official --scope project` (same for `security-guidance` and `render`). The security plugin's end-of-turn and commit reviews use extra model calls; its per-edit check and the other two plugins don't.
- In Cursor: `/add-plugin figma` and `/add-plugin render`.
- `.cursor/skills/web-design-guidelines` is Vercel's UI review checklist, adapted so Regulars rules win (review only, never design input).
