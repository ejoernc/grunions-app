# Overlay map: every sheet, panel, menu and dialog in the app

Figma: Regulars Design System › **07 · Overlays & pickers**. System rules are in `v3-patterns.md` (Overlay system). Use this map when you touch any `<dialog>` in the code: rebuild it as **shell + body block + header/footer text**, never as new markup.

Shells: **Sheet** (Compact = Bottom sheet · Medium = Side panel 400 · Expanded/Large = Side panel 440 · Dialog only for Confirm), **Menu** (Compact = sheet · Medium+ = popover 256 at the ⋯), **Toast** (one component, in 05 · Building blocks).
Bodies: Calendar (Schedule day · Form day · Month · Year · Range · Multi) · Time · Options · Field · Form · People (Pick · Coaches) · Payment · Document · Summary · Message (Default · Typed) · Upload · Place · Map · Team color · Code. States: Loading · Empty · Error · Success.

## Gates on an action (open on Going / Join / Check in)
| Code id | Moment | Shell | Body | Recipe |
|---|---|---|---|---|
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

**Tapping a person** (Going, Coaches, Rides, chat, Members) opens **Recipe / Person · Member / Coach / Admin view** = Sheet + **Body / Person** (`Viewer=`). Footer: Cancel · **Message <first name>** (opens the DM). Code ids: `personMenu` (member + staff branches), `roleSheet`, the member status drawer (`/members/<id>/status`, Mark paid), `editDetails`, `mergeSheet`, `removeSheet`.
- Member viewer: Report · Block. No compliance, contact or role.
- Coach viewer: this practice's check-in (Toggle), then read-only status (pills for compliance, meta text for payment).
- Admin viewer: the same rows carry the action that marks them (**Mark paid** pushes Recipe / Mark payment: Paying member · Drop-in paid · Not paying; **Update** opens compliance), then Manage: Role (pushes Recipe / Change role: Member · Coach · Admin), Edit details, Merge duplicate, Remove (opens Confirm).
| Code id | Shell | Body |
|---|---|---|
| assign, sheetCoaches, pqCoaches (coaches + head coach in ONE list: People · Coaches, Recipe / Assign coaches) | Sheet | People · Coaches |
| pickPeople, newChat, boardSheet, seatSheet | Sheet | People (checkbox; radio for one person) |
| sheetLead | Sheet | People · Coaches (same list as coaches: Head pill, “Make head”) |
| channelSheet | Sheet | Field → push People |
| mergeSheet | Sheet | People (radio) + Confirm |
| seenSheet, whoSheet, statusSheet, bouncedSheet, unopenedSheet | Sheet | People (list, Credential leading) — Who’s going pattern |

## Menus (⋯ and Create)
crestMenu, selfMenu, personMenu, evMore, pqMore, chatActions, actSheet (message actions), createSheet → **Menu**. Destructive items go last after a divider and open a Confirm.

## Confirm (Dialog everywhere)
cancel, cancelSheet, delete, deleteSheet, removeSheet, sendSheet, sheetSocialAll (“this event / following / all”) → **Sheet · Dialog** + Message (+ Options for scope). Title = the question; primary = the verb (Tone=Destructive when it removes or cancels); secondary = “Keep it”.

## Read / detail
| Code id | Shell | Body |
|---|---|---|
| mapSheet | Sheet | Map |
| docEdit, docPublish | Sheet | Document + Form |
| paidSheet, paidHistory, memSheet | Sheet | Summary (+ Options) |
| embedSheet | Sheet | Code |
| wx | Sheet | Message (+ action) |
| (event card on tablet/desktop) | Side panel | Summary + RSVP — Recipe / Event details |

## Rules that keep this honest
- One shell at a time. A field inside a shell pushes its picker into the same shell; footer secondary becomes **Back** (root view says **Cancel**).
- Bottom sheet on Compact, side panel on Medium+ (page stays usable, no backdrop), Dialog only for Confirm, Menu popover only for ⋯.
- Surface ladder: shell `surface/default`, items inside `surface/raised`.
- When you build a ⚑ body, design it in Figma first (07 · Body blocks), add it here, then code it.

## States every sheet can show
Loading (skeleton shaped like the content, after 300 ms; primary disabled) · Empty (what happened + next step, ≤ 1 action) · Error (Critical callout at the top + Try again; never auto-close; field problems use Input State=Error) · Success (end of a gated flow: lime check, what's true now, single "Done") · Keyboard open (sheet rides above the keyboard; footer always visible) · Typed confirm (irreversible actions: primary disabled until the exact word is typed).
