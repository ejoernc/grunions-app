# Feature: Flexible pricing and payments

**Status:** Structure built on `v3-app` (Dec 8, 2026): `pricing.py`, Track charges off by default. Screens next.
**Branch / PR:** `payments-structure`

## Eli's request (his words)

> Clubs do plans differently: some clubs have monthly, set week, set annual, set quarterly plans. Some have free trials based on number of practices, a week or set time, or it's only for one sport, or all the sports, and one may want to have practice passes or drop-in fees. A club may have an annual members fee on top of that, or may not, or it could be a quarterly fee or not, and it could be sport specific or not. There needs to be flexibility.

> Payments could take place at the time you hit Going, once a coach marks you present, or at the end of the week or month of practices you hit Going. Monthly memberships could be 100% the fee, a portion, or a set number of practices you can attend per week or per month.

> A portion could be a dollar amount or a percentage, like $5 off or 20% off.

> If the club charges at the end of a period (like the end of the month), reveal to members, only to themselves, what they owe or will be charged when that period comes, and admins can see that too. If the club charges at check-in or when they hit Going, there's no need to show it.

> No Stripe yet: Regulars isn't a legal business. Set the structure up. The Club Assistant URL for Grunions is temporary; we don't want it long-term.

> This is for practices. It may not cover games or scrimmages, and payments are different for leagues.

> A club may not need to have fees for practices.

> Memberships with discounts could be financial aid or a military offer. We should have a questionnaire and an approval from the admin for members to select a certain membership or payment plan. Admins should be able to build that questionnaire for someone to apply to. Then a coach or admin at practice can approve them, or change the plan for them to something else if they don't meet it. (Who approves is set per plan: yes.)

> I want secret plans that allow teams to apply memberships specifically to particular people.

> Build these features in the new Figma, with the mindset that you'll be rebuilding the app and need to keep or merge the existing data and data structures into the new build.

## Goal and scope

- Goal: any club can set up its own mix of plans, decide when sessions are charged, and track what each person owes in one ledger that a payment provider can settle later.
- Roles: Admin and Owner (set up pricing; settle charges with Board). Admin lite doesn't touch pricing or charges (D-025), Member (pays, sees a balance only under end-of-period billing), Coach (check-in can create a charge).
- In scope: plan types and rules, membership coverage, charge timing, club fees, charges ledger, member balance, merge plan for existing data.
- Out of scope: league and tournament payments (designed with Leagues; they share the charges ledger), Stripe or any card payments (until Regulars is a legal business), proration (open question), the Club › Pricing list and club-wide Charges screens (wait for the rebuilt app file).

## Model

| Concept | Fields | Notes |
|---|---|---|
| Free (default) | no plan for an activity | Every plan type is optional, and so is having any. With no plan covering an activity, Going has no payment step, no charges are created and no balance shows. Any mix works: free practices with paid games, only a club fee, only drop-ins. Club › Pricing with no plans reads "Practices are free" with one action, Add a plan. |
| Plan | type (membership, session pack, drop-in, free trial, club fee), price history, billed every (week, month, quarter, year), sports, activities, Lineup categories, audience, active dates, one per person, default plan, how it's paid | Price history is the existing `payment_prices` (effective dates). Activities default to **practices**; scrimmages and games are covered only if the club checks them, otherwise they use their own drop-in or plan. |
| Membership coverage | discount kind (percent or dollar) + value; sessions included (unlimited or N) + per (week or month) | Every session = 100% and unlimited. Part = 20% or $5 off. Set number = 100% with 8 a month. Past the limit: the drop-in price. |
| Session price | that sport's drop-in price minus the discount | If no drop-in price is set, the session is $0 and the board sees a warning. |
| Charge timing | charge on: Going, check-in, or end of period (week or month) | Set per plan that can charge for a session. The due date comes from the rule, so no month-end job is needed. Taking a Going back or undoing a check-in voids an unpaid charge. |
| Club fee | plan of type club fee: required, all sports or chosen sports, drop-ins pay it too (yes or no), due before the first Going or on a set date | Stacks on top of any plan. |
| Plans that need approval | audience `approved`; application questions (yes or no, pick from a list, short answer, upload; required or optional); approval lasts (until removed, 6 months, 1 year); who approves (Admins, or Admins and coaches) | A member applies from the plan choice. While pending, they can come another way. The approver approves, or uses Change plan to put them on another plan, with a note. Only approvers see the answers. A pending request shows on the check-in row, and coaches who can approve decide there. |
| Hidden plans | audience `specific` (Who can get it › Specific people) + its people list | Never shown to anyone else: not on the Going sheet, Me, the team page or the website. Only admins see it, in Pricing and Mark payment. Adding a person puts them on it: no picking, no application. For a coaches rate, a sponsor comp, a one-off deal. Uses today's `plan_people`. |
| Insurance free trial | Free trial plan with length = Insurance, plus "Offer it at the insurance step" | The length follows the sport's governing-body trial (set on the sport: USA Water Polo trial, 2 weeks). It powers "No number yet" at the first Going (D-026). |
| Event pricing | per practice / scrimmage / game and Lineup event: `price_mode` (plans · free · custom), `price_cents`, `member_pricing` (covered · discount), `member_price_cents`, `charge_on` | Club plans by default; Free; or a Custom price where members are Covered by their membership or get a discount at a member price (D-027, D-149). Register for one session charges the visitor the event's price, or the drop-in under plans. Additive columns on `practices`; existing rows = plans. |
| Charge (ledger) | person, plan, event, amount, reason, due date, status (owed, paid, waived, void), paid how (link, by hand, Regulars later), who, when | $0 sessions are logged too, so packs and session limits count from the same rows. |
| Leagues and tournaments | not plans: priced per registration (team fee, player fee, or both) with their own deadlines | Designed with Leagues (LATER). They write to the same charges ledger (reason: league or tournament), so balances and the board's Charges show everything in one place. |
| Member balance | owed and upcoming charges for end-of-period plans | Shown only to that member and to admins. |

## Merge from today's data (additive only)

| Today | New build |
|---|---|
| `payment_plans` | Kept. `kind` adds `fee`. `frequency` adds `quarter`. New columns: `discount_kind`, `discount_value`, `included_sessions`, `included_per`, `charge_on`, `charge_period`, `required`, `dropins_pay`, `due_rule`, `is_default`. |
| `payment_prices`, `access_entitlements`, `plan_programs`, `plan_people` | Kept as they are. |
| `payment_records` (marked paid) | Become `charges` with status `paid`. |
| `payment_checks` (picks at Going) | Become `charges` with status `owed`. |
| `payment_providers` | Kept. Stripe stays off. |
| `rsvps`, `checkins` | Unchanged. They only create charges. |
| `plan_people` (audience `specific`) | Approved people stay here; an approval adds a row with an end date. New: `plan_questions` (plan, prompt, type, choices, required, order) and `plan_applications` (plan, person, answers, uploads, status pending · approved · changed, decided by, decided at, note, new plan, expires). |
| — | New club setting **Track charges**, off by default, so Grunions works as it does today until the board turns it on. |

Today's default plan is picked by name ("monthly" and not "coach", `app.py`, `default_plan_id`). It will be replaced by the plan's `is_default` field. "No end date" is already on by default in Mark payment.

## Figma

**Regulars · App** (`0SoNyF1LIJdCmYOVA58T2N`), one row per role:

- **A9 · Manage:** Admin row has Pricing (empty: "Practices are free"), the plan list, New plan, and every plan editor (membership ×3, club fee, drop-in, session pack, free trial, Who can get it: approval or hidden, Application question). Board row has a person's Charges, Review request, Change plan and Mark payment. Owner: same as Admin. Admin lite: none (D-025). Coach: none.
- **A2 · Member flow:** Cleared member row has Pay for this practice, Before your first practice (club fee), plans with Apply and Pending, Apply · Financial aid, and Apply · Military. Notes on Pending, Uncleared, Trial and Expired.
- **A6 · Me:** Cleared member row has What you owe (end-of-period billing only).
- **A7 · Check-in:** Coach row has a pending request on the check-in row and a Military review (a plan coaches can approve). Admin row has the same with Financial aid. Notes on Board, Admin lite and Owner.

**Regulars Design System** (`UawfbpdpVhsGuLY9yUlVsg`), page 07: the Body / Form variants and `Recipe / …` sheets these screens use. No feature page in the library.

## Workflow

- **Admin:** Club › Pricing → New plan → pick type → that type's editor → Save plan. Long editors open full screen on phones and as a side panel on tablet and desktop (overlay map, focus editor).
- **Member, by billing rule:**
  - Covered (membership, pack, trial): Going works with no extra step. A pack shows "3 of 10 left" in the toast.
  - End of period: no sheet. The toast reads "Going · $16 added to December". The balance is on Me (`Recipe / My balance`).
  - Charged at Going and not covered: `Recipe / Going · Member price` (pay link today).
  - Charged at check-in: no step at Going; the coach's check-in adds the charge.
  - Club fee not paid yet: `Recipe / Going · Club fee due`, combined with the plan choice in one sheet.
- **Approval:** Admin: plan › Who can get it › Approved members → build the questions (`Recipe / Application question`) → Who approves. Member: plan choice shows "Apply" → `Recipe / Apply · …` → Send request; the plan shows "Pending" until decided. Coach or admin: from the person or the check-in row → `Recipe / Review application` → Approve, or Change plan (`Recipe / Change plan`).
- **Board:** People → person → Charges (`Recipe / Member charges`): Mark paid or Waive. Both stay in the history.

## Decided (Dec 7, 2026, see `docs/decisions.md`)

- D-041 Pricing screens in Manage: Club › Pricing is a list of List rows; Charges is People filtered to "Owes", each row opens that person's Charges. No new screen type.
- D-044 Prorating: a membership or club fee that starts mid-period is charged in full.
- D-045 Two plans at once: the one that costs the person least pays for the session; if both are free, the membership goes first.
