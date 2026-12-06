# Figma file layout (Regulars Design System and the app file)

Every page reads like a document: what it is, then its parts, in order. Nothing is placed by hand, so nothing overlaps.

## The rules
1. **Canvas is black** (`#000000`) on every page, including dividers and the cover.
2. **One top-level frame per page**, named `Page · <page name>`, at x 0, y 0. Vertical auto layout, padding 120, gap 160, no fill, Color mode set to Dark (so tokens resolve for text on black). Nothing else sits loose on the canvas.
3. **Page header first:** caps eyebrow "Regulars Design System · v3", page title (Display/M), one intro paragraph (Lead, 880 wide): what the page holds and how to use it.
4. **Sections in reading order:** `Section · <name>` = vertical auto layout, gap 40 → `Section header` (Heading/M title + Body description, 720 wide) → `Content` (horizontal wrap, gap 80 both ways, fixed width ≥ 3200 or the widest child).
5. **Every component set, doc frame, stress test and demo lives in a section.** New component → add it to the right section's Content, never on the canvas.
6. **Text colors are tokens** (`text/primary`, `text/secondary`). Doc backdrops inside component sets use `surface/bg` + dashed `border/subtle`.
7. **No duplicates.** Before creating a component, search every page for the name and the job (Toast, Stepper already existed once). Extend or wrap the existing one.
8. **Section order per page** (keep it): Foundations: Overview · Color · Type · Space · Size classes · Motion. Controls: Actions · Selection · Status & people · Input · Stress tests. Building blocks: Rows & structure · Content · Feedback. Regulars: Identity · Dashboard tiles · Week strip · Events & RSVP. Overlays: Bones · Rows & cells · Body blocks · Shells · Recipes · Responsive.

## Audit (run with `use_figma`, read-only, before handing anything to Eli)
```js
const issues = [];
const names = {};
for (const p of figma.root.children) {
  await figma.setCurrentPageAsync(p);
  const bg = p.backgrounds?.[0]?.color; if (!bg || bg.r + bg.g + bg.b > 0.001) issues.push(`${p.name}: canvas not black`);
  const top = p.children.filter(n => !n.name.startsWith('Cover'));
  if (top.length > 1 || (top[0] && !top[0].name.startsWith('Page · '))) issues.push(`${p.name}: loose top-level nodes: ${top.map(n => n.name).join(', ')}`);
  for (const s of p.findAll(n => n.type === 'COMPONENT_SET' || (n.type === 'COMPONENT' && n.parent.type !== 'COMPONENT_SET'))) {
    if (!s.parent.name.startsWith('Content') && !s.parent.name.startsWith('Page') && !['FRAME', 'COMPONENT', 'INSTANCE'].includes(s.parent.type)) issues.push(`${p.name}: ${s.name} not in a section`);
    (names[s.name] = names[s.name] || []).push(p.name); }
  for (const i of p.findAll(n => n.type === 'INSTANCE' && /^Icon\//.test(n.mainComponent?.name || ''))) {
    const ids = new Set(i.findAll(v => v.type === 'VECTOR' && v.strokes?.length).map(v => v.strokes[0].boundVariables?.color?.id || 'raw'));
    if (ids.size > 1) issues.push(`${p.name}: multicolored icon in ${i.parent?.name}`); }
}
for (const [n, pages] of Object.entries(names)) if (pages.length > 1 && !n.startsWith('Recipe')) issues.push(`duplicate component "${n}" on ${pages.join(', ')}`);
return issues;
```
Then the color/style audit from SKILL.md (unbound paints, text without a style). Report what's left; never hand over with an unexplained issue.

## Screen pages (below the divider)
Pages named `A1 · Event page`, `A2 · …` hold screens built only from library instances. Same layout rules: black canvas, one `Page · <name>` frame, sections per size (Phone · 390 / Tablet & desktop). Phone screens are full-length frames (390 wide, hug height, radius 28) with the nav pinned 24 from the bottom; tablet 1112×834 with the rail; desktop 1280×800 with the sidebar.
Audit also: **no icon the same color as the shape behind it** (the merge/swap of icons can leave an arrow the color of its own circle).

## Pinned nav and overlays are bottom-bound
On every screen frame, the phone Nav bar is absolute with constraints **horizontal CENTER, vertical MAX (bottom)**, 24 from the bottom; scrims are STRETCH × STRETCH; bottom sheets are STRETCH × MAX (top no higher than 64). Then adding or removing content (e.g. “Load earlier messages”) can’t leave the nav floating over the composer. Eli caught a nav sitting on the message box after the screen grew. After any change to a screen’s content, re-run the pin check: every Nav bar’s `y == frame.height - height - 24`.
