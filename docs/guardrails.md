# Guardrails: how the AI stays on your system

Plain-language guide for Eli. Everything here lives in the repo, so Cursor (and any other agent that opens it) follows it automatically.

## The loop

1. **You ask** for a feature or change.
2. **The agent grounds it** in your sources: this repo's `docs/decisions.md`, the Figma file, `AGENTS.md`, the skills and existing components (`regulars-feature-pipeline` skill).
3. **Gaps come to you.** Anything not covered goes into `docs/decisions.md` › Open as a question with options and a recommendation. You answer; it gets moved to Decided.
4. **Figma first.** New screens are built in Figma from the 02 Components library and 01 variables, in all four sizes, and every affected screen is updated. You approve.
5. **Code matches Figma,** built from `components.py` and the palette tokens.
6. **The hooks and the pull request check** catch drift before it merges.

## What each hook does (`.cursor/hooks.json`)

| When | Script | What it does |
|---|---|---|
| A Cursor session starts | `session_start.py` | Tells the agent the rule (follow your sources; ask, don't invent) and how many questions are waiting on you |
| Before the agent edits a file | `guard_write.py` | **Blocks** new raw colors in UI code, new palette colors without your approval, edits to deploy files (`render.yaml`, `Dockerfile`, `run.sh`) and to the guardrails themselves, and deleting core files |
| After it edits a file | `after_write.py` | Runs the design check on that file and sends any problem straight back to the agent to fix |
| Before it runs a command | `guard_shell.py` | **Blocks** `reset_real.py`, anything pointing at the live database, deleting `.db` files, pushing to `main`, force pushes, dropping tables. **Asks you** before `git reset --hard`, seed scripts, direct database edits and Render deploys |
| When it says it's done | `stop_review.py` | If UI files changed: makes it fix new findings, list the source of every design choice, and flag anything unsourced as NEEDS DECISION. Runs once per set of changes, so it can't loop |

Settings (which files are protected, which commands are blocked) are in `.cursor/hooks/guard_config.json`. Agents can't edit it; you can.

## The design check (`scripts/check_design.py`)

- **Errors** (block the edit and fail the pull request): raw colors outside `foundation.css`, new palette colors, `DROP TABLE` / `DROP COLUMN`.
- **Warnings** (sent back to the agent): `font-family` outside the token file, hand-written `rg-` component markup outside `components.py`.
- Existing code was recorded in `scripts/design_baseline.json` (about 1,000 findings, mostly hand-written component markup in `ui.py` and `flows2.py`). Old code doesn't fail; **new** drift does. As screens move onto components, the count goes down. To accept a finding on purpose, run `python3 scripts/check_design.py --update-baseline` yourself (agents are blocked from doing it).

## The pull request check (`.github/workflows/guardrails.yml`)

- **Design system check:** blocking. Runs the design check and the hook tests.
- **App tests:** advisory for now, because a few existing tests already fail (a missing `.env.local`, tests that need the network, and one legacy check-in test). Fix those, then remove `continue-on-error` to make tests blocking too.
- To make the design check required before merging: GitHub › repo Settings › Branches › add a rule for `main` › require the "Design system check" status.

## Live data (Slice 0)

- **Backup before every migration:** schema changes go in `migrations.py`. Each runs once per database file, after the whole file is copied to `backups/` beside it (on Render, `/data/backups/`, and `/data/groups/backups/` for group files). No copy, or too little disk, means nothing runs and the app keeps the old schema. A failed step is rolled back. After each new copy, older copies of that same file are deleted: the newest copy from each of its last three migrations stays (`migrations.KEEP`), and nothing outside that `backups/` folder, or not named like a backup, is touched.
- **A copy of live data to test on:** `datacopy.py snapshot` copies `/data` read-only from the Render shell. `datacopy.py rehearse` then runs a branch's code on that copy, off Render, and fails if any existing row changed. Run it before merging anything that touches the schema. The copy holds members' personal data, so delete it when the work ships.
- **Per-group switches:** `flags.py` turns a feature on or off for one group, or as the platform default, without a deploy. The `SHOW_*` constants in `app.py` are the value in code when nothing is set.
- Each tool's first lines say how to run it.

## Changing the rules

- A rule is wrong or too strict: edit `.cursor/hooks/guard_config.json`, or tell the agent what to change and make the edit yourself.
- Turn a hook off: remove its line from `.cursor/hooks.json`.
- Test the hooks: `python3 -m pytest -q scripts/test_guardrails.py`.
