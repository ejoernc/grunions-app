# Overlay map: every sheet, panel, menu and dialog in the app

Figma: Regulars Design System › **07 · Overlays & pickers**. System rules are in `v3-patterns.md` (Overlay system). Use this map when you touch any `<dialog>` in the code: rebuild it as **shell + body block + header/footer text**, never as new markup.

Shells: **Sheet** (Compact = Bottom sheet · Medium = Side panel 400 · Expanded/Large = Side panel 440 · Dialog only for Confirm), **Menu** (Compact = sheet · Medium+ = popover 256 at the ⋯), **Toast** (one component, in 05 · Building blocks).
Bodies: Calendar (Schedule day · Form day · Month · Year · Range · Multi) · Time · Options · Field · Form · People (Pick · Coaches) · Payment · Document · Summary · Message (Default · Typed) · Upload · Place · Map · Team color · Code. States: Loading · Empty · Error · Success.

## Gates on an action (open on Going / Join / Check in)
| Code id | Moment | Shell | Body | Recipe |
|---|---|---|---|---|
| (first Going) | First Going only, 3 steps with a step bar: insurance (USA Water Polo # + legal sex; “No number yet” checkbox disables the # → free week only; after the trial the checkbox is gone and Free trial drops from step 2) → pass (membership · practice pass · drop-in · free trial) → sport waiver if the sport has one (D-036). Club waiver is at team sign-up. | Sheet (pushed steps) | Form · First Going · 1 Insurance / 2 Pass / 3 Sport waiver | Recipe / First Going · 1 Insurance / 2 Pass / 3 Sport waiver (flow 12 step 8) |
| rideAsk | Ask for a ride (always available, D-032) | Sheet | Form · Ride ask | Recipe / Ask for a ride (flow 12 step 10) |
| goingMemSheet | Going, not marked paid (paid members never see it) | Sheet | Payment (Membership · Drop-in) | Recipe / Going · Membership, Recipe / Going · Drop-in — primary follows the choice: “Go to Club Assistant” / “Pay drop-in fee” (club’s payment link; pick recorded, board tracks payment) |
| trialDialog | Going on water polo without USAWP (trial pledge) | Sheet | Document (agree) | Recipe / Waiver pattern |
| docRead | Required club document not accepted | Sheet | Document | Recipe / Waiver |
| (USAWP prompt) | Going on water polo without a number | Sheet | Field | Notes pattern, title “Your USAWP number” |
| (waitlist) | Going when full | — | — | RSVP pill reads “Waitlist”; Toast “You’re on the waitlist” |
| ckSheet | Check in (here today as…) | Sheet | Options (radio) | Pick pattern |

## Pickers
| Code id | Shell | Body |
|---|---|---|
| calPop, sheetDate | Sheet | Calendar · Schedule day |
| (birthday, deadlines, any form date) | Sheet | Calendar · Form day (or typed DOB field) |
| sheetTime, sheetSocialTime, daySheet | Sheet | Time |
| sheetFreq, sheetEnds, sheetSport, roleSheet, sexSheet, opensSheet, templateSheet, sheetDivision, pqDivs | Sheet | Options · Single |
| sheetDays, sheetLevels, pqLevels, tabsSheet | Sheet | Options · Multi |
| scheduleSheet | Sheet | Calendar → push Time |
| sheetSkips | Sheet | Calendar · Multi |
| awaySheet | Sheet | Calendar · Range |
| colorSheet | Sheet | Team color |

## Edit one thing
| Code id | Shell | Body |
|---|---|---|
| sheetName, notes, setNotes, plan, message, msgSheet, setVol, emailSheet | Sheet | Field (Single / Multi line) |
| social, setSocial, sheetSocialPlace, sheetVenue | Sheet | Field + Place (verified address) |
| image, sheetCover, photoDlg, attachSheet (photo) | Sheet | Upload |
| importSheet | Sheet | Upload (CSV) |
| editSheet, editDetails, pqWhen, setReg, bodyAdd, bodySheet, roleAdd, passNew, ps_, paidNew, insSheet, icSetup, requestSheet | Sheet | Form (Input, picker fields push, Stepper row, Toggle row) |
| rideAsk, rideOffer, rbAsk, rbOffer, fxAsk, fxOffer | Sheet | Form · Ride offer (Recipe / Offer a ride) |
| cfocus, focusSheet, hostedit | Full screen (Compact) / Side panel | Form — focus editor (full page when > 6 fields) |

## People

**Tapping a person** (Going, Coaches, Rides, chat, roster) opens **Recipe / Person · Teammate / Coach / Admin / Outside team / Staff · About tab** (coaches and admins land on Manage; see v3-patterns "Profile sheet"); the USA Water Polo row opens **Recipe / USA Water Polo** = Sheet (no footer; right side panel on tablet/desktop) + **Body / Person** (`Viewer=`), built from Regulars 2.0 / Person profile. Code ids: `personMenu` (member + staff branches), `roleSheet`, member status drawer (`/members/<id>/status`), `editDetails`, `mergeSheet`, `removeSheet`.
- Teammate: identity (pronouns, sports, since, teams), **Message · Ask for a ride**, Practices · Month · Events, About + sport chips, Teams in common · Going together · Drives to practice.
- Coach / Admin add **Coaches & admins only**: Cleared to practice (status pill), Paying member, Attendance, Trial, Staff notes. **Coaches only:** Checked in for the event in view (Toggle) — only coaches check people in. Paying member is read-only for coaches.
- Admin also (only admins mark payment): Paying member **Change** → Recipe / Mark payment (Body / Form Form=Paid membership = `paidSheet`/`paidNew`: Plan, Status, Valid from, Paid through, Notes, End membership); Emergency contact. Header **Edit** → Menu (Edit details → `editDetails`, Role → Recipe / Change role = `roleSheet`, Merge duplicate → `mergeSheet`, Remove → Confirm = `removeSheet`).
- Outside team (shares a network, not a team): no stats or together rows; Message disabled with "Jane only takes messages from teammates." when they've turned that off.

