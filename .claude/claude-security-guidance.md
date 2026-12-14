# Security guidance for Regulars

Read by the security-guidance plugin's reviews (end of turn and commit). Regulars is a Flask + Jinja app for adult sports and recreation clubs, with live member data in SQLite on the Render disk (`DATA_DIR=/data`). Flag anything below as a finding.

## Live data

- Schema changes are additive only (`CREATE TABLE IF NOT EXISTS`, `ADD COLUMN`). No `DROP`, `TRUNCATE`, row rewrites on boot, or migrations that rename or retype a column. Any `DELETE` or `UPDATE` must be scoped by id and group.
- Code paths must never point at `/data` or the live database from tests, seed scripts or tools; they use a temporary `DATA_DIR`.

## Who can see what (authorization)

- People belong to several groups and can be admin of only one: roles are per group. Every route that reads or writes a group's members, charges, notes, documents, chats or exports must check the signed-in person's role **in that group** (not a global flag, not the group in the URL alone). Treat a missing check as an IDOR.
- Board chat, coach notes, member notes, charges and plan applications are visible only to the roles that own them. A member sees only what they owe, never another member's charges.
- Private groups join with a 6-digit code: the check must stay server-side, and repeated wrong codes should be rate limited.
- Public pages (`/t/<slug>`, `/t/<slug>/schedule`, `/widget`, `/api/public/feed`) show only what a group published: no member names, photos, contact details or private groups.
- The bot read APIs need the `BOT_API_KEY` bearer token compared with `secrets.compare_digest`.

## Personal data

- Sensitive fields: birth date (members are 18+), phone, email, a member's last location (for leave-by and travel time), the sex on a governing-body (association) membership, how someone identifies, association membership numbers, waivers and uploaded documents. Never log them, never put them in URLs or public payloads, and never send them to third parties.
- The members CSV export is admin-only for that group.
- There must be no code that looks up insurance or association membership automatically (USA Water Polo or any other body): admins check by hand. Flag any scraping or lookup of a governing body's site or API.

## Input and output

- Every POST checks the CSRF token (`csrf` form field or `X-CSRF` header).
- Jinja autoescaping stays on; HTML built in Python escapes user text (names, group names, messages, event titles, about text). Flag `Markup()`, `|safe` or string-built HTML that includes user input without escaping.
- Admin-entered links (payment URLs, document URLs, website embeds) must be `https://` and rendered as links, never as `javascript:` or raw HTML. The email template builder must not let a block inject script or tracking into another club's mail.
- Uploads (images, PDFs): check type and size, re-encode images, store outside the static folder, and serve with the stored content type.
- Messages from non-members to coaches or the board (public team page) need rate limiting and must not reveal the recipients' contact details.
- Redirects after login or join only go to local paths.

## Secrets

- `SECRET_KEY`, `BOT_API_KEY`, SMTP, Google and Mapbox credentials come from the environment. Never hardcode them, log them or commit `.env.local`.

## Payments (coming)

- Today clubs set external payment URLs and admins mark payments by hand. When Stripe Connect lands: verify webhook signatures, compute amounts on the server from the club's plans (never trust a client amount), make charge creation idempotent, and keep each club's connected account separate.
