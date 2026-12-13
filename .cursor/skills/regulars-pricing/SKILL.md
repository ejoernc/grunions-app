---
name: regulars-pricing
description: Use for anything about memberships, club fees (dues), drop-ins, passes, free trials, what someone owes, payment steps at Going or check-in, or the pricing/charges screens. Defines the model, the rules and the words.
---

# Pricing, memberships and club fees

Full spec: `docs/features/pricing-and-payments.md`. Decisions: D-021, D-024 to D-027. Figma: library 07 (`Recipe / Plan · …`, `Going · …`, `Apply · …`, `Review application`, `Change plan`, `Member charges`, `My balance`); app file A9 (Admin, Board), A2 (member rows), A6 (What you owe), A7 (check-in), A8 (event pricing).

## The model

- **Free is the default.** No plan covering an activity = no payment step, no charge, no balance. Every plan type is optional.
- **Plan types:** Membership (billed every week, month, quarter or year) · Session pack · Drop-in · Free trial · Club fee.
- **Scope:** sports (one, several, all) × activities. Defaults to **practices**; scrimmages and games only if checked. Leagues and tournaments are priced per registration, not by plans.
- **Membership coverage** = discount on each session (percent or dollars off that sport's drop-in price; 100% = every session) + sessions included (unlimited, or N per week/month; past it, the drop-in price).
- **Club fee** (what clubs call dues): stacked on top of any plan; all or chosen sports; required; drop-ins pay it or not; due before the first Going (then each period) or on a set date. UI word: **club fee**. "Dues" is fine in a club's own plan name.
- **Free trial** length: days, sessions, or **Insurance** (matches the sport's governing-body trial, set on the sport; USA Water Polo = 2 weeks). "Offer it at the insurance step" makes it the "No number yet" choice at the first Going (D-026). "Start at their first Going" (Days or Insurance length) starts it on its own at a new member's first Going: no plan list, number asked when it ends (D-114).
- **Who can get a plan:** Everyone · New members only · Approved members (admin-built questions; Who approves = Admins, or Admins and coaches; approve or Change plan, never a plain decline; D-024) · Specific people (hidden plan: only those people and admins ever see it).
- **Per-event pricing** (D-027): Club plans (default) · Free · Custom price (separate fee; "Memberships still cover it"; when it's charged).
- **When a session is charged** (per plan): when they tap Going · when a coach checks them in (no-shows free) · at the end of the week or month. Due dates come from the rule; nothing runs at month end. Pass or undoing a check-in voids an unpaid charge.
- **Charges ledger:** one row per amount owed (person, plan, event, amount, reason, due date, status owed · paid · waived · void, paid how). $0 sessions are logged so packs and limits count from it. Payment links today and Regulars payments later settle the same rows.
- **No Stripe** until Regulars is a legal business. Payment links (Club Assistant for Grunions) are temporary; say so on screen.

## What people see

- Going, covered → no step. End-of-period billing → no sheet; toast "Going · $16 added to December"; **What you owe** on Me (only then, only to that member and admins). At check-in → no step. Charged at Going → **"Pay for this practice"** sheet. Club fee unpaid → it comes first, with the plan choice, in one sheet. Approval plan → Apply, then Pending.
- Sheet titles: "Pay for this practice", "Before your first practice", "Apply", "Review request", "Change plan", "What you owe", "Charges". Option lists say "Choose one".
- Answer words come from `regulars-signups` (Going · Interested · Pass). Never "How are you coming?", "In", "Maybe".

## Who does what (D-025)

- Pricing setup (plans, fees, applications, hidden plans): **Admin, Owner**.
- Settle charges (Mark paid, Waive) and review requests: **Board, Admin, Owner**. Coaches review only plans whose Who approves includes coaches, at check-in.
- **Admin lite:** no pricing, no charges.

## Data (additive only)

Keep `payment_plans`, `payment_prices`, `access_entitlements`, `plan_programs`, `plan_people`, `payment_providers`. New plan columns (coverage, charge timing, club-fee rules, default, insurance-trial length), `charges` (from `payment_records` = paid, `payment_checks` = owed), `plan_questions`, `plan_applications`, per-event pricing columns on `practices`, and a **Track charges** club setting that is off by default. Never rewrite RSVPs or live rows.
- Club fee: charged at Going once per period for the sports it covers; **Who doesn’t pay it** lists plans whose holders skip it, checked at every Going (D-117).
