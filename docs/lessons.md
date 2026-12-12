# Lessons

Every correction from Eli, newest first: `date · what went wrong · the rule · where it lives now`. Agents read the top of this file at session start (hook) and add a line in the same turn as any correction (`regulars-definition-of-done` › Learning loop).

- 2026-12-10 · The join-code sheet's Group card said "Water polo · Swim · San Diego" right above a Sports list with the same sports · Say a fact once per view: when a sheet lists something below, the card above drops it (Group card Detail = city only in Body / Group) · library Body / Group description
- 2026-12-07 · The + and Send icons in the chat composer sat 2px right and 2–4px low ("don't seem center in their button"): an old `.iconbtn svg` rule kept them 24px and the button's 44px line-height pushed them down · For every icon button, measure the icon's box inside the button (equal insets on all sides) and reset inherited svg size, line-height and pseudo-elements on the button itself
- 2026-12-07 · The practice tile in Chat kept the Event tile's 168 minimum height with its RSVP bar hidden, leaving an empty band ("Why so much space… for the practice card?") · When an optional part of a component is off, check that no fixed or minimum size still holds its space; minimums belong to the variant that needs them (Square), not to every variant · library Event tile Wide now hugs
- 2026-12-07 · Lineup kept the code's type chips as a second wrapping row next to Figma's When chips, with the simpler option only written up as a question ("Did you rethink these filters to simplify?") · When the code has a control Figma lacks, design the merge first (one row, a Filter chip opening a sheet) and ask before building the stacked version · D-036, `craftsmanship-standard` (Merge patterns)
- 2026-12-07 · The Attendance faces (and Avatar XS, Sport dot) drew their 2px ring inside the 24 circle, so initials like "DP" ran past the edge · Read stroke alignment from Figma: an OUTSIDE stroke is a `box-shadow: 0 0 0 2px` ring around a content-box circle, never a border · `.cursor/skills/regulars-design-system/SKILL.md`
- 2026-12-06 · Signed-out screens had no Regulars brand; my first fix stacked an oversized lockup on a back-arrow bar and crammed the spacing · Signed-out screens: brand area (mark 28, 32 top) → Large title → 24 → content; root screens have no back · A10 Guest
- 2026-12-06 · Lineup Coming up was out of order (April, June, then December) with no years · Date lists are sorted by date with month-year dividers · D-032
- 2026-12-06 · Row notes grew to two lines and ran over the screens on 99 rows · Screens sit 24 below their note; the app audit fails a note that overlaps · `regulars-definition-of-done`
- 2026-12-06 · Schedule home had no title (greeting buried in the drawer) and a ghost "No map." below contrast, both carried over from 2.0 · Page title at the top; error states use the Empty state pattern with readable text tokens; never a fill token as text · D-032
- 2026-12-06 · A Primary button kept a light icon after its Style was switched ("odd light icon") · Icon = label color; run ICON_AUDIT after Figma writes; stop hook requires it · `regulars-figma`, `regulars-definition-of-done`, stop gate
- 2026-12-06 · Competition crest was a rounded square (my own rule) and looked off in the nav bar · Crests are always round; no invented shapes · `regulars-figma`, library Crest
- 2026-12-06 · Seen by showed 3 people + "+3 more"; names weren't tappable · Lists show everyone and scroll; a person row opens their profile pushed into the same sheet · library Body / People Mode=Seen
- 2026-12-06 · Profile had no way to edit details or the photo, though the live app has it · Inventory the code before redesigning an area (`regulars-area-audit`) · A6 Edit profile
- 2026-12-06 · Credential showed "Not cleared" in lime on lines 2–3 (only line 1 followed the status) and red for sports never asked about · Status is per sport line (library Clearance line); sports never asked about are gray with no label; red only when Going is blocked · D-028, `regulars-role-rows`
- 2026-12-06 · Role rows were filled with copies of Cleared member that changed only the nav bar (Uncleared showed Cleared sports; the member Profile said Coach) · A copy is right only once the role's differences are applied and read on a screenshot · `regulars-role-rows`, `role_rows_reminder.py`, stop gate
- 2026-12-06 · Role rows that matched another role had only a Note, so they read as missing pages · Every role row shows its screens: turn the source screen into a local component and place linked instances (nav swapped per role); a Note explains, never replaces · `regulars-definition-of-done` (app audit fails an empty row), `regulars-figma-files`
- 2026-12-06 · Agents understood the rules but didn't apply them: changes landed in one place, checks were skipped, "done" was claimed without proof · Find every place with the system map, spread every change, prove it, end with a Spread to block · `regulars-system-map`, `regulars-change-propagation`, `regulars-definition-of-done`, Claude Code hooks
- 2026-12-06 · Interest-check screens used "In / Maybe / Out" copied from old code · Answers are only Going · Interested · Pass; banned words live in the glossary and are scanned by hooks · `regulars-signups`, `docs/glossary.json`
- 2026-12-06 · Going payment sheet titled "How are you coming?" · Title is "Pay for this practice"; lists say "Choose one" · D-027, glossary
- 2026-12-06 · "No number yet" offered a separate "free week" · It is the club's Free trial plan; length can match the insurance trial (USA Water Polo 2 weeks) · D-026, `regulars-pricing`
- 2026-12-06 · Pricing screens and a feature page were put in the library · Library = components only; screens and flows go in Regulars · App · `regulars-figma-files`, PreToolUse hook asks before adding a library page
- 2026-12-06 · App screens sat on top of an old "Page ·" frame and each other · Restack rows after every write; run the app audit · `regulars-definition-of-done`
- 2026-12-06 · New library sheets weren't usable in the app file · Library changes need Eli to publish; list them under Needs publish · `regulars-figma-files`, PostToolUse tracker
- 2026-12-06 · Admin lite was going to see pricing · Admin lite never touches pricing or charges · D-025
- 2026-12-08 · Channel rows showed who's in and the channel's rules as the second line, read literally from frame 31 · A chat row's second line is always the chat: last message or poll, else "You're a member"; rules and following live elsewhere · D-053
- 2026-12-10 · Part-time coaches were a fixed "Coach lite" role · Roles belong to the group (name, access, coaches' pass) in Manage › Club › Roles; outside Manage a coach-access role still shows as Coach · D-078
- 2026-12-11 · The automatic Sport:80 lookup was only switched off (stubs, a 410 API, an always-False flag), so its code and tests stayed in the app · When Eli removes a feature for legal reasons, delete it: routes, helpers, settings, docs and tests. Keep only the hand process and stored data; never stub it
- 2026-12-12 · Regulars admin showed two headers (‹ Discover from the shell, then × Regulars admin from the page) · A page that draws its own top bar is a sheet in nav.py, so the shell doesn't add one
- 2026-12-12 · Wrapping results in a display:contents block (D-108) moved them out of `.rg-ck>*`, so the section header got its 24/12 margins back on top of the stack's 24 gap (48 above "60 people", 36 below) · A wrapper that lays out as absent must be added to every child-combinator rule of its parent (`.rg-ck>[data-live-results]>*`)
- 2026-12-12 · The Participants search sent ?q= but people_html never read it, so searching showed everyone · A field that sends a value needs a test that the value changes the result
- 2026-12-12 · Fixed search on one page when Eli meant every search bar; Manage's search was also submitting to a JSON endpoint · When Eli names a control, fix the class: inventory every instance (grep the component and raw markup) before building
- 2026-12-12 · Participants' back pointed at /manage/area/people, which redirects to /members, so back reloaded the same page · A parent that redirects to its child is a loop: point back at where the redirect lands from (Manage); filtered views go up to the list · nav.py _members_parent
- 2026-12-12 · The chat seed sat in a <template> and was read with .textContent (always "" for a template), so every chat waited for a fetch and Seen by popped in after the messages · Read a <template>'s text from .content; a seed that silently fails must fail a test
- 2026-12-12 · Assign (Button component) was 48 tall beside the hand-written 36px Mark resolved: the bar's rule set height but not min-height, and .rg-btn's min-height won · When a container resizes buttons, set min-height too

## Hook ideas

Ideas for checks a hook could run. Eli adds them to `.cursor/hooks.json` (protected) or `.claude/settings.json`.

- Cursor `sessionStart` (`.cursor/hooks/session_start.py`, protected): mention both Figma files, `docs/system-map.md` and the top of this file, like the Claude Code session hook does.
- Cursor `stop` (`stop_review.py`, protected): require the Spread to block when files changed, like the Claude Code stop gate.

- 2026-12-12 · Merged v3 to live with Everything/Discover still on, though app.py said "the first live Grunions push turns both off." · Before any merge to main, grep for live-only switches and "live push" notes and set them first.

- 2026-12-12 · D-108 changed the Manage search form but test_public.py still checked the old action, so main carried a new failure hidden under "advisory". · After changing markup, grep every test file for the old string, and read the advisory CI log before merging, not only its pass count.
