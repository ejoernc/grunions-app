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
| Code | A list of each frame's groups, statuses and row actions checked off against the branch, with every difference reported (AGENTS.md › Matching Figma 2); tests for the behavior; the affected test files run and pass (paste the summary); `python3 scripts/check_design.py --changed` clean; `python3 scripts/build_system_map.py --check` passes; Playwright measurements against the Figma frame for UI (AGENTS.md › Matching Figma); before asking to merge, the built screen shown to Eli at phone size beside its frame, as screenshots or a preview page, with a phone checklist (Matching Figma 7) |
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
    const note = s.children.find(c => c.type === 'TEXT' && c.name === 'Note'); if (note && fr.some(f => f.y < note.y + note.height)) issues.push('note overlaps screens ' + s.name);
    for (const f of fr) if (f.x + f.width > s.width || f.y + f.height > s.height) issues.push('outside row ' + f.name); }
  const loose = pg.children.filter(c => c.type !== 'SECTION'); if (loose.length && pg.name !== '00 Cover') issues.push('loose nodes');
  out[pg.name] = issues; }
return out;
```

Name it with "audit" in the `use_figma` description; the stop hook looks for that.

### Icon audit (read-only `use_figma`, after any Figma write; keep the `ICON_AUDIT` marker, the stop hook looks for it)

```js
// ICON_AUDIT: every visible icon is the color of the label next to it
figma.skipInvisibleInstanceChildren = true;
const hex = p => p && p.type === 'SOLID' && p.visible !== false ? [p.color.r, p.color.g, p.color.b].map(x => Math.round(x * 255).toString(16).padStart(2, '0')).join('') : null;
const bad = [];
for (const pg of figma.root.children) { await pg.loadAsync();
  for (const b of pg.findAll(n => n.type === 'INSTANCE' && /^(Button|Menu item|Chip|Nav item)/.test(n.mainComponent?.parent?.name || n.mainComponent?.name || '') && !/Layout=Rail/.test(n.mainComponent?.name || ''))) {
    const label = b.findAll(n => n.type === 'TEXT' && n.characters.trim())[0], icon = b.findAll(n => n.type === 'INSTANCE' && /^Icon/.test(n.name))[0];
    if (!label || !icon) continue;
    const lc = hex(label.fills[0]);
    if (icon.findAll(n => /VECTOR|BOOLEAN_OPERATION|LINE|ELLIPSE/.test(n.type)).some(v => (hex((v.strokes || [])[0]) || hex((v.fills || [])[0])) !== lc)) bad.push(pg.name + ' › ' + b.id);
  } }
return bad;
```
The app file is big: if the audit errors, run it on `figma.root.children.slice(0, 8)` and `.slice(8)` separately. Exception: Nav item Layout=Rail (the active icon sits in a lime pill, the label sits outside it on the page background), so it's skipped. Fix every hit by giving the icon's vectors the label's paint (same token), or fix the component if the main is wrong. Switching a Button's Style keeps an old icon color override: that's how the light "+" on New request happened (Dec 6, 2026).


### Icon size audit (read-only `use_figma` on the frames you touched; keep the `ICON_SIZE_AUDIT` marker)

```js
// ICON_SIZE_AUDIT: every icon is 16, 20 or 24, and the size its component uses (List row 20 in a 32 slot, Button 20, Callout 20, Chip 16)
const roots = [/* ids of the frames or sections you changed */].map(id => figma.getNodeById(id));
const bad = [];
for (const r of roots) for (const n of r.findAll(n => n.type === 'INSTANCE' && /^Icon\//.test(n.mainComponent?.name || n.name))) {
  const s = Math.round(Math.max(n.width, n.height));
  if (![16, 20, 24].includes(s)) bad.push(n.id + ' ' + n.name + ' ' + s);
}
return bad;
```
Eli, Dec 13, 2026 (Regulars · Website, 06 — Organization Websites): "don't make the icons this large.. too large". Icons in list rows had been scaled up to about 40. Fix a hit by swapping in the component's own slot (List row Show leading + Slot/Icon) or resizing the icon back to its size, never by scaling the vector.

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
