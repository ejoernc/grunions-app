# Flows map

## Inventory · Manage (Dec 6, 2026)

Source of truth: routes in `app.py`, templates in `ui.py`, `clubemail.py`, `publicfeed.py`. Built? = a v3 screen exists in Regulars · App A9 (Admin row; Board and Owner get linked copies; Admin lite and coaches per D-025).

| Feature | Lives in code | Who | States | Built? |
|---|---|---|---|---|
| Manage dashboard, areas | `/manage`, `/manage/area/<area>` | Admin, Board, Owner (Admin lite: no People, no pricing) | — | Yes |
| Search | `/manage/search` | same | results, empty | Yes (Admin, Board, Owner; empty state not drawn) |
| People list, filters, person | `/members`, `/admin/member/<id>` | Admin, Board, Owner | default, filtered, filter sheet | Yes (D-029) |
| Approvals queue | `/approvals` (`can_host_practice`) | Admin, Board, Owner, Admin lite, active coaches | list, event, empty | Yes (list + event; empty state not drawn) |
| Email home (templates, drafts, scheduled, sent) | `/manage/email`, `T["email_home"]` | Admin, Board, Owner, Admin lite | empty, drafts, sent | Yes (list) |
| Email builder (To, Subject, blocks, Preview, Send…) | `/manage/email/<id>`, `T["email_builder"]` | same | draft | Yes (To first, no header Save, draft note, Delete draft) |
| Template sheet | `templateSheet` | same | — | Yes |
| Add block sheet (Header, Text, Practice, Image, Button, Footer) | `addBlock` | same | — | Yes |
| Block editors: Header (kicker, big text, headline, color), Text, Practice (pick a practice), Image (alt, link), Button (label, link); Move up/down, Remove | block sheets | same | — | Yes |
| Preview (Send test to me, Schedule, Send) | `/manage/email/<id>/preview` | same | — | Yes |
| Send confirm | `sendSheet` | same | — | Yes |
| Schedule (when, Pacific) | `scheduleSheet` | same | — | Yes |
| Report (Duplicate, Didn't open, Bounced) | `/manage/email/<id>/report` | same | sent, sheets | Yes |
| Unsubscribe page | `T["email_unsub"]` | anyone with the link | done | Yes (A10 Guest) |
| Website widget (message, weekly, accent, embed code, platform steps, share link) | `/manage/widget` | Admin, Board, Owner (`admin_required`; not Admin lite) | — | Yes (main screen + sheets Message · Tabs · Opens on · Color · Embed) |
| Public widget preview | `/widget` | visitors | schedule, empty | No |
| Public team page (D-030 “Use Regulars for our website”) | new | visitors | — | Yes (A10 Guest › Team page · about / schedule) |
| Club: Sports, Sport, divisions, requirements | `/manage/club/programs…` | Admin, Board, Owner | — | Yes |
| Club: per-sport rules, usual schedule day | `…/rules`, `…/schedule` | same | — | Yes (Requirement · edit, Weekly schedule · day) |
| Club: venues, documents, staff, permissions, reminders | `/manage/club/…` | same | — | Yes |
| Club: leadership (board, per sport), coach pages | `/manage/club/leadership`, `/leaders`, `/coaches/<slug>` | same | — | Partly (merged into Club · Staff; public coach pages not drawn) |
| Club: compliance requirements list and editor | `/manage/club/compliance`, `/requirements` | same | — | Partly (per-sport editor; club-wide definition editor not drawn) |
| Club: integrations | `/manage/club/integrations` | same | — | No |
| Pricing: plans, fee, drop-in, pack, trial, approval, hidden | `/manage/pricing…`, `/manage/club/plans` | Admin, Board, Owner (never Admin lite) | — | Yes |
| Pricing: payment providers (temporary Club Assistant link) | `/manage/pricing/providers` | same | — | Yes (Stripe off · coming later) |
| Tools: QR, transfer, usage, weather | `/manage/tools/…` | Admin, Board, Owner, Admin lite | — | Yes |
| Tools: import members | `/import` | same | upload, done | Yes (upload + result on Data transfer) |
| Tools: export (CSV, Google Sheet, all.zip) | `/export…` | same | — | Yes |
| Tools: email test | `/admin/email-test` | Admin | — | No |

## Inventory · Access (signed out)

| Feature | Code | States | Built? |
|---|---|---|---|
| Sign in (Google, email link) | `/login`, `T["login"]` | default; link expired; Google failed; no account for email | Yes |
| Check your email | `send_link` | sent, resend, different email | Yes |
| Join (invite) | `/join`, `T["join"]` | form, under 18 | Yes |
| Google not verified email | `/auth/google/callback` | notice | No |

## Inventory · Chat (A5, Dec 7, 2026)

Figma App file page A5 · Chat (cleared member row `1:92`, 37 screens; the same set repeats per role). Code: `/chat` (app.py ~3786), `team_chat_html`, `T["chat"]` (ui.py, thread + composer JS), `chat_sheets`, `_actions_bundle`, `_request_dialog`, polls routes (`/polls/*`, `/chat/polls`).

| # | Screen (Figma) | Code | Who | v3 component / recipe | Built? |
|---|---|---|---|---|---|
| 1 | chat/list · Chat | `/chat?view=list` · `team_chat_html` | all | Top bar Large · Chat row · Event tile Wide · Slot/Icon row | ✅ Dec 7 |
| 2 | chat/team · #everyone | `/chat?c=team` · `T["chat"]` | all | Top bar Chat · message bubbles · composer | ✅ Dec 7 (Seen by under your last message) |
| 3 | Message actions · theirs | `#actSheet` (react, reply, copy, report) | all | Menu · Show reactions | ☐ |
| 4 | Message actions · mine | `#actSheet` (edit, delete) | all | Menu · Show reactions | ☐ |
| 5 / 5b | Seen by › Person | `#seenSheet` → `/chat/person/<id>` | all | Recipe / Seen by · Person | ☐ |
| 6 | Typing | thread JS | all | typing row | ☐ |
| 7 | Reply | `#quoteBar` | all | composer reply bar | ☐ |
| 8 | Edit | `#editBar` | all | composer edit bar | ☐ |
| 9 | Photo messages | photo bubbles · `/api/messages` | all | photo bubble | ☐ |
| 10 | Read-only practice chat | `chat_locked` | all | locked composer | ☐ |
| 11 | Add to chat (+) | `#attachSheet` (photo · poll) | all | Recipe / Add to chat | ☐ |
| 12 / 32 | New poll · Edit poll | `T["poll_new"]` / `T["poll_edit"]` | all | Body / Form | ☐ |
| 13 | Poll attached | `#pollAttach` | all | composer attachment | ☐ |
| 14 | Poll in chat · not voted | `components.poll_card` | all | Poll card | ☐ |
| 15 / 16 | Poll page · vote / results | `T["poll_page"]` | all | Option rows · results | ☐ |
| 17 | Polls list | `/chat/polls` · `T["chat_polls"]` | all | List rows | ☐ |
| 18 / 34 | Chat actions · DM actions | `data-kind` action sheet (`_actions_bundle`) | all | Menu | ☐ |
| 19 | Mute | `/chat/mute` | all | Recipe / Mute | ☐ |
| 20 / 21 | New chat · New group | `.chatplus` → `chat_sheets` | all | Recipe / New chat · Pick people | ☐ |
| 22 / 35 | New channel · Edit channel | `/chat/channels` | admin, board, owner | Recipe / New channel · Edit channel | ☐ |
| 23 | Personal messages (Me › Chat) | `/inbox?place=me` · `_chat_title("direct")` | all | Top bar Large (YOU) · Chat rows | ◐ top bar only |
| 24 | Your requests | `/chat?c=requests` · `requests_list_html` | members | Chat rows | ☐ |
| 25 | Ask the club | `_request_dialog` | members | Recipe / New request | ☐ |
| 26 / 36 | Request thread · Assign | `/chat?c=req:<id>` · `/chat/requests/<id>/assign` | all · staff | thread · Recipe / Assign request | ☐ |
| 27 | Coaches room · not for you | coach channel refusal | members | Empty / refusal | ☐ |
| 28 | Who reacted | `#whoSheet` · `/api/messages/<id>/reactors` | all | Recipe / Who reacted | ☐ |
| 29 | Delete message | `#actConfirm` | sender, admin | Confirm dialog | ☐ |
| 30 | Practice chats | `/chat?view=practices` · `practice_picker_html` | all | Chat rows | ☐ |
| 31 | Channels | `/chat/channels` | all | Chat rows · Browse | ☐ |
| 33 | Photo actions | photo `#actSheet` | all | Menu | ☐ |
| — | Left channels · Rejoin | `_rejoin_form` in list | all | Chat row + Rejoin | kept, restyled rows |
| — | Following a practice (not going) | `chat_follows` row + Leave | all | Chat row | kept, restyled rows |
