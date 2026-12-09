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
    """Copy recorded payments (paid) and picks at Going (owed) into the ledger, once. The source rows stay."""
    if d.execute("SELECT 1 FROM club_meta WHERE key='charges_merge_v1'").fetchone():
        return
    try:
        for r in d.execute("SELECT * FROM payment_records").fetchall():
            d.execute("""INSERT INTO charges(member_id, plan_id, event_ref, amount_cents, reason, label, status, paid_how, at, settled_at)
                VALUES(?,?,?,?,?,?,?,?,?,?)""", (r["member_id"], r["plan_id"], ("practice:%d" % r["practice_id"]) if r["practice_id"] else "",
                                                int(r["amount_cents"] or 0), "plan", r["note"] or "", "paid", "by hand", r["at"], r["at"]))
        for r in d.execute("SELECT * FROM payment_checks WHERE status='pending'").fetchall():
            d.execute("""INSERT INTO charges(member_id, plan_id, event_ref, amount_cents, reason, label, status, at)
                VALUES(?,?,?,0,'session',?,'owed',?)""", (r["member_id"], r["plan_id"], ("practice:%d" % r["practice_id"]) if r["practice_id"] else "",
                                                         r["note"] or "", r["at"]))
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


def _plan_sports(plan):
    return [s for s in (plan["sports"] or "").split(",") if s]


def _covers(plan, sport_slug, activity):
    sports = _plan_sports(plan)
    acts = [a for a in (plan["activities"] or "practice").split(",") if a]
    return (not sports or sport_slug in sports) and activity in acts


def dropin_price(d, sport_slug, activity, on_date):
    """The sport's drop-in price: the session price before any membership discount."""
    for p in d.execute("SELECT * FROM payment_plans WHERE kind='drop_in' AND active=1 AND COALESCE(archived,0)=0 ORDER BY id"):
        if _covers(p, sport_slug, activity):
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
                if p["kind"] in ("monthly", "membership", "annual", "quarterly", "weekly") and _covers(p, sport_slug, activity):
                    return 0, p
        return price, None
    base, drop = dropin_price(d, sport_slug, activity, on)
    options = []
    for p in holdings:
        if not _covers(p, sport_slug, activity) or p["kind"] in ("drop_in", "fee"):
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
    now = now or dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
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
    now = now or dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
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
