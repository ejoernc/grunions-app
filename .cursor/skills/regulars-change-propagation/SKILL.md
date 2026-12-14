---
name: regulars-change-propagation
description: Use for every change to Regulars, however small (a word, a rule, a component, a screen, a decision). Makes the change land in every place it lives across the library, the app file, code, emails and docs, and proves it with a Spread to report.
---

# Change propagation

A change isn't done when the first place is right. It's done when every place that shows, stores or describes the same thing agrees, and you can list them.

## 1. Classify the change

| Kind | Examples | Usually also touches |
|---|---|---|
| Word | a label, a title, an answer word | glossary, every screen and email with it, code templates, skills that quote it |
| Rule | who can do what, when something is charged, a gate | decisions, roles matrix (app 01), spec, skills, every role row it changes, code logic, emails |
| Component | a library part or recipe | every app screen using it (they update only after Eli publishes), code `components.py`, `docs/components.md` |
| Screen | an app-file screen | its role row note, the other rows that say "same as", the flow it sits in, the code route/template |
| Data | a field or table | spec merge table, code migration (additive only), exports (CSV), the screens that show it |

## 2. Find every place (search, don't remember)

1. **Map:** `docs/system-map.md` for the concept(s).
2. **Code:** `rg -n "<term>" app.py ui.py components.py clubadmin.py sportspay.py publicfeed.py mailhtml.py docs .cursor/skills` (plus the routes, templates and sheets the map lists).
3. **Figma, both files.** Run this read-only `use_figma` in each file (library and app). It searches text, component names and component text properties:

```js
const term = /How are you coming/i;           // the thing you're changing
const hits = [];
for (const pg of figma.root.children) { await pg.loadAsync();
  for (const n of pg.findAllWithCriteria({ types: ['TEXT','INSTANCE','COMPONENT','COMPONENT_SET'] })) {
    let s = n.type === 'TEXT' ? n.characters : n.name;
    if (n.type === 'INSTANCE') s += ' ' + Object.values(n.componentProperties || {}).map(p => String(p.value)).join(' ');
    if (term.test(s)) hits.push(`${pg.name} › ${n.parent?.name} › ${n.name} (${n.id})`); } }
return hits.slice(0, 200);
```

4. **Emails:** the Email page (app file) and `mailhtml.py` / `send_*`.
5. **Rules:** `docs/decisions.md`, the feature spec, `docs/glossary.json`, the skills that quote it, the roles matrix (app file › 01).

## 3. Change all of them

- Change the **main component** in the library, never instance overrides screen by screen. Edit recipe header text inside the `Header` instance only (row titles share the name `Title`).
- App file: change the screen and its row **Note**; rows whose note says "same as X" inherit, so check X's note still holds.
- Library changes reach the app only after Eli publishes. Add each changed library part to your report under **Needs publish** (the hook also records it in `.claude/state/pending-publish.json`).
- Code: additive data changes only; never rewrite live rows; the component in `components.py`, not page markup.
- **When Eli names a control, fix the class:** "the search bar" means every search bar. Inventory every instance (grep the component and any raw markup) before building, and change them all.
- **Removing a feature** (e.g. for legal reasons, like the Sport:80 lookup on Dec 11): delete it everywhere: routes, helpers, settings, docs and tests. Keep only the hand process and stored data; never stub it or switch it off.
- Docs: decision entry (new or updated), spec, glossary (new approved word or a banned one), skills that quote it, system map JSON if places moved.
- **Decision IDs:** before numbering a decision, search `docs/decisions.md` and the library's component descriptions for the next free ID, and log every decision in `docs/decisions.md` the same day Figma uses it (Dec 13: D-116/D-117 were used in the library but not logged).

## 4. Verify (see `regulars-definition-of-done`)

Re-run the search from step 2. The old thing should return zero hits (or only hits you list as intentionally unchanged, with the reason). Then the audits and screenshots the definition of done asks for.

## 5. Report: the "Spread to" block

Every final message after a change ends with this block. The stop hook checks it's there.

```
Spread to:
- Library: <part> (needs publish) …
- App file: <page row: screen> …
- Code: <file: function/template> … (or "not yet: waits for review")
- Docs: <decision/spec/skill/glossary/map> …
- Checked, unchanged on purpose: <place: reason> …
- Search after: "<term>" → 0 hits in library, 0 in app, 0 in code
```

If something couldn't be updated (blocked, needs Eli, needs publish), it goes in the block with the reason. Never leave it out.
