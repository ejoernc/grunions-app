---
name: regulars-definition-of-done
description: Use before saying any Regulars task is done, built, fixed or ready. Lists the proof each kind of work needs, how to report it, and the learning loop for Eli's corrections. Never claim a check you didn't run.
---

# Definition of done

"Done" means the proof below exists in this session, after your last change. If you didn't run a check, say so plainly; don't imply it.

## Proof by kind of work

| Work | Required proof (after the last write) |
|---|---|
| Library part or recipe | Screenshot of the changed main component(s); the layout audit (`regulars-figma/layout.md`) and color/style audit on the changed page; no duplicate names; listed under **Needs publish** |
| App-file screens | A screenshot of **every** new or changed screen (batch them: clone into a temporary row, screenshot, delete); the app audit below; every role row has screens (linked copies count; a Note alone does not); rows restacked with no overlap |
| Wording | The propagation search returns 0 hits for the old words in both Figma files and the code (or listed exceptions); glossary updated |
| Rule / decision | Decision entry written; roles matrix (app 01) updated if access changed; spec and skills updated; every affected row note updated |
| Code | Tests for the behavior; the affected test files run and pass (paste the summary); `python3 scripts/check_design.py --changed` clean; `python3 scripts/build_system_map.py --check` passes; Playwright measurements against the Figma frame for UI (AGENTS.md › Matching Figma) |
| Data | Additive migration only; a test proves existing rows are unchanged; export/CSV still includes the field if it should |

### App-file audit (read-only `use_figma`, run after the last write)

```js
const out = {};
for (const pg of figma.root.children) { await pg.loadAsync();
  const secs = pg.children.filter(c => c.type === 'SECTION').sort((a, b) => a.y - b.y); const issues = [];
  for (let i = 1; i < secs.length; i++) if (secs[i].y < secs[i-1].y + secs[i-1].height) issues.push('row overlap ' + secs[i].name);
  for (const s of secs) { const fr = s.children.filter(c => ['FRAME','INSTANCE','COMPONENT'].includes(c.type)).sort((a, b) => a.x - b.x);
    for (let i = 1; i < fr.length; i++) if (fr[i].x < fr[i-1].x + fr[i-1].width) issues.push('screen overlap ' + s.name);
    if (!fr.length) issues.push('empty row ' + s.name);
    for (const f of fr) if (f.x + f.width > s.width || f.y + f.height > s.height) issues.push('outside row ' + f.name); }
  const loose = pg.children.filter(c => c.type !== 'SECTION'); if (loose.length && pg.name !== '00 Cover') issues.push('loose nodes');
  out[pg.name] = issues; }
return out;
```

Name it with "audit" in the `use_figma` description; the stop hook looks for that.

## Report format (end of every task)

1. What changed, in a sentence or two.
2. **Spread to** block (`regulars-change-propagation`).
3. **Checked:** each proof you ran, with its result ("App audit: 0 issues", "28 tests passed", "screenshots of 12 screens").
4. **Not checked / not done:** each thing you didn't do and why. Never leave this out when something is missing.
5. **Needs Eli:** publish, decisions (`NEEDS DECISION`), approvals.

## Scope

When Eli asks for "everything", "all screens" or "the whole thing", write the scope list first (pages × roles × sizes × modes) and confirm it once, unless he says to just go. Then work the list to the end; don't stop at the first coherent chunk. Report against the list.

## Learning loop (every correction from Eli)

In the same turn as the fix:
1. Add a line to `docs/lessons.md`: `YYYY-MM-DD · what went wrong · the rule that prevents it · where the rule now lives`.
2. Put the rule where it will be read next time: the relevant skill, the glossary (`banned` with `use` and `why`), the system map (`watch` or a missing place), or a decision.
3. If a hook could have caught it, note it under "Hook ideas" in `docs/lessons.md` so Eli can add it.
