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
