"""Pricing structure (docs/features/pricing-and-payments.md). No payment provider: the ledger records what each
person owes and how it was settled by hand. Everything here is additive and switched off until the board turns on
Track charges, so the club works as it does today.

Model
- Plans stay in `payment_plans`; this adds coverage (discount, sessions included), charge timing, club-fee rules and
  the default plan, plus approval settings for plans that need an application.
- Events (`practices`) get a price mode: club plans (default), free, or a custom price.
- `charges` is the one ledger (competitions already write to it): owed · paid · waived · void.
- `plan_questions` / `plan_applications`: what a member answers to get a plan that needs approval (D-024).
"""
import datetime as dt

PLAN_COLUMNS = (
    ("discount_kind", "TEXT NOT NULL DEFAULT ''"),       # '' (every session) · percent · dollar
    ("discount_value", "INTEGER NOT NULL DEFAULT 0"),    # percent, or cents off
    ("included_sessions", "INTEGER NOT NULL DEFAULT 0"), # 0 = unlimited
    ("included_per", "TEXT NOT NULL DEFAULT ''"),        # week · month
    ("charge_on", "TEXT NOT NULL DEFAULT ''"),           # going · checkin · period
    ("charge_period", "TEXT NOT NULL DEFAULT ''"),       # week · month (charge_on = period)
    ("required", "INTEGER NOT NULL DEFAULT 0"),          # club fee: everyone pays it
    ("dropins_pay", "INTEGER NOT NULL DEFAULT 0"),       # club fee: drop-ins pay it too
    ("due_rule", "TEXT NOT NULL DEFAULT ''"),            # club fee: first_going · YYYY-MM-DD
    ("is_default", "INTEGER NOT NULL DEFAULT 0"),        # the plan Going offers first
    ("approval_lasts", "TEXT NOT NULL DEFAULT ''"),      # removed · 6m · 1y (audience approved)
    ("approvers", "TEXT NOT NULL DEFAULT ''"),           # admins · admins_coaches
    ("exempt_plans", "TEXT NOT NULL DEFAULT ''"),        # club fee: plan ids whose holders don't pay it (D-117)
)
EVENT_COLUMNS = (
    ("price_mode", "TEXT NOT NULL DEFAULT 'plans'"),     # plans · free · custom (D-027)
    ("price_cents", "INTEGER NOT NULL DEFAULT 0"),
    ("members_covered", "INTEGER NOT NULL DEFAULT 1"),   # custom price: memberships still cover it
    ("charge_on", "TEXT NOT NULL DEFAULT 'going'"),      # custom price: going · checkin
)
STATUSES = ("owed", "paid", "waived", "void")


def ensure_schema(d):
    """Additive only: new columns and tables; existing rows are never rewritten."""
    cols = {r[1] for r in d.execute("PRAGMA table_info(payment_plans)")}
    for c, t in PLAN_COLUMNS:
        if c not in cols:
            d.execute("ALTER TABLE payment_plans ADD COLUMN %s %s" % (c, t))
    cols = {r[1] for r in d.execute("PRAGMA table_info(practices)")}
    for c, t in EVENT_COLUMNS:
        if c not in cols:
            d.execute("ALTER TABLE practices ADD COLUMN %s %s" % (c, t))
    d.execute("""CREATE TABLE IF NOT EXISTS charges(id INTEGER PRIMARY KEY, member_id INTEGER, plan_id INTEGER, event_ref TEXT,
        amount_cents INTEGER NOT NULL DEFAULT 0, reason TEXT NOT NULL DEFAULT '', label TEXT NOT NULL DEFAULT '',
        due_date TEXT, status TEXT NOT NULL DEFAULT 'owed', paid_how TEXT, by_id INTEGER, at TEXT, settled_at TEXT)""")
    d.execute("CREATE INDEX IF NOT EXISTS charges_member ON charges(member_id, status)")
    d.execute("""CREATE TABLE IF NOT EXISTS plan_questions(id INTEGER PRIMARY KEY, plan_id INTEGER NOT NULL,
        prompt TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'short', choices TEXT NOT NULL DEFAULT '',
        required INTEGER NOT NULL DEFAULT 1, sort INTEGER NOT NULL DEFAULT 0)""")
    d.execute("""CREATE TABLE IF NOT EXISTS plan_applications(id INTEGER PRIMARY KEY, plan_id INTEGER NOT NULL,
        member_id INTEGER NOT NULL, answers TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL DEFAULT 'pending',
        decided_by INTEGER, decided_at TEXT, note TEXT NOT NULL DEFAULT '', new_plan_id INTEGER, expires TEXT,
        created_at TEXT)""")
    d.execute("CREATE TABLE IF NOT EXISTS club_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    _merge_once(d)


def _merge_once(d):
    """Copy recorded payments (paid) into the ledger, once. The source rows stay; pending checks are not copied."""
    if d.execute("SELECT 1 FROM club_meta WHERE key='charges_merge_v1'").fetchone():
        return
    try:
        for r in d.execute("SELECT * FROM payment_records").fetchall():
            d.execute("""INSERT INTO charges(member_id, plan_id, event_ref, amount_cents, reason, label, status, paid_how, at, settled_at)
                VALUES(?,?,?,?,?,?,?,?,?,?)""", (r["member_id"], r["plan_id"], ("practice:%d" % r["practice_id"]) if r["practice_id"] else "",
                                                int(r["amount_cents"] or 0), "plan", r["note"] or "", "paid", "by hand", r["at"], r["at"]))
        # Pending payment checks are not debts: they stay in their own queue (Membership › to confirm) for an admin.
    except Exception:
        pass  # a database without the old tables has nothing to merge
    d.execute("INSERT OR IGNORE INTO club_meta(key, value) VALUES('charges_merge_v1', ?)", (dt.date.today().isoformat(),))


# ---------- settings ----------

def tracking(d):
    """Track charges (club setting, off by default): nothing is charged while it's off."""
    row = d.execute("SELECT value FROM club_meta WHERE key='track_charges'").fetchone()
    return bool(row and row["value"] == "1")


def set_tracking(d, on):
    d.execute("INSERT INTO club_meta(key, value) VALUES('track_charges', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
              ("1" if on else "0",))


# ---------- prices ----------

def plan_price(d, plan_id, on_date):
    """The plan's price on a date, from payment_prices (effective dates)."""
    row = d.execute("SELECT amount_cents FROM payment_prices WHERE plan_id=? AND effective_on<=? ORDER BY effective_on DESC, id DESC LIMIT 1",
                    (plan_id, on_date)).fetchone()
    if not row:
        row = d.execute("SELECT amount_cents FROM payment_prices WHERE plan_id=? ORDER BY effective_on, id LIMIT 1", (plan_id,)).fetchone()
    return int(row["amount_cents"]) if row else 0


def _plan_sports(plan, d=None):
    """The plan's sports (slugs): plan_programs when set, else the older comma list."""
    if d is not None:
        try:
            slugs = [r[0] for r in d.execute("SELECT p.slug FROM plan_programs x JOIN programs p ON p.id=x.program_id WHERE x.plan_id=?", (plan["id"],))]
            if slugs:
                return slugs
        except Exception:
            pass
    return [s for s in (plan["sports"] or "").split(",") if s]


def _covers(plan, sport_slug, activity, d=None):
    sports = _plan_sports(plan, d)
    acts = [a for a in (plan["activities"] or "practice").split(",") if a]
    return (not sports or sport_slug in sports) and activity in acts


def dropin_price(d, sport_slug, activity, on_date):
    """The sport's drop-in price: the session price before any membership discount."""
    for p in d.execute("SELECT * FROM payment_plans WHERE kind='drop_in' AND active=1 AND COALESCE(archived,0)=0 ORDER BY id"):
        if _covers(p, sport_slug, activity, d):
            return plan_price(d, p["id"], on_date), p
    return 0, None


def _sessions_used(d, member_id, plan_id, per, on_date):
    day = dt.date.fromisoformat(on_date)
    start = day - dt.timedelta(days=day.weekday()) if per == "week" else day.replace(day=1)
    return d.execute("""SELECT COUNT(*) FROM charges WHERE member_id=? AND plan_id=? AND reason='session'
        AND status!='void' AND substr(COALESCE(due_date, at),1,10) BETWEEN ? AND ?""",
                     (member_id, plan_id, start.isoformat(), on_date)).fetchone()[0]


def session_price(d, member_id, event, sport_slug, activity, holdings):
    """What one session costs this person, and which plan pays for it (D-045: the cheapest applies; if both are free,
    the membership goes first). holdings = the person's current plans (payment_plans rows). Returns (cents, plan)."""
    on = event["date"]
    mode = (event["price_mode"] if "price_mode" in event.keys() else "plans") or "plans"
    if mode == "free":
        return 0, None
    if mode == "custom":
        price = int(event["price_cents"] or 0)
        if event["members_covered"]:
            for p in holdings:
                if p["kind"] in ("monthly", "membership", "annual", "quarterly", "weekly") and _covers(p, sport_slug, activity, d):
                    return 0, p
        return price, None
    base, drop = dropin_price(d, sport_slug, activity, on)
    options = []
    for p in holdings:
        if not _covers(p, sport_slug, activity, d) or p["kind"] in ("drop_in", "fee"):
            continue
        cost = 0
        if p["discount_kind"] == "percent":
            cost = base - base * int(p["discount_value"] or 0) // 100
        elif p["discount_kind"] == "dollar":
            cost = max(0, base - int(p["discount_value"] or 0))
        limit = int(p["included_sessions"] or 0)
        if limit and _sessions_used(d, member_id, p["id"], p["included_per"] or "month", on) >= limit:
            cost = base  # past the limit: the drop-in price
        options.append((cost, 0 if p["kind"] not in ("pack", "trial") else 1, p))
    if not options:
        return base, drop
    cost, _, plan = min(options, key=lambda x: (x[0], x[1]))
    return cost, plan


# ---------- the ledger ----------

def add_charge(d, member_id, amount_cents, reason, label, event_ref="", plan_id=None, due_date=None, by_id=None, status="owed", now=None):
    now = now or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    return d.execute("""INSERT INTO charges(member_id, plan_id, event_ref, amount_cents, reason, label, due_date, status, by_id, at)
        VALUES(?,?,?,?,?,?,?,?,?,?)""", (member_id, plan_id, event_ref, int(amount_cents), reason, label, due_date, status, by_id, now)).lastrowid


def charge_session(d, member_id, event, sport_slug, activity, holdings, moment, by_id=None):
    """Called when someone taps Going (moment='going') or is checked in (moment='checkin'). Charges once per
    person and event, only when Track charges is on and the paying plan charges at this moment. $0 sessions are
    logged too, so packs and session limits count from the same rows. Returns the charge id or None."""
    if not tracking(d):
        return None
    ref = "practice:%d" % event["id"]
    if d.execute("SELECT 1 FROM charges WHERE member_id=? AND event_ref=? AND reason='session' AND status!='void'", (member_id, ref)).fetchone():
        return None
    cost, plan = session_price(d, member_id, event, sport_slug, activity, holdings)
    if (event["price_mode"] if "price_mode" in event.keys() else "plans") == "custom" and plan is None:
        when = event["charge_on"] or "going"
    else:
        when = (plan["charge_on"] if plan is not None else "") or "going"
    if when == "period":
        due = _period_end(event["date"], (plan["charge_period"] if plan is not None else "") or "month")
        if moment != "going":
            return None
    else:
        if when != moment:
            return None
        due = event["date"]
    label = "%s · %s" % (event["title"] or "Practice", event["date"])
    return add_charge(d, member_id, cost, "session", label, ref, plan["id"] if plan is not None else None, due, by_id)


PERIOD_MONTHS = {"week": 0, "month": 1, "quarter": 3, "year": 12}


def _months_back(day, months):
    y, m = divmod(day.year * 12 + day.month - 1 - months, 12)
    m += 1
    last = (dt.date(y + (m // 12), m % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(y, m, min(day.day, last))


def fee_period_start(plan, on_date):
    """The first day of the club fee period that holds on_date. A set due date (YYYY-MM-DD) anchors every period
    (everyone renews together); "before their first Going" counts back one period from on_date."""
    day = dt.date.fromisoformat(str(on_date)[:10])
    freq = (plan["frequency"] if "frequency" in plan.keys() else "") or "year"
    rule = (plan["due_rule"] or "").strip()
    if len(rule) == 10 and rule[4] == "-":
        anchor = dt.date.fromisoformat(rule)
        if freq == "week":
            return day - dt.timedelta(days=(day - anchor).days % 7)
        step = PERIOD_MONTHS.get(freq, 12)
        start = anchor
        while start > day: start = _months_back(start, step)
        while True:
            nxt = _months_back(start, -step)
            if nxt > day: return start
            start = nxt
    if freq == "week":
        return day - dt.timedelta(days=6)
    return _months_back(day, PERIOD_MONTHS.get(freq, 12)) + dt.timedelta(days=1)


def exempt_ids(plan):
    raw = (plan["exempt_plans"] if "exempt_plans" in plan.keys() else "") or ""
    return {int(x) for x in raw.split(",") if x.strip().isdigit()}


def charge_club_fee(d, member_id, event, sport_slug, activity, holdings, session_plan=None, by_id=None):
    """D-117: at Going, a required club fee that covers this sport is added to what they owe, once per period.
    Skipped while they hold a plan the fee lists under Who doesn't pay it (checked at every Going, so a lapsed
    membership means the fee is due at the next Going), and for drop-ins unless Drop-ins pay it too.
    Returns the charge ids added."""
    if not tracking(d):
        return []
    held = {p["id"] for p in holdings}
    added = []
    for fee in d.execute("SELECT * FROM payment_plans WHERE kind='fee' AND active=1 AND COALESCE(archived,0)=0 ORDER BY id").fetchall():
        if not fee["required"] or not _covers(fee, sport_slug, activity, d):
            continue
        if held & exempt_ids(fee):
            continue
        dropin = (session_plan is not None and session_plan["kind"] == "drop_in") or (
            session_plan is None and dropin_price(d, sport_slug, activity, event["date"])[1] is not None)
        if dropin and not fee["dropins_pay"]:
            continue  # a free sport with no drop-in plan has no drop-ins: everyone there pays the fee
        start = fee_period_start(fee, event["date"]).isoformat()
        if d.execute("""SELECT 1 FROM charges WHERE member_id=? AND plan_id=? AND reason='club_fee' AND status!='void'
                AND COALESCE(due_date, substr(at,1,10))>=?""", (member_id, fee["id"], start)).fetchone():
            continue
        cents = plan_price(d, fee["id"], event["date"])
        if not cents:
            continue
        added.append(add_charge(d, member_id, cents, "club_fee", fee["name"], "fee:%d:%s" % (fee["id"], start), fee["id"], event["date"], by_id))
    return added


def void_session(d, member_id, event_id):
    """Taking a Going back or undoing a check-in voids an unpaid session charge."""
    d.execute("UPDATE charges SET status='void' WHERE member_id=? AND event_ref=? AND reason='session' AND status='owed'",
              (member_id, "practice:%d" % event_id))


def _period_end(on_date, period):
    day = dt.date.fromisoformat(on_date)
    if period == "week":
        return (day + dt.timedelta(days=6 - day.weekday())).isoformat()
    nxt = (day.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return (nxt - dt.timedelta(days=1)).isoformat()


def settle(d, charge_id, status, by_id, how="by hand", now=None):
    """Mark paid or Waive (Board, Admin, Owner; D-025). Both stay in the history."""
    if status not in ("paid", "waived"):
        raise ValueError("Pick paid or waived.")
    now = now or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    d.execute("UPDATE charges SET status=?, paid_how=?, by_id=?, settled_at=? WHERE id=? AND status='owed'",
              (status, how if status == "paid" else "", by_id, now, charge_id))


def member_charges(d, member_id):
    return d.execute("SELECT * FROM charges WHERE member_id=? AND status!='void' ORDER BY COALESCE(due_date, substr(at,1,10)) DESC, id DESC",
                     (member_id,)).fetchall()


def balance(d, member_id):
    """Owed now and upcoming (end-of-period charges whose period hasn't ended), in cents."""
    today = dt.date.today().isoformat()
    owed = upcoming = 0
    for r in d.execute("SELECT amount_cents, due_date FROM charges WHERE member_id=? AND status='owed'", (member_id,)):
        if r["due_date"] and r["due_date"] > today:
            upcoming += int(r["amount_cents"])
        else:
            owed += int(r["amount_cents"])
    return {"owed": owed, "upcoming": upcoming}


def money(cents):
    cents = int(cents or 0)
    return ("$%d" % (cents // 100)) if cents % 100 == 0 else ("$%d.%02d" % (cents // 100, cents % 100))


# ---------- plan editor helpers ----------

PER = {"week": "/wk", "month": "/mo", "quarter": "/qtr", "year": "/yr"}
TYPES = (("monthly", "Membership", "Recurring · weekly, monthly, quarterly or yearly"),
         ("pass", "Session pack", "A set number of sessions, like 10 for $150"),
         ("drop_in", "Drop-in", "Pay for one session at a time"),
         ("trial", "Free trial", "Days, sessions, or the insurance trial’s length"),
         ("fee", "Club fee", "Dues on top of any plan, like $60 a year"))


def plan_summary(d, plan, today):
    """One line for the Pricing list (A9 81:33224): price · scope · rule."""
    cents = plan_price(d, plan["id"], today)
    kind = plan["kind"]
    sports = [r[0] for r in d.execute("SELECT p.name FROM plan_programs x JOIN programs p ON p.id=x.program_id WHERE x.plan_id=? ORDER BY p.name", (plan["id"],))]
    acts = [a for a in (plan["activities"] or "practice").split(",") if a]
    scope = "%s %s" % (", ".join(sports) if sports else "Every sport", "practices" if acts == ["practice"] else "sessions")
    if kind == "trial":
        bits = ["Free", ("%d sessions" % plan["length_sessions"]) if plan["length_mode"] == "sessions" else
                (("%d days" % plan["length_days"]) if plan["length_days"] else "same as the insurance trial")]
        if (plan["audience"] or "") == "new": bits.append("new members")
    elif kind == "fee":
        bits = ["%s%s" % (money(cents), PER.get(plan["frequency"] or "year", "")), "required" if plan["required"] else "optional",
                "every sport" if not sports else ", ".join(sports)]
    elif kind == "pass":
        bits = [money(cents), "%d sessions" % (plan["length_sessions"] or 0)]
        if plan["length_days"]: bits[-1] += " within %d months" % max(1, round(plan["length_days"] / 30))
    else:
        bits = ["%s%s" % (money(cents), PER.get(plan["frequency"], "") if kind == "monthly" else ""), scope]
        if plan["charge_on"] == "checkin": bits.append("charged at check-in")
        elif plan["charge_on"] == "period": bits.append("charged each %s" % (plan["charge_period"] or "month"))
    aud = plan["audience"] or "everyone"
    if aud == "specific":
        n = d.execute("SELECT COUNT(*) FROM plan_people WHERE plan_id=?", (plan["id"],)).fetchone()[0]
        bits = ["Hidden", "%d %s" % (n, "person" if n == 1 else "people")]
    elif aud == "approved":
        bits.append("needs approval · %s approve" % ("admins and coaches" if plan["approvers"] == "admins_coaches" else "admins"))
    af, au = (plan["active_from"] or "")[:10], (plan["active_until"] or "")[:10]
    if af or au:
        f = lambda iso: dt.date.fromisoformat(iso).strftime("%b ") + str(dt.date.fromisoformat(iso).day) + dt.date.fromisoformat(iso).strftime(", %Y")
        bits.append(("%s to %s" % (f(af), f(au))) if af and au else (("from %s" % f(af)) if af else ("until %s" % f(au))))
    if plan["is_default"]: bits.append("default")
    if not plan["active"]: bits.append("off")
    return " · ".join(bits)


def save_rules(d, plan_id, form):
    """The pricing-spec fields the older pass editor doesn't have. Only the fields present in the form change."""
    def num(key, lo=0, hi=100000):
        try:
            return max(lo, min(hi, int(float(form.get(key) or 0))))
        except ValueError:
            raise ValueError("Use a number for %s." % key.replace("_", " "))
    sets = {}
    if "covers" in form:
        covers = form.get("covers")
        if covers == "part":
            kind = "dollar" if form.get("discount_kind") == "dollar" else "percent"
            val = num("discount_value", 0, 100 if kind == "percent" else 100000)
            sets.update(discount_kind=kind, discount_value=val * (100 if kind == "dollar" else 1), included_sessions=0, included_per="")
        elif covers == "set":
            sets.update(discount_kind="", discount_value=0, included_sessions=num("included_sessions", 1, 99),
                        included_per="week" if form.get("included_per") == "week" else "month")
        else:
            sets.update(discount_kind="", discount_value=0, included_sessions=0, included_per="")
    if "charge_on" in form:
        on = form.get("charge_on") if form.get("charge_on") in ("going", "checkin", "period") else "going"
        sets.update(charge_on=on, charge_period=("week" if form.get("charge_period") == "week" else "month") if on == "period" else "")
    if form.get("rules_fee"):
        exempt = sorted({int(x) for x in (form.getlist("exempt_plan") if hasattr(form, "getlist") else []) if str(x).isdigit() and int(x) != plan_id})
        sets.update(required=1 if form.get("required") else 0, dropins_pay=1 if form.get("dropins_pay") else 0,
                    exempt_plans=",".join(str(x) for x in exempt))
        due = form.get("due") or "first_going"
        if due == "date":
            day = (form.get("due_date") or "").strip()[:10]
            if len(day) != 10: raise ValueError("Pick the date the fee is due.")
            sets["due_rule"] = day
        else:
            sets["due_rule"] = "first_going"
    if form.get("rules_default"):
        on = 1 if form.get("is_default") else 0
        if on: d.execute("UPDATE payment_plans SET is_default=0 WHERE id!=?", (plan_id,))
        sets["is_default"] = on
    if form.get("audience") == "approved":
        sets.update(approval_lasts=form.get("approval_lasts") if form.get("approval_lasts") in ("removed", "6m", "1y") else "removed",
                    approvers="admins_coaches" if form.get("approvers") == "admins_coaches" else "admins")
    for k, v in sets.items():
        d.execute("UPDATE payment_plans SET %s=? WHERE id=?" % k, (v, plan_id))
