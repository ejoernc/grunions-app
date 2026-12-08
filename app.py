"""Grunions Water Polo team app prototype: member login, team chat, admin check-in tools. Flask + SQLite."""
import time, csv, io, os, re, sqlite3, secrets, hashlib, datetime as dt, functools, base64, threading, logging
import json, urllib.request, urllib.parse, urllib.error
import gspread
from google.oauth2.service_account import Credentials
from zoneinfo import ZoneInfo
import qrcode, qrcode.image.svg
from markupsafe import Markup, escape
import lineupfeed
import mailhtml
import publicfeed
import sportspay
import flows2
import clubdocs
import leaders
import clubemail
import nav
import components
import routing
import sports
import ui
from ui import T
_PANEL_AT = '{#fxpanel#}'
assert _PANEL_AT in T["practice"], "practice template anchor moved"
T["practice"] = T["practice"].replace(_PANEL_AT, _PANEL_AT + flows2.PRACTICE_PANEL, 1)
_WEEK_AT = '<div class=weekhead><h2>'
assert _WEEK_AT in T["home"], "home template anchor moved"
T["home"] = T["home"].replace(_WEEK_AT, '{% set setup = setup_card() %}' + flows2.SETUP_CARD + _WEEK_AT, 1)
from flask import (Flask, request, redirect, url_for, session, g, render_template_string, Response, abort, flash, jsonify, send_from_directory)

DATA_DIR = os.environ.get("DATA_DIR") or os.path.dirname(os.path.abspath(__file__))  # persistent disk in production
os.makedirs(DATA_DIR, exist_ok=True)
DB = os.environ.get("GRUNIONS_DB", os.path.join(DATA_DIR, "grunions.db"))
PUBLIC_URL = os.environ.get("PUBLIC_URL")
ADMIN_EMAILS = {e.strip().lower() for e in (os.environ.get("ADMIN_EMAIL", "") + "," + os.environ.get("ADMIN_EMAIL_EXTRA", "")).split(",") if e.strip()}  # bootstrap admins (comma-separated); ADMIN_EMAIL_EXTRA adds more without touching ADMIN_EMAIL
def org_name():
    """Club name filled into the generic mail templates at send time."""
    return (os.environ.get("ORG_NAME") or "Grunions Water Polo").strip() or "Grunions Water Polo"
ADMIN_EMAIL = next(iter(sorted(ADMIN_EMAILS)), "")
LINK_MINUTES = int(os.environ.get("LINK_MINUTES", 15))
SMTP = {k: os.environ.get(k) for k in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM")}
EXPIRING_DAYS = int(os.environ.get("EXPIRING_DAYS", 30))
BOT_API_KEY = os.environ.get("BOT_API_KEY")  # inbound: bearer token for the bot read APIs
CRON_KEY = os.environ.get("CRON_KEY")  # lets a scheduler call /api/expiring without a session
DEV_SHOW_LINKS = os.environ.get("DEV_SHOW_LINKS", "0") == "1"  # local testing only: show magic link on screen
UPLOADS = os.environ.get("GRUNIONS_UPLOADS", os.path.join(DATA_DIR, "uploads"))
MAPBOX_TOKEN = (os.environ.get("MAPBOX_TOKEN") or "").strip()
try:
    MAPBOX_DAILY_CAP = max(0, int(os.environ.get("MAPBOX_DAILY_CAP") or 2000))
except ValueError:
    MAPBOX_DAILY_CAP = 2000
MAX_UPLOAD = 8 * 1024 * 1024
CHAT_PHOTO_MAX = 20 * 1024 * 1024
REACTIONS = ["👍", "👎", "❤️", "😂", "🎉", "😮", "🔥", "👀", "🙏", "🥲", "💯"]
QUICK_REACTIONS = ["👍", "❤️", "😂", "🔥", "🙌", "😮", "🙏", "💯"]  # Message actions row (Figma A5 · 3/4); + opens every emoji
app = Flask(__name__)
logging.warning(
    "MAPBOX_TOKEN set=%s length=%d pk_prefix=%s",
    bool(MAPBOX_TOKEN), len(MAPBOX_TOKEN), MAPBOX_TOKEN.startswith("pk."),
)
app.config["MAX_CONTENT_LENGTH"] = CHAT_PHOTO_MAX + 64 * 1024
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("SECURE_COOKIES", "1" if (PUBLIC_URL or "").startswith("https://") else "0") == "1",
                  PERMANENT_SESSION_LIFETIME=dt.timedelta(days=60))
if os.environ.get("BEHIND_PROXY", "1" if PUBLIC_URL else "0") == "1":  # Render etc. terminate HTTPS in front of us
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# The team is in California. Render's clock is UTC, so date.today() flips at 5pm PDT / 4pm PST
# and hides that evening's practice. All calendar dates and practice times are Pacific wall time.
# tzdata (the package) supplies America/Los_Angeles when the slim image has no system zoneinfo.
try:
    PT = ZoneInfo("America/Los_Angeles")
except Exception:
    import tzdata  # noqa: F401  registers the PyPI fallback
    PT = ZoneInfo("America/Los_Angeles")
def now_pt():
    return dt.datetime.now(PT)
def as_pt(when=None):
    """Pacific time. A naive input is a Pacific wall time; an aware input is converted."""
    if when is None: when = now_pt()
    if when.tzinfo is None: return when.replace(tzinfo=PT)
    return when.astimezone(PT)
def today_pt():
    return as_pt().date()
def wall_pt(when=None):
    return as_pt(when).replace(tzinfo=None)
def stamp_pt(timespec="seconds"):
    return wall_pt().isoformat(timespec=timespec)
def upcoming_bounds(now=None):
    """A practice stays through its end minute. One with a social address stays until an hour after that.
    A month-only session stays through the last day of its window. Times are Pacific minutes."""
    n = wall_pt(now)
    day = n.date().isoformat()
    prev = (n.date() - dt.timedelta(days=1)).isoformat()
    minute = n.hour * 60 + n.minute
    return (day, day, minute, minute, prev, minute, day)
def _end_minutes_sql(alias):
    col = "COALESCE(NULLIF(%send,''),'20:30')" % alias
    return "(CAST(substr(%s,1,2) AS INTEGER)*60 + CAST(substr(%s,4,2) AS INTEGER))" % (col, col)
def _social_address_sql(alias):
    col = "%ssocial_address" % alias
    return ("(trim(COALESCE(%s,''))!='' AND lower(trim(%s)) NOT LIKE 'http://%%' AND lower(trim(%s)) NOT LIKE 'https://%%')"
            % (col, col, col))
def upcoming_where(alias=""):
    p = (alias + ".") if alias else ""
    end_min = _end_minutes_sql(p)
    has = _social_address_sql(p)
    return ("((COALESCE(%sdate_precision,'exact')!='month' AND (%sdate > ? OR (%sdate = ? AND (%s >= ? OR (%s AND %s + 60 >= ?)))"
            " OR (%s AND %sdate = ? AND %s + 60 >= 1440 AND (%s + 60 - 1440) >= ?)))"
            " OR (COALESCE(%sdate_precision,'exact')='month' AND COALESCE(NULLIF(%send_date,''), %sdate) >= ?))"
            ) % (p, p, p, end_min, has, end_min, has, p, end_min, end_min, p, p, p)

SCHEMA = """
CREATE TABLE IF NOT EXISTS members(id INTEGER PRIMARY KEY, first TEXT NOT NULL, last TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE, phone TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP, is_admin INTEGER DEFAULT 0,
  usawp_status TEXT DEFAULT 'unknown', usawp_raw TEXT, usawp_number TEXT, usawp_valid_until TEXT, usawp_updated TEXT,
  preferred_first TEXT, trial_acknowledged_at TEXT, joined INTEGER DEFAULT 0, require_background INTEGER DEFAULT 0, photo TEXT);
CREATE TABLE IF NOT EXISTS checkins(id INTEGER PRIMARY KEY, member_id INTEGER REFERENCES members(id),
  practice_date TEXT NOT NULL, location TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(member_id, practice_date));
CREATE TABLE IF NOT EXISTS login_tokens(token_hash TEXT PRIMARY KEY, member_id INTEGER, expires TEXT, used INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS requirements(id INTEGER PRIMARY KEY, name TEXT NOT NULL, applies_to TEXT DEFAULT 'all',
  keywords TEXT, expires INTEGER DEFAULT 1, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS member_reqs(member_id INTEGER, req_id INTEGER, completed_on TEXT, expires_on TEXT, source TEXT, by TEXT, at TEXT,
  PRIMARY KEY(member_id, req_id));
CREATE TABLE IF NOT EXISTS practices(id INTEGER PRIMARY KEY, date TEXT NOT NULL, start TEXT DEFAULT '19:00', end TEXT DEFAULT '20:30',
  location TEXT, address TEXT, note TEXT, cancelled INTEGER DEFAULT 0, cancel_reason TEXT, image TEXT,
  lat REAL, lng REAL, social_lat REAL, social_lng REAL, series_id INTEGER, series_detached INTEGER DEFAULT 0, skipped INTEGER DEFAULT 0, UNIQUE(date, location));
CREATE TABLE IF NOT EXISTS practice_series(id INTEGER PRIMARY KEY, weekdays TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL,
  location TEXT NOT NULL, start_date TEXT NOT NULL, end_date TEXT, interval_weeks INTEGER DEFAULT 1, end_count INTEGER);
CREATE TABLE IF NOT EXISTS series_coaches(series_id INTEGER NOT NULL, member_id INTEGER NOT NULL, is_lead INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(series_id, member_id));
CREATE TABLE IF NOT EXISTS series_skips(series_id INTEGER NOT NULL, date TEXT NOT NULL, PRIMARY KEY(series_id, date));
CREATE TABLE IF NOT EXISTS rsvps(practice_id INTEGER, member_id INTEGER, going INTEGER, at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(practice_id, member_id));
CREATE TABLE IF NOT EXISTS practice_coaches(practice_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY(practice_id, member_id));
CREATE TABLE IF NOT EXISTS social_joins(practice_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY(practice_id, member_id));
CREATE TABLE IF NOT EXISTS coaching_list(member_id INTEGER PRIMARY KEY, source TEXT NOT NULL DEFAULT 'manual', at TEXT);
CREATE TABLE IF NOT EXISTS referee_list(member_id INTEGER PRIMARY KEY, source TEXT NOT NULL DEFAULT 'manual', at TEXT);
CREATE TABLE IF NOT EXISTS verify_requests(id INTEGER PRIMARY KEY, member_id INTEGER REFERENCES members(id), name TEXT, email TEXT,
  member_number TEXT, requested_by TEXT, member_submitted INTEGER DEFAULT 0, status TEXT DEFAULT 'pending', created TEXT, answered TEXT, result TEXT, note TEXT, webhook TEXT);
CREATE TABLE IF NOT EXISTS reactions(message_id INTEGER, member_id INTEGER, emoji TEXT, PRIMARY KEY(message_id, member_id, emoji));
CREATE TABLE IF NOT EXISTS notices(id INTEGER PRIMARY KEY, member_id INTEGER REFERENCES members(id), body TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP, seen INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS name_audits(id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL, actor_id INTEGER, actor TEXT NOT NULL, old_name TEXT NOT NULL, new_name TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS usawp_submits(id INTEGER PRIMARY KEY, member_id INTEGER, at TEXT);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, member_id INTEGER REFERENCES members(id), body TEXT NOT NULL,
  announcement INTEGER DEFAULT 0, at TEXT DEFAULT CURRENT_TIMESTAMP, channel TEXT DEFAULT 'team', image TEXT,
  edited_at TEXT, deleted INTEGER DEFAULT 0, deleted_at TEXT, reply_to INTEGER);
CREATE TABLE IF NOT EXISTS push_subscriptions(id INTEGER PRIMARY KEY, member_id INTEGER REFERENCES members(id),
  endpoint TEXT NOT NULL UNIQUE, p256dh TEXT NOT NULL, auth TEXT NOT NULL, created TEXT);
CREATE TABLE IF NOT EXISTS sent_notices(member_id INTEGER, kind TEXT, sent_at TEXT, PRIMARY KEY(member_id, kind));
CREATE TABLE IF NOT EXISTS job_locks(name TEXT PRIMARY KEY, locked_at TEXT);
CREATE TABLE IF NOT EXISTS sheet_sync(id INTEGER PRIMARY KEY, at TEXT, ok INTEGER, detail TEXT);
CREATE TABLE IF NOT EXISTS chat_reads(member_id INTEGER NOT NULL, channel TEXT NOT NULL, last_read INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(member_id, channel));
CREATE TABLE IF NOT EXISTS chat_read_marks(member_id INTEGER NOT NULL, channel TEXT NOT NULL, upto INTEGER NOT NULL, at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(member_id, channel, upto));
CREATE TABLE IF NOT EXISTS practice_notices(practice_id INTEGER NOT NULL, member_id INTEGER NOT NULL, kind TEXT NOT NULL, seen_at TEXT, PRIMARY KEY(practice_id, member_id, kind));
CREATE TABLE IF NOT EXISTS route_budget(day TEXT PRIMARY KEY, calls INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS search_sessions(token TEXT PRIMARY KEY, day TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS drive_cache(member_id INTEGER NOT NULL, practice_id INTEGER NOT NULL,
  minutes INTEGER NOT NULL, traffic INTEGER NOT NULL, estimated INTEGER NOT NULL, fetched_at TEXT NOT NULL,
  place TEXT, PRIMARY KEY(member_id, practice_id));
CREATE TABLE IF NOT EXISTS lineup_events(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, date TEXT NOT NULL,
  end_date TEXT, city TEXT, venue TEXT, start TEXT, location TEXT, description TEXT, link TEXT, stage TEXT, hosting TEXT);
CREATE TABLE IF NOT EXISTS lineup_rsvps(event_id INTEGER NOT NULL, member_id INTEGER NOT NULL, going INTEGER NOT NULL,
  at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(event_id, member_id));
"""
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB); g.db.row_factory = sqlite3.Row; g.db.executescript(SCHEMA)
        migrate_members(g.db)
        migrate_practice_coaches(g.db)
        migrate_practices(g.db)
        migrate_social_joins(g.db)
        migrate_referee_list(g.db)
        migrate_verify_requests(g.db)
        migrate_drive_cache(g.db)
        if not g.db.execute("SELECT 1 FROM requirements").fetchone():
            g.db.executemany("INSERT INTO requirements(name,applies_to,keywords,expires) VALUES(?,?,?,?)", DEFAULT_REQS); g.db.commit()
        # drop_club_waiver() used to delete the waiver requirement on every boot. Regulars 2.0 needs a waiver
        # (flows2.club_waiver), so nothing here deletes rows any more.
        drop_concussion_rule(g.db)
        ensure_referee_req(g.db)
        migrate_messages(g.db)
        migrate_login_tokens(g.db)
        migrate_checkins(g.db)
        migrate_notices(g.db)
        migrate_lineup(g.db)
        migrate_series(g.db)
        publicfeed.ensure_schema(g.db)
        sportspay.ensure_schema(g.db)
        flows2.ensure_schema(g.db)
        backfill_checkin_going(g.db)
        drop_bot_verify_messages(g.db)
        seed_chat_reads(g.db)
        migrate_chat_extras(g.db)
        seed_preview_club(g.db)
        expire_sweep(g.db)
        for e in ADMIN_EMAILS: g.db.execute("UPDATE members SET is_admin=1 WHERE email=?", (e,))
        g.db.commit()
    return g.db
def migrate_verify_requests(d):
    """Remember whether the member submitted the request. Existing rows stay admin-requested."""
    cols = [r[1] for r in d.execute("PRAGMA table_info(verify_requests)")]
    if "member_submitted" not in cols:
        d.execute("ALTER TABLE verify_requests ADD COLUMN member_submitted INTEGER DEFAULT 0")
    if "admin_requested" not in cols:
        d.execute("ALTER TABLE verify_requests ADD COLUMN admin_requested INTEGER DEFAULT 0")
def migrate_referee_list(d):
    """Referee list mirrors the coaching list. Existing members are not added."""
    d.execute("""CREATE TABLE IF NOT EXISTS referee_list(
        member_id INTEGER PRIMARY KEY, source TEXT NOT NULL DEFAULT 'manual', at TEXT)""")
def migrate_drive_cache(d):
    """Remember which pool a saved drive time belongs to. The member's own location is not stored."""
    cols = [r[1] for r in d.execute("PRAGMA table_info(drive_cache)")]
    if "place" not in cols:
        d.execute("ALTER TABLE drive_cache ADD COLUMN place TEXT")
        d.commit()
def migrate_practices(d):
    """Store a cancellation reason, an optional social, and a coach message. Existing practices stay unchanged."""
    cols = [r[1] for r in d.execute("PRAGMA table_info(practices)")]
    for c, t in (("cancel_reason", "TEXT"), ("social_kind", "TEXT"), ("social_place", "TEXT"),
                 ("social_address", "TEXT"), ("social_time", "TEXT"), ("social_note", "TEXT"),
                 ("coach_note", "TEXT"), ("coach_note_by", "TEXT"), ("coach_note_at", "TEXT"),
                 ("image", "TEXT"), ("lat", "REAL"), ("lng", "REAL"), ("social_lat", "REAL"), ("social_lng", "REAL"),
                 ("social_route", "TEXT"), ("social_drive_min", "INTEGER"), ("social_routed", "INTEGER DEFAULT 0"),
                 ("social_when", "TEXT"), ("social2_kind", "TEXT"), ("social2_place", "TEXT"), ("color", "TEXT"),
                 ("social2_address", "TEXT"), ("social2_time", "TEXT"),
                 ("address", "TEXT"), ("coaching_plan", "TEXT"),
                 ("series_id", "INTEGER"), ("series_detached", "INTEGER DEFAULT 0"), ("skipped", "INTEGER DEFAULT 0"),
                 ("activity_type", "TEXT"), ("sport", "TEXT"), ("title", "TEXT"), ("skill_levels", "TEXT"),
                 ("divisions", "TEXT"), ("division_custom", "TEXT"), ("opponent", "TEXT"), ("home_away", "TEXT"),
                 ("gameplay_notes", "TEXT"), ("segments", "TEXT"), ("comp_format", "TEXT"),
                 ("date_precision", "TEXT"), ("date_part", "TEXT"), ("end_date", "TEXT")):
        if c not in cols:
            d.execute("ALTER TABLE practices ADD COLUMN %s %s" % (c, t))
    d.execute("UPDATE practices SET activity_type='practice' WHERE activity_type IS NULL OR trim(activity_type)=''")
    d.execute("UPDATE practices SET sport='Water Polo' WHERE sport IS NULL OR trim(sport)=''")
    d.execute("""UPDATE practices SET date_part='all'
        WHERE date_precision='month' AND (date_part IS NULL OR trim(date_part)='' OR lower(trim(date_part))='tba')""")
    migrate_social_kinds(d)
    pin_known_pools(d)
def migrate_social_joins(d):
    """Who is joining the after-practice social. Existing practices start with nobody.
    A practice can have a second social (social2_*); its joins live in their own table so joining one never joins both."""
    d.execute("""CREATE TABLE IF NOT EXISTS social_joins(
        practice_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY(practice_id, member_id))""")
    d.execute("""CREATE TABLE IF NOT EXISTS social2_joins(
        practice_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY(practice_id, member_id))""")
def migrate_practice_coaches(d):
    """Create practice coach assignments on an older database under DATA_DIR. Existing rows stay."""
    d.execute("""CREATE TABLE IF NOT EXISTS practice_coaches(
        practice_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY(practice_id, member_id))""")
    cols = [r[1] for r in d.execute("PRAGMA table_info(practice_coaches)")]
    if "is_lead" not in cols:
        d.execute("ALTER TABLE practice_coaches ADD COLUMN is_lead INTEGER NOT NULL DEFAULT 0")
    if "focus" not in cols:
        d.execute("ALTER TABLE practice_coaches ADD COLUMN focus TEXT")
    if "plan_note" not in cols:
        d.execute("ALTER TABLE practice_coaches ADD COLUMN plan_note TEXT")
def migrate_members(d):
    """Add columns missing from a database created by an older version (production SQLite on /data)."""
    cols = [r[1] for r in d.execute("PRAGMA table_info(members)")]
    for c, t in (("is_admin", "INTEGER DEFAULT 0"), ("role", "TEXT DEFAULT 'athlete'"), ("usawp_verified_by", "TEXT"),
                 ("usawp_verified_at", "TEXT"), ("sport80_contact_id", "TEXT"), ("preferred_first", "TEXT"),
                 ("trial_acknowledged_at", "TEXT"), ("notify_prefs", "TEXT"),
                 ("email_reminders", "INTEGER DEFAULT 1"), ("practice_reminder", "TEXT DEFAULT 'both'"), ("membership_type", "TEXT"), ("joined", "INTEGER DEFAULT 0"),
                 ("require_background", "INTEGER DEFAULT 0"), ("photo", "TEXT"), ("trial_claim_until", "TEXT"),
                 ("board_member", "INTEGER DEFAULT 0"),
                 ("show_attendance", "INTEGER DEFAULT 1"), ("show_pronouns", "INTEGER DEFAULT 1"),
                 ("messages_outside", "INTEGER DEFAULT 0"), ("show_in_picker", "INTEGER DEFAULT 1"),
                 ("share_exact_location", "INTEGER DEFAULT 1"), ("pronouns", "TEXT"), ("other_clubs", "TEXT"),
                 ("appearance", "TEXT DEFAULT 'dark'"), ("lineup_email", "INTEGER"), ("chat_email", "INTEGER")):
        if c not in cols: d.execute(f"ALTER TABLE members ADD COLUMN {c} {t}")
    # /join always stores a phone. Existing registrations keep Google sign-in; a blank phone is not one.
    cols = [r[1] for r in d.execute("PRAGMA table_info(members)")]
    if "phone" in cols and "joined" in cols:
        d.execute("""UPDATE members SET joined=1 WHERE COALESCE(joined,0)=0 AND COALESCE(role,'')!='system'
                     AND trim(COALESCE(phone,''))!=''""")
def migrate_lineup(d):
    """Away and hosted lineup events. Existing databases gain the tables and columns without touching practices."""
    d.execute("""CREATE TABLE IF NOT EXISTS lineup_events(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL,
        date TEXT NOT NULL, end_date TEXT, city TEXT, venue TEXT, start TEXT, location TEXT, description TEXT, link TEXT)""")
    d.execute("""CREATE TABLE IF NOT EXISTS lineup_rsvps(event_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
        going INTEGER NOT NULL, at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(event_id, member_id))""")
    cols = [r[1] for r in d.execute("PRAGMA table_info(lineup_events)")]
    for c, t in (("end_date", "TEXT"), ("city", "TEXT"), ("venue", "TEXT")):
        if c not in cols:
            d.execute("ALTER TABLE lineup_events ADD COLUMN %s %s" % (c, t))
    d.execute("UPDATE lineup_events SET end_date=date WHERE end_date IS NULL OR trim(end_date)=''")
    d.execute("UPDATE lineup_events SET venue=location WHERE (venue IS NULL OR trim(venue)='') AND trim(COALESCE(location,''))!=''")
    cols = [r[1] for r in d.execute("PRAGMA table_info(lineup_events)")]
    if "volunteer_link" not in cols:
        d.execute("ALTER TABLE lineup_events ADD COLUMN volunteer_link TEXT")
    if "draft_form" not in cols:
        d.execute("ALTER TABLE lineup_events ADD COLUMN draft_form TEXT")
    if "type_custom" not in cols:
        d.execute("ALTER TABLE lineup_events ADD COLUMN type_custom TEXT")
    if "stage" not in cols:
        d.execute("ALTER TABLE lineup_events ADD COLUMN stage TEXT")
    if "hosting" not in cols:
        d.execute("ALTER TABLE lineup_events ADD COLUMN hosting TEXT")
    if "cancel_reason" not in cols:
        d.execute("ALTER TABLE lineup_events ADD COLUMN cancel_reason TEXT")
    # Legacy single-field kinds, only before hosting is filled in. New rows already store Tournament, Clinic, or Social.
    d.execute("UPDATE lineup_events SET kind='Away tournament' WHERE kind='Tournament' AND (hosting IS NULL OR trim(hosting)='')")
    d.execute("UPDATE lineup_events SET kind='Team trip' WHERE kind IN ('Social', 'Team trip/Social') AND (hosting IS NULL OR trim(hosting)='')")
    d.execute("UPDATE lineup_events SET stage='going' WHERE (stage IS NULL OR stage='') AND kind='Away tournament' AND (hosting IS NULL OR trim(hosting)='')")
    d.execute("UPDATE lineup_events SET stage='attending' WHERE (hosting IS NULL OR trim(hosting)='') AND (kind IN ('Hosted tournament', 'Hosted social', 'Team trip') OR stage IS NULL OR stage='')")
    legacy = {
        "Away tournament": ("Away", "Tournament"),
        "Hosted tournament": ("Hosting", "Tournament"),
        "Hosted social": ("Hosting", "Social"),
        "Team trip": ("Away", "Clinic"),
    }
    for row in d.execute("SELECT id, kind FROM lineup_events"):
        pair = legacy.get(row[1])
        if pair:
            d.execute("UPDATE lineup_events SET hosting=?, kind=? WHERE id=?", (pair[0], pair[1], row[0]))
    d.execute("UPDATE lineup_events SET hosting='Away' WHERE hosting IS NULL OR trim(hosting)=''")
    d.execute("UPDATE lineup_events SET hosting='Attending' WHERE hosting='Away'")
    d.execute("UPDATE lineup_events SET stage='going' WHERE stage='attending' AND kind IN ('Tournament', 'Clinic')")
    d.execute("UPDATE lineup_events SET stage='attending' WHERE kind IN ('Social', 'Volunteering')")
    d.execute("UPDATE lineup_events SET stage='interest' WHERE (stage IS NULL OR trim(stage)='') AND kind IN ('Tournament', 'Clinic')")
    d.execute("UPDATE lineup_events SET stage='attending' WHERE stage IS NULL OR trim(stage)=''")
    lineupfeed.ensure_schema(d)
    for row in d.execute("SELECT id, city, venue FROM lineup_events"):
        city = " ".join(str((row["city"] if hasattr(row, "keys") else row[1]) or "").split())
        venue = " ".join(str((row["venue"] if hasattr(row, "keys") else row[2]) or "").split())
        eid = row["id"] if hasattr(row, "keys") else row[0]
        if city and venue and city.casefold() == venue.casefold():
            d.execute("UPDATE lineup_events SET city=?, venue='', lat=NULL, lng=NULL WHERE id=?", (city, eid))
        elif venue and not city:
            d.execute("UPDATE lineup_events SET city=?, venue='', lat=NULL, lng=NULL WHERE id=?", (venue, eid))
def migrate_series(d):
    """Practice series, their coaches, and skipped dates. Existing one-off practices stay unattached."""
    d.execute("""CREATE TABLE IF NOT EXISTS practice_series(id INTEGER PRIMARY KEY, weekdays TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL,
        location TEXT NOT NULL, start_date TEXT NOT NULL, end_date TEXT)""")
    d.execute("""CREATE TABLE IF NOT EXISTS series_coaches(series_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
        is_lead INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(series_id, member_id))""")
    d.execute("CREATE TABLE IF NOT EXISTS series_skips(series_id INTEGER NOT NULL, date TEXT NOT NULL, PRIMARY KEY(series_id, date))")
    d.execute("CREATE TABLE IF NOT EXISTS schedule_gaps(date TEXT NOT NULL, location TEXT NOT NULL, PRIMARY KEY(date, location))")
    cols = [r[1] for r in d.execute("PRAGMA table_info(practices)")]
    for c, t in (("series_id", "INTEGER"), ("series_detached", "INTEGER DEFAULT 0"), ("skipped", "INTEGER DEFAULT 0")):
        if c not in cols:
            d.execute("ALTER TABLE practices ADD COLUMN %s %s" % (c, t))
    scols = [r[1] for r in d.execute("PRAGMA table_info(practice_series)")]
    for c, t in (("activity_type", "TEXT"), ("sport", "TEXT"), ("title", "TEXT"), ("skill_levels", "TEXT"),
                 ("divisions", "TEXT"), ("division_custom", "TEXT"), ("opponent", "TEXT"), ("home_away", "TEXT"),
                 ("gameplay_notes", "TEXT"), ("segments", "TEXT"), ("comp_format", "TEXT")):
        if c not in scols:
            d.execute("ALTER TABLE practice_series ADD COLUMN %s %s" % (c, t))
    d.execute("UPDATE practice_series SET activity_type='practice' WHERE activity_type IS NULL OR trim(activity_type)=''")
    d.execute("UPDATE practice_series SET sport='Water Polo' WHERE sport IS NULL OR trim(sport)=''")
    scols = [r[1] for r in d.execute("PRAGMA table_info(practice_series)")]
    for c, t in (("interval_weeks", "INTEGER DEFAULT 1"), ("end_count", "INTEGER")):
        if c not in scols:
            d.execute("ALTER TABLE practice_series ADD COLUMN %s %s" % (c, t))
    d.execute("UPDATE practice_series SET interval_weeks=1 WHERE interval_weeks IS NULL OR interval_weeks NOT IN (1, 2)")
    if "color" not in [r[1] for r in d.execute("PRAGMA table_info(practice_series)")]:
        d.execute("ALTER TABLE practice_series ADD COLUMN color TEXT")
def migrate_notices(d):
    """Retry bookkeeping for notices. Rows already stored were successful sends."""
    cols = [r[1] for r in d.execute("PRAGMA table_info(sent_notices)")]
    for col, sql in (
        ("delivered", "ALTER TABLE sent_notices ADD COLUMN delivered INTEGER NOT NULL DEFAULT 1"),
        ("attempts", "ALTER TABLE sent_notices ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0"),
        ("next_at", "ALTER TABLE sent_notices ADD COLUMN next_at TEXT"),
    ):
        if col in cols: continue
        try: d.execute(sql)
        except sqlite3.OperationalError: pass
def migrate_checkins(d):
    """Additive: how a non-member came to this session (drop_in or guest), picked at check-in."""
    cols = [r[1] for r in d.execute("PRAGMA table_info(checkins)")]
    if "visit" not in cols: d.execute("ALTER TABLE checkins ADD COLUMN visit TEXT")
def migrate_login_tokens(d):
    """Additive: the page a login link reopens, so it survives the link opening in another browser or app."""
    cols = [r[1] for r in d.execute("PRAGMA table_info(login_tokens)")]
    if "next_path" not in cols: d.execute("ALTER TABLE login_tokens ADD COLUMN next_path TEXT")
def migrate_messages(d):
    """Add chat columns missing from a database created by an older version (production SQLite on DATA_DIR)."""
    cols = [r[1] for r in d.execute("PRAGMA table_info(messages)")]
    for c, t in (("channel", "TEXT DEFAULT 'team'"), ("image", "TEXT"), ("edited_at", "TEXT"), ("deleted", "INTEGER DEFAULT 0"), ("deleted_at", "TEXT"), ("reply_to", "INTEGER"), ("image_w", "INTEGER"), ("image_h", "INTEGER"), ("event", "INTEGER DEFAULT 0")):
        if c not in cols: d.execute("ALTER TABLE messages ADD COLUMN %s %s" % (c, t))
    d.execute("CREATE INDEX IF NOT EXISTS messages_channel_id ON messages(channel, id)")
    pending = d.execute("SELECT id, image FROM messages WHERE COALESCE(image,'')!='' AND (image_w IS NULL OR image_h IS NULL)").fetchall()
    for row in pending:
        w, h = chat_thumb_size(row["image"])
        if w and h: d.execute("UPDATE messages SET image_w=?, image_h=? WHERE id=?", (w, h, row["id"]))
def clean_preferred(v):
    v = str(v or "").strip()[:40]
    return v or None
def clean_legal(v):
    """Collapse whitespace. Empty means the field was left blank."""
    return " ".join(str(v or "").split())[:80]
def display_first(m):
    """Name shown in the app. Blank preferred_first falls back to the legal first name."""
    if not m: return ""
    if "preferred_first" in m.keys():
        pref = (m["preferred_first"] or "").strip()
        if pref: return pref
    return m["first"]
def initials(m):
    """First initial plus last initial, for a profile picture that has not been set."""
    if not m: return ""
    first = (display_first(m) or "").strip()
    last = ""
    try:
        if "last" in m.keys(): last = (m["last"] or "").strip()
    except (AttributeError, TypeError):
        last = ""
    letters = (first[:1] + last[:1]).upper()
    return letters or "?"
def normalize_phone(raw):
    """10 US digits, or None. A leading 1 is dropped. Stored without punctuation."""
    digits = re.sub(r"\D", "", str(raw or ""))
    if len(digits) == 11 and digits.startswith("1"): digits = digits[1:]
    return digits if len(digits) == 10 else None
def fmt_phone(raw):
    """(720) 535-5925 when the number has 10 digits. Anything else is shown as stored."""
    digits = normalize_phone(raw)
    if digits: return "(%s) %s-%s" % (digits[:3], digits[3:6], digits[6:])
    text = " ".join(str(raw or "").split())
    return text or "—"
# Preview keeps Discover in Everything, and keeps Find or join a team.
# The first live Grunions push turns both off. Do not deploy that hide to grunions.regulars.team from this branch.
SHOW_DISCOVER = False      # Nov 13 live: hidden for now
SHOW_FIND_TEAM = False     # Nov 13 live: hidden for now
SHOW_EVERYTHING = False    # Nov 13 live: the Everything place is hidden from the crest menu for now
def _route_area():
    """Nav 3.0 lights the tab of the area the route belongs to (route tree), not where the user came from."""
    ep = request.endpoint or ""
    return nav.area(ep, dict(request.view_args or {})) if nav.entry(ep) else ""
def _crest_competitions(m):
    """Crest menu › Competitions (library Recipe / Crest menu): live ones you organize or play in, as places."""
    try:
        import competitions as _cm
        d = db(); _cm.ensure(d)
        seen, out = set(), []
        rows = [(c, "Hosting") for c in _cm.hosting(d, m["id"]) if c["status"] == "live"] + [(c, "Registered") for c in _cm.playing(d, m["id"])]
        for c, chip in rows:
            if c["id"] in seen:
                continue
            seen.add(c["id"])
            words = [w for w in re.split(r"\s+", c["name"] or "") if w[:1].isalnum()]
            sub = " · ".join(x for x in ("League" if c["kind"] == "league" else "Tournament", _cm.span(c["starts"], c["ends"]), c["city"]) if x)
            out.append({"id": c["id"], "name": c["name"], "crest": "".join(w[0] for w in words[:2]).upper(), "tone": c["tone"] or "mango",
                        "sub": sub, "chip": chip})
        return out[:6]
    except sqlite3.Error:
        return []
def _competition_nav(m, c):
    """Nav bar · Place=Competition (library 121:17947): crest = the competition's tone + initials, then
    Schedule · Standings · About. Shown signed out too (public pages). Chat waits for competition chat (Q-020)."""
    words = [w for w in re.split(r"\s+", c["name"] or "") if w[:1].isalnum()]
    crest = "".join(w[0] for w in words[:2]).upper() or "C"
    base = "/competitions/%d" % c["id"]
    tabs = [("calendar", "Schedule", base + "/schedule", c["tab"] == "schedule"), ("standings", "Standings", base + "/standings", c["tab"] == "standings"),
            ("info", "About", base, c["tab"] == "about")]
    name = ("%s %s" % (display_first(m), m["last"] or "")).strip() if m else ""
    role = ""
    if m:
        role = "Board" if is_board_member(m) else ("Admin" if m["is_admin"] else ("Coach" if (m["role"] or "") == "coach" else "Member"))
    return {"show": True, "place": "competition", "tabs": tabs, "crest": crest, "crest_tone": c["tone"], "name": name, "role": role,
            "competitions": _crest_competitions(m) if m else [],
            "team": "", "switch_title": c["name"], "switch_sub": "Competition", "chat_unread": 0,
            "everything_href": "/discover" if SHOW_DISCOVER else "/home", "everything_sub": "Discover · map · chat" if SHOW_DISCOVER else "Map · chat",
            "show_find": SHOW_FIND_TEAM and bool(m), "show_everything": SHOW_EVERYTHING and bool(m)}
def nav_context():
    """Where the crest is, and which tabs belong there. Grunions is the only live team."""
    m = me()
    cmp_nav = getattr(g, "cmp_nav", None)
    if cmp_nav:
        return _competition_nav(m, cmp_nav)
    if (request.endpoint or "").startswith("competition"):  # A11: setup, workspace tools and Join have no nav bar
        return {"show": False}
    if not m:
        return {"show": False}
    path = request.path or "/"
    forced = (request.args.get("place") or "").strip()
    if forced in ("everything", "me", "team"):
        place = forced
    elif path in ("/discover", "/find", "/home") or path.startswith("/inbox"):
        place = "everything"
    elif _route_area() in ("calendar", "profile"):
        place = "me"
    elif _route_area() in ("schedule", "lineup", "chat", "manage") and path not in ("/home",):
        place = "team"
    elif path.startswith("/calendar") or path.startswith("/profile") or path.startswith("/notifications") or path.startswith("/privacy") or path.startswith("/appearance") or path.startswith("/rides") or path.startswith("/availability"):
        # Me is Calendar, Chat, Profile. The older Schedule · Settings · Lineup brief is not used.
        place = "me"
    else:
        place = "team"
    if is_board_member(m):
        role = "Board"
    elif m["is_admin"]:
        role = "Admin"
    elif (m["role"] or "") == "coach":
        role = "Coach"
    else:
        role = "Member"
    def here(prefix):
        return path == prefix or path.startswith(prefix + "/")
    if place == "everything":
        on_personal = path.startswith("/inbox") or (path.startswith("/chat") and forced == "everything")
        tabs = []
        if SHOW_DISCOVER:
            tabs.append(("search", "Discover", "/discover", path == "/discover"))
        tabs.extend([
            ("pin", "Map", "/home", path == "/home"),
            ("chat", "Chat", "/inbox", on_personal),
        ])
        crest = ""
        switch = ("Everything", "Discover · map · chat" if SHOW_DISCOVER else "Map · chat")
    elif place == "me":
        # Calendar, Chat, Profile. Calendar is the first tab and the default.
        on_personal = (path.startswith("/inbox") and forced == "me") or (path.startswith("/chat") and forced == "me")
        tabs = [
            ("calendar", "Calendar", "/calendar", _route_area() == "calendar"),
            ("chat", "Chat", "/inbox?place=me", on_personal),
            ("profile", "Profile", "/profile", _route_area() == "profile"),
        ]
        crest = initials(m)
        switch = (("%s %s" % (display_first(m), m["last"] or "")).strip(), "Calendar · chat · profile")
    else:
        tabs = [
            ("calendar", "Schedule", "/practices", _route_area() == "schedule" and forced != "me"),
            ("ticket", "Lineup", "/lineup", _route_area() == "lineup" and forced != "me"),
            ("chat", "Chat", "/chat?view=list", _route_area() == "chat" and forced not in ("me", "everything")),
        ]
        if can_open_manage():
            tabs.append(("manage", "Manage", "/manage", _route_area() == "manage"))
        crest = "G"
        switch = ("Grunions", role)
    staff = bool(m["is_admin"] or (m["role"] or "") == "coach")
    try:
        unread = chat_tab_unread(db(), m["id"], staff)
    except Exception:
        unread = 0
    return {"show": True, "place": place, "tabs": tabs, "crest": crest, "competitions": _crest_competitions(m),
            "name": ("%s %s" % (display_first(m), m["last"] or "")).strip(), "role": role,
            "team": "Grunions", "switch_title": switch[0], "switch_sub": switch[1], "chat_unread": unread,
            "everything_href": "/discover" if SHOW_DISCOVER else "/home",
            "everything_sub": "Discover · map · chat" if SHOW_DISCOVER else "Map · chat",
            "show_find": SHOW_FIND_TEAM, "show_everything": SHOW_EVERYTHING}
app.jinja_env.globals.update(components.jinja_globals())
def membership_sexes():
    """[(slug, label)] for the sex on a governing-body membership, defined on the sport (Club › Sports)."""
    import clubadmin
    try:
        d = db(); clubadmin.ensure(d)
        return clubadmin.sex_options(clubadmin.membership_program(d))
    except Exception:
        return [(clubadmin.sex_slug(x), x) for x in clubadmin.DEFAULT_SEXES]
def membership_sex_label(slug):
    old = dict(flows2.LEGAL_GENDERS)
    return dict(membership_sexes()).get(slug or "", old.get(slug or "", ""))
def _membership_body_name():
    import clubadmin
    try:
        p = clubadmin.membership_program(db())
        return clubadmin.body_label(db(), p["governing_body"]) if p else "sport"
    except Exception:
        return "sport"
def _rg_membership_sex(current="", body=None, name="membership_sex"):
    return components.membership_sex(current, body or _membership_body_name(), name, membership_sexes())
app.jinja_env.globals.update(rg_membership_sex=_rg_membership_sex, membership_sexes=membership_sexes, membership_sex_label=membership_sex_label)
import polls as _polls_mod
app.jinja_env.globals.update(polls_enabled=_polls_mod.enabled)
app.jinja_env.globals.update(display_first=display_first, initials=initials, fmt_phone=fmt_phone, nav_context=nav_context, nav_icon=ui.nav_icon)
app.jinja_env.globals.update(GENDER_IDENTITIES=flows2.GENDER_IDENTITIES, LEGAL_GENDERS=flows2.LEGAL_GENDERS)
# applies_to: all | athlete | coach. keywords: normalized substrings to find this item's columns in a Sport:80 export.
DEFAULT_REQS = [("SafeSport training", "all", "safesport", 1), ("Background screening", "coach", "background", 1)]
def drop_club_waiver(d):
    """Remove the Club waiver requirement from an existing database. Other rows stay put."""
    ids = []
    for rid, name, keywords in d.execute("SELECT id, name, keywords FROM requirements"):
        label = (name or "").strip().lower()
        kws = [k.strip().lower() for k in (keywords or "").split(",") if k.strip()]
        if label == "club waiver" or "waiver" in kws: ids.append(rid)
    if not ids: return
    marks = ",".join("?" * len(ids))
    d.execute("DELETE FROM member_reqs WHERE req_id IN (%s)" % marks, ids)
    d.execute("DELETE FROM requirements WHERE id IN (%s)" % marks, ids)
    d.commit()
def drop_concussion_rule(d):
    """Retire the seeded Concussion training rule. Dates already on file stay and no longer count."""
    ids = []
    for rid, name, keywords in d.execute("SELECT id, name, keywords FROM requirements"):
        label = (name or "").strip().lower()
        kws = [k.strip().lower() for k in (keywords or "").split(",") if k.strip()]
        if label == "concussion training" or "concussion" in label or "concussion" in kws: ids.append(rid)
    if not ids: return
    d.execute("DELETE FROM requirements WHERE id IN (%s)" % ",".join("?" * len(ids)), ids)
    d.commit()
def req_keywords(d):
    kws = [k for r in d.execute("SELECT keywords FROM requirements") for k in (r[0] or "").split(",") if k]
    for extra in ("waiver", "concussion"):  # leftover Sport:80 columns are not membership dates
        if extra not in kws: kws.append(extra)
    return kws
def safesport_req(d):
    for q in d.execute("SELECT * FROM requirements WHERE active=1 ORDER BY id"):
        name = (q["name"] or "").lower()
        kws = [k.strip().lower() for k in (q["keywords"] or "").split(",") if k.strip()]
        if "safesport" in kws or "safesport" in name: return q
    return None
def background_req(d):
    for q in d.execute("SELECT * FROM requirements WHERE active=1 ORDER BY id"):
        name = (q["name"] or "").lower()
        kws = [k.strip().lower() for k in (q["keywords"] or "").split(",") if k.strip()]
        if "background" in kws or "background" in name: return q
    return None
def referee_req(d):
    for q in d.execute("SELECT * FROM requirements WHERE active=1 ORDER BY id"):
        blob = ((q["name"] or "") + " " + (q["keywords"] or "")).lower()
        if "referee certification" in blob or "refereecert" in blob: return q
    return None
def ensure_referee_req(d):
    """Older databases gain a place to store a referee certification expiry."""
    if referee_req(d): return
    d.execute("INSERT INTO requirements(name,applies_to,keywords,expires) VALUES(?,?,?,?)",
              ("Referee certification", "all", "refereecert", 1))
    d.commit()
def _member_flag(member, key):
    if not member: return None
    try:
        if key in member.keys(): return member[key]
    except (AttributeError, TypeError):
        return None
    return None
def is_role_coach(member):
    """True after Make coach. An admin who was not made a coach stays false."""
    return bool(member) and (_member_flag(member, "role") or "") == "coach"
def background_required(member):
    """Background screening is required only for members promoted with Make coach."""
    return is_role_coach(member)
def background_view(d, member):
    """Dated background screening line. Missing only when a coach has no date. None when someone else has no date."""
    if not member: return None
    q = background_req(d)
    if not q: return None
    mr = d.execute("SELECT * FROM member_reqs WHERE member_id=? AND req_id=?", (member["id"], q["id"])).fetchone()
    date = str(mr["expires_on"])[:10] if mr and mr["expires_on"] else ""
    required = background_required(member)
    if not date and not required: return None
    if not date:
        return dict(date="", kind="bad", text="Background screening missing", required=required, req_id=q["id"])
    left = days_left(date)
    if left is None or left < 0: kind = "bad"
    elif left <= EXPIRING_DAYS: kind = "warn"
    else: kind = "ok"
    return dict(date=date, kind=kind, text="Background screening expires " + date, required=required, req_id=q["id"])
def coach_clearance(d, member):
    """Cleared to coach requires a current background screening. Only Make coach members get this status."""
    if not is_role_coach(member): return None
    bg = background_view(d, member)
    ok = bool(bg and bg["date"] and bg["kind"] != "bad")
    return dict(ok=ok, text="Cleared to coach" if ok else "Not cleared to coach")
def save_background_expiry(d, mid, exp, by):
    q = background_req(d)
    if not q or not exp: return
    now = stamp_pt("minutes")
    d.execute("""INSERT INTO member_reqs(member_id,req_id,completed_on,expires_on,source,by,at) VALUES(?,?,?,?,'manual',?,?)
        ON CONFLICT(member_id,req_id) DO UPDATE SET expires_on=excluded.expires_on,
        completed_on=COALESCE(member_reqs.completed_on, excluded.completed_on), source='manual', by=excluded.by, at=excluded.at""",
        (mid, q["id"], today_pt().isoformat(), exp.isoformat() if hasattr(exp, "isoformat") else str(exp)[:10], by, now))
def clearance(d, member):
    """Cleared to play = USAWP membership verified and current, and SafeSport current.
    An active 2-week trial counts as cleared until it ends or the membership is verified.
    Background screening never blocks play."""
    today = today_pt().isoformat(); reasons = []; items = []
    until = member["usawp_valid_until"] if member and "usawp_valid_until" in member.keys() else None
    membership_expired = bool(until and until < today)
    if membership_expired: reasons.append("Membership expired")
    elif member["usawp_status"] != "verified": reasons.append(f"Membership {member['usawp_status']}")
    q = safesport_req(d)
    reqs = [q] if q else []
    if not q: reasons.append("SafeSport training missing")
    for q in reqs:
        mr = d.execute("SELECT * FROM member_reqs WHERE member_id=? AND req_id=?", (member["id"], q["id"])).fetchone()
        if not mr or not (mr["completed_on"] or mr["expires_on"]): st = "missing"
        elif mr["expires_on"] and mr["expires_on"] < today: st = "expired"
        elif q["expires"] and not mr["expires_on"]: st = "no date"
        else: st = "ok"
        items.append(dict(req=q, mr=mr, status=st, days_left=days_left(mr["expires_on"]) if mr else None))
        if st in ("missing", "expired"): reasons.append(f"{q['name']} {st}")
    tw = trial_window(member)
    if tw and tw["active"] and (member["usawp_status"] or "") != "verified" and not membership_expired:
        return dict(ok=True, reasons=[], checks=items)
    return dict(ok=not reasons, reasons=reasons, checks=items)
def expiry_notes(member, cl=None):
    """Lines for the home card once a membership or SafeSport date has passed."""
    today = today_pt().isoformat()
    until = None
    if member:
        try: keys = member.keys()
        except AttributeError: keys = member
        if "usawp_valid_until" in keys: until = member["usawp_valid_until"]
    membership = bool(until and until < today)
    safesport = None
    for it in (cl or {}).get("checks") or []:
        q = it["req"]; name = (q["name"] or "").lower(); kws = (q["keywords"] or "").lower()
        if it["status"] == "expired" and ("safesport" in kws or "safesport" in name) and it.get("mr") and it["mr"]["expires_on"]:
            safesport = it["mr"]["expires_on"]
    lines = []
    if membership: lines.append(f"Membership expired {until}")
    if safesport: lines.append(f"SafeSport expired {safesport}")
    skip = set()
    if membership: skip.add("Membership expired")
    if safesport: skip.add("SafeSport training expired")
    rest = [r for r in (cl or {}).get("reasons") or [] if r not in skip]
    return {"membership": membership, "safesport": safesport, "lines": lines, "rest": rest}
_STATUS_KEYS = ("usawp_status", "usawp_raw", "usawp_number", "usawp_valid_until", "usawp_updated",
                "usawp_verified_by", "usawp_verified_at", "membership_type", "trial_acknowledged_at",
                "sport80_contact_id")
def can_see_member_status(member=None):
    """Own clearance stays visible. Another person's clearance is for admins and active coaches."""
    viewer = me()
    if not viewer: return False
    if member is None: return bool(viewer["is_admin"] or is_active_coach(viewer))
    try: mid = member["id"]
    except (TypeError, KeyError, IndexError): return False
    if mid == viewer["id"]: return True
    return bool(viewer["is_admin"] or is_active_coach(viewer))
def _hidden_clearance():
    return {"ok": False, "reasons": [], "checks": [], "hidden": True}
def view_clearance(member):
    if not can_see_member_status(member): return _hidden_clearance()
    return clearance(db(), member)
def view_expiry_notes(member, cl=None):
    if not can_see_member_status(member): return {"membership": None, "safesport": None, "lines": [], "rest": []}
    return expiry_notes(member, cl if cl is not None else view_clearance(member))
def view_background(member):
    if not can_see_member_status(member): return None
    return background_view(db(), member)
def view_coach_clearance(member):
    if not can_see_member_status(member): return None
    return coach_clearance(db(), member)
def view_coach_eligibility(member):
    if not can_see_member_status(member): return {"eligible": False, "expired": None, "text": ""}
    return coach_eligibility(db(), member)
def view_referee_eligibility(member):
    if not can_see_member_status(member): return {"eligible": False, "expired": None, "text": ""}
    return referee_eligibility(db(), member)
def view_credential_dates(member):
    if not can_see_member_status(member): return {}
    return credential_dates(member)
def view_coach_row_expiry(member):
    if not can_see_member_status(member): return {"eligible": False, "date": "", "tone": ""}
    return coach_row_expiry(db(), member)
def view_panel_status(member):
    if not can_see_member_status(member): return {"label": "", "dot": "", "reason": "", "hidden": True}
    return panel_status(member)
def view_usawp_coach_badge(member):
    if not can_see_member_status(member): return False
    return usawp_coach_badge(member)
def redact_member_status(row):
    """Drop clearance columns before a member-visible template or JSON payload sees the row."""
    if row is None or can_see_member_status(row): return row
    data = dict(row)
    for key in _STATUS_KEYS:
        if key in data: data[key] = None
    return data
app.jinja_env.globals.update(clearance=view_clearance, expiry_notes=view_expiry_notes,
    background_view=view_background, coach_clearance=view_coach_clearance, can_see_member_status=can_see_member_status)
def expire_sweep(d):
    """Auto-flip: anyone whose expires_on (usawp_valid_until) has passed becomes expired."""
    d.execute("UPDATE members SET usawp_status='expired', usawp_raw='Expired '||usawp_valid_until WHERE usawp_status IN ('verified','pending') AND usawp_valid_until IS NOT NULL AND usawp_valid_until < ?", (today_pt().isoformat(),)); d.commit()
def expiry_report(d, days=None):
    days = days or EXPIRING_DAYS; today = today_pt()
    rows = d.execute("SELECT id, first, last, preferred_first, email, phone, usawp_status, usawp_valid_until FROM members WHERE usawp_valid_until IS NOT NULL ORDER BY usawp_valid_until").fetchall()
    rq = d.execute("""SELECT m.id, m.first, m.last, m.preferred_first, m.email, m.phone, 'verified' AS usawp_status, x.expires_on AS usawp_valid_until, q.name AS item
      FROM member_reqs x JOIN members m ON m.id=x.member_id JOIN requirements q ON q.id=x.req_id
      WHERE q.active=1 AND x.expires_on IS NOT NULL AND (q.applies_to='all' OR q.applies_to=m.role
        OR lower(q.name) LIKE '%background%' OR lower(ifnull(q.keywords,'')) LIKE '%background%')""").fetchall()
    out = {"expired": [], "within_7": [], "within_%d" % days: []}
    for r in sorted([dict(r, item="USAWP membership") for r in rows] + [dict(r) for r in rq], key=lambda x: x["usawp_valid_until"]):
        left = (dt.date.fromisoformat(r["usawp_valid_until"]) - today).days
        item = dict(r, days_left=left)
        if left < 0 or r["usawp_status"] == "expired": out["expired"].append(item)
        elif left <= 7: out["within_7"].append(item)
        elif left <= days: out["within_%d" % days].append(item)
    return out
def days_left(v):
    return (dt.date.fromisoformat(v) - today_pt()).days if v else None
TRIAL_DAYS = 14
TRIAL_JOIN_URL = "https://usawp.sport80.com/public/widget/1"  # official registration widget linked from usawaterpolo.org; trial is a membership type in that flow
def fmt_md(iso):
    d = dt.date.fromisoformat(str(iso)[:10]); return d.strftime("%b ") + str(d.day)
def trial_window(m):
    """2-week USAWP trial. The end date is the acknowledgment date plus 14 days, and that end date still counts."""
    if not m: return None
    try: keys = m.keys()
    except AttributeError: keys = m
    if "trial_acknowledged_at" not in keys: return None
    raw = m["trial_acknowledged_at"]
    if not raw: return None
    try: start = dt.date.fromisoformat(str(raw)[:10])
    except ValueError: return None
    end = start + dt.timedelta(days=TRIAL_DAYS)
    today = today_pt()
    left = (end - today).days
    return {"start": start.isoformat(), "end": end.isoformat(), "ends": fmt_md(end.isoformat()), "active": today <= end, "expired": today > end, "days_left": left}
def trial_left_phrase(tw):
    """Countdown from the trial end date: expires today, expires in 1 day, or expires in N days."""
    if not tw or not tw.get("active"): return ""
    left = tw.get("days_left")
    if left is None or left <= 0: return "expires today"
    if left == 1: return "expires in 1 day"
    return "expires in %d days" % left
def trial_badge(tw):
    """Status label for an active trial, counted from the trial end date."""
    phrase = trial_left_phrase(tw)
    return ("Trial · " + phrase) if phrase else ""
def relative_day(iso):
    """TODAY, TOMORROW, a weekday within the next week, otherwise a short date."""
    if not iso: return ""
    try: day = dt.date.fromisoformat(str(iso)[:10])
    except ValueError: return ""
    left = (day - today_pt()).days
    if left == 0: return "TODAY"
    if left == 1: return "TOMORROW"
    if 2 <= left <= 6: return day.strftime("%A").upper()
    return day.strftime("%b ") + str(day.day)
def remind(d, mid, by="Grunions"):
    r = d.execute("SELECT first, preferred_first, usawp_valid_until FROM members WHERE id=?", (mid,)).fetchone()
    if not r: return
    n = days_left(r["usawp_valid_until"])
    when = "has expired" if n is not None and n < 0 else (f"expires in {n} days ({r['usawp_valid_until']})" if n is not None else "needs to be confirmed")
    d.execute("INSERT INTO notices(member_id, body) VALUES(?,?)", (mid, f"Hi {display_first(r)}, your USA Water Polo membership {when}. Renew at usawp.sport80.com with Grunions as your club so you can keep playing. ({by})"))
app.jinja_env.globals.update(days_left=days_left, EXPIRING_DAYS=EXPIRING_DAYS, trial_window=trial_window, trial_badge=trial_badge, trial_left_phrase=trial_left_phrase, TRIAL_JOIN_URL=TRIAL_JOIN_URL, relative_day=relative_day)
@app.teardown_appcontext
def _close(e):
    d = g.pop("db", None)
    if d: d.close()

def norm(s): return re.sub(r"[^a-z]", "", (s or "").lower())
def location_for(d):
    wd = dt.date.fromisoformat(d).weekday()
    return {1: "Marina HS · Tue", 4: "Westminster HS · Fri"}.get(wd, "Other")
def me():
    if "me" not in g:
        mid = session.get("mid")
        g.me = db().execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone() if mid else None
    return g.me
def login_required(f):
    @functools.wraps(f)
    def w(*a, **k):
        if not me():
            rsvp = request.args.get("rsvp") if request.method == "GET" else ""
            return redirect(url_for("login", next=request.path + ("?rsvp=" + rsvp if rsvp in ("going", "interested") else "")))
        return f(*a, **k)
    return w
def admin_required(f):
    @functools.wraps(f)
    def w(*a, **k):
        if not me(): return redirect(url_for("login", next=request.path))
        if not is_club_admin(): abort(403)
        return f(*a, **k)
    return w
def is_active_coach(m=None):
    """Coach access from Make active coach. Being an admin does not count."""
    m = m or me()
    return bool(m and (m["role"] or "") == "coach")
def is_staff(m=None):
    """Check-in and coaches chat. Only active coaches."""
    return is_active_coach(m)
def is_board_member(m=None):
    """Board member is its own role. The file's role enum still lists only member, coach, and admin."""
    m = m or me()
    if not m:
        return False
    try:
        return bool(m["board_member"])
    except (KeyError, IndexError):
        return False
def is_board(m=None):
    """The board chat. Only board members. An admin who is not on the board does not see it."""
    return is_board_member(m)
def is_club_admin(m=None):
    """Full Manage. Board members are admins. Not every admin is on the board."""
    m = m or me()
    return bool(m and (m["is_admin"] or is_board_member(m)))
def can_open_manage(m=None):
    """Manage for coaches, admins, admin lite, and board members."""
    return can_host_practice(m) or is_board_member(m)
def club_sports(d):
    """Sports the club has. Members pick one when they ask that sport's coaches."""
    try:
        import clubadmin
        clubadmin.ensure(d)
        rows = d.execute("SELECT slug, public_name, name FROM programs ORDER BY name").fetchall()
    except Exception:
        rows = []
    sports = [{"slug": row["slug"], "name": row["public_name"] or row["name"]} for row in rows]
    return sports or [{"slug": "water-polo", "name": "Water polo"}]
def coach_sports(d, m):
    """A coach sees the sports they coach. An admin sees every sport. Anyone else sees none."""
    if not m:
        return []
    sports = club_sports(d)
    if is_club_admin(m):
        return sports
    if (m["role"] or "") != "coach":
        return []
    try:
        import clubadmin
        slugs = clubadmin.coached_slugs(d, m["id"])
    except Exception:
        slugs = set()
    slugs = slugs or {legacy_coach_slug(d)}  # no sport yet: they keep the original coaches room
    return [sport for sport in sports if sport["slug"] in slugs]
def _can_read_coach_chat(ch):
    slug = ch.split(":", 1)[1]
    return any(sport["slug"] == slug for sport in coach_sports(db(), me()))
def legacy_coach_slug(d):
    """The sport whose coaches chat is the pre-2.0 coaches room. Its history stays where it was
    (channel 'coaches'); the sport chat reads and writes there, so nothing is moved or rewritten."""
    slugs = [s["slug"] for s in club_sports(d)]
    return "water-polo" if "water-polo" in slugs or not slugs else slugs[0]
def chat_enabled(d, ch):
    """Board chat and coaches chats can be turned off in Staff. Off: hidden and unreadable; messages kept."""
    try:
        import leaders
        if ch == "board":
            return leaders.chat_on(d, "board")
        if ch == "coaches":
            return leaders.chat_on(d, "coach:" + legacy_coach_slug(d))
        if ch.startswith("coach:"):
            return leaders.chat_on(d, ch)
    except Exception:
        return True
    return True
def coach_channel(d, slug):
    return "coaches" if slug == legacy_coach_slug(d) else "coach:" + slug
def coach_room_members(d, slug, include_readers=False):
    """The coaches in a sport's coaches chat: active coaches of that sport (program, series, or practice).
    The original room also keeps coaches who have no sport assigned yet, as before 2.0.
    Admins and the board can read it (include_readers) but aren't counted or notified."""
    import clubadmin
    legacy = slug == legacy_coach_slug(d)
    out = []
    for m in d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system' AND COALESCE(joined,0)=1 ORDER BY id"):
        if (m["role"] or "") != "coach":
            if include_readers and (m["is_admin"] or is_board_member(m)):
                out.append(m)
            continue
        try:
            slugs = clubadmin.coached_slugs(d, m["id"])
        except Exception:
            slugs = set()
        if slug in slugs or (legacy and not slugs):
            out.append(m)
    return out
def can_make_channel(m=None):
    """Official channels. Coach or admin only. Admin lite has no manage-chats grant yet."""
    m = m or me()
    return bool(m and (m["is_admin"] or (m["role"] or "") == "coach"))
def can_host_practice(m=None):
    """Admins, active coaches, and Admin lite can set a social and a coach message."""
    m = m or me()
    if not m:
        return False
    if is_club_admin(m) or is_active_coach(m):
        return True
    try:
        import clubadmin
        return clubadmin.member_has_permission(db(), m["id"], "admin_lite")
    except Exception:
        return False
def lineup_organizer_required(f):
    """Create, edit, and delete Lineup events. Members can still view and RSVP."""
    @functools.wraps(f)
    def w(*a, **k):
        if not me(): return redirect(url_for("login", next=request.path))
        if not can_host_practice(): abort(403)
        return f(*a, **k)
    return w
def role_label(m): return "admin" if m["is_admin"] else ("coach" if m["role"] == "coach" else "member")
_COACH_WORD = re.compile(r"\bcoach\b", re.IGNORECASE)
_REFEREE_WORD = re.compile(r"\breferee\b", re.IGNORECASE)
def is_coach_membership(text):
    """USAWP Coach membership. The word coach counts; coaches and coaching do not."""
    return bool(text and _COACH_WORD.search(str(text)))
def is_referee_membership(text):
    """USAWP Referee membership. The word referee counts; referees does not."""
    return bool(text and _REFEREE_WORD.search(str(text)))
def screening_dates(d, mid):
    """Latest SafeSport and background expiry on file for one member."""
    found = {}
    for name, keywords, exp in d.execute("""SELECT q.name, q.keywords, x.expires_on FROM member_reqs x
            JOIN requirements q ON q.id=x.req_id WHERE x.member_id=?""", (mid,)):
        if not exp: continue
        blob = ((name or "") + " " + (keywords or "")).lower()
        for key in ("safesport", "background", "referee"):
            day = str(exp)[:10]
            hit = ("referee certification" in blob or "refereecert" in blob) if key == "referee" else key in blob
            if hit and (key not in found or day > found[key]): found[key] = day
    return found
def screenings_current(d, mid):
    """Background screening and SafeSport are current when each expiry date is today or later."""
    today = today_pt().isoformat(); found = screening_dates(d, mid)
    return bool(found.get("safesport") and found["safesport"] >= today and found.get("background") and found["background"] >= today)
def coach_eligibility(d, member):
    """Verified current USAWP coach membership, plus current background and SafeSport.
    Make admin and Make coach do not depend on this. A past date on a verified coach membership
    is reported as Coach eligibility expired <date>."""
    empty = {"eligible": False, "expired": None, "text": ""}
    if not member: return empty
    try: mid = member["id"]; keys = member.keys()
    except (TypeError, KeyError, IndexError): return empty
    if not is_coach_membership(member["membership_type"] if "membership_type" in keys else None): return empty
    status = (member["usawp_status"] if "usawp_status" in keys else "") or ""
    until = str(member["usawp_valid_until"])[:10] if ("usawp_valid_until" in keys and member["usawp_valid_until"]) else ""
    today = today_pt().isoformat(); dates = screening_dates(d, mid)
    ss, bg = dates.get("safesport") or "", dates.get("background") or ""
    membership_ok = status == "verified" and (not until or until >= today)
    if membership_ok and ss and ss >= today and bg and bg >= today:
        return {"eligible": True, "expired": None, "text": "Coach eligible"}
    past = [day for day in (until, ss, bg) if day and day < today]
    if (status == "verified" or (status == "expired" and until)) and past:
        day = min(past)
        return {"eligible": False, "expired": day, "text": "Coach eligibility expired " + day}
    return empty
def referee_eligibility(d, member):
    """Verified current USAWP referee membership, plus current background and SafeSport.
    A past date on a verified referee membership is Referee eligibility expired <date>."""
    empty = {"eligible": False, "expired": None, "text": ""}
    if not member: return empty
    try: mid = member["id"]; keys = member.keys()
    except (TypeError, KeyError, IndexError): return empty
    today = today_pt().isoformat(); dates = screening_dates(d, mid)
    cert = dates.get("referee") or ""
    if not is_referee_membership(member["membership_type"] if "membership_type" in keys else None) and not cert: return empty
    status = (member["usawp_status"] if "usawp_status" in keys else "") or ""
    until = str(member["usawp_valid_until"])[:10] if ("usawp_valid_until" in keys and member["usawp_valid_until"]) else ""
    ss, bg = dates.get("safesport") or "", dates.get("background") or ""
    membership_ok = status == "verified" and (not until or until >= today)
    cert_ok = not cert or cert >= today
    if membership_ok and ss and ss >= today and bg and bg >= today and cert_ok:
        return {"eligible": True, "expired": None, "text": "Referee eligible"}
    past = [day for day in (until, ss, bg, cert) if day and day < today]
    if (status == "verified" or (status == "expired" and until)) and past:
        day = min(past)
        return {"eligible": False, "expired": day, "text": "Referee eligibility expired " + day}
    return empty
def usawp_coach_badge(m):
    return coach_eligibility(db(), m)["eligible"]
def _req_blob(q):
    return ((q["name"] or "") + " " + (q["keywords"] or "")).lower()
def _req_kind(q):
    blob = _req_blob(q)
    if "concussion" in blob: return "concussion"
    if "safesport" in blob: return "safesport"
    if "background" in blob: return "background"
    if "referee certification" in blob or "refereecert" in blob: return "referee"
    return "other"
def _is_usawp_req(q):
    """The USA Water Polo membership rule is tracked by the member's USAWP # and expiry, not a member_reqs date."""
    blob = ((q["name"] or "") + " " + (q["keywords"] or "")).lower()
    return ("water polo" in blob or "usawp" in blob) and "membership" in blob
def _req_label(q, kind):
    if kind == "safesport": return "SafeSport"
    if kind == "background": return "Background screening"
    if kind == "referee": return "Referee certification"
    return " ".join((q["name"] or "Requirement").split()) or "Requirement"
def _people_req_index(d):
    """Active rules and saved expiry dates for the people lists. Cached for this request."""
    try:
        cached = getattr(g, "_people_reqs", None)
        if cached and cached[0] is d: return cached[1]
    except RuntimeError:
        cached = None
    reqs = [q for q in d.execute("SELECT * FROM requirements WHERE active=1 ORDER BY id") if _req_kind(q) != "concussion"]
    # A rule tied only to sports that are switched off doesn't count. Rules tied to no sport apply club-wide.
    try:
        links = {}
        for rid, on in d.execute("""SELECT rp.requirement_id, COALESCE(p.active,0) FROM requirement_programs rp
                                    JOIN programs p ON p.id=rp.program_id"""):
            links.setdefault(rid, []).append(bool(on))
        reqs = [q for q in reqs if q["id"] not in links or any(links[q["id"]])]
    except sqlite3.Error:
        pass
    dates = {}
    for mid, rid, exp in d.execute("SELECT member_id, req_id, expires_on FROM member_reqs"):
        if exp: dates[(mid, rid)] = str(exp)[:10]
    payload = (reqs, dates)
    try: g._people_reqs = (d, payload)
    except RuntimeError: pass
    return payload
def _counts_on_list(kind, applies, view, member):
    """Which Rules rows count on each People page. Concussion is already dropped."""
    applies = (applies or "all").lower()
    if view == "members":
        if kind in ("background", "referee"): return False
        if kind == "safesport": return True
        return applies in ("all", "athlete")
    if view == "coaches":
        if kind == "referee": return False
        if kind in ("safesport", "background"): return True
        return applies == "coach"
    if view == "admins":
        if kind == "safesport": return True
        if kind == "background": return background_required(member)
        return False
    if view == "referees":
        return kind in ("safesport", "referee")
    return False
def list_status(d, member, view):
    """Earliest requirement for one People page. Tone, word, and the named date stay together."""
    view = view if view in ("members", "coaches", "admins", "referees") else "members"
    today = today_pt().isoformat()
    items = []
    def add(name, date, state, order):
        items.append({"name": name, "date": date or "", "state": state, "order": order})
    until = ""
    status = ""
    try:
        keys = member.keys()
        if "usawp_valid_until" in keys and member["usawp_valid_until"]: until = str(member["usawp_valid_until"])[:10]
        if "usawp_status" in keys: status = member["usawp_status"] or ""
        mid = member["id"]
    except (TypeError, KeyError, IndexError):
        return {"tone": "bad", "word": "Not cleared", "rest": "", "ok": False}
    tw = trial_window(member) if view == "members" else None
    if tw and tw["active"] and status != "verified":
        left = tw.get("days_left")
        state = "expiring" if left is not None and left <= EXPIRING_DAYS else "ok"
        add("Membership", tw["end"], state, 0)
    elif until and until < today:
        add("Membership", until, "expired", 0)
    elif until:
        left = days_left(until)
        add("Membership", until, "expiring" if left is not None and left <= EXPIRING_DAYS else "ok", 0)
    elif status != "verified":
        add("Membership", "", "missing", 0)
    reqs, dates = _people_req_index(d)
    order = 1
    for q in reqs:
        kind = _req_kind(q)
        if not _counts_on_list(kind, q["applies_to"], view, member): continue
        if not q["expires"]: continue
        if _is_usawp_req(q): continue
        date = dates.get((mid, q["id"]), "")
        if not date: state = "missing"
        elif date < today: state = "expired"
        else:
            left = days_left(date)
            state = "expiring" if left is not None and left <= EXPIRING_DAYS else "ok"
        add(_req_label(q, kind), date, state, order)
        order += 1
    blocking = [it for it in items if it["state"] in ("missing", "expired")]
    if blocking:
        missing = [it for it in blocking if it["state"] == "missing"]
        if missing:
            it = missing[0]
            return {"tone": "bad", "word": "Not cleared", "rest": " · %s missing" % it["name"], "ok": False}
        it = min((it for it in blocking if it["date"]), key=lambda it: (it["date"], it["order"]))
        return {"tone": "bad", "word": "Not cleared", "rest": " · %s expired %s" % (it["name"], fmt_long(it["date"])), "ok": False}
    dated = [it for it in items if it["date"]]
    if not dated:
        return {"tone": "ok", "word": "Cleared", "rest": "", "ok": True}
    it = min(dated, key=lambda it: (it["date"], it["order"]))
    tone = "warn" if it["state"] == "expiring" else "ok"
    word = "Expiring soon" if tone == "warn" else "Cleared"
    return {"tone": tone, "word": word, "rest": " · %s thru %s" % (it["name"], fmt_long(it["date"])), "ok": True}
def view_list_status(member, view):
    if not can_see_member_status(member): return {"tone": "ok", "word": "", "rest": "", "ok": True, "hidden": True}
    st = list_status(db(), member, view)
    try:
        if (member["vr_status"] or "") == "pending":
            return {"tone": "warn", "word": "Check pending", "rest": "", "ok": st.get("ok", False)}
    except (TypeError, KeyError, IndexError):
        pass
    return st
app.jinja_env.globals.update(list_row_status=view_list_status)
def coach_row_expiry(d, member):
    """Earliest membership, SafeSport, or background date for the Coaches list chip."""
    until = ""
    try:
        keys = member.keys()
        if "usawp_valid_until" in keys and member["usawp_valid_until"]:
            until = str(member["usawp_valid_until"])[:10]
        mid = member["id"]
    except (TypeError, KeyError, IndexError):
        return {"eligible": False, "date": ""}
    dates = screening_dates(d, mid)
    days = [day for day in (until, dates.get("safesport") or "", dates.get("background") or "") if day]
    date = min(days) if days else ""
    eligible = coach_eligibility(d, member)["eligible"]
    tone = "bad"
    if eligible:
        left = days_left(date) if date else None
        tone = "warn" if left is not None and left <= EXPIRING_DAYS else ""
    return {"eligible": eligible, "date": date, "tone": tone}
def credential_dates(m):
    """SafeSport, background, and referee certification expiries for the recheck form."""
    if not m: return {}
    try: mid = m["id"]
    except (TypeError, KeyError, IndexError): return {}
    return screening_dates(db(), mid)
def fmt_long(iso):
    """Nov 3, 2026."""
    if not iso: return ""
    try: d = dt.date.fromisoformat(str(iso)[:10])
    except ValueError: return ""
    return d.strftime("%b ") + str(d.day) + ", " + str(d.year)
def fmt_when(s):
    """Oct 23, 6:57 PM from a Pacific stamp."""
    if not s or "T" not in str(s): return ""
    day, clock = str(s).split("T", 1)
    try:
        d = dt.date.fromisoformat(day[:10])
        h, m = map(int, clock[:5].split(":"))
    except (ValueError, IndexError):
        return ""
    am = "AM" if h < 12 else "PM"
    h12 = (h - 1) % 12 + 1
    return d.strftime("%b ") + str(d.day) + ", %d:%02d %s" % (h12, m, am)
def date_dot(iso):
    """Green, amber, or red for an expiry date. Empty when there is no date."""
    if not iso: return ""
    left = days_left(str(iso)[:10])
    if left is None or left < 0: return "bad"
    if left <= EXPIRING_DAYS: return "warn"
    return "ok"
def _expiring_label(n):
    if n <= 0: return "Expiring soon today"
    if n == 1: return "Expiring soon in 1 day"
    return "Expiring soon in %d days" % n
def panel_status(member):
    """Headline for the expanded member row: a status, a dot, and one reason."""
    cl = clearance(db(), member)
    tw = trial_window(member)
    ex = expiry_notes(member, cl)
    status, until = "", ""
    try:
        status = (member["usawp_status"] or "") if member else ""
        if member and member["usawp_valid_until"]: until = str(member["usawp_valid_until"])[:10]
    except (TypeError, KeyError, IndexError):
        pass
    dl = days_left(until) if until else None
    if tw and tw["active"] and status != "verified" and not ex["membership"]:
        return {"label": trial_badge(tw), "dot": "warn", "reason": trial_badge(tw)}
    if tw and tw["expired"] and status != "verified":
        return {"label": "Expired", "dot": "bad", "reason": "Trial membership ended " + fmt_long(tw["end"])}
    if ex["membership"] or status == "expired":
        return {"label": "Expired", "dot": "bad", "reason": ("Membership expired " + fmt_long(until)) if until else "Membership expired"}
    if status != "verified":
        reason = "Membership not verified"
        return {"label": "Not verified", "dot": "bad", "reason": reason}
    if ex.get("safesport"):
        return {"label": "Expired", "dot": "bad", "reason": "SafeSport expired " + fmt_long(ex["safesport"])}
    if not cl["ok"]:
        reason = (cl.get("reasons") or ["Not cleared"])[0]
        if reason == "SafeSport training missing": reason = "SafeSport not on file"
        elif reason.startswith("Membership "): reason = "Membership not verified"
        return {"label": "Not cleared", "dot": "bad", "reason": reason}
    if dl is not None and dl <= EXPIRING_DAYS:
        return {"label": _expiring_label(dl), "dot": "warn", "reason": "Membership expires " + fmt_long(until)}
    ss = credential_dates(member).get("safesport") or ""
    left = days_left(ss) if ss else None
    if left is not None and left <= EXPIRING_DAYS:
        return {"label": _expiring_label(left), "dot": "warn", "reason": "SafeSport expires " + fmt_long(ss)}
    return {"label": "Cleared", "dot": "ok", "reason": ""}
def approval_count():
    m = me()
    if not m or not can_host_practice(m): return 0
    try: return db().execute("SELECT COUNT(*) FROM lineup_events WHERE status='pending'").fetchone()[0]
    except sqlite3.OperationalError: return 0
def on_coaching_list(member):
    try: mid = member["id"]
    except (TypeError, KeyError, IndexError): return False
    return db().execute("SELECT 1 FROM coaching_list WHERE member_id=?", (mid,)).fetchone() is not None
def verify_webhook_configured():
    """Automatic Sport:80 lookup is removed. Kept so older templates render; always False."""
    return False
app.jinja_env.globals.update(is_staff=is_staff, can_host_practice=can_host_practice, approval_count=approval_count, role_label=role_label, usawp_coach_badge=view_usawp_coach_badge, coach_eligibility=view_coach_eligibility, referee_eligibility=view_referee_eligibility, credential_dates=view_credential_dates, coach_row_expiry=view_coach_row_expiry, fmt_long=fmt_long, fmt_when=fmt_when, date_dot=date_dot, panel_status=view_panel_status, on_coaching_list=on_coaching_list, verify_webhook_configured=verify_webhook_configured)
def staff_required(f):
    @functools.wraps(f)
    def w(*a, **k):
        if not me(): return redirect(url_for("login", next=request.path))
        if not is_staff(): abort(403)
        return f(*a, **k)
    return w
# CSRF: per-session token on every POST form/fetch
def csrf_token():
    if "csrf" not in session: session["csrf"] = secrets.token_urlsafe(16)
    return session["csrf"]
@app.before_request
def _csrf():
    if request.method in ("POST", "DELETE") and not request.path.startswith(("/api/verify-requests/", "/api/practice-reminder/")):  # keyed APIs, no cookies
        t = request.form.get("csrf") or request.headers.get("X-CSRF")
        if not t or t != session.get("csrf"): abort(400, "Bad CSRF token, reload the page.")
def csrf_field(): return Markup('<input type=hidden name=csrf value="%s">' % csrf_token())
def admin_notices():
    if not (me() and me()["is_admin"]): return []
    d = db(); rows = d.execute("SELECT * FROM notices WHERE member_id=? AND seen=0 ORDER BY id DESC", (me()["id"],)).fetchall()
    d.execute("UPDATE notices SET seen=1 WHERE member_id=? AND seen=0", (me()["id"],)); d.commit(); return rows
def person_tags(member):
    import clubadmin
    try:
        clubadmin.ensure(db())
        return clubadmin.display_tags(db(), member, today_pt().isoformat())
    except Exception:
        return []
def pay_label(member):
    import clubadmin
    try:
        clubadmin.ensure(db())
        view = clubadmin.payment_view(db(), member["id"], today_pt().isoformat())
    except Exception:
        return ""
    return view["label"] + ((" · " + view["plan"]) if view.get("plan") else "")
app.jinja_env.globals.update(REACTIONS=REACTIONS, QUICK_REACTIONS=QUICK_REACTIONS, csrf_token=csrf_token, csrf_field=csrf_field, admin_notices=admin_notices, me=me, foundation_css=ui.FOUNDATION, person_tags=person_tags, pay_label=pay_label)
def start_session(mid):
    session.clear(); session.permanent = True; session["mid"] = mid; csrf_token()
def safe_return_path(raw):
    """A same-site path the login link may reopen. Anything else still lands on Home."""
    raw = (raw or "").strip()
    if "://" in raw or "\n" in raw or not raw.startswith("/") or len(raw) > 180:
        return ""
    if raw.startswith("/register?event="):
        return raw
    if re.fullmatch(r"/practices/\d+(/event\.ics)?", raw) or re.fullmatch(r"/lineup/\d+(\?rsvp=(going|interested))?", raw):
        return raw
    return ""
def auth_destination(mid):
    """Keep a registration or practice the visitor already opened. Every other sign-in opens the team Schedule."""
    nxt = safe_return_path(session.get("next") or "")
    start_session(mid)
    return nxt or "/practices"

_MACRO_AT = ui.BASE.find("{% macro")
_BODY_AT = ui.BASE.find("<body")
_BODY_END = ui.BASE.find(">", _BODY_AT) + 1
def nav_args():
    """View args + query args for the route tree. Sport pages also carry the sport's display name."""
    args = dict(request.view_args or {})
    for k, v in request.args.items():
        args.setdefault(k, v)
    if "slug" in args:
        try:
            row = db().execute("SELECT name FROM programs WHERE slug=?", (args["slug"],)).fetchone()
            if row: args["_sport_name"] = row["name"]
        except Exception:
            pass
    return args
@app.context_processor
def nav_context_processor():
    """2.0 navigation (Figma 60): one source for back href / back label / area / kind. Templates never compute back."""
    ep = request.endpoint or ""
    if not nav.entry(ep):
        return {"nav_kind": "", "nav_back_href": "", "nav_back_title": "", "nav_area": "", "nav_topbar": False}
    args = nav_args()
    kind = nav.kind(ep, args)
    href = nav.parent_url(ep, args, url_for) or ""
    back_title = nav.parent_title(ep, args)
    # Figma 63 · 6: Check-in opened from a practice goes back to that practice ("‹ Practice").
    if ep == "admin" and (request.args.get("from") or "") == "practice" and (request.args.get("ev") or "").startswith("p-"):
        pid = (request.args.get("ev") or "")[2:]
        if pid.isdigit(): href, back_title = "/practices/%s" % pid, "Practice"
    # Leave-by opened from the drive card on the map / week goes back there; from a practice, back to the practice.
    if ep == "leave_by_page" and (request.args.get("from") or "") in ("home", "week"):
        href, back_title = ("/home" if request.args.get("from") == "home" else "/practices"), "My week"
    # Polls go back to the chat they live in ("‹ #everyone", A5 · 12–17, Q-029); Edit poll goes back to its poll.
    if ep in ("poll_new", "poll_page", "chat_polls", "poll_edit"):
        ch = request.args.get("c") or ""
        pid = (request.view_args or {}).get("pid")
        if pid:
            row = db().execute("SELECT channel FROM polls WHERE id=?", (pid,)).fetchone()
            ch = row["channel"] if row else ch
        if ep == "poll_edit" and pid:
            href, back_title = "/polls/%d" % pid, "Poll"
        elif ch:
            href, back_title = "/chat?c=%s" % ch, _thread_title(db(), me(), ch)
    return {"nav_kind": kind, "nav_area": nav.area(ep, args), "nav_back_href": href,
            "nav_back_title": back_title, "nav_title": nav.title(ep, args),
            "nav_topbar": kind == "page" and bool(href)}
def _build_id():
    """Changes whenever page CSS/templates change. In-app navigation swaps only <main>, so a tab opened before a
    deploy would keep the old inline CSS; the client reloads fully when this differs."""
    import hashlib
    h = hashlib.sha1()
    for mod in (ui, flows2, components):
        try: h.update(open(mod.__file__, "rb").read())
        except OSError: pass
    h.update(ui.FOUNDATION.encode())
    return h.hexdigest()[:12]
BUILD_ID = _build_id()
app.jinja_env.globals.update(build_id=BUILD_ID)
_NAV_DOC = ("<!doctype html><html lang=en><head><meta charset=utf-8><meta name=grunions-build content=\"{{ build_id }}\"><title>Regulars</title></head>"
            + ui.BASE[_BODY_AT:_BODY_END] + ui.BASE[_MACRO_AT:])
_TABS_NAV = ui.TABS[:ui.TABS.find("<script>")]
APPEARANCES = ("system", "light", "dark")
def ui_theme():
    """Me › Settings › Appearance (09.17). The app paints dark unless the member picks Light or System."""
    try:
        m = me()
        v = (m["appearance"] if m and "appearance" in m.keys() else None) or "dark"
    except Exception:
        v = "dark"
    return v if v in APPEARANCES else "dark"

def page(body, tab="", **kw):
    """Full documents carry the shell. In-app navigation asks for the page only.
    Both are private and uncached so RSVP, chat, and profile data stay fresh."""
    partial = request.headers.get("X-Grunions-Nav") == "1"
    template = (_NAV_DOC + body + _TABS_NAV) if partial else (ui.BASE + body + ui.TABS)
    kw.setdefault("ui_theme", ui_theme())
    html = render_template_string(template, tab=tab, **kw)
    resp = Response(html, mimetype="text/html; charset=utf-8")
    resp.headers["Cache-Control"] = "private, no-store"
    return resp

# ---------- public: signup + login ----------
@app.route("/manifest.webmanifest")
def webmanifest():
    resp = Response(json.dumps({
        "name": "Regulars", "short_name": "Regulars", "start_url": "/", "scope": "/", "display": "standalone",
        "background_color": "#0B0B0C", "theme_color": "#0B0B0C",
        "icons": [
            {"src": "/static/icons/icon-192.png?v=120", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "/static/icons/icon-512.png?v=120", "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": "/static/icons/maskable-512.png?v=120", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }), mimetype="application/manifest+json")
    resp.headers["Cache-Control"] = "no-cache"
    return resp
@app.route("/")
def index(): return redirect("/practices" if me() else "/join")
@app.route("/discover")
def discover():
    """Explore › Discover (A10 Guest 58:1012 · 74:7107): Teams near you, Open to visitors, Open for registration.
    Chips filter to one of Teams · Events · Competitions (Q-026). One live club, so Teams lists this club."""
    import competitions as _cm
    d = db(); _cm.ensure(d); m = me(); today = today_pt()
    view = request.args.get("view") if request.args.get("view") in ("teams", "events", "competitions") else ""
    out = [components.top_bar("large", "Discover", eyebrow="EXPLORE"),
           components.filters([(k, l, "/discover?view=%s" % k if k != view else "/discover") for k, l in
                               (("teams", "Teams"), ("events", "Events"), ("competitions", "Competitions"))], view, label="Show")]
    if view in ("", "teams"):
        import clubadmin
        try: sport_names = [r["name"] for r in clubadmin.programs(d, active_only=True)]
        except Exception: sport_names = []
        city = (os.environ.get("CLUB_CITY") or "").strip()
        words = [sn.lower() for sn in dict.fromkeys(sport_names)]
        if words: words[0] = words[0][:1].upper() + words[0][1:]
        sub = " · ".join(words + ([city] if city else []))
        out += [components.section("Teams near you"), '<div class=cmp-list>%s</div>' % components.row(org_short(), sub, "/practices" if m else "/join")]
    if view in ("", "events"):
        rows = []
        p = d.execute("""SELECT p.*, (SELECT COUNT(*) FROM rsvps r WHERE r.practice_id=p.id AND r.going=1) AS n FROM practices p
            WHERE p.date>=? AND COALESCE(p.cancelled,0)=0 AND COALESCE(p.skipped,0)=0 ORDER BY p.date, p.start LIMIT 1""", (today.isoformat(),)).fetchone()
        if p:
            when = " · ".join(x for x in (_cm.weekday_short(p["date"]), fmt_clock(p["start"]) if p["start"] else "", p["location"] or "") if x)
            rows.append(components.event_row("/e/p-%d" % p["id"], (p["sport"] or "").upper(), "%s · %s" % (org_short(), p["title"] or "Practice"), when,
                                             count=p["n"], count_label="going", tone=components.event_tone(p["activity_type"] or "practice")))
        try:
            evs = d.execute("""SELECT e.*, (SELECT COUNT(*) FROM lineup_rsvps r WHERE r.event_id=e.id AND r.state='going') AS n FROM lineup_events e
                WHERE COALESCE(e.status,'published')='published' AND e.date>=? ORDER BY e.date LIMIT 2""", (today.isoformat(),)).fetchall()
        except sqlite3.OperationalError:
            evs = []
        for e in evs:
            when = " · ".join(x for x in (_cm.weekday_short(e["date"]), e["city"] or "") if x)
            rows.append(components.event_row("/e/e-%d" % e["id"], (e["sport"] or "").upper(), e["title"], when, count=e["n"], count_label="going",
                                             tone=components.event_tone(e["event_type"] or "lineup", False, components.row_color(e))))
        out += [components.section("Open to visitors"), '<div class=cmp-list>%s</div>' % "".join(str(r) for r in rows) if rows else
                components.empty("Nothing open yet", "Practices and events open to visitors show up here.")]
    if view in ("", "competitions"):
        rows = []
        for c in d.execute("SELECT * FROM competitions WHERE status='live' ORDER BY starts").fetchall():
            if not _cm.registration_open(d, c, today):
                continue
            sports = _cm.sports_of(d, c["id"])
            kick = " · ".join(x for x in ((sports[0]["name"].upper() if sports else ""), "LEAGUE" if c["kind"] == "league" else "TOURNAMENT") if x)
            meta = " · ".join(x for x in (_cm.span(c["starts"], c["ends"]), c["city"] or c["venue"], "until %s" % _cm.short(_cm.closes_on(d, c))) if x)
            rows.append(components.event_row("/competitions/%d" % c["id"], kick, c["name"], meta, count=len(_cm.teams(d, c["id"])), count_label="teams",
                                             tone=components.event_tone("game")))
        out += [components.section("Open for registration"), '<div class=cmp-list>%s</div>' % "".join(str(r) for r in rows) if rows else
                components.empty("Nothing open for registration", "Tournaments and leagues taking teams show up here.", "New competition" if m else "", "/competitions/new")]
    return page('<div class=cmp>%s</div>' % "".join(str(x) for x in out), tab="competitions")
@app.route("/inbox")
@login_required
def inbox():
    """Personal chat: your teams, then direct messages. Me and Everything share this list."""
    return page(personal_chat_html(db(), me()), tab="chat")
@app.route("/calendar")
@login_required
def calendar():
    """Me › Calendar (A6 · 1): one week at a time — Week strip, then each day you have something as a Section header
    with Event rows, then Your week. Availability (A6 · 2) stays at ?when=availability."""
    d = db()
    m = me()
    today = today_pt().isoformat()
    if (request.args.get("when") or "") == "availability":
        return page(me_week_html(d, m, request.args.get("sheet") == "away"), tab="me_screen")
    return page(me_calendar_html(d, m, request.args.get("week") or "", request.args.get("day") or ""), tab="calendar")
def _me_week_items(d, m, first, last):
    """What you're in this week (A6 · 1): practices you're Going to or coaching, Lineup events you're Going to or
    Interested in, games of competition teams you play on. (day, start, href, sport caps, title, meta, count, tone)."""
    items = []
    rows = d.execute("""SELECT p.id, p.date, p.start, p.title, p.sport, p.location, COALESCE(p.activity_type,'practice') AS kind,
        (SELECT r.going FROM rsvps r WHERE r.practice_id=p.id AND r.member_id=?) AS going,
        EXISTS(SELECT 1 FROM practice_coaches c WHERE c.practice_id=p.id AND c.member_id=?) AS coaching,
        (SELECT COUNT(*) FROM rsvps r WHERE r.practice_id=p.id AND r.going=1) AS n
        FROM practices p WHERE COALESCE(p.cancelled,0)=0 AND COALESCE(p.skipped,0)=0 AND p.date BETWEEN ? AND ?
        ORDER BY p.date, p.start""", (m["id"], m["id"], first, last)).fetchall()
    past = today_pt().isoformat()
    for row in rows:
        if not (row["going"] == 1 or row["coaching"]):
            continue
        k = (row["kind"] or "practice").lower()
        sport = (row["sport"] or (k if k != "practice" else "") or org_short()).upper()
        state = "Coaching" if row["coaching"] else ("Went" if str(row["date"]) < past else "Going")
        meta = " · ".join(x for x in (fmt_clock(row["start"]) if row["start"] else "", (row["location"] or "").strip(), state) if x)
        items.append((str(row["date"])[:10], row["start"] or "", "/practices/%d" % row["id"], sport,
                      (row["title"] or "%s %s" % (dt.date.fromisoformat(str(row["date"])[:10]).strftime("%A"), k)).strip(),
                      meta, row["n"], "coaching" if row["coaching"] else k))
    try:
        events = d.execute("""SELECT e.id, e.date, e.start, e.title, e.event_type, e.venue, e.city,
            (SELECT r.state FROM lineup_rsvps r WHERE r.event_id=e.id AND r.member_id=?) AS state,
            (SELECT COUNT(*) FROM lineup_rsvps r WHERE r.event_id=e.id AND r.state IN ('going','registered')) AS n
            FROM lineup_events e WHERE COALESCE(e.status,'published')='published' AND e.date BETWEEN ? AND ?
            ORDER BY e.date, e.start""", (m["id"], first, last)).fetchall()
    except sqlite3.OperationalError:
        events = []
    for e in events:
        if (e["state"] or "") not in ("going", "registered", "interested"):
            continue
        kind = (e["event_type"] or "lineup").lower()
        meta = " · ".join(x for x in (fmt_clock(e["start"]) if e["start"] else "", (e["venue"] or e["city"] or "").strip(),
                                      "Interested" if e["state"] == "interested" else "Going") if x)
        items.append((str(e["date"])[:10], e["start"] or "", "/lineup/%d" % e["id"], kind.upper() if kind != "lineup" else "LINEUP",
                      e["title"] or "Lineup", meta, e["n"], kind))
    try:
        import competitions as _cm
        _cm.ensure(d)
        for gm in d.execute("""SELECT g.*, c.name AS cname FROM competition_games g JOIN competitions c ON c.id=g.competition_id
                WHERE c.status='live' AND g.day BETWEEN ? AND ? AND EXISTS(SELECT 1 FROM competition_teams t WHERE t.id IN (g.home_id, g.away_id)
                AND (t.captain_id=? OR EXISTS(SELECT 1 FROM competition_players p WHERE p.team_id=t.id AND p.member_id=?)))""",
                (first, last, m["id"], m["id"])).fetchall():
            tn = _cm.team_names(d, gm["competition_id"])
            items.append((str(gm["day"])[:10], gm["start"] or "", "/competitions/%d/schedule" % gm["competition_id"], "GAME",
                          "%s vs. %s" % (tn.get(gm["home_id"], "TBD"), tn.get(gm["away_id"], "TBD")),
                          " · ".join(x for x in (fmt_clock(gm["start"]) if gm["start"] else "", gm["cname"]) if x), None, "game"))
    except sqlite3.OperationalError:
        pass
    items.sort(key=lambda item: (item[0], item[1]))
    return items
def your_week_line(d, m):
    """Your week in one line (A6 · 1 row, A6 · 6 Settings): the days you usually come, "evenings" when every window
    starts at 5 PM or later; the next away dates under it."""
    wins = flows2.windows(d, m["id"])
    days = [flows2.DAYS[i] for i in sorted({w["weekday"] for w in wins})] or [x for x in (m["avail_days"] or "").split(",") if x]
    title = " · ".join(days)
    if title and wins and all(flows2._hm(w["start"]) >= 17 * 60 for w in wins):
        title += " evenings"
    aways = flows2.away(d, m["id"], today_pt().isoformat())
    away = ""
    if aways:
        s0, e0 = dt.date.fromisoformat(aways[0]["start_date"]), dt.date.fromisoformat(aways[0]["end_date"])
        away = "Away " + (s0.strftime("%b %-d") if s0 == e0 else "%s – %s" % (s0.strftime("%b %-d"), e0.strftime("%b %-d") if e0.month != s0.month else e0.strftime("%-d")))
    return title, away
def _range_text(a, b):
    """Dec 18 – 23 · Dec 20 – Jan 2 · Dec 18 (one day)."""
    s0, e0 = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
    if s0 == e0:
        return s0.strftime("%b %-d")
    return "%s – %s" % (s0.strftime("%b %-d"), e0.strftime("%-d") if (e0.month, e0.year) == (s0.month, s0.year) else e0.strftime("%b %-d"))
def me_week_html(d, m, open_away=False):
    """Me › Your week (A6 · 2, Figma 81:9618): ‹ Calendar; Days you usually come (Chips, save as you tap); Mark me
    Going on my days (Option row · Checkbox, auto_rsvp); Away (Section header + Add) with a List row per away
    range. Add or a row opens Away dates (A6 · 3, 81:9619): a Sheet with the range calendar, Cancel · Save."""
    picked = [x for x in (m["avail_days"] or "").split(",") if x]
    keys = m.keys() if hasattr(m, "keys") else []
    auto = bool(m["auto_rsvp"]) if "auto_rsvp" in keys else False
    tok = str(csrf_field())
    days = ('<form method=post action=/availability/days class=mwdays>%s%s</form>' % (
        tok, components.chip_picks("day", [(x, x) for x in flows2.DAYS], picked, attrs='onchange="this.form.requestSubmit()"')))
    going = ('<form method=post action=/availability/auto class=mwauto>%s<input type=hidden name=back value="/calendar?when=availability">%s</form>' % (
        tok, components.choice("auto_rsvp", "1", "Mark me Going on my days", "You can still Pass on any practice", checked=auto,
                               type="checkbox", attrs='onchange="this.form.requestSubmit()"')))
    rows = ""
    for a in flows2.away(d, m["id"], today_pt().isoformat()):
        note = (a["note"] or "").strip()
        rows += str(components.row(_range_text(a["start_date"], a["end_date"]), (note + " · no reminders") if note else "No reminders", "#",
                                   chevron="always", extra='data-away="%d" data-start="%s" data-end="%s"' % (a["id"], a["start_date"], a["end_date"])))
    body = ('<div class=mwsheet>%s<p class=mwnote id=awayNote>Tap the first day, then the last.</p></div>' %
            components.calendar_range("start_date", "end_date", "", "", today_pt().isoformat(), "awayNote"))
    # Editing a range, Remove takes the secondary place and Cancel moves to ✕ (D-056, was Q-032).
    foot = components.sheet_footer("Save", value="save", swap=components.button(
        "Remove", "secondary", attrs="name=action value=delete formnovalidate data-away-remove hidden"))
    sheet = str(components.sheet("awaySheet", "Away dates", Markup(body), Markup(foot),
                                 eyebrow="Away dates", form_action="/availability/away",
                                 hidden=Markup(tok + "<input type=hidden name=id value=''>"), form_id="awayForm"))
    script = ("""<script>(function(){var dlg=document.getElementById("awaySheet");if(!dlg)return;var f=dlg.querySelector("form"),
 box=f.querySelector(".rg-calpick"),h=f.querySelector(".rg-shtitles h2"),eye=f.querySelector(".rg-shtitles p"),
 M=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
function txt(a,b){var x=a.split("-"),y=b.split("-");if(a===b)return M[+x[1]-1]+" "+(+x[2]);
 return M[+x[1]-1]+" "+(+x[2])+" – "+(x[1]===y[1]&&x[0]===y[0]?(+y[2]):M[+y[1]-1]+" "+(+y[2]));}
function title(){var ins=box.querySelectorAll("input[type=hidden]"),a=ins[0].value,b=ins[1].value;
 h.textContent=a?txt(a,b||a):"Away dates";if(eye)eye.hidden=!a;f.querySelector(".rg-shacts .primary").disabled=!a;}
box.addEventListener("calchange",title);
function open(id,a,b){f.elements.id.value=id||"";f.querySelector("[data-away-remove]").hidden=!id;
 f.querySelector(".rg-shacts .secondary:not([data-away-remove])").hidden=!!id;var ins=box.querySelectorAll("input[type=hidden]");ins[0].value=a||"";ins[1].value=b||"";
 box.dataset.start=a||"";box.removeAttribute("data-ready");var g=box.cloneNode(true);box.replaceWith(g);box=g;box.addEventListener("calchange",title);
 if(window.grunionsCal)grunionsCal();title();if(window.grunionsOpenSheet)grunionsOpenSheet(dlg);else dlg.showModal();}
document.addEventListener("click",function(e){var r=e.target.closest("[data-away]");if(r){e.preventDefault();open(r.dataset.away,r.dataset.start,r.dataset.end);return}
 if(e.target.closest("[data-away-add]")){e.preventDefault();open("","","")}});
if(%s)open("","","");})();</script>""" % ("true" if open_away else "false"))
    return ('%s<div class="rg-screen rg-mweek">%s%s%s%s<div class=mwaway>%s</div></div>%s%s%s' % (
        components.top_bar("compact", "Calendar", back_href="/calendar", back_label="Calendar"),
        components.section("Days you usually come"), days, going,
        components.section_count("Away", action_label="Add", action_attrs="data-away-add"), rows,
        sheet, components.CALENDAR_JS, script))
def me_calendar_html(d, m, week="", day=""):
    """Me › Calendar (A6 · 1, Figma 81:9617)."""
    today = today_pt()
    try:
        anchor = dt.date.fromisoformat(week) if week else today
    except ValueError:
        anchor = today
    first = anchor - dt.timedelta(days=anchor.weekday())
    last = first + dt.timedelta(days=6)
    try:
        chosen = dt.date.fromisoformat(day) if day else None  # Today is an outline; a day is Selected once tapped
    except ValueError:
        chosen = None
    items = _me_week_items(d, m, first.isoformat(), last.isoformat())
    by_day = {}
    for it in items:
        by_day.setdefault(it[0], []).append(it)
    def wk(dd):
        return "/calendar?week=%s" % dd.isoformat()
    strip_days = []
    for i in range(7):
        dd = first + dt.timedelta(days=i)
        state = "selected" if dd == chosen else ("today" if dd == today else "")
        strip_days.append((dd.strftime("%a").upper(), str(dd.day), "%s&day=%s#d%s" % (wk(first), dd.isoformat(), dd.isoformat()),
                           "sun" if dd.isoformat() in by_day else "", state))
    out = [components.week_strip(strip_days, wk(first - dt.timedelta(days=7)), wk(first + dt.timedelta(days=7)), "This week")]
    if not by_day:
        out.append(components.empty("Nothing scheduled this week", "Coaches add practices from Manage. You can suggest an event for the Lineup."))
    for key in sorted(by_day):
        dd = dt.date.fromisoformat(key)
        rows = "".join(str(components.event_row(href, sport, title, meta, n, "Went" if key < today.isoformat() else "going", components.event_tone(kind)))
                       for _d, _s, href, sport, title, meta, n, kind in by_day[key])
        out.append(Markup('<section class=rg-calday id=d%s>%s<div class=rg-calrows>%s</div></section>' % (
            key, components.section(dd.strftime("%a, %b %-d")), rows)))
    title, away = your_week_line(d, m)
    out.append(Markup('<section class=rg-calday>%s%s</section>' % (
        components.section("Your week", "Edit", "/calendar?when=availability"),
        components.row(title or "Set the days you can usually play", away, "/calendar?when=availability", chevron="always"))))
    script = ('<script>(function(){var s=document.querySelector(".rg-weekstrip");if(!s)return;var x0=null,y0=0;'
              's.addEventListener("touchstart",function(e){x0=e.touches[0].clientX;y0=e.touches[0].clientY},{passive:true});'
              's.addEventListener("touchend",function(e){if(x0===null)return;var dx=e.changedTouches[0].clientX-x0,dy=e.changedTouches[0].clientY-y0;x0=null;'
              'if(Math.abs(dx)>48&&Math.abs(dx)>Math.abs(dy)*1.5)location.href=s.getAttribute(dx<0?"data-next":"data-prev");});})();</script>')
    return '<div class="rg-screen rg-mecal">%s</div>%s' % ("".join(str(x) for x in out), script)
def org_short():
    return (org_name() or "Team").split()[0]
app.jinja_env.globals.update(org_short=org_short)
@app.route("/find")
@login_required
def find_team():
    """Find or join opens Everything. The live push sends this to Map with the button off."""
    return redirect("/discover" if SHOW_FIND_TEAM else "/home")

# ---------- Competitions (Figma App A11 · Competitions; D-013) ----------
# Organizer: My competitions → setup (5 steps) → workspace. Everyone else: the public page, Join, schedule, standings.
# Screens draw their own top bar (nav kind "screen"); the Competition place adds the crest + Schedule · Standings · About.
import competitions as cmpn


def _cmp_db():
    d = db(); cmpn.ensure(d); return d


def _cmp_or_404(cid):
    c = cmpn.get(_cmp_db(), cid)
    if not c or (c["status"] == "draft" and not _cmp_is_organizer(c)):
        abort(404)
    return c


def _cmp_is_organizer(c, m=None):
    m = m if m is not None else me()
    return bool(m and c and c["created_by"] == m["id"])


def _cmp_page(body, tab="competitions", **kw):
    return page('<div class=cmp>%s</div>' % body, tab=tab, **kw)


def _cmp_list(rows):
    return '<div class=cmp-list>%s</div>' % "".join(str(r) for r in rows)


def _cmp_host_line(d, c):
    """HOSTED BY: the organization, or the organizer's club · the organizer."""
    who = d.execute("SELECT first, last FROM members WHERE id=?", (c["created_by"],)).fetchone() if c["created_by"] else None
    name = ("%s %s" % (who["first"] or "", who["last"] or "")).strip() if who else ""
    if c["host_mode"] == "org" and c["host_org"]:
        return c["host_org"]
    return " · ".join(x for x in (org_short(), name) if x)


def _cmp_sports_caps(d, c):
    return " · ".join(s["name"].upper() for s in cmpn.sports_of(d, c["id"])) or ("LEAGUE" if c["kind"] == "league" else "TOURNAMENT")


def _cmp_game_row(d, c, g, names, href=""):
    div = d.execute("SELECT name, sport FROM competition_divisions WHERE id=?", (g["division_id"],)).fetchone() if g["division_id"] else None
    sport = dict(cmpn.SPORTS).get(div["sport"], "") if div else ""
    kicker = " · ".join(x for x in (sport.upper(), (div["name"] or "").upper() if div else "") if x)
    title = "%s vs. %s" % (names.get(g["home_id"], "TBD"), names.get(g["away_id"], "TBD"))
    meta = " · ".join(x for x in (g["pool"], cmpn.clock(g["start"])) if x)
    if g["day"] and g["day"] != c["starts"] and not g["pool"]:
        meta = " · ".join(x for x in (cmpn.weekday_short(g["day"]), cmpn.clock(g["start"])) if x)
    score = ("%d–%d" % (g["home_score"], g["away_score"])) if g["final"] and g["home_score"] is not None else None
    return components.event_row(href, kicker, title, meta, count=score, count_label="final", tone=components.event_tone("game"))


def _cmp_status_word(d, c):
    if c["status"] == "draft":
        return "Draft"
    if cmpn.day(c["ends"]) and cmpn.day(c["ends"]) < today_pt():
        return "Over"
    return "Live"


@app.route("/competitions")
@login_required
def competitions_home():
    """My competitions (A11 70:2 · 71:788 · 71:1600): Hosting, then Playing. Anyone signed in can organize (01 Roles)."""
    d = _cmp_db(); m = me(); today = today_pt()
    out = [components.top_bar("large", "Competitions", eyebrow="ME", action_href="/competitions/new", action_label="New competition")]
    hosted = cmpn.hosting(d, m["id"])
    if hosted:
        rows = []
        for c in hosted:
            if c["status"] == "draft":
                rows.append(components.row(c["name"] or "New competition", "Draft · setup %d of 5" % max(1, min(5, c["step"])),
                                           "/competitions/%d/setup/%s" % (c["id"], cmpn.STEPS[max(1, min(5, c["step"])) - 1])))
                continue
            n = len(cmpn.teams(d, c["id"]))
            if c["host_mode"] == "org" and c["host_org"]:
                sub = "Hosted by %s · %s" % (c["host_org"], _cmp_status_word(d, c))
            else:
                sub = " · ".join(x for x in (cmpn.span(c["starts"], c["ends"]), c["city"] or c["venue"], _cmp_status_word(d, c)) if x)
            rows.append(components.row(c["name"], sub, "/competitions/%d" % c["id"], trail="%d team%s" % (n, "" if n == 1 else "s")))
        out += [components.section("Hosting"), _cmp_list(rows)]
    play = []
    for c in cmpn.playing(d, m["id"]):
        nxt = d.execute("""SELECT day FROM competition_games WHERE competition_id=? AND (home_id=? OR away_id=?) AND final=0 AND day>=?
            ORDER BY day, start LIMIT 1""", (c["id"], c["team_id"], c["team_id"], today.isoformat())).fetchone()
        when = (nxt["day"] if nxt else c["starts"])
        play.append(components.row(c["name"], "%s · registered · %s" % (c["team_name"], cmpn.weekday_short(when)), "/competitions/%d" % c["id"]))
    for c in cmpn.open_to_join(d, m["id"], today):
        play.append(components.row(c["name"], "Registration open until %s" % cmpn.short(cmpn.closes_on(d, c)),
                                   "/competitions/%d" % c["id"], trail="Join"))
    if play:
        out += [components.section("Playing"), _cmp_list(play)]
    if not hosted and not play:
        out.append(components.empty("No competitions yet", "Tournaments and leagues you organize or play in show up here.",
                                    "New competition", "/competitions/new", "ticket"))
    return _cmp_page("".join(str(x) for x in out))


def _cmp_task(c, step, body, error_body=""):
    """Setup screens: Top bar Task (✕ · New competition · Save), content, one primary Next."""
    title = "New competition" if c is None or c["status"] == "draft" else "Edit competition"
    save = components.button("Save", "primary", name="go", value="save", attrs="form=cmpForm")
    bar = components.top_bar("task", title, back_href="/competitions", action_html=save)
    return _cmp_page(str(bar) + error_body + body)


def _cmp_basics_form(c, form, errs):
    v = lambda k, dflt="": (form.get(k) if form is not None and k in form else (c[k] if c is not None else dflt)) or ""
    kind, host = v("kind", "tournament") or "tournament", v("host_mode", "self") or "self"
    parts = [
        components.text_field("name", "Name", v("name"), placeholder="Harbor Regulars Invitational", error="name" in errs,
                              helper=errs.get("name", ""), attrs="maxlength=120 autocomplete=off"),
        components.seg_choice("kind", [("tournament", "Tournament"), ("league", "League")], kind),
        '<div class=cmp-list>%s%s</div>' % (
            components.choice("host_mode", "self", "Host it myself", "You manage it", host == "self", attrs="data-cmp-host"),
            components.choice("host_mode", "org", "An organization hosts it", "Name the club; you still manage it", host == "org", attrs="data-cmp-host")),
        '<div class=cmp-org%s>%s</div>' % ("" if host == "org" else " hidden", components.text_field("host_org", "Organization", v("host_org"), placeholder="Bay Club Water Polo")),
        components.text_field("venue", "Venue", v("venue"), placeholder="Pool or address", helper="Verified address" if v("venue") else "",
                              attrs='data-places data-place-name=venue_place autocomplete=off'),
        '<div class=cmp-two>%s%s</div>' % (
            components.text_field("starts", "Starts", v("starts"), type="date", error="starts" in errs, helper=errs.get("starts", ""), trail_icon="chevron_down"),
            components.text_field("ends", "Ends", v("ends"), type="date", error="ends" in errs, helper=errs.get("ends", ""), trail_icon="chevron_down")),
        components.button(cmpn.STEP_NEXT["basics"], "primary full", name="go", value="next"),
    ]
    return ('<form method=post id=cmpForm class=cmp-form>%s%s</form>'
            '<script>document.querySelectorAll("[data-cmp-host]").forEach(function(r){r.addEventListener("change",function(){'
            'document.querySelector(".cmp-org").hidden=r.value!=="org"||!r.checked})})</script>') % (csrf_field(), "".join(str(p) for p in parts))


def _cmp_errors_callout(errs):
    if not errs:
        return ""
    title = "Add a name and dates" if ("name" in errs or "starts" in errs) else "Check the dates"
    return str(components.notice(title, "Fix the fields below to continue.", tone="critical", icon_name="calendar", dismiss=False))


@app.route("/competitions/new", methods=["GET", "POST"])
@login_required
def competition_new():
    """Setup · 1 basics (70:399) for a new competition; the draft is created on Next or Save."""
    d = _cmp_db()
    if request.method == "POST":
        errs = cmpn.basics_errors(request.form)
        if errs and request.form.get("go") != "save":
            return _cmp_task(None, "basics", _cmp_basics_form(None, request.form, errs), _cmp_errors_callout(errs))
        if errs and not (request.form.get("name") or "").strip():
            return _cmp_task(None, "basics", _cmp_basics_form(None, request.form, {"name": "Give it a name"}), _cmp_errors_callout({"name": 1}))
        cid = cmpn.create(d, me()["id"], request.form, now_pt().isoformat(timespec="seconds"))
        if request.form.get("go") == "save":
            return redirect("/competitions")
        d.execute("UPDATE competitions SET step=MAX(step,2) WHERE id=?", (cid,)); d.commit()
        return redirect("/competitions/%d/setup/sports" % cid)
    return _cmp_task(None, "basics", _cmp_basics_form(None, None, {}))


def _cmp_organizer_or_403(cid):
    c = _cmp_or_404(cid)
    if not _cmp_is_organizer(c):
        abort(403)
    return c


@app.route("/competitions/<int:cid>/setup/<step>", methods=["GET", "POST"])
@login_required
def competition_setup(cid, step):
    """Setup steps 1–5 (70:399 · 70:867 · 70:1116 · 70:1351 · 70:1607 / 70:1841)."""
    d = _cmp_db(); c = _cmp_organizer_or_403(cid)
    if step not in cmpn.STEPS:
        abort(404)
    n = cmpn.STEPS.index(step) + 1
    f = request.form
    if request.method == "POST":
        go = f.get("go") or "next"
        if step == "basics":
            errs = cmpn.basics_errors(f)
            if errs and go != "save":
                return _cmp_task(c, step, _cmp_basics_form(c, f, errs), _cmp_errors_callout(errs))
            cmpn.save_basics(d, cid, f)
        elif step == "sports":
            if go in ("sports", "next", "save") and f.get("sports_form"):
                cmpn.set_sports(d, cid, f.getlist("sport"))
            if go == "division":
                _cmp_save_division(d, c, f)
            if go == "sports":
                return redirect("/competitions/%d/setup/sports" % cid)
            if go == "division":
                return redirect("/competitions/%d/setup/sports" % cid)
        elif step == "format":
            cmpn.save_format(d, cid, f)
        elif step == "registration":
            if go in ("window", "addon"):
                _cmp_save_price_row(d, c, f, go)
                return redirect("/competitions/%d/setup/registration" % cid)
            cmpn.save_registration(d, cid, f)
        elif step == "review" and go == "publish":
            rows, problems = cmpn.review(d, cmpn.get(d, cid))
            if problems:
                return redirect("/competitions/%d/setup/review" % cid)
            d.execute("UPDATE competitions SET status='live', step=5, published_at=? WHERE id=?", (now_pt().isoformat(timespec="seconds"), cid)); d.commit()
            return redirect("/competitions/%d" % cid)
        if go == "save":  # Save keeps the draft at the step you're on ("Draft · setup 3 of 5")
            d.execute("UPDATE competitions SET step=MAX(step,?) WHERE id=?", (n, cid)); d.commit()
            return redirect("/competitions")
        nxt = cmpn.STEPS[min(n, 4)]
        d.execute("UPDATE competitions SET step=MAX(step,?) WHERE id=?", (min(n + 1, 5), cid)); d.commit()
        return redirect("/competitions/%d/setup/%s" % (cid, nxt))
    c = cmpn.get(d, cid)
    if step == "basics":
        return _cmp_task(c, step, _cmp_basics_form(c, None, {}))
    if step == "sports":
        return _cmp_task(c, step, _cmp_sports_body(d, c))
    if step == "format":
        return _cmp_task(c, step, _cmp_format_body(d, c))
    if step == "registration":
        return _cmp_task(c, step, _cmp_registration_body(d, c))
    return _cmp_task(c, step, _cmp_review_body(d, c))


def _cmp_save_division(d, c, f):
    try: spots = max(0, min(64, int(f.get("spots") or 0)))
    except ValueError: spots = 4
    name = (f.get("name") or "").strip()[:60]
    did = f.get("division_id")
    if did and f.get("remove"):
        if not d.execute("SELECT 1 FROM competition_teams WHERE division_id=?", (did,)).fetchone():
            d.execute("DELETE FROM competition_divisions WHERE id=? AND competition_id=?", (did, c["id"]))
    elif did and name:
        d.execute("UPDATE competition_divisions SET name=?, spots=? WHERE id=? AND competition_id=?", (name, spots, did, c["id"]))
    elif name and f.get("sport") in dict(cmpn.SPORTS):
        d.execute("INSERT INTO competition_divisions(competition_id, sport, name, spots) VALUES(?,?,?,?)", (c["id"], f.get("sport"), name, spots))
    d.commit()


def _cmp_save_price_row(d, c, f, kind):
    rid, name = f.get("row_id"), (f.get("name") or "").strip()[:60]
    fee = cmpn.cents(f.get("fee")) or 0
    table = "competition_windows" if kind == "window" else "competition_addons"
    if rid and f.get("remove"):
        d.execute("DELETE FROM %s WHERE id=? AND competition_id=?" % table, (rid, c["id"]))
    elif kind == "window" and name:
        until = (f.get("until") or "")[:10]
        if rid: d.execute("UPDATE competition_windows SET name=?, until=?, fee_cents=? WHERE id=? AND competition_id=?", (name, until, fee, rid, c["id"]))
        else: d.execute("INSERT INTO competition_windows(competition_id, name, until, fee_cents) VALUES(?,?,?,?)", (c["id"], name, until, fee))
    elif name:
        if rid: d.execute("UPDATE competition_addons SET name=?, fee_cents=? WHERE id=? AND competition_id=?", (name, fee, rid, c["id"]))
        else: d.execute("INSERT INTO competition_addons(competition_id, name, fee_cents) VALUES(?,?,?)", (c["id"], name, fee))
    d.commit()


def _cmp_sheet_form(dialog_id, title, cid, step, go, fields, hidden="", primary="Save", remove=False):
    hid = csrf_field() + Markup('<input type=hidden name=go value="%s">' % escape(go)) + Markup(hidden)
    foot = components.sheet_footer(primary, value="1", name="ok")
    if remove:
        foot = Markup(str(foot) + str(components.button("Remove", "ghost", name="remove", value="1")))
    return components.sheet(dialog_id, title, "".join(str(x) for x in fields), foot,
                            form_action="/competitions/%d/setup/%s" % (cid, step), hidden=hid)


def _cmp_sports_body(d, c):
    picked = [s["sport"] for s in cmpn.sports_of(d, c["id"])]
    out = ['<form method=post id=cmpForm class=cmp-form>%s<input type=hidden name=sports_form value=1>%s' % (
        csrf_field(), components.chip_picks("sport", list(cmpn.SPORTS), picked, attrs='onchange="this.form.go.value=\'sports\';this.form.requestSubmit()"'))]
    sheets = []
    for s in cmpn.sports_of(d, c["id"]):
        if s["sport"] == "swimming":
            out.append(str(components.section("Swimming")))
            base = "/competitions/%d/setup/swimming" % c["id"]
            out.append(_cmp_list([components.row("Events", cmpn.swim_events_line(s), base),
                                  components.row("Genders", " · ".join(cmpn.picks(s, "genders")) or "None selected", base),
                                  components.row("Relays", cmpn.swim_relays_line(s), base)]))
            continue
        did = "cmpDiv-%s" % s["sport"]
        out.append(str(components.section_count(s["name"], action_label="Add division", action_attrs='data-open-dialog="%s"' % did)))
        rows = []
        for v in cmpn.divisions(d, c["id"], s["sport"]):
            eid = "cmpDivEdit-%d" % v["id"]
            rows.append(components.row(v["name"], cmpn.division_line(c, v), extra=' data-open-dialog="%s"' % eid))
            sheets.append(_cmp_sheet_form(eid, v["name"], c["id"], "sports", "division", [
                components.text_field("name", "Name", v["name"], attrs="required maxlength=60"),
                components.text_field("spots", "Teams", str(v["spots"]), type="number", attrs="min=0 max=64 inputmode=numeric")],
                hidden='<input type=hidden name=division_id value="%d">' % v["id"], remove=True))
        out.append(_cmp_list(rows))
        sheets.append(_cmp_sheet_form(did, "Add division", c["id"], "sports", "division", [
            components.text_field("name", "Name", "", placeholder="Women’s", attrs="required maxlength=60 autofocus"),
            components.text_field("spots", "Teams", "4", type="number", attrs="min=0 max=64 inputmode=numeric")],
            hidden='<input type=hidden name=sport value="%s">' % escape(s["sport"]), primary="Add division"))
    out.append('<input type=hidden name=go value=next>')
    out.append(str(components.button(cmpn.STEP_NEXT["sports"], "primary full", attrs='onclick="this.form.go.value=\'next\'"')))
    out.append('</form>')
    return "".join(out) + "".join(str(x) for x in sheets)


@app.route("/competitions/<int:cid>/setup/swimming", methods=["GET", "POST"])
@login_required
def competition_swimming(cid):
    """Setup · 2 sports › Swimming events (111:84007): 1 Events · 2 Genders · 3 Relays, then Done (D-031)."""
    d = _cmp_db(); c = _cmp_organizer_or_403(cid)
    row = cmpn.sport_row(d, cid, "swimming")
    if not row:
        return redirect("/competitions/%d/setup/sports" % cid)
    if request.method == "POST":
        cmpn.save_swimming(d, cid, request.form.getlist("event"), request.form.getlist("gender"), request.form.getlist("relay"))
        return redirect("/competitions/%d/setup/sports" % cid)
    ev, gd, rl = cmpn.picks(row, "events"), cmpn.picks(row, "genders"), cmpn.picks(row, "relays")
    def group(n, title, name, items, sel):
        act = 'data-cmp-all="%s"' % name
        return '%s%s' % (components.section_count("%d · %s" % (n, title), action_label="Select all", action_attrs=act),
                         components.chip_picks(name, [(x, x) for x in items], sel, attrs="data-cmp-count"))
    body = ('<form method=post class=cmp-form>%s%s%s%s%s</form>' % (
        csrf_field(), group(1, "Events", "event", cmpn.SWIM_EVENTS, ev), group(2, "Genders", "gender", cmpn.SWIM_GENDERS, gd),
        group(3, "Relays", "relay", cmpn.SWIM_RELAYS, rl),
        components.button("Done · %d events, %d relays" % (len(ev), len(rl)), "primary full", attrs="data-cmp-done")))
    script = ('<script>(function(){var f=document.currentScript.previousElementSibling;function n(k){return f.querySelectorAll("input[name="+k+"]:checked").length}'
              'function upd(){f.querySelector("[data-cmp-done] span").textContent="Done · "+n("event")+" events, "+n("relay")+" relays"}'
              'f.addEventListener("change",upd);f.querySelectorAll("[data-cmp-all]").forEach(function(b){b.addEventListener("click",function(){'
              'f.querySelectorAll("input[name="+b.getAttribute("data-cmp-all")+"]").forEach(function(i){i.checked=true});upd()})})})()</script>')
    bar = components.top_bar("compact", "Swimming events", back_href="/competitions/%d/setup/sports" % cid, back_label="Sports")
    return _cmp_page(str(bar) + body + script)


def _cmp_format_body(d, c):
    label, _ = cmpn.game_length(c)
    custom = c["scoring"] == "custom"
    pts = '<div class="cmp-two cmp-pts"%s>%s%s%s</div>' % ("" if custom else " hidden",
        components.text_field("win_pts", "Win", str(c["win_pts"]), type="number", attrs="min=0 max=10 inputmode=numeric"),
        components.text_field("tie_pts", "Tie", str(c["tie_pts"]), type="number", attrs="min=0 max=10 inputmode=numeric"),
        components.text_field("loss_pts", "Loss", str(c["loss_pts"]), type="number", attrs="min=0 max=10 inputmode=numeric"))
    parts = [
        components.seg_choice("format", list(cmpn.FORMATS), c["format"]),
        '<div class=cmp-two>%s%s</div>' % (
            components.select_field("game_length", "Game length", [(k, l) for k, l, _m in cmpn.GAME_LENGTHS], c["game_length"]),
            components.select_field("break_min", "Break", list(cmpn.BREAKS), c["break_min"])),
        components.section("Scoring"),
        '<div class=cmp-list>%s%s</div>' % (
            components.choice("scoring", "simple", "Simple: win 3 · tie 1 · loss 0", "Ties broken by goal difference", not custom, attrs="data-cmp-score"),
            components.choice("scoring", "custom", "Custom points", "", custom, attrs="data-cmp-score")),
        pts,
        components.button(cmpn.STEP_NEXT["format"], "primary full", name="go", value="next"),
    ]
    return ('<form method=post id=cmpForm class=cmp-form>%s%s</form><script>document.querySelectorAll("[data-cmp-score]").forEach(function(r){'
            'r.addEventListener("change",function(){document.querySelector(".cmp-pts").hidden=!(r.value==="custom"&&r.checked)})})</script>') % (
        csrf_field(), "".join(str(p) for p in parts))


def _cmp_registration_body(d, c):
    sheets, wrows, arows = [], [], []
    for w in cmpn.windows(d, c["id"]):
        sid = "cmpWin-%d" % w["id"]
        wrows.append(components.row(w["name"], "Until %s · %s" % (cmpn.short(w["until"]), cmpn.money(w["fee_cents"])) if w["until"] else cmpn.money(w["fee_cents"]),
                                    extra=' data-open-dialog="%s"' % sid))
        sheets.append(_cmp_sheet_form(sid, w["name"], c["id"], "registration", "window", [
            components.text_field("name", "Name", w["name"], attrs="required maxlength=60"),
            components.text_field("until", "Until", w["until"], type="date", trail_icon="chevron_down"),
            components.text_field("fee", "Fee", cmpn.money(w["fee_cents"]), attrs="inputmode=decimal")],
            hidden='<input type=hidden name=row_id value="%d">' % w["id"], remove=True))
    for a in cmpn.addons(d, c["id"]):
        sid = "cmpAdd-%d" % a["id"]
        arows.append(components.row(a["name"], "%s per person" % cmpn.money(a["fee_cents"]), extra=' data-open-dialog="%s"' % sid))
        sheets.append(_cmp_sheet_form(sid, a["name"], c["id"], "registration", "addon", [
            components.text_field("name", "Name", a["name"], attrs="required maxlength=60"),
            components.text_field("fee", "Fee per person", cmpn.money(a["fee_cents"]), attrs="inputmode=decimal")],
            hidden='<input type=hidden name=row_id value="%d">' % a["id"], remove=True))
    sheets.append(_cmp_sheet_form("cmpWinNew", "Add window", c["id"], "registration", "window", [
        components.text_field("name", "Name", "", placeholder="Early", attrs="required maxlength=60 autofocus"),
        components.text_field("until", "Until", "", type="date", trail_icon="chevron_down"),
        components.text_field("fee", "Fee", "", placeholder="$350", attrs="inputmode=decimal")], primary="Add window"))
    sheets.append(_cmp_sheet_form("cmpAddNew", "Add add-on", c["id"], "registration", "addon", [
        components.text_field("name", "Name", "", placeholder="Team dinner", attrs="required maxlength=60 autofocus"),
        components.text_field("fee", "Fee per person", "", placeholder="$25", attrs="inputmode=decimal")], primary="Add add-on"))
    fee = ("%s per %s" % (cmpn.money(c["base_fee_cents"]), cmpn.per(c))) if c["base_fee_cents"] else ""
    parts = [
        components.seg_choice("fee_mode", [("team", "Team fee"), ("player", "Player fee")], c["fee_mode"]),
        components.text_field("base_fee", "Base fee", fee, placeholder="$400 per team", attrs="inputmode=decimal autocomplete=off"),
        components.section_count("Windows", action_label="Add", action_attrs='data-open-dialog="cmpWinNew"'),
        _cmp_list(wrows) if wrows else "",
        components.section_count("Add-ons", action_label="Add", action_attrs='data-open-dialog="cmpAddNew"'),
        _cmp_list(arows) if arows else "",
        '<div class=cmp-list>%s</div>' % components.choice("require_insurance", "1", "Require insurance for every player",
                                                           "Checked per sport’s governing body", bool(c["require_insurance"]), type="checkbox"),
        components.button(cmpn.STEP_NEXT["registration"], "primary full", name="go", value="next"),
    ]
    return '<form method=post id=cmpForm class=cmp-form>%s%s</form>%s' % (csrf_field(), "".join(str(p) for p in parts), "".join(str(s) for s in sheets))


def _cmp_review_body(d, c):
    rows, problems = cmpn.review(d, c)
    if problems:
        n = len(problems)
        out = [components.notice("%d thing%s to fix" % (n, "" if n == 1 else "s"), escape(" ".join(problems)), tone="critical", icon_name="calendar", dismiss=False),
               _cmp_list([components.row(t, s, "/competitions/%d/setup/%s" % (c["id"], k), trail="Fix") for k, t, s, bad in rows if bad])]
        return '<form method=post id=cmpForm class=cmp-form>%s%s</form>' % (csrf_field(), "".join(str(x) for x in out))
    out = [_cmp_list([components.row(t, s, "/competitions/%d/setup/%s" % (c["id"], k)) for k, t, s, _bad in rows]),
           components.notice("Ready to publish", "It shows on Discover and your team page. Registration opens now.", tone="lime", icon_name="calendar", dismiss=False),
           components.button("Publish", "primary full", name="go", value="publish")]
    return '<form method=post id=cmpForm class=cmp-form>%s%s</form>' % (csrf_field(), "".join(str(x) for x in out))


# --- published competition: About (workspace overview for the organizer; public / join for everyone else) ---

def _cmp_nav(c, tab):
    """Competition place (library Nav bar · Place=Competition) for nav_context."""
    g.cmp_nav = {"id": c["id"], "name": c["name"], "tone": c["tone"] or "mango", "tab": tab}


@app.route("/competitions/<int:cid>")
def competition_page(cid):
    d = _cmp_db()
    c = cmpn.get(d, cid)
    if not c or (c["status"] == "draft" and not _cmp_is_organizer(c)):
        return _cmp_not_found()
    if c["status"] == "draft":
        return redirect("/competitions/%d/setup/%s" % (cid, cmpn.STEPS[max(1, min(5, c["step"])) - 1]))
    m = me(); today = today_pt()
    names = cmpn.team_names(d, cid)
    if _cmp_is_organizer(c, m) and request.args.get("view") != "public":
        _cmp_nav(c, "about")
        return _cmp_overview(d, c, names, today)
    info = ('<div class=cmp-info>%s%s%s</div>' % (
        components.info_block("WHEN", cmpn.when_line(c), "pin"), components.info_block("WHERE", c["venue"] or c["city"] or "To be announced", "pin"),
        components.info_block("HOSTED BY", _cmp_host_line(d, c), "pin")))
    cap = cmpn.capacity(d, cid)
    metrics = components.metric_row(
        components.metric(str(len(names)), "TEAMS", tone="surface", unit=("/ %d" % cap) if cap else ""),
        components.metric(cmpn.money(c["base_fee_cents"]), "FEE", tone="surface", unit="/ %s" % cmpn.per(c)))
    if _cmp_is_organizer(c, m):  # Public page · host view (71:1372)
        _cmp_nav(c, "about")
        bar = components.top_bar("large", c["name"], eyebrow=_cmp_sports_caps(d, c))
        return _cmp_page(str(bar) + info + str(components.button("Open workspace", "secondary full", href="/competitions/%d" % cid)))
    if not m:  # Public page · open / closed (71:2636 · 71:3091)
        if cmpn.registration_open(d, c, today):
            _cmp_nav(c, "about")
            bar = components.top_bar("large", c["name"], eyebrow=_cmp_sports_caps(d, c))
            nextp = "/competitions/%d" % cid
            return _cmp_page(str(bar) + info + metrics + str(components.button("Sign in to register", "primary full", href=url_for("login", next=nextp)))
                             + str(components.button("Join Regulars", "secondary full", href=url_for("join", next=nextp))))
        bar = components.top_bar("compact", c["name"], back_href="/discover", back_label="Discover")
        return _cmp_page(str(bar) + info + metrics + str(components.notice("Registration is closed", "Schedule, results and standings stay public.",
                                                                           tone="neutral", icon_name="calendar", dismiss=False)))
    team = cmpn.my_team(d, cid, m["id"])
    if team:  # Join · already registered (71:2051)
        bar = components.top_bar("compact", c["name"], back_href="/competitions", back_label="Competitions")
        mine = d.execute("SELECT * FROM competition_games WHERE competition_id=? AND (home_id=? OR away_id=?) AND final=0 ORDER BY day, start LIMIT 1",
                         (cid, team["id"], team["id"])).fetchone()
        line = " · ".join(x for x in (cmpn.weekday_short(c["starts"]), c["venue"]) if x) + ". Your games show on your Calendar."
        out = [bar, components.notice("%s is registered" % team["name"], escape(line), tone="lime", icon_name="calendar", dismiss=False)]
        if mine:
            out.append(_cmp_list([_cmp_game_row(d, c, mine, names, "/competitions/%d/schedule" % cid)]))
        return _cmp_page("".join(str(x) for x in out))
    if not cmpn.registration_open(d, c, today):  # Join · closed (71:2242)
        bar = components.top_bar("compact", c["name"], back_href="/competitions", back_label="Competitions")
        close = cmpn.closes_on(d, c)
        title = ("Registration closed %s" % cmpn.short(close)) if close and today.isoformat() > close else "Registration is closed"
        dm = "/chat?c=%s" % dm_channel(m["id"], c["created_by"]) if c["created_by"] and c["created_by"] != m["id"] else ""
        return _cmp_page(str(bar) + info + metrics + str(components.notice(title, "Message the organizer to ask about a spot.", tone="neutral", icon_name="calendar", dismiss=False))
                         + (str(components.button("Message the organizer", "secondary full", href=dm)) if dm else ""))
    return _cmp_join(d, c, m, today, info, metrics)


def _cmp_join(d, c, m, today, info, metrics, err=""):
    """Join · open (71:1799): register your team as captain, or join a registered team as a player."""
    fee, window = cmpn.fee_today(d, c, today)
    team_name = org_short()
    early = [w for w in cmpn.windows(d, c["id"]) if w["until"] and today.isoformat() <= w["until"]]
    sub = "As team captain · %s" % cmpn.money(c["base_fee_cents"])
    if early and early[0]["fee_cents"] != c["base_fee_cents"]:
        sub += " · %s until %s (%s)" % (early[0]["name"].lower(), cmpn.short(early[0]["until"]), cmpn.money(early[0]["fee_cents"]))
    divs = cmpn.divisions(d, c["id"])
    regd = cmpn.teams(d, c["id"])
    sport_names = [s["name"].lower() for s in cmpn.sports_of(d, c["id"]) if s["sport"] in cmpn.GOVERNING]
    first = cmpn.sports_of(d, c["id"])
    body_key = first[0]["sport"] if first else ""
    parts = [info, metrics, '<div class=cmp-list>%s%s</div>' % (
        components.choice("as", "captain", "Register %s" % team_name, sub, True, attrs="data-cmp-as"),
        components.choice("as", "player", "Join as a player", "Pick a team that’s already registered", False, attrs="data-cmp-as" + ("" if regd else " disabled")))]
    if divs:
        parts.append('<div class=cmp-cap>%s</div>' % components.select_field("division_id", "Division", [(v["id"], v["name"]) for v in divs]))
    if regd:
        parts.append('<div class=cmp-player hidden>%s</div>' % components.select_field("team_id", "Team", [(t["id"], t["name"]) for t in regd]))
    if c["require_insurance"] and body_key in cmpn.GOVERNING:
        parts.append('<div class=cmp-list>%s</div>' % components.choice("cleared", "1", "Every player cleared for %s" % (sport_names[0] if sport_names else "this sport"),
                                                                       "Checked against %s before your first game" % cmpn.GOVERNING[body_key], False, type="checkbox", attrs="required"))
    if err:
        parts.insert(0, components.notice(err, "", tone="critical", icon_name="calendar", dismiss=False))
    label = "Register · %s" % cmpn.money(fee) if fee else "Register"
    parts.append(components.button(label, "primary full"))
    bar = components.top_bar("compact", "Join %s" % c["name"], back_href="/competitions", back_label="Competitions")
    script = ('<script>document.querySelectorAll("[data-cmp-as]").forEach(function(r){r.addEventListener("change",function(){var p=r.value==="player"&&r.checked;'
              'var a=document.querySelector(".cmp-player"),b=document.querySelector(".cmp-cap");if(a)a.hidden=!p;if(b)b.hidden=p})})</script>')
    return _cmp_page(str(bar) + '<form method=post action="/competitions/%d/join" class=cmp-form>%s%s</form>%s' % (
        c["id"], csrf_field(), "".join(str(p) for p in parts), script))


@app.route("/competitions/<int:cid>/join", methods=["POST"])
@login_required
def competition_join(cid):
    d = _cmp_db(); c = _cmp_or_404(cid); m = me(); today = today_pt(); now = now_pt().isoformat(timespec="seconds")
    if c["status"] != "live" or cmpn.my_team(d, cid, m["id"]):
        return redirect("/competitions/%d" % cid)
    if not cmpn.registration_open(d, c, today):
        return redirect("/competitions/%d" % cid)
    if c["require_insurance"] and not request.form.get("cleared") and cmpn.sports_of(d, cid) and cmpn.sports_of(d, cid)[0]["sport"] in cmpn.GOVERNING:
        abort(400)
    if request.form.get("as") == "player":
        cmpn.join_team(d, c, m, request.form.get("team_id"), today, now)
    else:
        div = request.form.get("division_id")
        divs = {str(v["id"]) for v in cmpn.divisions(d, cid)}
        cmpn.register_team(d, c, m, org_short(), int(div) if div in divs else None, today, now)
    return redirect("/competitions/%d" % cid)


def _cmp_wp_cleared(p):
    """Cleared for water polo in a competition: USA Water Polo membership verified and current, or the club trial."""
    until = p["usawp_valid_until"] or ""
    if (p["usawp_status"] or "") == "verified" and not (until and until < today_pt().isoformat()):
        return True
    tw = trial_window(p)
    return bool(tw and tw["active"])


def _cmp_needs(d, c, today):
    """Needs you: players not cleared per team (water polo, USA Water Polo), and teams with charges owed."""
    out = []
    wp = any(s["sport"] == "water-polo" for s in cmpn.sports_of(d, c["id"]))
    for t in cmpn.teams(d, c["id"]):
        if wp and c["require_insurance"]:
            bad = [p for p in cmpn.team_members(d, t) if not _cmp_wp_cleared(p)]
            if bad:
                out.append(components.row("%d player%s not cleared" % (len(bad), "" if len(bad) == 1 else "s"), "%s · USA Water Polo" % t["name"],
                                          "/competitions/%d/teams" % c["id"], trail="Review"))
    unpaid = [t for t in cmpn.teams(d, c["id"]) if not cmpn.team_paid(d, c, t)]
    if unpaid:
        owed = sum(cmpn.team_owed(d, c, t) for t in unpaid)
        out.append(components.row("%d team%s unpaid" % (len(unpaid), "" if len(unpaid) == 1 else "s"),
                                  "%s · %s" % (", ".join(t["name"] for t in unpaid), cmpn.money(owed)), "/competitions/%d/registration" % c["id"], trail="Charges"))
    return out


def _cmp_overview(d, c, names, today):
    """Workspace · overview (70:2049) / org host (71:1137)."""
    gs = cmpn.games(d, c["id"])
    eyebrow = ("HOSTED BY %s" % c["host_org"].upper()) if c["host_mode"] == "org" and c["host_org"] else \
        "%s · %s" % (_cmp_status_word(d, c).upper(), cmpn.span(c["starts"], c["ends"]).upper())
    out = [components.top_bar("large", c["name"], eyebrow=eyebrow, action_href="/competitions/%d/fit" % c["id"], action_label="Fit the schedule"),
           components.metric_row(components.metric(str(len(names)), "TEAMS", tone="surface"),
                                                   components.metric(str(len(gs)), "GAMES", tone="surface"),
                                                   components.metric(str(sum(1 for x in gs if x["final"])), "PLAYED", tone="surface"))]
    deck = [x for x in gs if not x["final"]][:2]
    if deck:
        org = c["host_mode"] == "org"
        if not org:
            out.append(components.section("On deck", "Schedule", "/competitions/%d/schedule" % c["id"]))
        out.append(_cmp_list([_cmp_game_row(d, c, x, names, "/competitions/%d/games/%d" % (c["id"], x["id"])) for x in deck]))
    needs = _cmp_needs(d, c, today)
    if needs and c["host_mode"] != "org":
        out += [components.section("Needs you"), _cmp_list(needs)]
    if c["host_mode"] == "org" and c["host_org"]:
        out.append(components.notice("You manage it because you created it",
                                     "%s is listed as host. Board members of %s can be added as co-organizers." % (escape(c["host_org"]), escape(c["host_org"])),
                                     tone="neutral", icon_name="calendar", dismiss=False))
    if not deck and not gs:
        out.append(components.empty("No games yet", "Fit the schedule to place every team’s games.", "Fit the schedule", "/competitions/%d/fit" % c["id"], "calendar"))
    return _cmp_page("".join(str(x) for x in out))


def _cmp_not_for_players(c):
    """Workspace · not for players (71:2455)."""
    bar = components.top_bar("compact", c["name"], back_href="/competitions/%d" % c["id"], back_label=c["name"])
    return _cmp_page(str(bar) + str(components.empty("Organizers only", "Playing isn’t organizing. You’ll see your games, results and standings on the competition page.", icon_name="calendar"))
                     + str(components.button("Back to the competition", "primary full", href="/competitions/%d" % c["id"])))


def _cmp_not_found():
    """Not found (71:3300)."""
    bar = components.top_bar("compact", "Competitions", back_href="/competitions" if me() else "/discover", back_label="Competitions")
    resp = _cmp_page(str(bar) + str(components.empty("We can’t find that competition", "The link may be old, or it was taken down by the organizer.", icon_name="calendar"))
                     + str(components.button("Discover competitions", "primary full", href="/discover")))
    resp.status_code = 404
    return resp


def _cmp_division_chips(d, c, base, current, counts=True):
    divs = cmpn.divisions(d, c["id"])
    if len(divs) < 2:
        return "", (divs[0]["id"] if divs else None)
    cur = next((v for v in divs if str(v["id"]) == str(current)), divs[0])
    items = [(v["id"], ("%s · %d" % (v["name"], len(cmpn.teams(d, c["id"], v["id"])))) if counts else v["name"], "%s?division=%d" % (base, v["id"])) for v in divs]
    return str(components.filters(items, cur["id"], label="Division")), cur["id"]


@app.route("/competitions/<int:cid>/teams")
@login_required
def competition_teams(cid):
    """Workspace · teams (70:2328): division chips, one row per team (players · clearance · payment)."""
    d = _cmp_db(); c = _cmp_or_404(cid)
    if not _cmp_is_organizer(c):
        return _cmp_not_for_players(c)
    chips, div = _cmp_division_chips(d, c, "/competitions/%d/teams" % cid, request.args.get("division"))
    wp = any(s["sport"] == "water-polo" for s in cmpn.sports_of(d, cid))
    rows, sheets = [], []
    for t in cmpn.teams(d, cid, div) if div else cmpn.teams(d, cid):
        people = cmpn.team_members(d, t)
        bad = [p for p in people if wp and not _cmp_wp_cleared(p)]
        bits = ["%d player%s" % (len(people), "" if len(people) == 1 else "s")]
        if wp: bits.append(("%d not cleared" % len(bad)) if bad else "all cleared")
        bits.append("host" if t["is_host"] else ("paid" if cmpn.team_paid(d, c, t) else "unpaid"))
        sid = "cmpTeam-%d" % t["id"]
        rows.append(components.row(t["name"], " · ".join(bits), extra=' data-open-dialog="%s"' % sid))
        plist = "".join(str(components.person_row(display_first(p) + " " + (p["last"] or ""), ("Not cleared" if p in bad else ("Cleared" if wp else "")),
                                                  initials(p))) for p in people)
        sheets.append(components.sheet(sid, t["name"], plist or str(components.empty("No players yet")), eyebrow="TEAM"))
    bar = components.top_bar("compact", "Teams", back_href="/competitions/%d" % cid, back_label=c["name"])
    body = chips + (_cmp_list(rows) if rows else str(components.empty("No teams yet", "Teams show up here when they register.", icon_name="calendar")))
    return _cmp_page(str(bar) + body + "".join(str(s) for s in sheets))


@app.route("/competitions/<int:cid>/schedule")
def competition_schedule(cid):
    """Workspace · schedule (70:2552) for the organizer; Public page · schedule (71:2872) for everyone else."""
    d = _cmp_db(); c = cmpn.get(d, cid)
    if not c or c["status"] == "draft":
        return _cmp_not_found()
    org = _cmp_is_organizer(c)
    names = cmpn.team_names(d, cid)
    gs = cmpn.games(d, cid)
    _cmp_nav(c, "schedule")
    href = (lambda x: "/competitions/%d/games/%d" % (cid, x["id"])) if org else (lambda x: "")
    out = []
    if org:
        out.append(components.top_bar("compact", "Schedule", back_href="/competitions/%d" % cid, back_label=c["name"]))
        deck = [x for x in gs if not x["final"]][:1]
        if deck:
            out += [components.section("On deck"), _cmp_list([_cmp_game_row(d, c, x, names, href(x)) for x in deck])]
        days = []
        for x in gs:
            if x["day"] not in days: days.append(x["day"])
        for dy in days:
            dd = cmpn.day(dy)
            out += [components.section(dd.strftime("%A") if dd else "Games"), _cmp_list([_cmp_game_row(d, c, x, names, href(x)) for x in gs if x["day"] == dy])]
        if not gs:
            out.append(components.empty("No games yet", "Fit the schedule to place every team’s games.", "Fit the schedule", "/competitions/%d/fit" % cid, "calendar"))
    else:
        out.append(components.top_bar("large", c["name"], eyebrow=_cmp_sports_caps(d, c)))
        out.append(_cmp_list([_cmp_game_row(d, c, x, names) for x in gs]) if gs else components.empty("No games yet", "The schedule shows up here once the organizer posts it."))
    return _cmp_page("".join(str(x) for x in out))


@app.route("/competitions/<int:cid>/standings")
def competition_standings(cid):
    """Workspace · standings (70:3028): division chips, then rank · team over W–L · pts · goal difference."""
    d = _cmp_db(); c = cmpn.get(d, cid)
    if not c or c["status"] == "draft":
        return _cmp_not_found()
    _cmp_nav(c, "standings")
    chips, div = _cmp_division_chips(d, c, "/competitions/%d/standings" % cid, request.args.get("division"), counts=False)
    rows = [components.row("%d · %s" % (i + 1, r["team"]["name"]), cmpn.record_line(r), chevron=False) for i, r in enumerate(cmpn.standings(d, c, div))]
    bar = components.top_bar("compact", "Standings", back_href="/competitions/%d" % cid, back_label=c["name"])
    return _cmp_page(str(bar) + chips + (_cmp_list(rows) if rows else str(components.empty("No standings yet", "Standings show up after the first result."))))


@app.route("/competitions/<int:cid>/fit", methods=["GET", "POST"])
@login_required
def competition_fit(cid):
    """Workspace · fit planner (70:2807): a division, a window and pools; shows how many games fit, then places them."""
    d = _cmp_db(); c = _cmp_or_404(cid)
    if not _cmp_is_organizer(c):
        return _cmp_not_for_players(c)
    f = request.form if request.method == "POST" else request.args
    divs = cmpn.divisions(d, cid)
    div = next((v for v in divs if str(v["id"]) == str(f.get("division_id"))), divs[0] if divs else None)
    start, end = f.get("start") or "09:00", f.get("end") or "17:00"
    pools = [p.strip() for p in (f.get("pools") or "Pool A, Pool B").split(",") if p.strip()][:8]
    _label, play = cmpn.game_length(c)
    tids = [t["id"] for t in cmpn.teams(d, cid, div["id"])] if div else []
    placed, total, b2b = cmpn.fit(tids, start, end, pools, play + int(c["break_min"] or 0))
    existing = d.execute("SELECT COUNT(*) FROM competition_games WHERE division_id=?", (div["id"],)).fetchone()[0] if div else 0
    if request.method == "POST" and div and placed and not existing:
        day = (f.get("day") or c["starts"])[:10]
        for a, b, pool, t in placed:
            d.execute("INSERT INTO competition_games(competition_id, division_id, home_id, away_id, pool, day, start) VALUES(?,?,?,?,?,?,?)",
                      (cid, div["id"], a, b, pool, day, t))
        d.commit()
        return redirect("/competitions/%d/schedule" % cid)
    if existing:
        note = components.notice("%s already has %d games" % (div["name"], existing), "Results and standings use them.", tone="neutral", icon_name="calendar", dismiss=False)
    elif len(tids) < 2:
        note = components.notice("Needs 2 teams", "Games can be placed once 2 teams have registered.", tone="neutral", icon_name="calendar", dismiss=False)
    else:
        per_team = len(tids) - 1
        title = ("%d games fit in %d pool%s" % (total, len(pools), "" if len(pools) == 1 else "s")) if len(placed) == total else \
            "%d of %d games fit" % (len(placed), total)
        body = "Every team plays %d; %s" % (per_team, "nobody plays back to back." if not b2b else "some teams play back to back.")
        if len(placed) < total:
            body = "Make the window longer or add a pool."
        note = components.notice(title, body, tone="neutral", icon_name="calendar", dismiss=False)
    times = [("%02d:%02d" % (h, mm), cmpn.clock("%02d:%02d" % (h, mm))) for h in range(6, 23) for mm in (0, 30)]
    days = []
    x, y = cmpn.day(c["starts"]), cmpn.day(c["ends"]) or cmpn.day(c["starts"])
    while x and y and x <= y and len(days) < 14:
        days.append((x.isoformat(), x.strftime("%a"))); x += dt.timedelta(days=1)
    parts = [components.select_field("division_id", "Division", [(v["id"], v["name"]) for v in divs], div["id"] if div else "", attrs="onchange=this.form.requestSubmit()"),
             '<div class=cmp-two>%s%s</div>' % (
                 components.select_field("start", "Window starts", [(v, "%s %s" % (days[0][1] if days else "", l)) for v, l in times], start, attrs="onchange=this.form.requestSubmit()"),
                 components.select_field("end", "Window ends", [(v, "%s %s" % (days[0][1] if days else "", l)) for v, l in times], end, attrs="onchange=this.form.requestSubmit()")),
             components.text_field("pools", "Pools", ", ".join(pools), attrs="onchange=this.form.requestSubmit() autocomplete=off", trail_icon="chevron_down"),
             note,
             components.button("Fit schedule", "primary full", attrs='formmethod=post' + (" disabled" if existing or len(placed) == 0 else ""))]
    bar = components.top_bar("compact", "Fit the schedule", back_href="/competitions/%d" % cid, back_label=c["name"])
    return _cmp_page(str(bar) + '<form method=get class=cmp-form>%s%s</form>' % (csrf_field(), "".join(str(p) for p in parts)))


@app.route("/competitions/<int:cid>/games/<int:gid>", methods=["GET", "POST"])
@login_required
def competition_game(cid, gid):
    """Workspace · enter result (70:3291): both scores, Final, Save result; standings update and teams get a push."""
    d = _cmp_db(); c = _cmp_or_404(cid)
    if not _cmp_is_organizer(c):
        return _cmp_not_for_players(c)
    gm = d.execute("SELECT * FROM competition_games WHERE id=? AND competition_id=?", (gid, cid)).fetchone()
    if not gm:
        abort(404)
    names = cmpn.team_names(d, cid)
    home, away = names.get(gm["home_id"], "Home"), names.get(gm["away_id"], "Away")
    if request.method == "POST":
        def score(k):
            try: return max(0, min(999, int(request.form.get(k))))
            except (TypeError, ValueError): return None
        h, a = score("home"), score("away")
        if h is not None and a is not None:
            final = bool(request.form.get("final"))
            cmpn.save_result(d, gid, h, a, final, now_pt().isoformat(timespec="seconds"))
            if final:
                for tid in (gm["home_id"], gm["away_id"]):
                    t = d.execute("SELECT * FROM competition_teams WHERE id=?", (tid,)).fetchone()
                    for p in (cmpn.team_members(d, t) if t else []):
                        try: push_member(d, p, "competition", "%s %d–%d %s" % (home, h, a, away), "Final · %s" % c["name"], "/competitions/%d/standings" % cid)
                        except Exception as e: app.logger.warning("competition push failed: %s", e)
        return redirect("/competitions/%d/schedule" % cid)
    v = lambda s: "" if s is None else str(s)
    parts = ['<div class=cmp-two>%s%s</div>' % (components.text_field("home", home, v(gm["home_score"]), type="number", attrs="min=0 max=999 inputmode=numeric required"),
                                                 components.text_field("away", away, v(gm["away_score"]), type="number", attrs="min=0 max=999 inputmode=numeric required")),
             '<div class=cmp-list>%s</div>' % components.choice("final", "1", "Final", "", bool(gm["final"]) or gm["home_score"] is None, type="checkbox"),
             components.button("Save result", "primary full"),
             components.notice("Standings update right away", "Teams get a push with the score.", tone="neutral", icon_name="calendar", dismiss=False)]
    bar = components.top_bar("compact", "%s vs. %s" % (home, away), back_href="/competitions/%d/schedule" % cid, back_label="Schedule")
    return _cmp_page(str(bar) + '<form method=post class=cmp-form>%s%s</form>' % (csrf_field(), "".join(str(p) for p in parts)))


@app.route("/competitions/<int:cid>/registration", methods=["GET", "POST"])
@login_required
def competition_registration(cid):
    """Workspace · registration & charges (70:3505): registered / paid / owed, Mark paid per team (charges ledger)."""
    d = _cmp_db(); c = _cmp_or_404(cid)
    if not _cmp_is_organizer(c):
        return _cmp_not_for_players(c)
    if request.method == "POST":
        t = d.execute("SELECT * FROM competition_teams WHERE id=? AND competition_id=?", (request.form.get("team_id"), cid)).fetchone()
        if t:
            cmpn.mark_paid(d, c, t, me()["id"], now_pt().isoformat(timespec="seconds"))
        return redirect("/competitions/%d/registration" % cid)
    ts = cmpn.teams(d, cid)
    cap = cmpn.capacity(d, cid)
    paid = [t for t in ts if cmpn.team_paid(d, c, t) and not t["is_host"]]
    owed = sum(cmpn.team_owed(d, c, t) for t in ts)
    rows, forms = [], []
    for t in ts:
        if t["is_host"]:
            continue
        ok = cmpn.team_paid(d, c, t)
        amount = cmpn.team_owed(d, c, t) if not ok else sum(int(r["amount_cents"]) for r in cmpn.team_charges(d, c, t))
        what = (t["window"].lower() if t["window"] else "%s fee" % cmpn.per(c))
        if ok:
            rows.append(components.row(t["name"], "%s · %s · paid" % (cmpn.money(amount), what), chevron=False))
        else:
            fid = "cmpPaid-%d" % t["id"]
            forms.append(components.confirm(fid, "Mark %s paid?" % t["name"], escape("%s · %s. It stays in the charges history." % (cmpn.money(amount), what)),
                                            "Mark paid", form_action="/competitions/%d/registration" % cid,
                                            hidden=csrf_field() + Markup('<input type=hidden name=team_id value="%d">' % t["id"]), cancel="Cancel", tone="primary"))
            rows.append(components.row(t["name"], "%s · %s · owed" % (cmpn.money(amount), what), trail="Mark paid", extra=' data-open-dialog="%s"' % fid))
    out = [components.top_bar("compact", "Registration", back_href="/competitions/%d" % cid, back_label=c["name"]),
           components.metric_row(components.metric(str(len(ts)), "REGISTERED", tone="surface", unit=("/ %d" % cap) if cap else ""),
                                                   components.metric(str(len(paid)), "PAID", tone="surface"),
                                                   components.metric(cmpn.money(owed), "OWED", tone="surface")),
           _cmp_list(rows) if rows else "",
           components.notice("Same charges as club pricing", "Registrations are charges with reason Competition; payment links now, Regulars payments later.",
                             tone="neutral", icon_name="calendar", dismiss=False)]
    return _cmp_page("".join(str(x) for x in out) + "".join(str(f) for f in forms))

def _short_span(start, end):
    """7–8:30 PM: one meridiem when both ends share it, :00 dropped."""
    def part(v):
        try: h, m = [int(x) for x in str(v)[:5].split(":")]
        except Exception: return None
        return ("%d" % ((h - 1) % 12 + 1)) + (":%02d" % m if m else ""), "AM" if h < 12 else "PM"
    a, b = part(start), part(end)
    if not a: return ""
    if not b: return "%s %s" % a
    return ("%s–%s %s" % (a[0], b[0], b[1])) if a[1] == b[1] else ("%s %s–%s %s" % (a[0], a[1], b[0], b[1]))
def _short_venue(name):
    return re.sub(r"\s+High School\b", " HS", (name or "").strip())
def _join_card():
    """The club's regular week + monthly price, for the Join card and the Log in line (Figma 10.02 / 10.07)."""
    try:
        data = publicfeed.load(db())
    except Exception:
        return {}
    sched = data.get("schedule") or {}
    slots = [sl for sl in (sched.get("slots") or []) if sl.get("days")]
    if not slots:
        return {}
    days, line_bits, time = [], [], ""
    for sl in slots:
        place = _short_venue(sl.get("venue") or sched.get("venue") or "")
        for dnum in sl.get("days") or []:
            days.append((publicfeed.DAY_SHORT[dnum].upper(), place))
            line_bits.append("%ss at %s" % (publicfeed.DAYS[dnum], place) if place else "%ss" % publicfeed.DAYS[dnum])
        time = time or _short_span(sl.get("start"), sl.get("end"))
    monthly = ((data.get("pricing") or {}).get("monthly") or "").strip()
    price = publicfeed.money(monthly) if monthly else ""
    note = ""
    try:
        import clubadmin
        bodies = {r["governing_body"] for r in clubadmin.programs(db()) if r["active"]}
        if "usawp" in bodies: note = "A current USA Water Polo membership is required."
        elif "usms" in bodies: note = "A current US Masters Swimming membership is required."
    except Exception:
        pass
    kicker = " · ".join(x for x in ((sched.get("name") or "").strip(), (os.environ.get("CLUB_CITY") or "").strip()) if x) or org_name()
    return {"kicker": kicker, "days": days[:4], "price": price, "per": "/mo" if price else "", "time": time.replace(" PM", " PM"), "note": note,
            "line": ". ".join(line_bits) + (". %s." % time if time else "")}
@app.route("/join", methods=["GET", "POST"])
def join():
    if request.method == "POST":
        f = {k: (request.form.get(k) or "").strip() for k in ("first", "last", "email", "phone")}
        if not all(f.values()) or not re.match(r"[^@\s]+@[^@\s]+\.[^@\s]+$", f["email"]):
            flash("Please fill in every field with a valid email."); return _join_page(request.form)
        birth = flows2.parse_birth(request.form.get("birth_date"))
        if not birth:
            return _join_page(request.form, {"birth_date": "Add your date of birth"})
        if not flows2.is_adult(birth, today_pt()):  # A10 Join · under 18: nothing is stored
            return _join_page(request.form, {"birth_date": "You must be 18 or older to join"})
        email = f["email"].lower(); d = db(); pref = clean_preferred(request.form.get("preferred_first"))
        if d.execute("SELECT 1 FROM members WHERE email=?", (email,)).fetchone():
            return send_link(email)  # Check your email: same screen as Sign in, so an address is never confirmed
        cur = d.execute("INSERT INTO members(first,last,email,phone,is_admin,preferred_first,joined,birth_date) VALUES(?,?,?,?,?,?,1,?)",
                        (f["first"], f["last"], email, f["phone"], int(email in ADMIN_EMAILS), pref, birth.isoformat()))
        gid = flows2.clean_choice(request.form.get("gender_identity"), flows2.GENDER_IDENTITIES)
        if gid:
            d.execute("UPDATE members SET gender_identity=?, gender_self=? WHERE id=?", (gid, (request.form.get("gender_self") or "").strip()[:40] if gid == "self" else None, cur.lastrowid))
        d.commit(); sync_practice_sheets(d)
        dest = auth_destination(cur.lastrowid)
        if dest.startswith("/register?") or dest.startswith("/lineup/"):
            # Came from a public event: straight back to it so they can say they're going. Their week can wait.
            flash(f"Welcome to the Grunions, {pref or f['first']}!", "toast")
            return redirect(dest)
        session["setup_next"] = dest
        dest = "/setup/week"
        flash(f"Welcome to the Grunions, {pref or f['first']}! Find a coach on deck to get checked in.")
        return redirect(dest)
    nxt = safe_return_path(request.args.get("next") or "")
    if nxt: session["next"] = nxt  # from the public schedule: come back to that event after joining
    return _join_page({})


def _join_page(form, errors=None):
    """A10 Join · create account (58:568) / under 18 (58:818). Keeps what was typed; errors sit on their field."""
    t = today_pt()
    keys = ("first", "preferred_first", "last", "email", "phone", "birth_date", "gender_identity", "gender_self")
    f = {k: (form.get(k) or "") for k in keys}
    return page(T["join"], tab="auth", f=f, errors=errors or {}, dob_max="%04d-%02d-%02d" % (t.year - 18, t.month, min(t.day, 28)))

def smtp_ready(): return all(SMTP.values())
class MailError(Exception):
    """SMTP failed at one named step. The message never includes a password."""
    def __init__(self, stage, cause):
        self.stage = stage
        self.cause = cause
        super().__init__("%s: %s" % (stage, cause.__class__.__name__))
def _smtp_ehlo_name():
    """A real hostname for EHLO. A container id is not one, and some relays drop the session."""
    raw = (PUBLIC_URL or "").split("://", 1)[-1].split("/")[0].split(":")[0].strip().lower()
    if raw and "." in raw and all(c.isalnum() or c in ".-" for c in raw): return raw
    return "localhost"
def send_email(to, subject, text, html=None, ics=None):
    """Send via SMTP. Port 465 is implicit TLS. Every other port must upgrade with STARTTLS.
    The certificate check stays on. The connection is closed even when a later step fails."""
    import smtplib, ssl
    from email.message import EmailMessage
    msg = EmailMessage()
    msg["From"] = SMTP["MAIL_FROM"]; msg["To"] = to; msg["Subject"] = subject; msg.set_content(text)
    if html and mailhtml.html_emails_enabled(): msg.add_alternative(html, subtype="html")
    if ics:
        msg.add_attachment(ics.encode("utf-8"), maintype="text", subtype="calendar", filename="practice.ics")
    host = (SMTP["SMTP_HOST"] or "").strip()
    port = int(SMTP["SMTP_PORT"])
    ctx = ssl.create_default_context()
    ehlo = _smtp_ehlo_name()
    srv = None
    stage = "connect"
    try:
        if port == 465:
            srv = smtplib.SMTP_SSL(host, port, local_hostname=ehlo, context=ctx, timeout=20)
        else:
            srv = smtplib.SMTP(host, port, local_hostname=ehlo, timeout=20)
            stage = "tls"
            srv.ehlo(ehlo)
            if not srv.has_extn("starttls"):
                raise smtplib.SMTPException("server does not offer STARTTLS")
            srv.starttls(context=ctx)
            srv.ehlo(ehlo)
        stage = "auth"
        srv.login(SMTP["SMTP_USER"], SMTP["SMTP_PASSWORD"])
        stage = "send"
        srv.send_message(msg)
    except MailError:
        raise
    except Exception as e:
        raise MailError(stage, e) from e
    finally:
        if srv is not None:
            try: srv.quit()
            except Exception:
                try: srv.close()
                except Exception: pass
# Login-link throttle: stops anyone from spamming members (or burning the Gmail send quota) by
# requesting links over and over. Per address it counts links issued in the window; per device (IP)
# it keeps a small in-memory log. Throttled requests get the same message, so nothing is revealed.
LINK_WINDOW_MIN = 15
LINK_MAX_PER_EMAIL = int(os.environ.get("LINK_MAX_PER_EMAIL", "3"))
LINK_MAX_PER_IP = int(os.environ.get("LINK_MAX_PER_IP", "10"))
_link_hits = {}
_link_lock = threading.Lock()
def _ip_throttled():
    ip = request.remote_addr or "?"
    now = time.time(); cutoff = now - LINK_WINDOW_MIN * 60
    with _link_lock:
        if len(_link_hits) > 5000:
            for key in [k for k, v in _link_hits.items() if not v or v[-1] < cutoff]: _link_hits.pop(key, None)
        hits = [t for t in _link_hits.get(ip, []) if t >= cutoff]
        limited = len(hits) >= LINK_MAX_PER_IP
        if not limited: hits.append(now)
        _link_hits[ip] = hits
    return limited
def _email_throttled(member_id):
    # Tokens store their expiry; one issued in the last window expires after now + LINK_MINUTES - window.
    since = (dt.datetime.utcnow() + dt.timedelta(minutes=LINK_MINUTES - LINK_WINDOW_MIN)).isoformat()
    n = db().execute("SELECT COUNT(*) FROM login_tokens WHERE member_id=? AND expires>?", (member_id, since)).fetchone()[0]
    return n >= LINK_MAX_PER_EMAIL
def send_link(email):
    m = db().execute("SELECT id, first, preferred_first FROM members WHERE email=? AND COALESCE(role,'')!='system'", (email,)).fetchone()
    link = None
    if _ip_throttled() or (m and _email_throttled(m["id"])):
        app.logger.warning("login link throttled")
        m = None
    if m:
        tok = secrets.token_urlsafe(32)
        db().execute("INSERT INTO login_tokens(token_hash, member_id, expires, used, next_path) VALUES(?,?,?,0,?)",
                     (hashlib.sha256(tok.encode()).hexdigest(), m["id"], (dt.datetime.utcnow() + dt.timedelta(minutes=LINK_MINUTES)).isoformat(),
                      safe_return_path(session.get("next") or "") or None)); db().commit()
        link = (PUBLIC_URL.rstrip("/") if PUBLIC_URL else request.host_url.rstrip("/")) + "/auth/" + tok
        if smtp_ready():
            try:
                plain = (f"Hi {display_first(m)},\n\nTap to sign in to the Grunions team app:\n{link}\n\n"
                         f"This link works once and expires in {LINK_MINUTES} minutes. If you didn't ask for it, ignore this email.\n\nGrunions Water Polo")
                send_email(email, "Your Grunions login link", plain, html=mailhtml.sign_in_html(PUBLIC_URL or request.host_url, display_first(m), link, LINK_MINUTES, org_name()))
            except Exception as e:
                app.logger.error("login email failed at %s: %s", getattr(e, "stage", "send"), getattr(e, "cause", e).__class__.__name__)
        elif DEV_SHOW_LINKS: app.logger.warning("MAGIC LINK for %s: %s", email, link)
        else: app.logger.error("No SMTP configured; login link not sent")
    # A10 Sign in · check your email: the same screen whether or not the email is on the team (no account enumeration).
    session["sent_to"] = email[:200]
    session["dev_link"] = link if (DEV_SHOW_LINKS and link) else ""
    return redirect("/login?sent=1")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        nxt = safe_return_path(request.args.get("next") or "")
        if nxt:
            session["next"] = nxt
    if request.method == "POST": return send_link((request.form.get("email") or "").strip().lower())
    sent_to = session.get("sent_to") if request.args.get("sent") else ""
    if not sent_to:
        session.pop("sent_to", None)
    return page(T["login"], tab="auth", sent_to=sent_to or "", dev_link=session.get("dev_link") if sent_to else "")

@app.route("/auth/<tok>")
def auth(tok):
    d = db(); h = hashlib.sha256(tok.encode()).hexdigest()
    r = d.execute("SELECT * FROM login_tokens WHERE token_hash=?", (h,)).fetchone()
    if not r or r["used"] or r["expires"] < dt.datetime.utcnow().isoformat():
        flash("That login link is invalid or expired. Request a new one."); return redirect("/login")
    d.execute("UPDATE login_tokens SET used=1 WHERE token_hash=?", (h,)); d.commit()
    # The link may open in a different browser (an email app's) that never saw the event page, so the
    # token carries the page the visitor was on.
    saved = safe_return_path((r["next_path"] if "next_path" in r.keys() else "") or "")
    if saved: session["next"] = saved
    return redirect(auth_destination(r["member_id"]))
# ---------- Sign in with Google (OpenID Connect) ----------
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID"); GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET")
oauth = None
def google_enabled(): return bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET)
def google_client():
    global oauth
    if oauth is None:
        from authlib.integrations.flask_client import OAuth
        oauth = OAuth(app)
        oauth.register("google", client_id=GOOGLE_CLIENT_ID, client_secret=GOOGLE_CLIENT_SECRET,
                       server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
                       client_kwargs={"scope": "openid email profile"})
    return oauth.google
def google_redirect_uri(): return (PUBLIC_URL.rstrip("/") if PUBLIC_URL else request.host_url.rstrip("/")) + "/auth/google/callback"
def google_authorize_redirect():  # Authlib stores state + nonce in the session and checks them on return
    return google_client().authorize_redirect(google_redirect_uri(), nonce=secrets.token_urlsafe(16), prompt="select_account")
def google_userinfo():  # exchanges the code, verifies state, ID-token signature, audience and nonce
    return google_client().authorize_access_token().get("userinfo") or {}
app.jinja_env.globals.update(google_enabled=google_enabled)

@app.route("/auth/google")
def auth_google():
    if not google_enabled(): abort(404)
    return google_authorize_redirect()

@app.route("/auth/google/callback")
def auth_google_callback():
    if not google_enabled(): abort(404)
    try: info = google_userinfo()
    except Exception as e:
        app.logger.warning("Google sign-in failed: %s", e); session.clear(); flash("Google sign-in didn't work. Try again or use an email link."); return redirect("/login")
    email = (info.get("email") or "").strip().lower()
    if not email or info.get("email_verified") not in (True, "true"):
        session.clear(); flash("Your Google email isn't verified. Use an email login link instead."); return redirect("/login")
    d = db(); m = d.execute("SELECT * FROM members WHERE lower(email)=?", (email,)).fetchone()
    # Google never creates an account. /join sets joined. An existing admin can still sign in.
    if m and (m["role"] or "") != "system" and (m["joined"] or m["is_admin"]):
        return redirect(auth_destination(m["id"]))
    session.clear()
    flash(Markup("We couldn't find a Grunions registration for ") + escape(email) + Markup(
        '. Sign up first at /join using this email, or sign in with the email you registered with.'
        '<a class="rg-btn secondary primary full" href="/join" style="margin-top:12px">Sign up</a>'))
    return redirect("/login")

@app.route("/logout")
def logout():
    mid = session.get("mid")
    if mid:
        d = db()
        d.execute("DELETE FROM drive_cache WHERE member_id=?", (mid,))
        d.commit()
    session.clear()
    return redirect("/login")

# ---------- member ----------
@app.route("/home", methods=["GET", "POST"])
@login_required
def home():
    m = me(); d = db()
    if request.method == "POST" and request.form.get("action") == "reverify_background":
        flash(create_verify_request(d, m["id"], update_pending=True)); return redirect("/home")
    if request.method == "POST" and request.form.get("action") == "preferred":
        d.execute("UPDATE members SET preferred_first=? WHERE id=?", (clean_preferred(request.form.get("preferred_first")), m["id"]))
        d.commit(); sync_practice_sheets(d); flash("Preferred name saved."); return redirect("/home")
    if request.method == "POST" and request.form.get("action") == "avatar":
        f = request.files.get("photo")
        if not f or not f.filename:
            flash("Choose a picture."); return redirect("/home")
        try: stored = save_image(f)
        except ValueError as e:
            flash(str(e)); return redirect("/home")
        d.execute("UPDATE members SET photo=? WHERE id=?", (stored, m["id"]))
        d.commit(); flash("Profile picture saved.", "toast"); return redirect("/home")
    if request.method == "POST" and request.form.get("action") == "avatar_clear":
        d.execute("UPDATE members SET photo='' WHERE id=?", (m["id"],))
        d.commit(); return redirect("/home")
    if request.method == "POST" and request.form.get("action") == "trial":
        row = d.execute("SELECT usawp_number, usawp_status, trial_acknowledged_at FROM members WHERE id=?", (m["id"],)).fetchone()
        if (row["usawp_status"] or "") == "verified" or (row["usawp_number"] or "").strip() or (row["trial_acknowledged_at"] or "").strip():
            return redirect("/home")
        now = stamp_pt()
        d.execute("""UPDATE members SET trial_acknowledged_at=? WHERE id=?
            AND (trial_acknowledged_at IS NULL OR trial_acknowledged_at='')
            AND (usawp_number IS NULL OR trim(usawp_number)='')
            AND COALESCE(usawp_status,'')!='verified'""", (now, m["id"]))
        if d.execute("SELECT changes()").fetchone()[0]: flash("2-week USAWP trial started", "toast")
        d.commit(); sync_practice_sheets(d); return redirect("/home")
    if request.method == "POST":
        until = m["usawp_valid_until"] or ""
        if (m["usawp_status"] or "") == "verified" and not (until and until < today_pt().isoformat()):
            flash("Your USAWP number is already verified."); return redirect("/home")
        num = (request.form.get("usawp_number") or "").strip()
        if not re.fullmatch(r"[0-9]{4,10}", num):
            flash("Membership number must be 4-10 digits."); return redirect("/home")
        since = (dt.datetime.now() - dt.timedelta(hours=1)).isoformat(timespec="seconds")
        if d.execute("SELECT COUNT(*) FROM usawp_submits WHERE member_id=? AND at>=?", (m["id"], since)).fetchone()[0] >= 3:
            flash("You can only submit a membership number 3 times per hour."); return redirect("/home")
        d.execute("UPDATE members SET usawp_number=? WHERE id=?", (num, m["id"]))
        d.execute("INSERT INTO usawp_submits(member_id, at) VALUES(?,?)", (m["id"], dt.datetime.now().isoformat(timespec="seconds")))
        bg_exp = parse_date(request.form.get("background_expires"))
        if bg_exp: save_background_expiry(d, m["id"], bg_exp, display_first(m) + " " + (m["last"] or ""))
        create_verify_request(d, m["id"], update_pending=True)
        sync_practice_sheets(d)
        flash("Sent to Grunions for verification", "toast")
        return redirect("/home")
    return combined_view("home")

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    m = me(); d = db()
    if request.method == "POST" and request.form.get("action") == "photo":
        wants_json = "application/json" in (request.headers.get("Accept") or "")
        try:
            f = request.files.get("photo")
            if request.form.get("photo_clear") == "1" and not (f and f.filename):
                d.execute("UPDATE members SET photo='' WHERE id=?", (m["id"],))
                d.commit()
                if wants_json: return jsonify(ok=True, photo="")
                flash("Saved", "toast"); return redirect("/profile")
            if not f or not f.filename:
                if wants_json: return jsonify(error="Choose a picture."), 400
                flash("Choose a picture."); return redirect("/profile")
            photo = save_image(f)
            d.execute("UPDATE members SET photo=? WHERE id=?", (photo, m["id"]))
            d.commit()
            if wants_json: return jsonify(ok=True, photo=photo, url="/avatar/%d?v=%s" % (m["id"], photo))
            flash("Saved", "toast"); return redirect("/profile")
        except ValueError as e:
            d.rollback()
            if wants_json: return jsonify(error=str(e)), 400
            flash(str(e)); return redirect("/profile")
    if request.method == "POST" and request.form.get("action") == "identity":
        first = clean_legal(request.form.get("first"))
        last = clean_legal(request.form.get("last"))
        email = (request.form.get("email") or "").strip().lower()
        phone = normalize_phone(request.form.get("phone"))
        if not first or not last or not re.match(r"[^@\s]+@[^@\s]+\.[^@\s]+$", email) or not phone:
            flash("Check the name, email, and phone.", "toast")
            return redirect("/profile")
        taken = d.execute("SELECT id FROM members WHERE email=? AND id!=?", (email, m["id"])).fetchone()
        if taken:
            flash("That email is already in use.", "toast")
            return redirect("/profile")
        d.execute("UPDATE members SET first=?, last=?, preferred_first=?, pronouns=?, email=?, phone=? WHERE id=?",
                  (first, last, clean_preferred(request.form.get("preferred_first")), (request.form.get("pronouns") or "").strip()[:40], email, phone, m["id"]))
        gid = flows2.clean_choice(request.form.get("gender_identity"), flows2.GENDER_IDENTITIES)
        gself = " ".join((request.form.get("gender_self") or "").split())[:40] if gid == "self" else None
        d.execute("UPDATE members SET gender_identity=?, gender_self=?, legal_gender=? WHERE id=?",
                  (gid, gself, flows2.clean_choice(request.form.get("legal_gender"), membership_sexes()), m["id"]))
        if gid not in ("woman", "nonbinary", "self"): d.execute("UPDATE members SET ride_wnb=0 WHERE id=?", (m["id"],))
        d.commit()
        flash("Saved", "toast")
        return redirect("/profile")
    if request.method == "POST" and request.form.get("action") == "save":
        phone = normalize_phone(request.form.get("phone"))
        if not phone:
            flash("Enter a 10-digit US phone number.", "toast"); return redirect("/profile")
        new_num = None
        if "usawp_number" in request.form:
            num = (request.form.get("usawp_number") or "").strip()
            current = (m["usawp_number"] or "").strip()
            if num != current:
                until = m["usawp_valid_until"] or ""
                if (m["usawp_status"] or "") == "verified" and not (until and until < today_pt().isoformat()):
                    flash("Your USAWP number is already verified."); return redirect("/profile")
                if not re.fullmatch(r"[0-9]{4,10}", num):
                    flash("Membership number must be 4-10 digits."); return redirect("/profile")
                since = (dt.datetime.now() - dt.timedelta(hours=1)).isoformat(timespec="seconds")
                if d.execute("SELECT COUNT(*) FROM usawp_submits WHERE member_id=? AND at>=?", (m["id"], since)).fetchone()[0] >= 3:
                    flash("You can only submit a membership number 3 times per hour."); return redirect("/profile")
                new_num = num
        try:
            photo = None
            f = request.files.get("photo")
            if f and f.filename: photo = save_image(f)
            d.execute("UPDATE members SET preferred_first=?, phone=? WHERE id=?", (clean_preferred(request.form.get("preferred_first")), phone, m["id"]))
            if photo: d.execute("UPDATE members SET photo=? WHERE id=?", (photo, m["id"]))
            elif request.form.get("photo_clear") == "1": d.execute("UPDATE members SET photo='' WHERE id=?", (m["id"],))
            if new_num:
                d.execute("UPDATE members SET usawp_number=? WHERE id=?", (new_num, m["id"]))
                d.execute("INSERT INTO usawp_submits(member_id, at) VALUES(?,?)", (m["id"], dt.datetime.now().isoformat(timespec="seconds")))
            d.commit(); sync_practice_sheets(d)
            if new_num:
                create_verify_request(d, m["id"], update_pending=True)
                flash("Sent to Grunions for verification", "toast")
            else:
                flash("Saved", "toast")
        except ValueError as e:
            d.rollback(); flash(str(e))
        return redirect("/profile")
    hist = d.execute("SELECT practice_date FROM checkins WHERE member_id=?", (m["id"],)).fetchall()
    month = today_pt().strftime("%Y-%m")
    vr_pending = d.execute("SELECT 1 FROM verify_requests WHERE member_id=? AND status='pending'", (m["id"],)).fetchone() is not None
    raw_tab = (request.args.get("tab") or "").strip()
    if raw_tab in ("lineup", "interested"): return redirect("/calendar?kind=lineup", 301)   # Figma 60: Lineup is a Calendar filter
    if raw_tab in ("hosting", "mine"): return redirect("/calendar?kind=hosting", 301)
    ptab = {"interested": "lineup", "mine": "hosting"}.get((request.args.get("tab") or "general").strip(), (request.args.get("tab") or "general").strip())
    if ptab not in ("general", "lineup", "hosting"): ptab = "general"
    hosts = d.execute("SELECT 1 FROM lineup_events WHERE created_by=? OR host_id=? LIMIT 1", (m["id"], m["id"])).fetchone() is not None
    if ptab == "hosting" and not hosts: ptab = "general"
    prof_upcoming, prof_past, prof_past_n = ([], [], 0)
    if ptab in ("lineup", "hosting"):
        prof_upcoming, prof_past, prof_past_n = profile_lineup(d, m["id"], "mine" if ptab == "hosting" else "interested")
    return page(T["profile"], tab="profile", m=m, hist=hist, nmonth=sum(1 for h in hist if h["practice_date"].startswith(month)), vr_pending=vr_pending,
        ptab=ptab, hosts=hosts, prof_upcoming=prof_upcoming, prof_past=prof_past, prof_past_n=prof_past_n, prof_back="/profile?tab=" + ptab)
def _privacy_prefs(m):
    def flag(key, default):
        try:
            value = m[key]
        except (KeyError, IndexError, TypeError):
            return default
        return default if value is None else bool(value)
    return {
        "show_attendance": flag("show_attendance", True),
        "show_pronouns": flag("show_pronouns", True),
        "messages_outside": flag("messages_outside", False),
        "show_in_picker": flag("show_in_picker", True),
        "share_exact_location": flag("share_exact_location", True),
        "save_location": flag("save_location", True),
        "loc_at": _loc_saved_label(m),
    }
def _loc_saved_label(m):
    if not m or "last_loc_at" not in m.keys() or not m["last_loc_at"]: return ""
    try: at = dt.datetime.fromisoformat(m["last_loc_at"])
    except ValueError: return ""
    return "%s %s" % (fmt_d(at.date().isoformat()), fmt_t(at.strftime("%H:%M")))
@app.route("/privacy/location/forget", methods=["POST"])
@login_required
def forget_location():
    d = db(); d.execute("UPDATE members SET last_lat=NULL, last_lng=NULL, last_loc_at=NULL WHERE id=?", (me()["id"],))
    d.execute("DELETE FROM leave_alerts WHERE member_id=?", (me()["id"],)); d.commit()
    flash("Location forgotten", "toast"); return redirect("/privacy")
@app.route("/settings")
@login_required
def settings():
    """Me › Profile › Settings (Figma 60 · D). Roles are per organization; there is no global Admin label."""
    m = me()
    return page(T["settings"], tab="settings", my_roles=[(org_name() or "Your club", role_label(m).capitalize())],
                push_on=bool(db().execute("SELECT 1 FROM push_subscriptions WHERE member_id=?", (m["id"],)).fetchone()))
@app.route("/privacy", methods=["GET", "POST"])
@login_required
def privacy():
    m = me(); d = db()
    if request.method == "POST":
        d.execute("""UPDATE members SET show_attendance=?, show_pronouns=?, messages_outside=?, show_in_picker=?, share_exact_location=? WHERE id=?""",
                  (1 if request.form.get("show_attendance") else 0, 1 if request.form.get("show_pronouns") else 0,
                   1 if request.form.get("messages_outside") else 0, 1 if request.form.get("show_in_picker") else 0,
                   1 if request.form.get("share_exact_location") else 0, m["id"]))
        keep = 1 if request.form.get("save_location") else 0
        d.execute("UPDATE members SET save_location=? WHERE id=?", (keep, m["id"]))
        if not keep: d.execute("UPDATE members SET last_lat=NULL, last_lng=NULL, last_loc_at=NULL WHERE id=?", (m["id"],))
        d.commit()
        flash("Saved", "toast")
        return redirect("/privacy")
    hist = d.execute("SELECT practice_date FROM checkins WHERE member_id=?", (m["id"],)).fetchall()
    return page(T["privacy"], tab="privacy", prefs=_privacy_prefs(m), hist=hist)
@app.route("/appearance", methods=["GET", "POST"])
@login_required
def appearance():
    """Me › Settings › Appearance (09.17): System, Light or Dark, saved per member."""
    m = me()
    if request.method == "POST":
        v = request.form.get("appearance", "")
        if v in APPEARANCES:
            d = db(); d.execute("UPDATE members SET appearance=? WHERE id=?", (v, m["id"])); d.commit()
            flash("Saved", "toast")
        return redirect("/appearance")
    return page(ui.APPEARANCE_PAGE, tab="appearance")
@app.route("/profile/delete", methods=["POST"])
@login_required
def delete_own_account():
    """Leaves this club. The row stays so history is not rewritten; the person is signed out."""
    d = db(); mid = me()["id"]
    if (request.form.get("confirm") or "") != "DELETE":
        flash("Type DELETE to confirm.", "toast")
        return redirect("/profile")
    d.execute("UPDATE members SET joined=0 WHERE id=?", (mid,))
    d.commit()
    session.clear()
    return redirect("/join")
@app.route("/profile/<int:mid>", methods=["GET"])
@login_required
def person_profile(mid):
    if mid == me()["id"]:
        return redirect("/profile")
    d = db()
    m = d.execute("SELECT * FROM members WHERE id=? AND COALESCE(role,'')!='system'", (mid,)).fetchone()
    if not m: abort(404)
    staff = bool(is_club_admin() or is_active_coach())
    prefs = _privacy_prefs(m)
    attendance_private = (not staff) and (not prefs["show_attendance"])
    hist = [] if attendance_private else d.execute("SELECT practice_date FROM checkins WHERE member_id=?", (mid,)).fetchall()
    month = today_pt().strftime("%Y-%m")
    cl = clearance(d, m) if staff else None
    cred = credential_dates(m) if staff else None
    needs = ""
    if staff and cl and not cl["ok"]:
        parts = []
        if (m["usawp_status"] or "") != "verified":
            parts.append("membership is pending")
        if not (cred and cred.get("safesport")):
            parts.append("SafeSport is missing")
        needs = ". ".join(parts[:2])
    return page(T["person"], tab="person", m=m, staff=staff, hist=hist, attendance_private=attendance_private,
        nmonth=sum(1 for h in hist if h["practice_date"].startswith(month)),
        cleared=bool(cl and cl["ok"]), needs=needs,
        safesport=(cred or {}).get("safesport") if cred else "",
        background=(cred or {}).get("background") if cred else "",
        message_href="/chat?c=%s&place=me" % dm_channel(me()["id"], mid),
        dm=dm_channel(me()["id"], mid), people=_merge_people(d, m) if staff else [])
@app.route("/profile/<int:mid>/role", methods=["POST"])
@login_required
def person_role(mid):
    if not is_club_admin() or mid == me()["id"]: abort(403)
    role = request.form.get("role") or ""
    d = db()
    if role == "admin":
        d.execute("UPDATE members SET is_admin=1 WHERE id=?", (mid,))
    elif role == "coach":
        d.execute("UPDATE members SET role='coach', is_admin=0 WHERE id=?", (mid,))
    elif role == "member":
        d.execute("UPDATE members SET role='athlete', is_admin=0 WHERE id=?", (mid,))
    else:
        abort(400)
    d.commit()
    return redirect("/profile/%d" % mid)
@app.route("/profile/<int:mid>/remove", methods=["POST"])
@login_required
def person_remove(mid):
    if not is_club_admin() or mid == me()["id"]: abort(403)
    db().execute("UPDATE members SET joined=0 WHERE id=?", (mid,))
    db().commit()
    flash("Removed from Grunions. Their account stays.", "toast")
    return redirect("/manage")
@app.route("/profile/<int:mid>/report", methods=["POST"])
@login_required
def person_report(mid):
    if mid == me()["id"]: abort(400)
    d = db()
    who = d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (mid,)).fetchone()
    if not who: abort(404)
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    name = ("%s %s" % (display_first(who), who["last"] or "")).strip()
    d.execute("""INSERT INTO club_requests(member_id, audience, topic, subject, status, created_at, updated_at, last_side, staff_replied)
        VALUES(?, 'board', 'other', ?, 'open', ?, ?, 'member', 0)""", (me()["id"], "Report %s" % name[:60], now, now))
    d.commit()
    flash("Sent to the Grunions admins.", "toast")
    return redirect("/profile/%d" % mid)
def _merge_people(d, person):
    phone = normalize_phone(person["phone"] or "")
    keep_name = ("%s %s" % (display_first(person), person["last"] or "")).strip()
    out = []
    for other in d.execute("SELECT * FROM members WHERE id!=? AND COALESCE(role,'')!='system'", (person["id"],)):
        chips = []
        other_phone = normalize_phone(other["phone"] or "")
        if phone and other_phone and phone == other_phone:
            chips.append("Same phone")
        if (other["last"] or "").strip().lower() and (other["last"] or "").strip().lower() == (person["last"] or "").strip().lower():
            chips.append("Similar name")
        name = ("%s %s" % (display_first(other), other["last"] or "")).strip()
        clubs = ""
        try:
            clubs = (other["other_clubs"] or "").strip()
        except (KeyError, IndexError):
            clubs = ""
        out.append({
            "id": other["id"], "name": name, "email": other["email"] or "", "phone": other["phone"] or "",
            "likely": bool(chips), "chips": " · ".join(chips), "other": clubs,
            "fields": {"name": name, "email": other["email"] or "—", "phone": other["phone"] or "—", "photo": "Their photo" if other["photo"] else "No photo"},
            "keep": {"name": keep_name, "email": person["email"] or "—", "phone": person["phone"] or "—", "photo": "This photo" if person["photo"] else "No photo"},
        })
    return out
def _ensure_merge_tables(d):
    d.execute("""CREATE TABLE IF NOT EXISTS merge_requests(id INTEGER PRIMARY KEY, kept_id INTEGER, other_id INTEGER, at TEXT, status TEXT)""")
    d.execute("""CREATE TABLE IF NOT EXISTS merge_undos(id INTEGER PRIMARY KEY, kept_id INTEGER, other_id INTEGER, snapshot TEXT, until TEXT, undone INTEGER DEFAULT 0)""")
@app.route("/profile/<int:mid>/details", methods=["POST"])
@login_required
def person_details(mid):
    if not is_club_admin() or mid == me()["id"]: abort(403)
    d = db()
    first = clean_legal(request.form.get("first"))
    last = clean_legal(request.form.get("last"))
    email = (request.form.get("email") or "").strip().lower()
    phone = normalize_phone(request.form.get("phone"))
    if not first or not last or not phone or not re.match(r"[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        flash("Check the name, email, and phone.", "toast")
        return redirect("/profile/%d" % mid)
    if d.execute("SELECT id FROM members WHERE email=? AND id!=?", (email, mid)).fetchone():
        flash("That email is already in use.", "toast")
        return redirect("/profile/%d" % mid)
    d.execute("UPDATE members SET first=?, last=?, preferred_first=?, email=?, phone=? WHERE id=?",
              (first, last, clean_preferred(request.form.get("preferred_first")), email, phone, mid))
    d.commit()
    flash("Saved. No email is sent from the preview.", "toast")
    return redirect("/profile/%d" % mid)
@app.route("/profile/<int:mid>/merge", methods=["POST"])
@login_required
def person_merge(mid):
    """Preview merge. The other login is parked and can be restored for 30 days. No email is sent."""
    if not is_club_admin(): abort(403)
    d = db()
    kept = d.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone()
    other = d.execute("SELECT * FROM members WHERE id=?", (request.form.get("other", type=int),)).fetchone()
    if not kept or not other or other["id"] == kept["id"]: abort(404)
    _ensure_merge_tables(d)
    clubs = ""
    try:
        clubs = (other["other_clubs"] or "").strip()
    except (KeyError, IndexError):
        clubs = ""
    if request.form.get("step") == "ask" or clubs:
        d.execute("INSERT INTO merge_requests(kept_id, other_id, at, status) VALUES(?,?,?, 'asked')", (kept["id"], other["id"], utc_stamp()))
        d.commit()
        flash("Request recorded. No email is sent from the preview.", "toast")
        return redirect("/profile/%d" % mid)
    use_other = request.form.get("keep_name") == "other"
    snapshot = json.dumps({
        "kept": {"first": kept["first"], "last": kept["last"], "preferred_first": kept["preferred_first"], "email": kept["email"], "phone": kept["phone"], "photo": kept["photo"]},
        "other": {"email": other["email"], "joined": other["joined"], "first": other["first"], "last": other["last"]},
    })
    until = (today_pt() + dt.timedelta(days=30)).isoformat()
    taken_email = other["email"]
    d.execute("UPDATE members SET email=?, joined=0 WHERE id=?", ("merged-%d@preview.regulars.invalid" % other["id"], other["id"]))
    if use_other:
        d.execute("UPDATE members SET first=?, last=?, preferred_first=? WHERE id=?", (other["first"], other["last"], other["preferred_first"], kept["id"]))
    if request.form.get("keep_email") == "other":
        d.execute("UPDATE members SET email=? WHERE id=?", (taken_email, kept["id"]))
    if request.form.get("keep_phone") == "other":
        d.execute("UPDATE members SET phone=? WHERE id=?", (other["phone"], kept["id"]))
    if request.form.get("keep_photo") == "other" and other["photo"]:
        d.execute("UPDATE members SET photo=? WHERE id=?", (other["photo"], kept["id"]))
    d.execute("INSERT INTO merge_undos(kept_id, other_id, snapshot, until) VALUES(?,?,?,?)", (kept["id"], other["id"], snapshot, until))
    d.commit()
    flash("Merged. Undo is available until %s. No email is sent from the preview." % until, "toast")
    return redirect("/profile/%d" % mid)
@app.route("/profile/merge/<int:uid>/undo", methods=["POST"])
@login_required
def person_merge_undo(uid):
    if not is_club_admin(): abort(403)
    d = db()
    _ensure_merge_tables(d)
    row = d.execute("SELECT * FROM merge_undos WHERE id=? AND undone=0", (uid,)).fetchone()
    if not row or row["until"] < today_pt().isoformat(): abort(404)
    snap = json.loads(row["snapshot"])
    kept, other = snap["kept"], snap["other"]
    d.execute("UPDATE members SET first=?, last=?, preferred_first=?, email=?, phone=?, photo=? WHERE id=?",
              (kept["first"], kept["last"], kept["preferred_first"], kept["email"], kept["phone"], kept["photo"], row["kept_id"]))
    d.execute("UPDATE members SET email=?, joined=? WHERE id=?", (other["email"], other["joined"], row["other_id"]))
    d.execute("UPDATE merge_undos SET undone=1 WHERE id=?", (uid,))
    d.commit()
    flash("Merge undone.", "toast")
    return redirect("/profile/%d" % row["kept_id"])

# ---------- unread badges ----------
def empty_unread():
    return {"team": 0, "coaches": 0, "chat": 0, "schedule": 0, "total": 0, "practices": {}}
def seed_chat_reads(d):
    """Baseline every member at the latest message so existing history is not a badge storm."""
    for ch in ("team", "coaches"):
        mx = d.execute("SELECT COALESCE(MAX(id),0) FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=?", (ch,)).fetchone()[0]
        d.execute("""INSERT OR IGNORE INTO chat_reads(member_id, channel, last_read)
            SELECT id, ?, ? FROM members WHERE COALESCE(role,'')!='system'""", (ch, mx))
def mark_chat_read(d, mid, channel):
    mx = d.execute("SELECT COALESCE(MAX(id),0) FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=?", (channel,)).fetchone()[0]
    had = d.execute("SELECT last_read FROM chat_reads WHERE member_id=? AND channel=?", (mid, channel)).fetchone()
    if mx and (not had or mx > int(had["last_read"] or 0)):
        # When the reader got this far: Seen by shows the time each person first saw your message.
        d.execute("INSERT OR IGNORE INTO chat_read_marks(member_id, channel, upto) VALUES(?,?,?)", (mid, channel, mx))
    d.execute("""INSERT INTO chat_reads(member_id, channel, last_read) VALUES(?,?,?)
        ON CONFLICT(member_id, channel) DO UPDATE SET last_read=MAX(chat_reads.last_read, excluded.last_read)""",
        (mid, channel, mx))
    d.commit()
def chat_unread_n(d, mid, channel):
    row = d.execute("SELECT last_read FROM chat_reads WHERE member_id=? AND channel=?", (mid, channel)).fetchone()
    if not row: return 0
    return d.execute("SELECT COUNT(*) FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=? AND id>? AND member_id!=?", (channel, row["last_read"], mid)).fetchone()[0]
def practice_chat_unread(pid):
    """New messages from others in this practice's chat since I last opened it (all of them if I never have)."""
    m = me()
    if not m or g.get("public_view"): return 0
    d = db(); ch = "practice:%d" % int(pid)
    row = d.execute("SELECT last_read FROM chat_reads WHERE member_id=? AND channel=?", (m["id"], ch)).fetchone()
    return d.execute("SELECT COUNT(*) FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=? AND id>? AND member_id!=?",
                     (ch, row["last_read"] if row else 0, m["id"])).fetchone()[0]
app.jinja_env.globals["practice_chat_unread"] = practice_chat_unread
def ensure_cancel_notices(d, mid):
    """One unseen cancel row per practice still on the schedule. Existing seen_at values stay put."""
    d.execute("""INSERT OR IGNORE INTO practice_notices(practice_id, member_id, kind, seen_at)
        SELECT id, ?, 'cancel', NULL FROM practices WHERE cancelled=1 AND """ + upcoming_where(), (mid, *upcoming_bounds()))
    if d.execute("SELECT changes()").fetchone()[0]: d.commit()
def flag_practice(d, pid, kind, actor_id):
    """Record a cancellation or edit. The person who made it has already seen it."""
    now = dt.datetime.now().isoformat(timespec="seconds")
    for r in d.execute("SELECT id FROM members WHERE COALESCE(role,'')!='system'"):
        seen = now if r["id"] == actor_id else None
        d.execute("""INSERT INTO practice_notices(practice_id, member_id, kind, seen_at) VALUES(?,?,?,?)
            ON CONFLICT(practice_id, member_id, kind) DO UPDATE SET seen_at=excluded.seen_at""",
            (pid, r["id"], kind, seen))
def mark_practice_seen(d, mid, pid):
    now = dt.datetime.now().isoformat(timespec="seconds")
    d.execute("UPDATE practice_notices SET seen_at=? WHERE member_id=? AND practice_id=? AND seen_at IS NULL", (now, mid, pid))
def compute_unread(d, member):
    mid = member["id"]
    staff = bool(member["is_admin"] or member["role"] == "coach")
    ensure_cancel_notices(d, mid)
    team = chat_unread_n(d, mid, "team")
    rooms = {coach_channel(d, sport["slug"]) for sport in coach_sports(d, member)}
    coaches = sum(chat_unread_n(d, mid, ch) for ch in rooms)
    rooms = {ch for ch in rooms if chat_enabled(d, ch)}
    coaches = sum(chat_unread_n(d, mid, ch) for ch in rooms)
    if is_board(member) and chat_enabled(d, "board"):
        coaches += chat_unread_n(d, mid, "board")
    rows = d.execute("""SELECT n.practice_id AS practice_id, COUNT(*) AS cnt FROM practice_notices n
        JOIN practices p ON p.id=n.practice_id
        WHERE n.member_id=? AND n.seen_at IS NULL AND """ + upcoming_where("p") + " GROUP BY n.practice_id", (mid, *upcoming_bounds())).fetchall()
    practices = {str(r["practice_id"]): r["cnt"] for r in rows}
    schedule = sum(practices.values())
    chat = team + coaches
    return {"team": team, "coaches": coaches, "chat": chat, "schedule": schedule, "total": chat + schedule, "practices": practices}
def unread_for_me():
    m = me()
    if not m: return empty_unread()
    if getattr(g, "_unread_mid", None) == m["id"]: return g._unread
    g._unread = compute_unread(db(), m)
    g._unread_mid = m["id"]
    return g._unread
app.jinja_env.globals.update(badges=unread_for_me)

# ---------- chat ----------
MSG_FROM = """FROM messages m JOIN members p ON p.id=m.member_id
  LEFT JOIN messages rm ON rm.id=m.reply_to LEFT JOIN members rp ON rp.id=rm.member_id"""
def msg_dict(r):
    deleted = bool(r["deleted"]) if "deleted" in r.keys() and r["deleted"] else False
    edited = bool(r["edited_at"]) if "edited_at" in r.keys() and r["edited_at"] else False
    mine = r["member_id"] == me()["id"]
    reply = None
    if "reply_to" in r.keys() and r["reply_to"] and "rfirst" in r.keys() and r["rfirst"]:
        who = display_first({"first": r["rfirst"], "last": r["rlast"], "preferred_first": r["rpref"]})
        if r["reply_deleted"]: text = "Message deleted"
        elif (r["reply_body"] or "").strip(): text = (r["reply_body"] or "").strip()[:140]
        elif r["reply_image"]: text = "Photo"
        else: text = ""
        reply = {"id": r["reply_to"], "who": "%s %s." % (who, (r["rlast"] or "")[:1]), "body": text}
    return {"id": r["id"], "uid": r["member_id"], "body": "" if deleted else (r["body"] or ""), "ann": bool(r["announcement"]), "at": _utc_iso(r["at"]),
            "ev": _is_event_msg(r) and not deleted,
            "who": f'{display_first(r)} {r["last"][:1]}.', "ini": initials(r), "mine": mine, "admin": bool(r["is_admin"]),
            "edited": edited and not deleted, "deleted": deleted,
            "deleted_at": (r["deleted_at"] if deleted and "deleted_at" in r.keys() else None) or None,
            "can_delete": (mine or bool(me()["is_admin"])) and not deleted,
            "reply": reply,
            "image": None if deleted or not r["image"] else {"thumb": f"/media/{r['id']}/thumb", "full": f"/media/{r['id']}/full",
                "w": r["image_w"] if "image_w" in r.keys() and r["image_w"] else None,
                "h": r["image_h"] if "image_h" in r.keys() and r["image_h"] else None}}
_REQ_EVENT = re.compile(r"^(Resolved by \S+( \S+)?|Reopened by \S+( \S+)?|\S+( \S+)? picked this up)$")
def _is_event_msg(r):
    """Status lines in a request thread (resolved, reopened, picked up) show as a centered event, not a chat bubble.
    New rows carry event=1; rows written before that column existed are recognised by their fixed wording."""
    keys = r.keys()
    if "event" in keys and r["event"]:
        return True
    ch = (r["channel"] if "channel" in keys else "") or ""
    return ch.startswith("req:") and not (r["image"] if "image" in keys else None) and bool(_REQ_EVENT.match((r["body"] or "").strip()))
def load_message(d, mid):
    return d.execute("""SELECT m.*, p.first, p.last, p.is_admin, p.preferred_first,
        rm.body AS reply_body, rm.deleted AS reply_deleted, rm.image AS reply_image,
        rp.first AS rfirst, rp.last AS rlast, rp.preferred_first AS rpref """ + MSG_FROM + " WHERE m.id=?", (mid,)).fetchone()
def valid_emoji(e):
    """One emoji, including a picker choice. Words and empty strings are not."""
    if not isinstance(e, str): return False
    e = e.strip()
    if not e or len(e) > 32: return False
    if re.search(r"[A-Za-z0-9]", e): return False
    return any(ord(c) > 127 for c in e)
def reply_target(d, ch, raw):
    try: rid = int(raw)
    except (TypeError, ValueError): return None
    src = d.execute("SELECT id, channel, deleted FROM messages WHERE id=?", (rid,)).fetchone()
    if not src or src["deleted"] or (src["channel"] or "team") != ch: return None
    return src["id"]
_CHANNEL_SLUG = re.compile(r"^[a-z0-9-]{1,40}$")
def parse_channel(ch):
    """team, coaches, practice:<id>, dm:<lo>:<hi>, ch:<slug>, ask:<slug>, grp:<slug>, or req:<id>."""
    ch = (ch or "").strip()
    if ch in ("team", "coaches", "board"):
        return ch
    if ch.startswith("coach:"):
        slug = ch.split(":", 1)[1]
        if _CHANNEL_SLUG.match(slug):
            try:
                return coach_channel(db(), slug)
            except Exception:
                return ch
    if ch.startswith("req:"):
        rid = ch.split(":", 1)[1]
        if rid.isdigit():
            return ch
    if ch.startswith("practice:"):
        pid = ch.split(":", 1)[1]
        if pid.isdigit():
            return ch
    if ch.startswith("dm:"):
        parts = ch.split(":")
        if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit() and int(parts[1]) < int(parts[2]):
            return ch
    for prefix in ("ch:", "ask:", "grp:"):
        if ch.startswith(prefix) and _CHANNEL_SLUG.match(ch[len(prefix):]):
            return ch
    return ""
def can_read(ch):
    ch = parse_channel(ch)
    if not ch or not me():
        return False
    if ch in ("coaches", "board") or ch.startswith("coach:"):
        if not chat_enabled(db(), ch): return False
    if ch == "coaches":
        return is_club_admin() or any(m["id"] == me()["id"] for m in coach_room_members(db(), legacy_coach_slug(db())))
    if ch == "board":
        return is_board()
    if ch.startswith("coach:"):
        return _can_read_coach_chat(ch)
    if ch.startswith("grp:"):
        return me()["id"] in group_member_ids(db(), ch)
    if ch in ("team",) or ch.startswith(("ch:", "ask:")):
        return True
    if ch.startswith("req:"):
        row = db().execute("SELECT * FROM club_requests WHERE id=?", (int(ch.split(":", 1)[1]),)).fetchone()
        return bool(row and _request_visible(row, me()))
    if ch.startswith("practice:"):
        return db().execute("SELECT 1 FROM practices WHERE id=?", (int(ch.split(":", 1)[1]),)).fetchone() is not None
    lo, hi = [int(x) for x in ch.split(":")[1:]]
    return me()["id"] in (lo, hi)
def migrate_chat_extras(d):
    """Additive chat tables. Existing messages and members stay put."""
    d.execute("""CREATE TABLE IF NOT EXISTS chat_mutes(
        member_id INTEGER NOT NULL, channel TEXT NOT NULL, until TEXT,
        PRIMARY KEY(member_id, channel))""")
    d.execute("""CREATE TABLE IF NOT EXISTS chat_channels(
        slug TEXT PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'official',
        created_by INTEGER, created_at TEXT)""")
    d.execute("""CREATE TABLE IF NOT EXISTS chat_follows(
        practice_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
        PRIMARY KEY(practice_id, member_id))""")
    d.execute("""CREATE TABLE IF NOT EXISTS chat_pins(
        member_id INTEGER NOT NULL, channel TEXT NOT NULL, at TEXT,
        PRIMARY KEY(member_id, channel))""")
    d.execute("""CREATE TABLE IF NOT EXISTS chat_hidden(
        member_id INTEGER NOT NULL, channel TEXT NOT NULL, reason TEXT, at_id INTEGER DEFAULT 0,
        PRIMARY KEY(member_id, channel))""")
    d.execute("""CREATE TABLE IF NOT EXISTS chat_blocks(
        member_id INTEGER NOT NULL, other_id INTEGER NOT NULL,
        PRIMARY KEY(member_id, other_id))""")
    d.execute("""CREATE TABLE IF NOT EXISTS club_requests(
        id INTEGER PRIMARY KEY,
        member_id INTEGER NOT NULL,
        audience TEXT NOT NULL,
        topic TEXT NOT NULL,
        subject TEXT NOT NULL,
        practice_id INTEGER,
        status TEXT NOT NULL DEFAULT 'open',
        assignee_id INTEGER,
        resolved_by INTEGER,
        resolved_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        last_side TEXT,
        staff_replied INTEGER NOT NULL DEFAULT 0,
        nudged_at TEXT, sport TEXT)""")
    req_cols = [r[1] for r in d.execute("PRAGMA table_info(club_requests)")]
    if req_cols and "sport" not in req_cols:
        d.execute("ALTER TABLE club_requests ADD COLUMN sport TEXT")
    if req_cols and "assignees" not in req_cols:  # A5 · 36: more than one person can pick a request up (JSON ids)
        d.execute("ALTER TABLE club_requests ADD COLUMN assignees TEXT")
    cols = [r[1] for r in d.execute("PRAGMA table_info(chat_channels)")]
    if cols and "rules" not in cols:
        d.execute("ALTER TABLE chat_channels ADD COLUMN rules TEXT")
def practice_chat_locked(d, ch):
    """A practice chat stays readable, and stops taking new messages 7 days after the practice."""
    if not (ch or "").startswith("practice:"):
        return False
    row = d.execute("SELECT date FROM practices WHERE id=?", (int(ch.split(":", 1)[1]),)).fetchone()
    if not row or not row["date"]:
        return False
    try:
        day = dt.date.fromisoformat(str(row["date"])[:10])
    except ValueError:
        return False
    return day < today_pt() - dt.timedelta(days=7)
def dm_channel(a, b):
    lo, hi = sorted((int(a), int(b)))
    return "dm:%d:%d" % (lo, hi)
PREVIEW_PEOPLE = (
    ("Mira", "Solano", "mira.solano@preview.regulars.invalid", "coach", 0),
    ("Jonah", "Peck", "jonah.peck@preview.regulars.invalid", "athlete", 1),
    ("Adele", "Voss", "adele.voss@preview.regulars.invalid", "athlete", 0),
    ("Priya", "Nand", "priya.nand@preview.regulars.invalid", "athlete", 0),
    ("Theo", "March", "theo.march@preview.regulars.invalid", "athlete", 0),
    ("Lena", "Ortiz", "lena.ortiz@preview.regulars.invalid", "athlete", 0),
    ("Noah", "Kim", "noah.kim@preview.regulars.invalid", "athlete", 0),
    ("Sasha", "Reed", "sasha.reed@preview.regulars.invalid", "athlete", 0),
)
ELI_PREVIEW_EMAIL = "ejoernc@gmail.com"
def seed_preview_club(d):
    """Fictional people for the pull-request preview disk. Never runs anywhere else, and never deletes rows."""
    if os.environ.get("IS_PULL_REQUEST") != "true":
        return {"ran": False, "promoted": False, "people": 0}
    ids = {}
    for first, last, email, role, admin in PREVIEW_PEOPLE:
        row = d.execute("SELECT id FROM members WHERE email=?", (email,)).fetchone()
        if row:
            ids[email] = row["id"]
            d.execute("UPDATE members SET role=?, is_admin=?, joined=1 WHERE id=?", (role, admin, row["id"]))
        else:
            cur = d.execute("""INSERT INTO members(first,last,email,phone,is_admin,role,preferred_first,joined)
                VALUES(?,?,?,?,?,?,?,1)""", (first, last, email, "555-0199", admin, role, first))
            ids[email] = cur.lastrowid
    day = today_pt()
    ahead = 0 if day.weekday() == 1 else (1 - day.weekday()) % 7
    when = (day + dt.timedelta(days=ahead)).isoformat()
    practice = d.execute("SELECT id FROM practices WHERE location=?", ("Preview Pool",)).fetchone()
    if practice:
        pid = practice["id"]
        try:
            d.execute("UPDATE practices SET date=?, start='19:00', end='20:30', sport='Water Polo', title='Preview practice' WHERE id=?", (when, pid))
        except sqlite3.IntegrityError:
            pass
    else:
        pid = d.execute("""INSERT INTO practices(date,start,end,location,address,note,sport,title)
            VALUES(?,?,?,?,?,?,?,?)""", (when, "19:00", "20:30", "Preview Pool", "1 Preview Way",
            "Preview only. Not a real Grunions practice.", "Water Polo", "Preview practice")).lastrowid
    for mid in ids.values():
        d.execute("INSERT OR IGNORE INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (pid, mid))
    lineup = d.execute("SELECT id FROM lineup_events WHERE title=?", ("Preview harbor weekend",)).fetchone()
    if not lineup:
        d.execute("""INSERT INTO lineup_events(kind, title, date, city, venue, start, description)
            VALUES('Team trip','Preview harbor weekend',?,'Long Beach','Preview Pool','09:00','Preview only.')""", (when,))
    def say(email, channel, body, at=None):
        row = d.execute("SELECT id FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=? AND body=?", (channel, body)).fetchone()
        if row:
            return row["id"]
        cur = d.execute("INSERT INTO messages(member_id, body, channel, at) VALUES(?,?,?,?)",
                        (ids[email], body, channel, at or utc_stamp()))
        return cur.lastrowid
    def react(message_id, email, emoji):
        if message_id:
            d.execute("INSERT OR IGNORE INTO reactions(message_id, member_id, emoji) VALUES(?,?,?)", (message_id, ids[email], emoji))
    def past_practice(days_ago, location, title, going_emails):
        when = (day - dt.timedelta(days=days_ago)).isoformat()
        row = d.execute("SELECT id FROM practices WHERE location=?", (location,)).fetchone()
        if row:
            ppid = row["id"]
        else:
            ppid = d.execute("""INSERT INTO practices(date,start,end,location,address,note,sport,title)
                VALUES(?,?,?,?,?,?,?,?)""", (when, "19:00", "20:30", location, "1 Preview Way",
                "Preview only. Not a real Grunions practice.", "Water Polo", title)).lastrowid
        for email in ids:
            d.execute("INSERT OR IGNORE INTO rsvps(practice_id, member_id, going) VALUES(?,?,?)",
                      (ppid, ids[email], 1 if email in going_emails else 0))
        return ppid, when + "T19:40:00+00:00"
    north, north_at = past_practice(16, "Preview lane north", "Preview Tuesday practice",
                                    {"mira.solano@preview.regulars.invalid", "jonah.peck@preview.regulars.invalid", "adele.voss@preview.regulars.invalid"})
    south, south_at = past_practice(10, "Preview lane south", "Preview Friday practice",
                                    {"theo.march@preview.regulars.invalid", "lena.ortiz@preview.regulars.invalid", "noah.kim@preview.regulars.invalid"})
    west, west_at = past_practice(3, "Preview lane west", "Preview recent practice",
                                  {"sasha.reed@preview.regulars.invalid", "mira.solano@preview.regulars.invalid", "priya.nand@preview.regulars.invalid"})
    say("jonah.peck@preview.regulars.invalid", "team", "Preview: caps at the pool tonight.")
    say("priya.nand@preview.regulars.invalid", "team", "Preview: I can bring an extra cap.")
    last = say("lena.ortiz@preview.regulars.invalid", "team", "Preview: see you at Preview Pool.")
    react(last, "noah.kim@preview.regulars.invalid", "👍")
    for slug in ("water-polo", "womens-open", "social"):
        d.execute("""INSERT OR IGNORE INTO chat_channels(slug, title, kind, created_by, created_at)
            VALUES(?,?,'official',?,?)""", (slug, slug, ids["mira.solano@preview.regulars.invalid"], utc_stamp()))
    d.execute("INSERT OR IGNORE INTO practice_coaches(practice_id, member_id, is_lead) VALUES(?,?,1)",
              (pid, ids["mira.solano@preview.regulars.invalid"]))
    say("mira.solano@preview.regulars.invalid", "ch:water-polo", "Preview: lanes 3 and 4 tonight.")
    say("theo.march@preview.regulars.invalid", "ch:water-polo", "Preview: I'll take lane 3.")
    say("lena.ortiz@preview.regulars.invalid", "ch:womens-open", "Preview: who's in for Coastal Cup?")
    say("jonah.peck@preview.regulars.invalid", "ch:social", "Preview: happy hour Friday.")
    if not d.execute("SELECT 1 FROM club_requests WHERE subject='Drop-in next month'").fetchone():
        now = utc_stamp()
        rid = d.execute("""INSERT INTO club_requests(member_id, audience, topic, subject, status, created_at, updated_at, last_side, staff_replied)
            VALUES(?,?, 'membership', 'Drop-in next month', 'open', ?, ?, 'member', 0)""",
            (ids["adele.voss@preview.regulars.invalid"], "coaches", now, now)).lastrowid
        say("adele.voss@preview.regulars.invalid", "req:%d" % rid, "Preview: can I switch to drop-in next month?")
    def preview_request(subject, audience, email, status, days_ago, resolver=None):
        if d.execute("SELECT 1 FROM club_requests WHERE subject=?", (subject,)).fetchone():
            return
        stamp = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days_ago)).isoformat()
        resolved_by = ids.get(resolver) if resolver else None
        d.execute("""INSERT INTO club_requests(member_id, audience, topic, subject, status, created_at, updated_at, last_side, staff_replied, resolved_by, resolved_at)
            VALUES(?,?, 'other', ?, ?, ?, ?, ?, ?, ?, ?)""",
            (ids[email], audience, subject, status, stamp, stamp,
             "staff" if status == "resolved" else "member", 1 if status == "resolved" else 0,
             resolved_by, stamp if status == "resolved" else None))
    preview_request("Pool key for Saturday", "coaches", "adele.voss@preview.regulars.invalid", "open", 0)
    preview_request("Does my trial end this week?", "board", "jonah.peck@preview.regulars.invalid", "open", 1)
    preview_request("Typo in my waiver name", "board", "lena.ortiz@preview.regulars.invalid", "resolved", 8, "mira.solano@preview.regulars.invalid")
    preview_request("Monthly vs drop-in", "coaches", "theo.march@preview.regulars.invalid", "resolved", 10, "mira.solano@preview.regulars.invalid")
    say("mira.solano@preview.regulars.invalid", "coaches", "Preview: Adele asked about drop-in. I said yes.")
    try:
        import clubadmin
        clubadmin.ensure(d)
        for slug, emails in (("water-polo", ("mira.solano@preview.regulars.invalid",)), ("pool-swimming", ("mira.solano@preview.regulars.invalid",))):
            program = d.execute("SELECT id FROM programs WHERE slug=?", (slug,)).fetchone()
            if not program:
                continue
            for email in emails:
                d.execute("INSERT OR IGNORE INTO program_coaches(program_id, member_id) VALUES(?,?)", (program["id"], ids[email]))
        d.execute("UPDATE members SET board_member=1, is_admin=1 WHERE email=?", ("priya.nand@preview.regulars.invalid",))
    except Exception:
        pass
    say("mira.solano@preview.regulars.invalid", "coach:water-polo", "Preview: coaches meet at the shallow end.")
    say("priya.nand@preview.regulars.invalid", "board", "Preview: board notes stay in this room.")
    say("jonah.peck@preview.regulars.invalid", "grp:carpool", "Preview: I can take two on Thursday.")
    say("sasha.reed@preview.regulars.invalid", "grp:carpool", "Preview: I'll ride with Jonah.")
    pch = "practice:%d" % pid
    say("mira.solano@preview.regulars.invalid", pch, "Preview: warm up is in the shallow end.")
    say("theo.march@preview.regulars.invalid", pch, "Preview: I'll be there by 6:40.")
    say("mira.solano@preview.regulars.invalid", "practice:%d" % north, "Preview: good set tonight.", north_at)
    say("adele.voss@preview.regulars.invalid", "practice:%d" % north, "Preview: leaving now.", north_at)
    say("theo.march@preview.regulars.invalid", "practice:%d" % south, "Preview: short practice, see you Friday.", south_at)
    say("lena.ortiz@preview.regulars.invalid", "practice:%d" % west, "Preview: running ten minutes late.", west_at)
    say("mira.solano@preview.regulars.invalid", dm_channel(ids["mira.solano@preview.regulars.invalid"], ids["jonah.peck@preview.regulars.invalid"]),
        "Preview: can you open the gate?")
    say("priya.nand@preview.regulars.invalid", dm_channel(ids["priya.nand@preview.regulars.invalid"], ids["adele.voss@preview.regulars.invalid"]),
        "Preview: want a ride at 6:31?")
    say("noah.kim@preview.regulars.invalid", dm_channel(ids["noah.kim@preview.regulars.invalid"], ids["sasha.reed@preview.regulars.invalid"]),
        "Preview: thanks, see you at the pool.")
    promoted = False
    eli = d.execute("SELECT id, is_admin FROM members WHERE lower(email)=?", (ELI_PREVIEW_EMAIL,)).fetchone()
    if eli:
        if not eli["is_admin"]:
            d.execute("UPDATE members SET is_admin=1, role='coach' WHERE id=?", (eli["id"],))
            promoted = True
        else:
            d.execute("UPDATE members SET role='coach' WHERE id=? AND COALESCE(role,'')!='coach'", (eli["id"],))
        program = d.execute("SELECT id FROM programs WHERE slug='water-polo'").fetchone()
        if program:
            d.execute("INSERT OR IGNORE INTO program_coaches(program_id, member_id) VALUES(?,?)", (program["id"], eli["id"]))
        d.execute("INSERT OR IGNORE INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (pid, eli["id"]))
        d.execute("""UPDATE practices SET lat=?, lng=?, address=?,
            social_kind=?, social_place=?, social_address=?, social_time=?, social_when=?,
            social2_kind=?, social2_place=?, social2_address=?, social2_time=?
            WHERE id=?""",
            (33.731441, -118.027846, "15871 Springdale St, Huntington Beach, CA 92649",
             "Dinner,Drinks", "The Harp", "130 Main St", "21:00", "after",
             "Coffee", "Preview Cafe", "12 Preview Way", "21:30", pid))
        early_day = (day + dt.timedelta(days=1)).isoformat()
        early = d.execute("SELECT id FROM practices WHERE location='Preview lane early'").fetchone()
        if early:
            early_id = early["id"]
            d.execute("""UPDATE practices SET date=?, start='07:00', end='08:00', title='Preview early practice',
                social_kind=?, social_place=?, social_address=?, social_time=?, social_when=? WHERE id=?""",
                (early_day, "Coffee", "Preview Cafe", "12 Preview Way", "06:30", "before", early_id))
        else:
            early_id = d.execute("""INSERT INTO practices(date,start,end,location,address,note,sport,title,lat,lng,
                social_kind,social_place,social_address,social_time,social_when)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (early_day, "07:00", "08:00", "Preview lane early", "12 Preview Way",
                 "Preview only. Not a real Grunions practice.", "Water Polo", "Preview early practice",
                 33.731441, -118.027846, "Coffee", "Preview Cafe", "12 Preview Way", "06:30", "before")).lastrowid
        d.execute("INSERT OR IGNORE INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (early_id, eli["id"]))
        for email in ("mira.solano@preview.regulars.invalid", "jonah.peck@preview.regulars.invalid", "adele.voss@preview.regulars.invalid"):
            if email in ids:
                d.execute("INSERT OR IGNORE INTO social_joins(practice_id, member_id) VALUES(?,?)", (early_id, ids[email]))
                d.execute("INSERT OR IGNORE INTO social_joins(practice_id, member_id) VALUES(?,?)", (pid, ids[email]))
        for past_id in (north, south, west):
            d.execute("INSERT OR IGNORE INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (past_id, eli["id"]))
            d.execute("INSERT OR IGNORE INTO chat_follows(practice_id, member_id) VALUES(?,?)", (past_id, eli["id"]))
        closed_when = (day - dt.timedelta(days=20)).isoformat()
        closed = d.execute("SELECT id FROM practices WHERE location='Preview pool closed'").fetchone()
        if not closed:
            closed_id = d.execute("""INSERT INTO practices(date,start,end,location,address,note,sport,title,cancelled,cancel_reason)
                VALUES(?,?,?,?,?,?,?,?,1,'pool closed')""", (closed_when, "19:00", "20:30", "Preview pool closed", "1 Preview Way",
                "Preview only.", "Water Polo", "Cancelled preview")).lastrowid
        else:
            closed_id = closed["id"]
        d.execute("INSERT OR IGNORE INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)", (closed_id, eli["id"]))
        say("mira.solano@preview.regulars.invalid", "practice:%d" % closed_id, "Preview: pool closed.")
        harbor = d.execute("SELECT id FROM lineup_events WHERE title='Harbor Invitational'").fetchone()
        if not harbor:
            harbor_id = d.execute("""INSERT INTO lineup_events(kind, title, date, city, venue, start, description)
                VALUES('Team trip','Harbor Invitational',?,'Long Beach','Preview Pool','09:00','Photos from the weekend')""",
                ((day - dt.timedelta(days=12)).isoformat(),)).lastrowid
        else:
            harbor_id = harbor["id"]
        try:
            d.execute("INSERT OR IGNORE INTO lineup_rsvps(event_id, member_id, going, state) VALUES(?,?,1,'going')", (harbor_id, eli["id"]))
        except sqlite3.OperationalError:
            pass
        channel = dm_channel(eli["id"], ids["adele.voss@preview.regulars.invalid"])
        if not d.execute("SELECT 1 FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=? AND body LIKE 'Preview: Eli,%'", (channel,)).fetchone():
            d.execute("INSERT INTO messages(member_id, body, channel) VALUES(?,?,?)",
                      (ids["adele.voss@preview.regulars.invalid"], "Preview: Eli, this direct chat is sample data on the preview.", channel))
        def hold_unread(channel_name):
            mx = d.execute("SELECT COALESCE(MAX(id),0) FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=? AND COALESCE(deleted,0)=0", (channel_name,)).fetchone()[0]
            if not mx:
                return
            d.execute("""INSERT INTO chat_reads(member_id, channel, last_read) VALUES(?,?,?)
                ON CONFLICT(member_id, channel) DO UPDATE SET last_read=excluded.last_read""",
                      (eli["id"], channel_name, max(0, mx - 1)))
        for channel_name in ("team", "ch:water-polo", "ch:womens-open", "practice:%d" % pid, channel):
            hold_unread(channel_name)
    d.commit()
    return {"ran": True, "promoted": promoted, "people": len(PREVIEW_PEOPLE)}
def member_brief(m):
    photo = ""
    try:
        if "photo" in m.keys(): photo = m["photo"] or ""
    except (AttributeError, TypeError):
        photo = ""
    return {"id": m["id"], "name": ("%s %s" % (display_first(m), m["last"] or "")).strip(),
            "initials": initials(m), "photo": ("/avatar/%d?v=%s" % (m["id"], photo)) if photo else ""}
def seen_summary(d, channel, message_id, sender_id):
    """Who else in the channel has a last-read at or past this message. The sender is never counted.
    One query supplies the audience and the reads, so the count cannot change mid-computation.
    Coaches counts coaches and admins. Team counts every member."""
    if not message_id: return None
    where = ""
    if channel == "coaches":
        where = "AND (COALESCE(m.role,'')='coach' OR COALESCE(m.is_admin,0)=1)"
    rows = d.execute("""SELECT m.id, m.first, m.last, m.preferred_first, m.photo,
        COALESCE(r.last_read,0) AS last_read
        FROM members m
        LEFT JOIN chat_reads r ON r.member_id=m.id AND r.channel=?
        WHERE COALESCE(m.role,'')!='system' """ + where + " ORDER BY m.id", (channel,)).fetchall()
    others = [m for m in rows if m["id"] != sender_id]
    if not others: return None
    others.sort(key=lambda m: (display_first(m).casefold(), (m["last"] or "").casefold(), m["id"]))
    mid = int(message_id)
    seen = [member_brief(m) for m in others if int(m["last_read"] or 0) >= mid]
    # Seen by (library Body / People · Mode=Seen): each person with the time they first saw it, newest last.
    when = {r["member_id"]: r["at"] for r in d.execute("""SELECT member_id, MIN(at) AS at FROM chat_read_marks
        WHERE channel=? AND upto>=? GROUP BY member_id""", (channel, mid))}
    for p in seen: p["at"] = _utc_iso(when[p["id"]]) if when.get(p["id"]) else ""
    seen.sort(key=lambda p: p["at"] or "")
    n, total = len(seen), len(others)
    label = "Seen by everyone" if n == total else "Seen by %d" % n
    return {"id": mid, "n": n, "total": total, "label": label, "seen": seen}
def latest_seen(d, channel):
    """Seen by sits under YOUR last message (library Chat message · Show seen), even when others wrote after it."""
    who = me()
    if not who: return None
    latest = d.execute("""SELECT id, member_id FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=? AND COALESCE(deleted,0)=0
        AND member_id=? ORDER BY id DESC LIMIT 1""", (channel, who["id"])).fetchone()
    if not latest: return None
    seen = seen_summary(d, channel, latest["id"], latest["member_id"])
    return seen if seen and seen["n"] else None  # nobody yet: no "Seen by 0" line
def reactions_for_ids(d, ids):
    """Reaction pills for these messages, so the thread can paint them with the bubble."""
    out = {}
    ids = [int(i) for i in ids if i]
    if not ids: return out
    marks = ",".join("?" * len(ids))
    me_id = me()["id"]
    for x in d.execute("""SELECT message_id, emoji, COUNT(*) n, SUM(member_id=?) mine FROM reactions
        WHERE message_id IN (%s) GROUP BY message_id, emoji""" % marks, (me_id, *ids)):
        out.setdefault(str(x["message_id"]), {})[x["emoji"]] = {"n": x["n"], "mine": bool(x["mine"])}
    return out
def with_seen(d, channel, rows, info=None):
    if info is None: info = latest_seen(d, channel)
    rx = reactions_for_ids(d, [r["id"] for r in rows])
    out = []
    poll_ids = [r["poll_id"] for r in rows if "poll_id" in r.keys() and r["poll_id"]]
    poll_html = {}
    if poll_ids:
        import polls, components
        for pid in set(poll_ids):
            p = polls.get(d, pid)
            if p: poll_html[pid] = str(components.poll_card(poll_summary(d, p), compact=True))
    for r in rows:
        item = msg_dict(r)
        item["rx"] = {} if item["deleted"] else rx.get(str(item["id"]), {})
        if "poll_id" in r.keys() and r["poll_id"] and not item["deleted"] and r["poll_id"] in poll_html:
            item["poll"] = poll_html[r["poll_id"]]
        if info and int(item["id"]) == int(info["id"]): item["seen"] = info
        out.append(item)
    return out
def _utc_iso(raw):
    """Message times go to the browser as one ISO form. Some rows already end in Z (preview seed); never add a second."""
    raw = str(raw or "").strip()
    if not raw:
        return ""
    raw = raw.replace(" ", "T").replace("+00:00", "Z")
    return raw if raw.endswith("Z") else raw + "Z"
def utc_stamp():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
def deleted_cutoff():
    """A deleted placeholder stays for five minutes, then leaves the feed."""
    return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=5)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
FRESH_DELETE = "(COALESCE(m.deleted,0)=0 OR (m.deleted_at IS NOT NULL AND m.deleted_at > ?))"
def messages_json(rows, seen):
    resp = jsonify(rows)
    if seen:
        resp.headers["X-Chat-Seen"] = json.dumps(
            {"id": seen["id"], "n": seen["n"], "total": seen["total"], "label": seen["label"]},
            separators=(",", ":"))
    else:
        resp.headers["X-Chat-Seen"] = "null"
    return resp
PHOTO_TYPES = "JPG, PNG, GIF, WEBP, or HEIC"
def photo_reject(kind=""):
    """A clear reason for a chat photo the app will not keep. Live Photos and ProRAW are named."""
    if kind == "video":
        return "Live Photo videos aren't supported. Send the still photo. Use a %s photo." % PHOTO_TYPES
    if kind == "proraw":
        return "ProRAW isn't supported. Export it as a JPEG or HEIC still. Use a %s photo." % PHOTO_TYPES
    return "That photo isn't supported. Use a %s photo." % PHOTO_TYPES
def _photo_container(data):
    """Brand of a container Pillow may not open. HEIC sequences count as HEIF stills."""
    if len(data) >= 12 and data[4:8] == b"ftyp":
        brand = data[8:min(len(data), 64)]
        if any(tok in brand for tok in (b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1", b"heim", b"heis", b"hevm", b"hevs")):
            return "heif"
        if b"qt  " in brand or b"mp4" in brand or b"isom" in brand:
            return "video"
    if data[:4] in (b"II*\x00", b"MM\x00*") and b"DNG" in data[:1024]:
        return "proraw"
    return ""
def _heif_opener():
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
        return pillow_heif
    except ImportError:
        return None
def _open_heif_still(data):
    """Primary still from a HEIC/HEIF file, including a sequence. Later frames are not kept."""
    heif = _heif_opener()
    if heif is None:
        raise ValueError(photo_reject())
    try:
        opened = heif.open_heif(io.BytesIO(data))
        frame = opened[0] if len(opened) else opened
        return frame.to_pillow()
    except Exception:
        raise ValueError(photo_reject())
def save_image(f, limit=None):
    """Validate + re-encode an upload. Returns stored base name. Strips metadata, fixes rotation, resizes (max 1600px, thumb 480px).
    HEIC and HEIF become JPEG so every browser can show them. Other stills stay WebP. Animated GIFs stay GIFs."""
    from PIL import Image, ImageOps
    _heif_opener()
    cap = limit or MAX_UPLOAD
    data = f.read(cap + 1)
    if len(data) > cap:
        raise ValueError("Photos only, up to 20 MB." if cap > MAX_UPLOAD else "Image is larger than 8 MB.")
    filename = (getattr(f, "filename", "") or "").lower()
    container = _photo_container(data)
    im = None
    fmt = ""
    try:
        im = Image.open(io.BytesIO(data)); fmt = (im.format or "").upper(); im.load()
    except Exception:
        im = None
    if im is None and (container == "heif" or filename.endswith((".heic", ".heif"))):
        im = _open_heif_still(data); fmt = "HEIF"
    if im is None:
        if container == "video" or filename.endswith((".mov", ".mp4")):
            raise ValueError(photo_reject("video"))
        if container == "proraw" or filename.endswith(".dng"):
            raise ValueError(photo_reject("proraw"))
        raise ValueError(photo_reject())
    heif = fmt in ("HEIF", "HEIC") or container == "heif" or filename.endswith((".heic", ".heif"))
    if not heif and fmt not in ("JPEG", "PNG", "GIF", "WEBP"):
        if fmt in ("TIFF", "DNG") or container == "proraw":
            raise ValueError(photo_reject("proraw"))
        raise ValueError(photo_reject())
    os.makedirs(UPLOADS, exist_ok=True); name = secrets.token_hex(12)
    if fmt == "GIF" and getattr(im, "is_animated", False) and len(data) <= cap and not heif:
        open(os.path.join(UPLOADS, name + ".gif"), "wb").write(data); ext = "gif"   # keep animation
    else:
        im = ImageOps.exif_transpose(im) or im
        if heif:
            try:
                im = im.convert("RGB")
            except Exception:
                raise ValueError(photo_reject())
            im.thumbnail((1600, 1600))
            # JPEG without an EXIF block drops orientation tags and GPS.
            im.save(os.path.join(UPLOADS, name + ".jpg"), "JPEG", quality=85, optimize=True)
            ext = "jpg"
        else:
            im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") and fmt in ("PNG", "WEBP", "GIF") else "RGB")
            im.thumbnail((1600, 1600)); im.save(os.path.join(UPLOADS, name + ".webp"), "WEBP", quality=85); ext = "webp"
    th = Image.open(os.path.join(UPLOADS, f"{name}.{ext}")); th = th.convert("RGBA" if th.mode in ("RGBA", "P") else "RGB"); th.thumbnail((480, 480))
    th.save(os.path.join(UPLOADS, name + "_t.webp"), "WEBP", quality=80)
    return f"{name}.{ext}"
def chat_thumb_size(filename):
    """Pixel size of the chat thumbnail, so the thread can reserve the box before the file loads."""
    base = os.path.basename(str(filename or ""))
    if not base: return None, None
    stem = base.rsplit(".", 1)[0]
    for name in (stem + "_t.webp", base):
        path = os.path.join(UPLOADS, name)
        if not os.path.isfile(path): continue
        try:
            from PIL import Image
            with Image.open(path) as im:
                w, h = im.size
            if w > 0 and h > 0: return int(w), int(h)
        except Exception:
            continue
    return None, None
def save_banner(f):
    """Event banner: center-crop to 3:2, longest edge 1600, stored on the uploads disk."""
    from PIL import Image, ImageOps
    try:
        import pillow_heif; pillow_heif.register_heif_opener()
    except ImportError: pass
    data = f.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD: raise ValueError("Image is larger than 8 MB.")
    try:
        im = Image.open(io.BytesIO(data)); fmt = (im.format or "").upper(); im.load()
    except Exception: raise ValueError("That file isn't a supported image.")
    if fmt not in ("JPEG", "PNG", "GIF", "WEBP", "HEIF", "HEIC"): raise ValueError("Use JPG, PNG, GIF, WEBP or HEIC.")
    im = ImageOps.exif_transpose(im)
    im = im.convert("RGB")
    w, h = im.size
    if w < 1 or h < 1: raise ValueError("That file isn't a supported image.")
    if w / h > 1.5:
        nw = int(round(h * 1.5)); left = max(0, (w - nw) // 2); im = im.crop((left, 0, left + nw, h))
    elif h / w > (2 / 3):
        nh = int(round(w / 1.5)); top = max(0, (h - nh) // 2); im = im.crop((0, top, w, top + nh))
    im.thumbnail((1600, 1600))
    os.makedirs(UPLOADS, exist_ok=True); name = secrets.token_hex(12)
    im.save(os.path.join(UPLOADS, name + ".webp"), "WEBP", quality=82)
    return name + ".webp"
def save_email_image(f):
    """Email image block: keeps the shape, longest edge 1200, JPEG (every mail app shows it)."""
    from PIL import Image, ImageOps
    try:
        import pillow_heif; pillow_heif.register_heif_opener()
    except ImportError: pass
    data = f.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD: raise ValueError("Image is larger than 8 MB.")
    try:
        im = Image.open(io.BytesIO(data)); fmt = (im.format or "").upper(); im.load()
    except Exception: raise ValueError("That file isn't a supported image.")
    if fmt not in ("JPEG", "PNG", "GIF", "WEBP", "HEIF", "HEIC"): raise ValueError("Use JPG, PNG, GIF, WEBP or HEIC.")
    im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((1200, 1200))
    os.makedirs(UPLOADS, exist_ok=True); name = "em_" + secrets.token_hex(12) + ".jpg"
    im.save(os.path.join(UPLOADS, name), "JPEG", quality=85, optimize=True)
    return name
@app.route("/email-image/<name>")
def email_image(name):
    """Public on purpose: mail apps load it without signing in. Names are random and only email images are served."""
    if not re.fullmatch(r"em_[0-9a-f]{24}\.jpg", name or ""): abort(404)
    fn = _stored_file(name)
    if not fn: abort(404)
    from flask import send_from_directory
    resp = send_from_directory(UPLOADS, fn, max_age=31536000)
    resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return resp
@app.route("/media/<int:mid>/<kind>")
@login_required
def media(mid, kind):
    r = db().execute("SELECT channel, image, deleted FROM messages WHERE id=?", (mid,)).fetchone()
    if not r or not r["image"] or r["deleted"] or kind not in ("thumb", "full"): abort(404)
    if not can_read(r["channel"]): abort(403)
    from flask import send_from_directory
    fn = r["image"].rsplit(".", 1)[0] + "_t.webp" if kind == "thumb" else r["image"]
    resp = send_from_directory(UPLOADS, fn, max_age=86400); resp.headers["Cache-Control"] = "private, max-age=86400"; return resp
def _stored_file(name):
    base = os.path.basename(str(name or ""))
    if not base or base != name or not os.path.isfile(os.path.join(UPLOADS, base)): return None
    return base
@app.route("/avatar/<int:mid>")
@login_required
def avatar(mid):
    r = db().execute("SELECT photo FROM members WHERE id=?", (mid,)).fetchone()
    fn = _stored_file(r["photo"] if r else "")
    if not fn: abort(404)
    resp = send_from_directory(UPLOADS, fn, max_age=86400)
    resp.headers["Cache-Control"] = "private, max-age=86400"
    return resp
@app.route("/practice-image/<int:pid>")
@login_required
def practice_image(pid):
    r = db().execute("SELECT image FROM practices WHERE id=?", (pid,)).fetchone()
    fn = _stored_file(r["image"] if r else "")
    if not fn: abort(404)
    resp = send_from_directory(UPLOADS, fn, max_age=86400)
    resp.headers["Cache-Control"] = "private, max-age=86400"
    return resp
def apply_practice_image(d, pid):
    """Replace or remove the Home-card image. An empty upload leaves the current picture."""
    f = request.files.get("image")
    if f and f.filename:
        d.execute("UPDATE practices SET image=? WHERE id=?", (save_image(f), pid))
        return True
    if request.form.get("image_clear"):
        d.execute("UPDATE practices SET image='' WHERE id=?", (pid,))
        return True
    return False
@app.errorhandler(413)
def too_big(e): return jsonify(error="Image is larger than 8 MB."), 413
@app.route("/api/messages/<int:mid>/react", methods=["POST"])
@login_required
def react(mid):
    d = db(); r = d.execute("SELECT channel, deleted FROM messages WHERE id=?", (mid,)).fetchone()
    if not r: abort(404)
    ch = r["channel"] or "team"
    if not can_read(ch): abort(403)
    if r["deleted"]: return jsonify(error="This message was deleted"), 400
    e = (request.get_json(silent=True) or {}).get("emoji")
    if not valid_emoji(e): return jsonify(error="unsupported emoji"), 400
    have = [row["emoji"] for row in d.execute("SELECT emoji FROM reactions WHERE message_id=? AND member_id=?", (mid, me()["id"]))]
    d.execute("DELETE FROM reactions WHERE message_id=? AND member_id=?", (mid, me()["id"]))
    if have != [e]:
        d.execute("INSERT INTO reactions VALUES(?,?,?)", (mid, me()["id"], e))
    d.commit(); return jsonify(reactions_for(d, ch).get(str(mid), {}))
@app.route("/api/messages/<int:mid>/reactors")
@login_required
def reactors(mid):
    d = db(); r = d.execute("SELECT channel FROM messages WHERE id=?", (mid,)).fetchone()
    if not r: abort(404)
    ch = r["channel"] or "team"
    if not can_read(ch): abort(403)
    e = request.args.get("emoji") or ""
    # Who reacted (A5 · 28): every reaction on the message, in the order people reacted, each with its emoji.
    # ?emoji= narrows to one.
    rows = d.execute("""SELECT p.id, p.first, p.last, p.preferred_first, p.photo, x.emoji
        FROM reactions x JOIN members p ON p.id=x.member_id
        WHERE x.message_id=? AND (?='' OR x.emoji=?) ORDER BY x.rowid""", (mid, e, e)).fetchall()
    people = [dict(member_brief(m), emoji=m["emoji"]) for m in rows]
    return jsonify(emoji=e, people=people)
@app.route("/api/messages/<int:mid>", methods=["POST", "DELETE"])
@login_required
def api_message_one(mid):
    """Edit (author only) or soft-delete (author, or an admin in team and coaches chat)."""
    d = db()
    r = load_message(d, mid)
    if not r: abort(404)
    ch = r["channel"] or "team"
    if not can_read(ch): abort(403)
    if request.method == "DELETE":
        if r["member_id"] != me()["id"] and not me()["is_admin"]: abort(403)
        if not r["deleted"]:
            d.execute("UPDATE messages SET deleted=1, body='', deleted_at=? WHERE id=?", (utc_stamp(), mid))
            d.execute("DELETE FROM reactions WHERE message_id=?", (mid,))
            d.commit()
        return jsonify(ok=True, message=msg_dict(load_message(d, mid)))
    if r["member_id"] != me()["id"]: abort(403)
    if r["deleted"]: return jsonify(error="This message was deleted"), 400
    body = ((request.get_json(silent=True) or {}).get("body") or "").strip()[:2000]
    if not body and not r["image"]: return jsonify(error="empty"), 400
    if body != (r["body"] or ""):
        d.execute("UPDATE messages SET body=?, edited_at=? WHERE id=?", (body, stamp_pt(), mid))
        d.commit()
    return jsonify(ok=True, message=msg_dict(load_message(d, mid)))
def reactions_for(d, ch):
    out = {}
    for x in d.execute("""SELECT x.message_id, x.emoji, COUNT(*) n, SUM(x.member_id=?) mine FROM reactions x JOIN messages m ON m.id=x.message_id
        WHERE COALESCE(NULLIF(m.channel,''),'team')=? AND COALESCE(m.deleted,0)=0 AND m.id > (SELECT COALESCE(MAX(id),0)-300 FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=?) GROUP BY x.message_id, x.emoji""", (me()["id"], ch, ch)):
        out.setdefault(str(x["message_id"]), {})[x["emoji"]] = {"n": x["n"], "mine": bool(x["mine"])}
    return out
@app.route("/api/reactions")
@login_required
def api_reactions():
    ch = parse_channel(request.args.get("c", "team"))
    if not can_read(ch): abort(403)
    return jsonify(reactions_for(db(), ch))
def chat_page_messages(d, ch, limit=50):
    """The same first page the thread would fetch, so chat can paint without a second round trip."""
    info = latest_seen(d, ch)
    rows = d.execute("""SELECT m.*, p.first, p.last, p.is_admin, p.preferred_first,
      rm.body AS reply_body, rm.deleted AS reply_deleted, rm.image AS reply_image,
      rp.first AS rfirst, rp.last AS rlast, rp.preferred_first AS rpref """ + MSG_FROM + """
      WHERE m.id>? AND COALESCE(NULLIF(m.channel,''),'team')=? AND """ + FRESH_DELETE + """ ORDER BY m.id DESC LIMIT ?""",
      (0, ch, deleted_cutoff(), limit)).fetchall()
    return with_seen(d, ch, list(reversed(rows)), info)
def chat_clock(at):
    """A short Pacific stamp for a chat row: 4:02p, or a weekday, or Mon 2."""
    if not at:
        return ""
    try:
        moment = dt.datetime.fromisoformat(str(at).replace("Z", "+00:00"))
    except ValueError:
        return ""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt.timezone.utc)
    local = moment.astimezone(PT)
    day = today_pt()
    if local.date() == day:
        hour = local.hour % 12 or 12
        return "%d:%02d%s" % (hour, local.minute, "a" if local.hour < 12 else "p")
    if (day - local.date()).days < 7:
        return local.strftime("%a")
    return "%s %d" % (local.strftime("%b"), local.day)
def channel_preview(d, channel):
    row = d.execute("""SELECT m.body, m.at, p.first, p.preferred_first FROM messages m
        LEFT JOIN members p ON p.id=m.member_id
        WHERE COALESCE(NULLIF(m.channel,''),'team')=? AND COALESCE(m.deleted,0)=0 ORDER BY m.id DESC LIMIT 1""", (channel,)).fetchone()
    if not row:
        return "", ""
    text = (row["body"] or "").strip()
    if text.startswith("Preview: "):
        text = text[9:]
    for tag in ("📊 Poll: ", "📊 Results: "):  # a poll sent without a message reads as its title
        if text.startswith(tag):
            text = ("Results: " if "Results" in tag else "") + text[len(tag):]
    who = display_first(row) if row["first"] else ""
    line = ("%s: %s" % (who, text)).strip(": ") if who else text
    live = _active_polls(d, channel)
    if live:
        line = ("📊 Active Poll | " if live == 1 else "📊 %d Active Polls | " % live) + line
    return line[:110], chat_clock(row["at"])
def _active_polls(d, channel):
    """How many posted polls are still open in this chat (0 where polls are off)."""
    try:
        import polls
        if not polls.enabled(channel): return 0
        polls.ensure(d)
        now = wall_pt()
        return sum(1 for p in polls.for_channel(d, channel) if not polls.is_closed(p, now))
    except Exception:
        return 0
def _unread_bits(d, mid):
    """Short line for the Grunions row: name the chats that still have unread messages."""
    bits = []
    total = 0
    n_team = chat_unread_n(d, mid, "team")
    if n_team:
        bits.append("#everyone")
        total += n_team
    for row in d.execute("""SELECT DISTINCT m.channel, p.date FROM messages m
            LEFT JOIN practices p ON p.id=CAST(substr(m.channel, 10) AS INTEGER)
            WHERE m.channel LIKE 'practice:%'"""):
        n = chat_unread_n(d, mid, row["channel"])
        if not n:
            continue
        total += n
        label = "practice chat"
        if row["date"]:
            try:
                label = "%s practice chat" % dt.date.fromisoformat(str(row["date"])[:10]).strftime("%a")
            except ValueError:
                pass
        bits.append(label)
    for row in d.execute("SELECT DISTINCT channel FROM messages WHERE channel LIKE 'ch:%'"):
        n = chat_unread_n(d, mid, row["channel"])
        if not n:
            continue
        total += n
        bits.append("#" + row["channel"].split(":", 1)[1])
    if not total:
        return 0, "You're caught up"
    shown = bits[:3]
    if len(shown) == 1:
        where = shown[0]
    elif len(shown) == 2:
        where = "%s and %s" % (shown[0], shown[1])
    else:
        where = "%s, %s, and %s" % tuple(shown)
    return total, "%d unread in %s" % (total, where)
def _mute_status(d, mid, channel):
    """Trailing Mute label. There is no mute-duration frame; this matches the durations the sheet offers."""
    row = d.execute("SELECT until FROM chat_mutes WHERE member_id=? AND channel=?", (mid, channel)).fetchone()
    if not row or not chat_muted(d, mid, channel):
        return "Off"
    until = (row["until"] or "").strip()
    if not until:
        return "Until I turn it back on"
    try:
        when = dt.datetime.fromisoformat(until.replace("Z", "+00:00"))
        if when.tzinfo is None:
            when = when.replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return "Until tomorrow"
    nxt = dt.datetime.combine(today_pt() + dt.timedelta(days=1), dt.time.min, PT).astimezone(dt.timezone.utc)
    if abs((when - nxt).total_seconds()) < 90 * 60:
        return "Until tomorrow"
    hours = (when - dt.datetime.now(dt.timezone.utc)).total_seconds() / 3600.0
    if hours <= 2:
        return "1 hour"
    if hours <= 10:
        return "8 hours"
    return "Until tomorrow"
def chat_muted(d, mid, channel):
    """A blank until means muted until they turn it back on. A timestamp mutes until that moment."""
    row = d.execute("SELECT until FROM chat_mutes WHERE member_id=? AND channel=?", (mid, channel)).fetchone()
    if not row:
        return False
    until = (row["until"] or "").strip()
    if not until:
        return True
    try:
        when = dt.datetime.fromisoformat(until.replace("Z", "+00:00"))
        if when.tzinfo is None:
            when = when.replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return True
    return when > dt.datetime.now(dt.timezone.utc)
def chat_tab_unread(d, mid, staff):
    """Unread across chats the person can see, skipping muted ones."""
    channels = ["team"]
    person = d.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone()
    if person and is_board(person) and chat_enabled(d, "board"):
        channels.append("board")
    if person:
        channels.extend(c for c in (coach_channel(d, sport["slug"]) for sport in coach_sports(d, person)) if c not in channels and chat_enabled(d, c))
    channels.extend(row["channel"] for row in d.execute("""SELECT DISTINCT channel FROM messages
            WHERE channel LIKE 'practice:%' OR channel LIKE 'ch:%' OR channel LIKE 'ask:%' OR channel LIKE 'grp:%' OR channel LIKE 'req:%' OR channel LIKE 'coach:%'"""))
    channels.extend(row[0] for row in _dm_unread(d, mid)[1])
    total = 0
    seen = set()
    for channel in channels:
        if channel in seen or chat_muted(d, mid, channel):
            continue
        seen.add(channel)
        total += chat_unread_n(d, mid, channel)
    return total
def _dm_unread(d, mid):
    total = 0
    rows = []
    like_a, like_b = "dm:%d:%%" % mid, "dm:%%:%d" % mid
    for row in d.execute("""SELECT channel, MAX(id) latest FROM messages
            WHERE channel LIKE ? OR channel LIKE ? GROUP BY channel ORDER BY latest DESC""", (like_a, like_b)):
        n = chat_unread_n(d, mid, row["channel"])
        total += n
        rows.append((row["channel"], n, row["latest"]))
    return total, rows
def _other_dm_name(d, channel, mid):
    lo, hi = [int(x) for x in channel.split(":")[1:]]
    other = hi if lo == mid else lo
    person = d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (other,)).fetchone()
    if not person:
        return "Someone"
    return ("%s %s" % (display_first(person), person["last"] or "")).strip()
_BELL_OFF = ('<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M4 4.7 18.3 19l1.2-1.2L5.2 3.5 4 4.7Zm7 15.3a2 2 0 0 0 2-2H9a2 2 0 0 0 2 2Zm7.2-4.2-1.4-1.4A6.8 6.8 0 0 1 18 12V9.5A6 6 0 0 0 8.6 5.1L7.2 3.7A8 8 0 0 1 20 9.5V12c0 1.2.4 2.3 1.2 3.2v.6Z"/></svg>')
_ENVELOPE = ('<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path fill="currentColor" d="M3 6.5A2.5 2.5 0 0 1 5.5 4h13A2.5 2.5 0 0 1 21 6.5v11a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5v-11Zm1.6.3 7.4 5.2 7.4-5.2a1 1 0 0 0-.9-.3h-13a1 1 0 0 0-.9.3ZM19.5 8.2l-6.7 4.7a1.4 1.4 0 0 1-1.6 0L4.5 8.2V17.5c0 .3.2.5.5.5h13c.3 0 .5-.2.5-.5V8.2Z"/></svg>')
def _chat_side(when, n, muted=False):
    if muted:
        badge = '<span class=chatmute aria-label="Muted">%s</span>' % _BELL_OFF
    else:
        badge = '<span class=unread>%d</span>' % n if n else ""
    clock = '<span class=chattime>%s</span>' % escape(when) if when else ""
    return '<span class=chatside>%s%s</span>' % (clock, badge)
def _action_meta(channel):
    """What the chat-actions sheet should offer for this row."""
    if not channel:
        return "", 0, 0, "", ""
    if channel == "team":
        return "everyone", 1, 0, "", "everyone"
    if channel == "coaches" or channel.startswith("coach:"):
        return "channel", 1, 0, "", "coaches"
    if channel == "board":
        return "channel", 1, 0, "", "board"
    if channel.startswith("dm:"):
        parts = channel.split(":")
        other = ""
        if len(parts) == 3 and me():
            lo, hi = int(parts[1]), int(parts[2])
            oid = hi if lo == me()["id"] else lo
            other = "/chat/person/%d" % oid
        return "direct", 0, 0, other, ""
    if channel.startswith("grp:"):
        return "group", 0, 0, "", ""
    if channel.startswith("req:"):
        return "request", 0, 0, "", ""
    if channel.startswith("practice:"):
        return "practice", 0, 0, "", ""
    if channel.startswith("ch:"):
        required = 0
        try:
            row = db().execute("SELECT rules FROM chat_channels WHERE slug=?", (channel.split(":", 1)[1],)).fetchone()
            if row and row["rules"]:
                rules = json.loads(row["rules"])
                if rules.get("can_leave") is False:
                    required = 1
        except (sqlite3.OperationalError, TypeError, ValueError):
            pass
        return "channel", required, 1 if is_club_admin() else 0, "", ""
    return "", 0, 0, "", ""
def _plain_chat_title(title):
    """Drop the roster count so a sheet title is the channel name, not 'social 10'."""
    text = re.sub(r"<span class=count[^>]*>.*?</span>", "", title or "", flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", "", text)
    return " ".join(text.split())
def _action_attrs(channel, title):
    kind, required, manage, profile, permanent = _action_meta(channel)
    people = muted = pinned = 0
    mute_label = "Off"
    if channel and me():
        try:
            people = _thread_people(db(), channel)
        except Exception:
            people = 0
        muted = 1 if chat_muted(db(), me()["id"], channel) else 0
        mute_label = _mute_status(db(), me()["id"], channel)
        try:
            pinned = 1 if db().execute("SELECT 1 FROM chat_pins WHERE member_id=? AND channel=?", (me()["id"], channel)).fetchone() else 0
        except sqlite3.OperationalError:
            pinned = 0
    admin = 1 if (me() and is_club_admin()) else 0
    return ('data-ch="%s" data-kind="%s" data-required="%d" data-manage="%d" data-title="%s" data-profile="%s" data-permanent="%s" data-people="%d" data-muted="%d" data-mute="%s" data-pinned="%d" data-admin="%d" data-channels="%d"'
            % (escape(channel or ""), kind, required, manage, escape(_plain_chat_title(title)), escape(profile), permanent, people, muted, escape(mute_label), pinned, admin, 1 if (me() and can_make_channel()) else 0))
_ROW_TONE = {"bubble": "bubblegum"}
def _chat_row(href, mark, title, sub, when="", n=0, tone="sun", muted=False):
    """Chat list row. Rendered by components.row(kind='chat') so every chat list matches 2.0 / List row."""
    channel = ""
    found = re.search(r"[?&]c=([^\"&]+)", href or "")
    if found:
        channel = found.group(1)
    kind, _required, _manage, _profile, _permanent = _action_meta(channel)
    attrs = (' ' + _action_attrs(channel, str(title).lstrip("#"))) if channel and kind else ""
    return str(components.row(Markup(title), sub or "", href, lead=Markup(mark), lead_tone=_ROW_TONE.get(tone, tone),
                              kind="chat", trail=("Muted" if muted else when), badge=("" if muted or not n else n), extra=attrs, muted=muted))
def _clock_face(hhmm):
    try:
        hour, minute = [int(x) for x in str(hhmm or "0:00").split(":")[:2]]
    except ValueError:
        return hhmm or ""
    return "%d:%02d" % (hour % 12 or 12, minute)
_CHANNEL_TONE = {"water-polo": "sun", "womens-open": "bubble", "social": "mango"}
def _channel_tone(slug):
    return _CHANNEL_TONE.get((slug or "").lower(), "sun")
def _session_eyebrow(iso, start):
    """Tonight, Today, or the weekday. Never a raw ISO date."""
    try:
        day = dt.date.fromisoformat(str(iso)[:10])
    except ValueError:
        return "Practice"
    if day == today_pt():
        try:
            hour = int(str(start or "19:00").split(":", 1)[0])
        except ValueError:
            hour = 19
        return "Tonight" if hour >= 17 else "Today"
    return day.strftime("%a")
def _joined_people(d, mid):
    return d.execute("""SELECT id, first, last, preferred_first, role, photo, COALESCE(show_in_picker,1) AS show_in_picker FROM members
        WHERE COALESCE(role,'')!='system' AND COALESCE(joined,0)=1 AND id!=?
          AND COALESCE(show_in_picker,1)=1
        ORDER BY first, last""", (mid,)).fetchall()
def _chat_title(mode, eye=""):
    # Nov 13: everyone gets the +. Members: message someone on their teams, ask the coaches, ask the board.
    # Top bar · Large (Figma A5 · 1, 23): caps eyebrow = the place (team / ME / EVERYTHING), Display/M "Chat", primary +.
    eye = eye or ("Me" if mode == "direct" else "Grunions")
    return ('<div class="chathead rg-tbl"><span class=rg-tbltitles><span class=rg-tbleye>%s</span><h1 class=chatdisplay>Chat</h1></span>'
            '<button type=button class="chatplus rg-plus rg-tblplus" data-scope="%s" aria-label="New chat">%s</button></div>') % (
                escape(eye), mode, components.icon("plus"))
def _person_tone(n):
    return ("sun", "sky", "bubble", "grape", "mango", "aqua")[n % 6]
def _ask_rows(d, m):
    """Figma 62 · N1 / L6: Ask the club — the board and each sport's leads that take requests."""
    import leaders
    rows = []
    if not is_board(m) and leaders.board_requests_on(d) and leaders.board_people(d):
        rows.append(str(components.row("The board", "Practices, dues, gear", "", lead="B", lead_tone="avatar", kind="chat",
                                       extra=" data-open-request data-to=board data-lock=board data-about=other")))
    coached = {s["slug"] for s in _assigned_sports(d, m)}
    try:
        import clubadmin
        progs = clubadmin.programs(d)
    except Exception:
        progs = []
    for p in progs:
        if p["slug"] in coached or not leaders.leads_requests_on(d, p["slug"]) or not leaders.sport_coaches(d, p["id"]):
            continue
        name = p["public_name"] or p["name"]
        rows.append(str(components.row("%s coaches" % name.capitalize(), "Practices, gear, teams", "", lead=name[:1].upper(), lead_tone="avatar", kind="chat",
                    extra=' data-open-request data-to=coaches data-lock=sport data-sport="%s" data-about=other' % escape(p["slug"]))))
    return rows
def _pick_people(d, m, ask=False):
    import leaders
    recent = []
    for channel, _n, _latest in _dm_unread(d, m["id"])[1][:4]:
        parts = channel.split(":")
        if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
            other = int(parts[2]) if int(parts[1]) == m["id"] else int(parts[1])
            recent.append(other)
    people = []
    sport = "Water polo"
    for i, person in enumerate(_joined_people(d, m["id"])):
        name = ("%s %s" % (display_first(person), person["last"] or "")).strip()
        kind = "Coach" if (person["role"] or "") == "coach" else "Player"
        people.append({
            "id": person["id"], "name": name,
            "initials": ("".join(part[:1] for part in name.split()[:2]) or "?").upper(),
            "line": leaders.member_line(d, person["id"], "%s · %s" % (kind, sport)), "tone": "sun",
            "recent": person["id"] in recent,
            "photo": ("/avatar/%d?v=%s" % (person["id"], person["photo"])) if person["photo"] else "",
            "href": "/chat?c=%s&place=me" % dm_channel(m["id"], person["id"]),
        })
    people.sort(key=lambda p: (not p["recent"], p["name"].lower()))
    rows = "".join(str(components.choice("pick", p["id"], p["name"], p["line"], False, "checkbox", lead=p["photo"] or p["initials"],
                                         label_attrs='data-href="%s" data-name="%s"' % (escape(p["href"]), escape(p["name"].lower()))))
                   for p in people)
    # New message / New group (A5 · 20, 21): pushed from the New chat menu (Back returns to it). Option rows with an
    # Avatar S; New message opens the 1:1 on tap, New group checks people, then Next · N asks for a name.
    head = ('<div class=rg-shhandle aria-hidden=true></div><div class=rg-shhead>'
            '<button type=button class=rg-shback data-pick-back aria-label="Back">%s</button>'
            '<div class=rg-shtitles><p>Personal · Me › Chat</p><h2 id=pickTitle>New message</h2></div>'
            '<button type=button class=rg-shclose data-sheet-close aria-label="Close">%s</button></div>') % (components.icon("chevron_left"), components.icon("close"))
    body = ('<div class="rg-shbody pickbody" id=pickBody>%s%s<div class=rg-choices id=pickList>%s</div>'
            '<p id=pickEmpty class=rg-pollintro hidden>No one on your teams by that name</p></div>'
            '<div class="rg-shbody pickbody" id=pickName hidden>%s</div>') % (
        components.search_field("pickSearch", "Search people"), components.label("%s · %d" % (org_name(), len(people))) if people else "", rows,
        components.text_field("groupName", "Group name", "", "Carpool, captains…", "text", "Optional", "maxlength=40 id=groupName"))
    foot = ('<div class=rg-shfoot id=pickFoot hidden><div class=rg-shacts><button type=button class="rg-btn secondary" data-pick-back>Back</button>'
            '<button type=button class="rg-btn primary" id=pickNext disabled>Next · 0</button>'
            '<button type=button class="rg-btn primary" id=pickCreate hidden>Create</button></div></div>')
    return ('<dialog id=pickPeople class="botsheet modal rg-shell pickpeople" data-mode=direct><div class=sheet tabindex=-1>%s%s%s%s</div></dialog>'
            % (head, body, foot, csrf_field()))
def _new_chat_sheet(d, m, team):
    """New chat (A5 · 20): Menu · Sheet from the + on Chat. New message and New group go to Me › Chat; New channel
    (official) only for people who can make one, on a team's Chat. Asking the coaches or the board lives in Requests."""
    items = [components.menu_item("New message", "chat", "", "data-pick=direct"),
             components.menu_item("New group", "people", "", "data-pick=group")]
    if team and can_make_channel():
        items.append(components.menu_item("New channel", "plus", "", "data-open-channel"))
    return str(components.menu("newChat", items))
def _channel_sheet(d, current=None):
    """New channel (A5 · 22) and Edit channel (35): one Sheet. Name (Input), Who's in (Option rows: Everyone on the
    team · By sport · By role · Pick people), Who can post (Everyone in it · Coaches and admins only), Settings
    (Toggle rows), Cancel · Create channel / Save. Choosing By sport, By role or Pick people pushes its pick inside
    the sheet (D-052, library Recipe / New channel · By sport / By role / Pick people); the row's subtitle shows it."""
    try:
        sports = d.execute("SELECT slug, public_name, name FROM programs WHERE COALESCE(active,0)=1 ORDER BY name").fetchall()
    except sqlite3.OperationalError:
        sports = []
    if not sports:
        sports = [{"slug": "water-polo", "public_name": "Water polo", "name": "Water polo"},
                  {"slug": "swimming", "public_name": "Swimming", "name": "Swimming"},
                  {"slug": "open-water", "public_name": "Open water", "name": "Open water"}]
    sport_items = [(x["slug"], x["public_name"] or x["name"]) for x in sports]
    roles = [("athlete", "Athlete"), ("coach", "Coach")]
    try:
        rules = json.loads((current["rules"] if current else "") or "{}")
    except ValueError:
        rules = {}
    aud = rules.get("audience") or "everyone"
    picked = {int(x) for x in rules.get("people") or [] if str(x).isdigit()}
    sport = rules.get("sport") or sport_items[0][0]
    role = rules.get("role") or "athlete"
    title = "Edit channel" if current else "New channel"
    leads = {r[0] for r in d.execute("SELECT DISTINCT member_id FROM series_coaches WHERE is_lead=1")}
    staff, members = [], []
    for r in d.execute("""SELECT id, first, last, preferred_first, photo, role, is_admin FROM members
            WHERE COALESCE(role,'')!='system' AND COALESCE(joined,0)=1 ORDER BY first, last"""):
        if r["role"] == "coach" or r["is_admin"]:
            staff.append((r, "Head coach" if r["id"] in leads else ("Coach" if r["role"] == "coach" else "Admin")))
        else:
            members.append((r, "Member"))
    def label(items, value):
        return dict(items).get(value, "")
    subs = {"sport": label(sport_items, sport) if aud == "sport" else " · ".join(l for _v, l in sport_items),
            "role": label(roles, role) if aud == "role" else "Athlete · Coach",
            "people": ("%d people" % len(picked) if len(picked) != 1 else "1 person") if aud == "people" else ""}
    def who(value, text):
        return str(components.choice("audience", value, text, subs.get(value, ""), checked=(aud == value),
                                     label_attrs=('data-push-view="%s"' % value) if value != "everyone" else ""))
    def options(name, items, value):
        return '<div class=chopts>%s</div>' % "".join(str(components.choice(name, v, l, checked=(v == value))) for v, l in items)
    views = "".join(str(components.sheet_view("chview-%s" % key, heading, Markup(body), components.sheet_footer("Done", pushed=True),
                                              eyebrow=title)) for key, heading, body in [
        ("sport", "By sport", options("sport", sport_items, sport)),
        ("role", "By role", options("role", roles, role)),
        ("people", "Pick people", _people_pick("person", [("Coaches", staff), ("Members", members)], picked))])
    posts = rules.get("who_posts") or "everyone"
    body = '<div class=chform>%s%s%s%s</div>' % (
        components.text_field("title", "Name", (current["title"] if current else ""), "carpool-fv",
                              helper="Official team chat · only coaches & admins create these", attrs="required maxlength=40 autocomplete=off"),
        components.group("Who’s in", Markup(who("everyone", "Everyone on the team") + who("sport", "By sport")
                                            + who("role", "By role") + who("people", "Pick people")), list_class=""),
        components.group("Who can post", Markup(str(components.choice("who_posts", "everyone", "Everyone in it", checked=posts != "staff"))
                                                + str(components.choice("who_posts", "staff", "Coaches and admins only", checked=posts == "staff"))), list_class=""),
        components.group("Settings", Markup(str(components.toggle("can_leave", "Members can leave", "Off: required, like #everyone", checked=rules.get("can_leave", True)))
                                            + str(components.toggle("auto_add", "Auto-add active people", checked=rules.get("auto_add", True)))
                                            + str(components.toggle("auto_remove", "Auto-remove when inactive", "After 90 days without a session",
                                                                    checked=rules.get("auto_remove", False)))), list_class=""))
    foot = components.sheet_footer("Save" if current else "Create channel", value="save")
    hidden = str(csrf_field()) + (('<input type=hidden name=edit value="%s">' % escape(current["slug"])) if current else "")
    eyebrow = ("#" + current["title"].lstrip("#")) if current else "Grunions · official team chat"
    sid, fid = ("channelEditSheet", "channelEditForm") if current else ("channelSheet", "channelForm")
    return (str(components.sheet(sid, title, Markup(body), Markup(foot), eyebrow=eyebrow, form_action="/chat/channels",
                                 hidden=Markup(hidden), form_id=fid, views=Markup(views)))
            + _CHANNEL_VIEWS_JS.replace("__FORM__", fid) + _PEOPLE_PICK_JS
            + ('' if not current else
               '<script>(function(){function open(){var c=document.getElementById("channelEditSheet");if(!c)return;'
               'if(window.grunionsOpenSheet)grunionsOpenSheet(c);else c.showModal();}'
               'document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("#actChanEdit");'
               'if(!a||!document.getElementById("channelEditSheet"))return;e.preventDefault();'
               'var m=a.closest("dialog");if(m&&window.grunionsCloseSheet)grunionsCloseSheet(m);open();},true);'
               'if(/[?&]edit=1/.test(location.search))open();})();</script>'))
# D-052: a Who's in row pushes its pick inside the form. Back puts everything back as it was (the audience too);
# Done keeps the pick and writes it into the row's subtitle. Closing the sheet returns to the first view.
_CHANNEL_VIEWS_JS = """<script>(function(){var f=document.getElementById("__FORM__");if(!f)return;var snap=null,open=null;
function fields(){return [].slice.call(f.querySelectorAll("input[name=sport],input[name=role],input[name=person]"));}
function aud(){var c=f.querySelector("input[name=audience]:checked");return c?c.value:"everyone";}
var kept=aud();f.addEventListener("change",function(e){if(e.target.name==="audience"&&e.target.value==="everyone")kept="everyone";});
function show(key){snap=fields().map(function(i){return i.checked});open=f.querySelector("#chview-"+key);if(!open)return;
 f.classList.add("pushed");open.hidden=false;f.scrollTop=0;}
function back(keep){if(!open)return;
 if(!keep){if(snap)fields().forEach(function(i,n){i.checked=snap[n]});var k=f.querySelector('input[name=audience][value="'+kept+'"]');if(k)k.checked=true;}
 else kept=open.id.slice(7);
 if(keep){var key=open.id.slice(7),sub=f.querySelector('[data-push-view="'+key+'"] small'),txt="";
  if(key==="people"){var n=open.querySelectorAll("input[name=person]:checked").length;txt=n===1?"1 person":n+" people";}
  else{var c=open.querySelector("input:checked");txt=c?c.closest("label").querySelector("b").textContent:"";}
  if(sub)sub.textContent=txt;var r=f.querySelector('input[name=audience][value="'+key+'"]');if(r)r.checked=true;}
 open.hidden=true;f.classList.remove("pushed");open=null;snap=null;}
f.addEventListener("click",function(e){var row=e.target.closest("[data-push-view]");
 if(row&&f.contains(row)&&!open){setTimeout(function(){show(row.getAttribute("data-push-view"))},0);return;}
 if(e.target.closest("[data-view-back]")||(open&&e.target.closest(".rg-view .rg-shback"))){e.preventDefault();back(false);return;}
 if(e.target.closest("[data-view-done]")){e.preventDefault();back(true);}});
var dlg=f.closest("dialog");if(dlg)dlg.addEventListener("close",function(){if(open)back(false)});})();</script>"""
_CHAT_PLUS_JS = """<script>
(function(){
 var mode='direct', picked={};
 function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
 function openSheet(id, anchor){var el=document.getElementById(id); if(!el) return; if(window.grunionsOpenSheet) grunionsOpenSheet(el); else el.showModal(); placePopover(el, anchor);}
 function shut(el){if(!el) return; if(window.grunionsCloseSheet) grunionsCloseSheet(el); else el.close();}
 function placePopover(el, anchor){
  if(!el || window.innerWidth<768 || !anchor){ if(el){ el.style.left=''; el.style.top=''; } return; }
  var r=anchor.getBoundingClientRect(), w=340, sheet=el.querySelector('.sheet'), h=sheet?sheet.offsetHeight:420;
  var left=Math.min(Math.max(16, r.right-w), window.innerWidth-w-16);
  var top=r.bottom+8;
  if(top+Math.min(h, window.innerHeight*0.9)>window.innerHeight-16) top=Math.max(16, r.top-Math.min(h, window.innerHeight*0.9)-8);
  el.style.left=left+'px'; el.style.top=top+'px';
 }
 function picks(){ return [].slice.call(document.querySelectorAll('#pickList input[name=pick]:checked')); }
 function paintPick(){
  var q=(document.getElementById('pickSearch').value||'').trim().toLowerCase(), shown=0;
  document.querySelectorAll('#pickList .rg-choice').forEach(function(row){ var hit=!q||(row.getAttribute('data-name')||'').indexOf(q)>=0; row.hidden=!hit; if(hit) shown++; });
  document.getElementById('pickEmpty').hidden=!!shown;
  var n=picks().length, next=document.getElementById('pickNext');
  next.disabled=n<1; next.textContent='Next · '+n;
 }
 function showPick(kind, anchor){
  mode=kind;
  var sheet=document.getElementById('pickPeople');
  sheet.setAttribute('data-mode', kind);
  document.getElementById('pickTitle').textContent=kind==='group'?'New group':'New message';
  document.getElementById('pickSearch').value='';
  picks().forEach(function(i){ i.checked=false; });
  document.getElementById('pickName').hidden=true;
  document.getElementById('pickBody').hidden=false;
  document.getElementById('pickFoot').hidden=kind!=='group';
  document.getElementById('pickNext').hidden=false; document.getElementById('pickCreate').hidden=true;
  paintPick();
  shut(document.getElementById('newChat'));
  openSheet('pickPeople', anchor);
 }
 document.addEventListener('input', function(e){ if(e.target && e.target.id==='pickSearch') paintPick(); });
 document.addEventListener('change', function(e){
  var box=e.target.closest&&e.target.closest('#pickList .rg-choice');
  if(!box) return;
  if(mode==='direct'){ e.target.checked=false; location.href=box.getAttribute('data-href'); return; }
  paintPick();
 });
 document.addEventListener('click', function(e){
  var plus=e.target.closest&&e.target.closest('.chatplus');
  if(plus){ e.preventDefault(); openSheet('newChat', plus); return; }
  var pick=e.target.closest&&e.target.closest('[data-pick]');
  if(pick){ showPick(pick.getAttribute('data-pick'), document.querySelector('.chatplus')); return; }
  var back=e.target.closest&&e.target.closest('[data-pick-back]');
  if(back){
   if(!document.getElementById('pickName').hidden){ document.getElementById('pickName').hidden=true; document.getElementById('pickBody').hidden=false; document.getElementById('pickNext').hidden=false; document.getElementById('pickCreate').hidden=true; return; }
   shut(document.getElementById('pickPeople')); openSheet('newChat', document.querySelector('.chatplus')); return;
  }
  var openC=e.target.closest&&e.target.closest('[data-open-channel]');
  if(openC){ shut(document.getElementById('newChat')); openSheet('channelSheet', document.querySelector('.chatplus')); return; }
  var bye=e.target.closest&&e.target.closest('[data-sheet-close]');
  if(bye){ shut(bye.closest('dialog')); return; }
  if(e.target && e.target.id==='pickNext'){
   document.getElementById('pickBody').hidden=true;
   document.getElementById('pickName').hidden=false;
   document.getElementById('pickNext').hidden=true; document.getElementById('pickCreate').hidden=false;
   return;
  }
  if(e.target && e.target.id==='pickCreate'){
   var fd=new FormData();
   var token=document.querySelector('#pickPeople input[name=csrf]');
   if(token) fd.append('csrf', token.value);
   fd.append('name', (document.getElementById('groupName').value||'').trim());
   picks().forEach(function(i){ fd.append('with', i.value); });
   fetch('/chat/dm', {method:'POST', body:fd, credentials:'same-origin'}).then(function(r){ location.href=r.url; });
   return;
  }
 });
 var search=document.getElementById('pickSearch');
 if(search) search.addEventListener('input', paintPick);
})();
</script>"""
def chat_sheets(d, m, mode):
    html = _new_chat_sheet(d, m, mode == "team") + _pick_people(d, m, ask=(mode == "team"))
    if mode == "team" and can_make_channel():
        html += _channel_sheet(d)
    if mode == "team":
        html += _request_dialog(d)
    return html + _actions_bundle() + _CHAT_PLUS_JS
def personal_chat_html(d, m):
    """YOUR TEAMS, then DIRECT. Grunions is the only live team."""
    mid = m["id"]
    place = "me" if (request.args.get("place") or "") == "me" else "everything"
    total, blurb = _unread_bits(d, mid)
    _preview, when = channel_preview(d, "team")
    roster = d.execute("SELECT COUNT(*) FROM members WHERE COALESCE(role,'')!='system' AND COALESCE(joined,0)=1").fetchone()[0]
    teams = _chat_row("/chat?view=list", "G", "Grunions <span class=count>%d</span>" % roster, blurb, when, total, "lime")
    directs = []
    board = ""
    if is_board() and chat_enabled(d, "board"):
        n = chat_unread_n(d, mid, "board")
        preview, when = channel_preview(d, "board")
        board = _chat_row("/chat?c=board&place=%s" % place, "B", "Board room", preview or "Private to board members", when, n, "avatar", chat_muted(d, mid, "board"))
    for channel, n, latest in _dm_unread(d, mid)[1]:
        if _hidden_row(d, mid, channel) or _dm_blocked(d, mid, channel):
            continue
        name = _other_dm_name(d, channel, mid)
        preview, when = channel_preview(d, channel)
        # A 1:1 needs no "Name:" before the last line (A5 · 23); groups keep it. Avatar S with two initials.
        first = (name.split(" ")[0] + ": ") if name else ""
        if preview and first and preview.startswith(first):
            preview = preview[len(first):]
        letters = "".join(part[:1] for part in name.split()[:2]).upper() or "?"
        directs.append((latest or 0, _chat_row("/chat?c=%s&place=%s" % (escape(channel), place), escape(letters), escape(name), preview or "Direct", when, n, "avatar", chat_muted(d, mid, channel))))
    seen = set()
    titles = {}
    for row in d.execute("SELECT DISTINCT channel FROM messages WHERE channel LIKE 'grp:%'"):
        seen.add(row["channel"])
    try:
        for row in d.execute("SELECT slug, title FROM chat_channels WHERE kind='group'"):
            seen.add("grp:" + row["slug"])
            titles["grp:" + row["slug"]] = row["title"]
    except sqlite3.OperationalError:
        pass
    for channel in seen:
        if _hidden_row(d, mid, channel):
            continue
        n = chat_unread_n(d, mid, channel)
        preview, when = channel_preview(d, channel)
        latest = d.execute("SELECT MAX(id) FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=?", (channel,)).fetchone()[0] or 0
        title = titles.get(channel) or channel.split(":", 1)[1].replace("-", " ").title()
        letters = "".join(part[:1] for part in title.replace("·", " ").split()[:2]).upper() or "?"
        directs.append((latest, _chat_row("/chat?c=%s&place=%s" % (escape(channel), place), escape(letters), escape(title), preview or "Group", when, n, "avatar", chat_muted(d, mid, channel))))
    directs.sort(key=lambda item: item[0], reverse=True)
    # Personal messages (A5 · 23): Me › Chat is Direct (1:1s and groups, newest first), then the Board room for board
    # members. Explore's Chat also lists your teams first.
    direct_html = "".join(html for _latest, html in directs)
    body = str(components.group("Direct", direct_html)) if direct_html else str(components.empty(
        "No messages yet", "Message someone on your teams, or start a group.", icon_name="chat"))
    if board:
        body += str(components.group("Board room · board members only", board))
    if place != "me":
        body = str(components.group("Your teams", teams)) + body
    return (_chat_title("direct", "Me" if place == "me" else "Everything")
            + '<div class="chatlistpage rg-personal">%s</div>%s') % (body, chat_sheets(d, m, "direct"))
def _chip_date(iso):
    day = dt.date.fromisoformat(str(iso)[:10])
    return "%s %d" % (day.strftime("%a %b"), day.day)
def _past_practice_summary(d, mid):
    """Earlier practices this person went to or opened. Not every practice in the club."""
    rows = d.execute("""SELECT p.date FROM practices p
        WHERE p.date < ? AND (
            EXISTS(SELECT 1 FROM rsvps r WHERE r.practice_id=p.id AND r.member_id=? AND r.going=1)
            OR EXISTS(SELECT 1 FROM chat_follows f WHERE f.practice_id=p.id AND f.member_id=?))
        ORDER BY p.date DESC""", (today_pt().isoformat(), mid, mid)).fetchall()
    if not rows:
        return 0, "Read-only after 7 days"
    chips = " · ".join(_chip_date(r["date"]) for r in rows[:3])
    return len(rows), chips + " — read-only after 7 days"
def team_chat_html(d, m, sheets=True):
    """Direct chats, the practice you're going to, channels, and ask-the-club. Members do not create channels.
    sheets=False: the list alone, for the list pane beside a thread on tablet and desktop."""
    mid = m["id"]
    dm_n, dm_rows = _dm_unread(d, mid)
    names = []
    for channel, _n, _latest in dm_rows:
        if _n:
            names.append(_other_dm_name(d, channel, mid).split(" ")[0])
        if len(names) == 2:
            break
    sub = ("%d unread" % dm_n + ((" · " + ", ".join(names)) if names else "")) if dm_n else "Your DMs and requests"
    personal = str(components.row("Personal messages", sub, "/inbox?place=me", lead=components.icon("chat"), lead_tone="icon",
                                  kind="chat", badge=(dm_n or ""), chevron="always"))
    nxt = d.execute("""SELECT p.* FROM practices p
        JOIN rsvps r ON r.practice_id=p.id AND r.member_id=? AND r.going=1
        WHERE COALESCE(p.cancelled,0)=0 AND COALESCE(p.skipped,0)=0 AND p.date>=?
        ORDER BY p.date, p.start LIMIT 1""", (mid, today_pt().isoformat())).fetchone()
    practice = ""
    if nxt:
        ch = "practice:%d" % nxt["id"]
        n = chat_unread_n(d, mid, ch)
        preview, _when = channel_preview(d, ch)
        going = d.execute("SELECT COUNT(*) FROM rsvps WHERE practice_id=? AND going=1", (nxt["id"],)).fetchone()[0]
        sport = (nxt["sport"] or "Practice").strip()
        where = (nxt["location"] or "").strip()
        meta = "%s · %s" % (sport, where) if where else sport
        detail = "%d going" % going + ((" · " + preview) if preview else "")
        # Practice chat · Event tile Wide, no RSVP (Figma A5 · 1). Opens the practice chat.
        faces = [initials(r) for r in d.execute("""SELECT m.* FROM rsvps r JOIN members m ON m.id=r.member_id
            WHERE r.practice_id=? AND r.going=1 ORDER BY r.rowid LIMIT 3""", (nxt["id"],)).fetchall()]
        clock = fmt_clock(nxt["start"]).split(" ") if nxt["start"] else [_chip_date(nxt["date"])]
        try: tile_title = practice_title(nxt)
        except (KeyError, IndexError): tile_title = (nxt["title"] or "Practice").strip()
        practice = str(components.group("Practice chat · next practice you’re going to", str(
            components.event_tile("/chat?c=%s" % ch, sport_short(sport), tile_title + ((" · %d new" % n) if n else ""), clock[0],
                                  clock[1] if len(clock) > 1 else "", where or sport, faces, going, components.event_tone("Practice"))), ""))
    else:
        following = d.execute("""SELECT p.id, p.date, p.title FROM practices p
            JOIN chat_follows f ON f.practice_id=p.id AND f.member_id=?
            WHERE COALESCE(p.cancelled,0)=0 AND p.date>=?
              AND NOT EXISTS (SELECT 1 FROM rsvps r WHERE r.practice_id=p.id AND r.member_id=? AND r.going=1)
            ORDER BY p.date, p.start LIMIT 1""", (mid, today_pt().isoformat(), mid)).fetchone()
        past_n, past_line = _past_practice_summary(d, mid)
        if following:
            practice = (_chat_row("/chat?c=practice:%d" % following["id"], "P", "Following",
                                  "%s · %s" % ((following["title"] or "Practice").strip(), following["date"]), "", 0, "sun")
                        + '<form method=post action=/chat/follow class=chattools>%s<input type=hidden name=practice value="%d">'
                          '<button class="rg-btn secondary" name=leave value=1>Leave</button></form>'
                          % (csrf_field(), following["id"]))
        else:
            practice = ('<p class="rg-day">Practice chats</p><div class=chatlist>'
                        + _chat_row("/practices", "+", "No practice chat right now",
                                    "Tap Going, or open Chat on a practice, to add it here", "", 0, "lime")
                        + (_chat_row("/chat?view=practices", "↺", "Past practices · %d" % past_n, past_line, "", 0, "lime") if past_n else "")
                        + "</div>")
    everyone_n = chat_unread_n(d, mid, "team")
    preview, when = channel_preview(d, "team")
    roster = d.execute("SELECT COUNT(*) FROM members WHERE COALESCE(role,'')!='system' AND COALESCE(joined,0)=1").fetchone()[0]
    # Team channels: crest in the team tone + initial, #channel, "Name: last message", time, unread badge (Chat row).
    channels = [_chat_row("/chat?c=team", "G", "#everyone", preview or "The whole team", when, everyone_n, "sun", chat_muted(d, mid, "team"))]
    shown = set()
    for row in d.execute("SELECT slug, title FROM chat_channels WHERE kind='official' ORDER BY title"):
        ch = "ch:" + row["slug"]
        shown.add(ch)
        preview, when = channel_preview(d, ch)
        label = escape(row["title"] or row["slug"])
        channels.append(_chat_row("/chat?c=%s" % escape(ch), "G", "#" + str(label), preview or CHAT_NOT_STARTED, when, chat_unread_n(d, mid, ch), "sun", chat_muted(d, mid, ch)))
    for row in d.execute("SELECT DISTINCT channel FROM messages WHERE channel LIKE 'ch:%' ORDER BY channel"):
        ch = row["channel"]
        if ch in shown:
            continue
        slug = ch.split(":", 1)[1]
        preview, when = channel_preview(d, ch)
        channels.append(_chat_row("/chat?c=%s" % escape(ch), "G", "#" + str(escape(slug)), preview or CHAT_NOT_STARTED, when, chat_unread_n(d, mid, ch), "sun", chat_muted(d, mid, ch)))
    channels, left = _without_hidden(d, mid, channels)
    channels = _pins_first(d, mid, channels)
    left_html = ('<p class="rg-day">Left</p><div class=chatlist>%s</div>' % "".join(
        html + _rejoin_form(ch) for html in left for ch in [_row_channel(html)])) if left else ""
    return (_chat_title("team") + '<div class=chatlistpage><div class=chatlist>%s</div>%s'
            '%s%s%s</div>%s') % (
                personal, practice, components.group("Grunions · team", Markup("".join(channels))), _inbox_role_sections(d, m), left_html,
                chat_sheets(d, m, "team") if sheets else "")
def join_practice_chat(d, pid, mid):
    """Going, or opening that practice's Chat, keeps the session on My practices."""
    if not pid or not mid:
        return
    d.execute("INSERT OR IGNORE INTO chat_follows(practice_id, member_id) VALUES(?,?)", (pid, mid))
def _practice_sessions(d, mid):
    """Upcoming sessions this person is Going to or has entered the chat for, then earlier ones."""
    today = today_pt().isoformat()
    upcoming = d.execute("""SELECT p.id, p.date, p.start, p.title, p.location, p.cancelled, p.cancel_reason, p.activity_type FROM practices p
        WHERE p.date>=? AND (
            EXISTS(SELECT 1 FROM rsvps r WHERE r.practice_id=p.id AND r.member_id=? AND r.going=1)
            OR EXISTS(SELECT 1 FROM chat_follows f WHERE f.practice_id=p.id AND f.member_id=?))
        ORDER BY p.date, p.start""", (today, mid, mid)).fetchall()
    earlier = d.execute("""SELECT p.id, p.date, p.start, p.title, p.location, p.cancelled, p.cancel_reason, p.activity_type FROM practices p
        WHERE p.date<? AND (
            EXISTS(SELECT 1 FROM rsvps r WHERE r.practice_id=p.id AND r.member_id=? AND r.going=1)
            OR EXISTS(SELECT 1 FROM chat_follows f WHERE f.practice_id=p.id AND f.member_id=?))
        ORDER BY p.date DESC LIMIT 20""", (today, mid, mid)).fetchall()
    return upcoming, earlier
def _session_row(d, mid, row, upcoming=False):
    """List row with a Date tile (A5 · 30): the practice's title; when and how many are going (coming up) or its last
    line (earlier); new messages, or Read-only once the chat is closed."""
    ch = "practice:%d" % row["id"]
    preview, _when = channel_preview(d, ch)
    n = chat_unread_n(d, mid, ch)
    day = dt.date.fromisoformat(str(row["date"])[:10])
    keys = row.keys() if hasattr(row, "keys") else []
    kind = (row["activity_type"] if "activity_type" in keys else "") or "practice"
    title = ((row["title"] if "title" in keys else "") or "").strip() or ("%s practice" % day.strftime("%A"))
    tile = components.date_tile(day.strftime("%a").upper(), str(day.day), components.event_tone(kind, bool(row["cancelled"])))
    if row["cancelled"]:
        reason = ((row["cancel_reason"] if "cancel_reason" in keys else "") or "").strip()
        sub, meta = ("Cancelled · %s" % reason) if reason else "Cancelled.", ""
    elif upcoming:
        when = "Tonight" if day == today_pt() else day.strftime("%a")
        bits = [when, fmt_clock(row["start"]) if row["start"] else ""]
        going = d.execute("SELECT COUNT(*) FROM rsvps WHERE practice_id=? AND going=1", (row["id"],)).fetchone()[0]
        if day == today_pt() and going:
            bits.append("%d going" % going)
        elif (row["location"] or "").strip():
            bits.append(row["location"].strip())
        sub, meta = " · ".join(b for b in bits if b), ("%d new" % n) if n else ""
    else:
        sub = preview or "No messages yet"
        meta = "Read-only" if practice_chat_locked(d, ch) else (("%d new" % n) if n else "")
    return str(components.row(title, sub, "/chat?c=%s&keep=1" % ch, lead=tile, trail=meta, kind="chat", chevron="always"))
def practice_picker_html(d, m, query="", sheet=False):
    """Practice chats (A5 · 30): Search, then Tonight · Up next · Earlier, each a list of Date tile rows."""
    upcoming, earlier = _practice_sessions(d, m["id"])
    try:  # Lineup events you're Going to: coming up ones join Up next, past ones Earlier.
        lineup = d.execute("""SELECT e.id, e.date, e.start, e.kind, e.title, e.venue, e.city, e.description FROM lineup_events e
            JOIN lineup_rsvps r ON r.event_id=e.id AND r.member_id=? AND (r.going=1 OR r.state='going')
            ORDER BY e.date DESC LIMIT 16""", (m["id"],)).fetchall()
    except sqlite3.OperationalError:
        lineup = []
    q = (query or "").strip().lower()
    def keep_practice(row):
        if not q:
            return True
        blob = " ".join([row["date"] or "", row["title"] or "", row["location"] or ""]).lower()
        preview, _when = channel_preview(d, "practice:%d" % row["id"])
        return q in blob or q in (preview or "").lower()
    upcoming = [row for row in upcoming if keep_practice(row)]
    earlier = [row for row in earlier if keep_practice(row)]
    today = today_pt().isoformat()
    tonight = [row for row in upcoming if str(row["date"])[:10] == today]
    later = [row for row in upcoming if str(row["date"])[:10] != today]
    early_bits = [(str(row["date"]), _session_row(d, m["id"], row)) for row in earlier]
    later_bits = [(str(row["date"]) + (row["start"] or ""), _session_row(d, m["id"], row, upcoming=True)) for row in later]
    for event in lineup:
        blob = " ".join([event["date"] or "", event["title"] or "", event["venue"] or "", event["city"] or ""]).lower()
        if q and q not in blob:
            continue
        day = dt.date.fromisoformat(str(event["date"])[:10])
        place = (event["venue"] or event["city"] or "").strip()
        tile = components.date_tile(day.strftime("%a").upper(), str(day.day), components.event_tone(event["kind"]))
        if day >= today_pt():
            sub = " · ".join(x for x in (day.strftime("%a"), fmt_clock(event["start"]) if event["start"] else "", "Lineup") if x)
            later_bits.append((str(event["date"]) + (event["start"] or ""), str(components.row(
                event["title"] or place, sub, "/lineup/%d" % event["id"], lead=tile, kind="chat", chevron="always"))))
        else:
            early_bits.append((str(event["date"]), str(components.row(event["title"] or place, (event["description"] or "").strip() or place,
                                                                   "/lineup/%d" % event["id"], lead=tile, kind="chat", chevron="always"))))
    early_bits.sort(key=lambda item: item[0], reverse=True)
    later_bits.sort(key=lambda item: item[0])
    body = ""
    if tonight:
        body += str(components.group("Tonight", "".join(_session_row(d, m["id"], row, upcoming=True) for row in tonight)))
    if later_bits:
        body += str(components.group("Up next", "".join(html for _key, html in later_bits)))
    if early_bits:
        body += str(components.group("Earlier", "".join(html for _date, html in early_bits)))
    if not body:
        body = str(components.empty("No practice chats yet", "Tap Going on a practice and its chat shows up here.", icon_name="chat"))
    search = ('<form method=get action=/chat class=rg-pcsearch><input type=hidden name=view value=practices>%s</form>'
              % components.text_field("q", "Search", query or "", "Search all practice chats", type="search", lead_icon="search",
                                      attrs="enterkeyhint=search autocomplete=off"))
    bar = "" if sheet else str(components.top_bar("compact", "Chat", back_href="/chat?view=list", back_label="Chat"))
    return bar + '<div class="chatlistpage rg-pcpage">%s%s</div>' % (search, body)
@app.route("/chat")
@login_required
def chat():
    if request.args.get("view") == "practices":
        return page(practice_picker_html(db(), me(), request.args.get("q") or "", sheet=request.args.get("sheet") == "1"), tab="chat")
    if request.args.get("view") == "list":
        return page(team_chat_html(db(), me()), tab="chat")
    raw = (request.args.get("c") or "team").strip()
    if raw == "requests":
        d = db()
        return page(requests_list_html(d, me()) + _request_dialog(d) + _actions_bundle(), tab="chat")
    ch = parse_channel(raw)
    if not can_read(ch):
        if ch == "coaches" or ch.startswith("coach:"):
            # Coaches room · not for you (A5 · 27): say whose room it is and where to ask instead, not a bare 403.
            d = db()
            bar = _thread_bar(d, me(), ch).replace('id=threadMore', 'id=threadMore hidden', 1)
            return page(bar + '<div class="chatlistpage rg-roomrefusal">%s</div>' % components.empty(
                "This room is for coaches and admins", "Ask the coaches from Ask the club instead."), tab="chat"), 403
        abort(403)
    d = db()
    if ch.startswith("practice:"):
        join_practice_chat(d, int(ch.split(":", 1)[1]), me()["id"])
        d.commit()
    mark_chat_read(d, me()["id"], ch)
    label = "#everyone" if ch == "team" else ("the coaches" if (ch == "coaches" or ch.startswith("coach:")) else ("the board" if ch == "board" else "this chat"))
    if ch.startswith("practice:"):
        head = _thread_bar(d, me(), ch) + _request_dialog(d)
    elif ch.startswith("req:"):
        row_ = d.execute("SELECT * FROM club_requests WHERE id=?", (int(ch.split(":", 1)[1]),)).fetchone()
        head = _thread_bar(d, me(), ch) + _weather_actions(d, me(), row_)
    else:
        head = _thread_bar(d, me(), ch)
    extra = _actions_bundle()
    if ch.startswith("req:"):
        extra = _request_resolve_bar(d, me(), ch) + _request_dialog(d) + extra
    if ch.startswith("ch:") and is_club_admin():
        chan = d.execute("SELECT title, slug, rules FROM chat_channels WHERE slug=? AND kind='official'", (ch[3:],)).fetchone()
        if chan:
            extra = _channel_sheet(d, chan) + extra
    if ch == "team":
        prompt = "Message the team"
    elif ch == "coaches" or ch.startswith("coach:"):
        prompt = "Message the coaches"
    elif ch == "board":
        prompt = "Message the board"
    elif ch.startswith("practice:"):
        prompt = "Message tonight's practice"
    elif ch.startswith("req:"):
        req = d.execute("SELECT * FROM club_requests WHERE id=?", (int(ch.split(":", 1)[1]),)).fetchone()
        author = d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (req["member_id"],)).fetchone() if req else None
        prompt = "Reply to %s" % display_first(author) if author and _staff_view(req, me()) else "Reply"
    elif ch.startswith("ask:"):
        prompt = "Message"
    elif ch.startswith("ch:"):
        prompt = "Message #%s" % ch.split(":", 1)[1]
    else:
        prompt = "Message"
    # Tablet and desktop (A5 · Desktop / Tablet): the Chat list sits in a pane beside the thread; its + needs the
    # new-chat sheets, minus the ones this thread already has.
    pane = ('<aside class=chatpane aria-label="Chats">%s</aside>' % team_chat_html(d, me(), sheets=False)
            + _new_chat_sheet(d, me(), True) + _pick_people(d, me(), ask=True)
            + (_channel_sheet(d) if can_make_channel() else "")
            + ("" if "id=requestSheet" in head + extra or 'id="requestSheet"' in head + extra else _request_dialog(d)) + _CHAT_PLUS_JS)
    return page(pane + head + extra + T["chat"], tab="chat", ch=ch, chat_label=label, chat_placeholder=prompt, chat_locked=practice_chat_locked(d, ch), chat_seed=chat_page_messages(d, ch, 50))
@app.route("/chat/follow", methods=["POST"])
@login_required
def chat_follow_leave():
    pid = request.form.get("practice", type=int)
    if not pid:
        abort(400)
    if request.form.get("leave") == "1":
        db().execute("DELETE FROM chat_follows WHERE practice_id=? AND member_id=?", (pid, me()["id"]))
        db().commit()
    return redirect("/chat?view=list")
REQUEST_TOPICS = (
    ("practice", "Practice"),
    ("equipment", "Equipment & keys"),
    ("membership", "Membership & payments"),
    ("waiver", "Waiver & insurance"),
    ("other", "Something else"),
)
_BOARD_TOPICS = {"membership", "waiver"}
def _row_channel(html):
    found = re.search(r'data-ch="([^"]+)"', html or "")
    return found.group(1) if found else ""
def _hidden_row(d, mid, channel):
    if not channel:
        return False
    try:
        row = d.execute("SELECT at_id, reason FROM chat_hidden WHERE member_id=? AND channel=?", (mid, channel)).fetchone()
    except sqlite3.OperationalError:
        return False
    if not row:
        return False
    if (row["reason"] or "") == "delete":
        latest = d.execute("SELECT COALESCE(MAX(id),0) FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=?", (channel,)).fetchone()[0]
        if latest > (row["at_id"] or 0):
            d.execute("DELETE FROM chat_hidden WHERE member_id=? AND channel=?", (mid, channel))
            d.commit()
            return False
    return True
def _dm_blocked(d, mid, channel):
    if not (channel or "").startswith("dm:"):
        return False
    parts = channel.split(":")
    if len(parts) != 3:
        return False
    lo, hi = int(parts[1]), int(parts[2])
    other = hi if lo == mid else lo
    try:
        return d.execute("SELECT 1 FROM chat_blocks WHERE member_id=? AND other_id=?", (mid, other)).fetchone() is not None
    except sqlite3.OperationalError:
        return False
def _without_hidden(d, mid, rows):
    kept, left = [], []
    for html in rows:
        ch = _row_channel(html)
        if ch and _hidden_row(d, mid, ch):
            left.append(html)
        else:
            kept.append(html)
    return kept, left
def _pins_first(d, mid, rows):
    pinned, rest = [], []
    for html in rows:
        ch = _row_channel(html)
        hit = None
        if ch:
            try:
                hit = d.execute("SELECT 1 FROM chat_pins WHERE member_id=? AND channel=?", (mid, ch)).fetchone()
            except sqlite3.OperationalError:
                hit = None
        (pinned if hit else rest).append(html)
    return pinned + rest
def _rejoin_form(channel):
    return ('<form method=post action=/chat/rejoin class=chattools>%s<input type=hidden name=c value="%s">'
            '<button class="rg-btn secondary">Rejoin</button></form>') % (csrf_field(), escape(channel))
def _request_visible(row, m):
    if not row or not m:
        return False
    if row["member_id"] == m["id"]:
        return True
    if m["is_admin"]:
        return True
    if row["audience"] == "coaches":
        if (m["role"] or "") != "coach":
            return False
        sport = ""
        try:
            sport = row["sport"] or ""
        except (KeyError, IndexError):
            sport = ""
        if not sport:
            return True
        return any(item["slug"] == sport for item in _assigned_sports(db(), m))
    if row["audience"] == "board":
        return is_board(m)
    return False
def _staff_view(row, m):
    """Staff tools are for someone else looking at a request they can answer."""
    return bool(row and m and row["member_id"] != m["id"] and _request_visible(row, m))
def sport_short(name):
    """Sport initials for a Sport dot: Water Polo -> WP, Swimming -> SW."""
    words = [w for w in str(name or "Water Polo").replace("-", " ").split() if w]
    return ("".join(w[0] for w in words[:2]) if len(words) > 1 else words[0][:2]).upper()
app.jinja_env.globals.update(sport_short=sport_short)
def short_ago(stamp):
    """Compact age for cards: just now · 5m · 2h · Dec 3 (Pacific)."""
    try:
        moment = dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00").replace(" ", "T"))
    except ValueError:
        return ""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt.timezone.utc)
    mins = int((dt.datetime.now(dt.timezone.utc) - moment).total_seconds() // 60)
    if mins < 1:
        return "just now"
    if mins < 60:
        return "%dm" % mins
    if mins < 60 * 24:
        return "%dh" % (mins // 60)
    local = moment.astimezone(PT)
    return "%s %d" % (local.strftime("%b"), local.day)
def clock_range(a, b=""):
    """8–11 AM · 11 AM–2 PM · 9:00 AM – 5:00 PM style compact ranges (Figma A4 volunteer rows)."""
    def part(t):
        try: h, m = map(int, str(t).split(":")[:2])
        except ValueError: return "", ""
        return ("%d" % ((h - 1) % 12 + 1)) + ("" if m == 0 else ":%02d" % m), ("PM" if h >= 12 else "AM")
    x, xm = part(a)
    if not x: return ""
    if not b: return "%s %s" % (x, xm)
    y, ym = part(b)
    if not y: return "%s %s" % (x, xm)
    return ("%s–%s %s" % (x, y, ym)) if xm == ym else ("%s %s–%s %s" % (x, xm, y, ym))
app.jinja_env.globals.update(clock_range=clock_range)
def days_ago(stamp):
    """Who's going rows: today · yesterday · 4 days ago · Nov 3 (Pacific days)."""
    try:
        moment = dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00").replace(" ", "T"))
    except ValueError:
        return ""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt.timezone.utc)
    local = moment.astimezone(PT).date()
    n = (today_pt() - local).days
    if n <= 0: return "today"
    if n == 1: return "yesterday"
    if n < 7: return "%d days ago" % n
    return "on %s %d" % (local.strftime("%b"), local.day)
app.jinja_env.globals.update(short_ago=short_ago)
def _opened_ago(stamp):
    try:
        moment = dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
    except ValueError:
        return "Opened"
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt.timezone.utc)
    mins = int((dt.datetime.now(dt.timezone.utc) - moment).total_seconds() // 60)
    if mins < 1:
        return "Opened just now"
    if mins < 60:
        return "Opened %dm ago" % mins
    if mins < 60 * 24:
        return "Opened %dh ago" % (mins // 60)
    local = moment.astimezone(PT)
    return "Opened %s %d" % (local.strftime("%b"), local.day)
def _resolved_line(d, row):
    who = "someone"
    if row["resolved_by"]:
        person = d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (row["resolved_by"],)).fetchone()
        if person:
            who = display_first(person)
    when = ""
    if row["resolved_at"]:
        try:
            moment = dt.datetime.fromisoformat(str(row["resolved_at"]).replace("Z", "+00:00"))
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=dt.timezone.utc)
            local = moment.astimezone(PT)
            when = "%s %d" % (local.strftime("%b"), local.day)
        except ValueError:
            when = ""
    return "Resolved by %s · %s" % (who, when) if when else "Resolved by %s" % who
def _request_status(row, viewer):
    if row["status"] == "resolved":
        return "resolved"
    staff = _staff_view(row, viewer)
    replied = bool(row["staff_replied"])
    side = row["last_side"] or "member"
    if staff:
        if not replied:
            return "New"
        return "Waiting on you" if side == "member" else "Waiting on them"
    if not replied:
        return "Waiting on them"
    return "Waiting on you" if side == "staff" else "Waiting on them"
def _requests_for(d, m):
    try:
        rows = d.execute("SELECT * FROM club_requests ORDER BY updated_at DESC").fetchall()
    except sqlite3.OperationalError:
        return []
    return [row for row in rows if _request_visible(row, m)]
def _requests_inbox_meta(d, m):
    rows = _requests_for(d, m)
    open_rows = [row for row in rows if row["status"] != "resolved"]
    staff = any(_staff_view(row, m) for row in open_rows) or bool(m["is_admin"] or (m["role"] or "") == "coach")
    if staff and (m["is_admin"] or (m["role"] or "") == "coach"):
        visible_open = [row for row in open_rows if row["member_id"] != m["id"] or True]
        count = len([row for row in open_rows if _staff_view(row, m) or row["member_id"] == m["id"]])
        # Staff badge is how many requests are still open for them to see.
        count = len(open_rows)
        sub = "%d open" % count if count else "No open requests — nice."
        return count, sub, count
    unread = 0
    for row in rows:
        unread += chat_unread_n(d, m["id"], "req:%d" % row["id"])
    sub = _request_status(open_rows[0], m) if open_rows else "No open requests — nice."
    return len(open_rows), sub, unread
def _coach_chat_title(d, ch):
    slug = ch.split(":", 1)[1]
    name = slug.replace("-", " ").title()
    for sport in club_sports(d):
        if sport["slug"] == slug:
            name = sport["name"]
            break
    return "%s coaches" % name
def _assigned_sports(d, m):
    """Sports this person coaches. An admin who is not a coach is not in this list."""
    if not m or (m["role"] or "") != "coach":
        return []
    try:
        import clubadmin
        slugs = clubadmin.coached_slugs(d, m["id"])
    except Exception:
        slugs = set()
    return [sport for sport in club_sports(d) if sport["slug"] in slugs]
def _open_scoped(d, m, audience, sport=""):
    n = 0
    for row in _requests_for(d, m):
        if row["status"] == "resolved" or row["audience"] != audience:
            continue
        if sport and (row["sport"] or "") != sport:
            continue
        n += 1
    return n
def _section(label, rows):
    if not rows:
        return ""
    return str(components.group(label, Markup("".join(rows))))
def _inbox_role_sections(d, m):
    """Coaches and Admin hold the staff inboxes. Ask the club is only for people who can still file one."""
    parts = []
    coach_rows = []
    assigned = _assigned_sports(d, m)
    if not assigned and is_active_coach(m):
        # A coach with no sport yet keeps the original coaches room (no requests until they have a sport).
        legacy = [s for s in club_sports(d) if s["slug"] == legacy_coach_slug(d)]
        for sport in legacy:
            ch = coach_channel(d, sport["slug"])
            if not chat_enabled(d, ch): continue
            preview, when = channel_preview(d, ch)
            coach_rows.append(_chat_row("/chat?c=%s" % ch, "C", "%s coaches" % sport["name"], preview or "Coaches only · can't be deleted", when, chat_unread_n(d, m["id"], ch), "sky", chat_muted(d, m["id"], ch)))
    for sport in assigned:
        ch = coach_channel(d, sport["slug"])
        if not chat_enabled(d, ch):
            continue
        preview, when = channel_preview(d, ch)
        coach_rows.append(_chat_row("/chat?c=%s" % ch, "C", "%s coaches" % sport["name"], preview or "Coaches only · can't be deleted", when, chat_unread_n(d, m["id"], ch), "sky", chat_muted(d, m["id"], ch)))
        n = _open_scoped(d, m, "coaches", sport["slug"])
        coach_rows.append(_chat_row("/chat?c=requests&sport=%s" % escape(sport["slug"]), "R", "%s requests" % sport["name"],
                                    "%d open" % n if n else "No open requests — nice.", "", n, "sun", False))
    if is_club_admin(m):
        # Admins and the board see every sport's coaches chat with its unread badge. They aren't notified.
        shown = {coach_channel(d, sp["slug"]) for sp in assigned}
        if not assigned and is_active_coach(m): shown.add(coach_channel(d, legacy_coach_slug(d)))
        for sport in club_sports(d):
            ch = coach_channel(d, sport["slug"])
            if ch in shown or not chat_enabled(d, ch) or not coach_room_members(d, sport["slug"]):
                continue
            shown.add(ch)
            preview, when = channel_preview(d, ch)
            coach_rows.append(_chat_row("/chat?c=%s" % ch, "C", "%s coaches" % sport["name"], preview or "Coaches chat · you can view it", when,
                                        chat_unread_n(d, m["id"], ch), "sky", chat_muted(d, m["id"], ch)))
    parts.append(_section("Coaches", coach_rows))
    admin_rows = []
    if is_board(m) and chat_enabled(d, "board"):
        preview, when = channel_preview(d, "board")
        admin_rows.append(_chat_row("/chat?c=board", "B", "Board room", preview or "Private to board members", when, chat_unread_n(d, m["id"], "board"), "grape", chat_muted(d, m["id"], "board")))
        n = _open_scoped(d, m, "board")
        admin_rows.append(_chat_row("/chat?c=requests&audience=board", "R", "Board requests",
                                    "%d open" % n if n else "No open requests — nice.", "", n, "grape", False))
    parts.append(_section("Admin", admin_rows))
    ask = []
    if not is_board(m):
        if (m["role"] or "") == "coach":
            if leaders.board_requests_on(d) and leaders.board_people(d):  # board chat off (no board yet) = requests off
                ask.append(str(components.row("Request the board", "Private to board members", "/chat?view=list", lead="B", lead_tone="grape",
                                              kind="chat", extra=" data-open-request data-to=board data-lock=board data-about=other")))
        else:
            ask += _ask_rows(d, m)
            _n, sub, badge = _requests_inbox_meta(d, m)
            ask.append(str(components.row("Your requests", sub, "/chat?c=requests", lead="R", lead_tone="avatar", kind="chat", badge=badge or "")))
    parts.append(_section("Ask the club", ask))
    return "".join(parts)
def _thread_title(d, m, ch):
    if ch == "team":
        return "#everyone"
    if ch == "board":
        return "Board room"
    if ch == "coaches":
        return _coach_chat_title(d, "coach:" + legacy_coach_slug(d))
    if ch.startswith("coach:"):
        return _coach_chat_title(d, ch)
    if ch.startswith("ch:"):
        return "#" + ch.split(":", 1)[1]
    if ch.startswith("grp:"):
        slug = ch.split(":", 1)[1]
        row = d.execute("SELECT title FROM chat_channels WHERE slug=? AND kind='group'", (slug,)).fetchone()
        return (row["title"] if row and row["title"] else slug.replace("-", " ").title())
    if ch.startswith("dm:"):
        return _other_dm_name(d, ch, m["id"])
    if ch.startswith("practice:"):
        row = d.execute("SELECT title FROM practices WHERE id=?", (int(ch.split(":", 1)[1]),)).fetchone()
        return (row["title"] if row and row["title"] else "Practice")
    if ch.startswith("req:"):
        row = d.execute("SELECT subject FROM club_requests WHERE id=?", (int(ch.split(":", 1)[1]),)).fetchone()
        return ((row["subject"] or "").strip() if row else "") or "Request"
    return "Chat"
def _joined_count(d):
    return d.execute("SELECT COUNT(*) FROM members WHERE COALESCE(role,'')!='system' AND COALESCE(joined,0)=1").fetchone()[0]
def _thread_people(d, ch):
    if ch == "board":
        return d.execute("SELECT COUNT(*) FROM members WHERE COALESCE(board_member,0)=1").fetchone()[0]
    if ch == "coaches":
        return len(coach_room_members(d, legacy_coach_slug(d)))
    if ch.startswith("coach:"):
        return len(coach_room_members(d, ch.split(":", 1)[1]))
    return _joined_count(d)
def _thread_subtitle(d, ch):
    if ch.startswith("dm:"):
        return "Direct message"
    if ch.startswith("req:"):
        # Top bar · Chat on a request (A5 · 26): who it went to (or who asked) and where it stands.
        row = d.execute("SELECT * FROM club_requests WHERE id=?", (int(ch.split(":", 1)[1]),)).fetchone()
        if not row:
            return ""
        m = me()
        if row["member_id"] == m["id"]:
            where = "To the board" if row["audience"] == "board" else "To coaches"
        else:
            asker = d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (row["member_id"],)).fetchone()
            where = "From %s" % (display_first(asker) if asker else "someone")
        if row["status"] == "resolved":
            return "%s · resolved" % where
        status = _request_status(row, m).lower()
        return "%s · %s" % (where, "waiting" if status.startswith("waiting on them") else status)
    if ch.startswith("practice:"):
        # Top bar · Chat on a practice chat (A5 · 10): when it is, or that it ended ("Nov 10 · ended").
        row = d.execute("SELECT date, start, cancelled FROM practices WHERE id=?", (int(ch.split(":", 1)[1]),)).fetchone()
        if not row:
            return ""
        day = dt.date.fromisoformat(row["date"])
        short = "%s %d" % (day.strftime("%b"), day.day)
        if row["cancelled"]:
            return "%s · cancelled" % short
        if practice_chat_locked(d, ch):
            return "%s · ended" % short
        when = "Tonight" if day == today_pt() else ("%s, %s" % (day.strftime("%a"), short))
        return "%s · %s" % (when, fmt_clock(row["start"])) if row["start"] else when
    if ch == "coaches" or ch.startswith("coach:"):
        n = _thread_people(d, ch)
        return "%d %s · Admins & Board can view" % (n, "coach" if n == 1 else "coaches")
    if ch.startswith("grp:"):
        return "Group · Grunions Aquatics"
    n = _thread_people(d, ch)
    return "%d %s · Grunions Aquatics" % (n, "person" if n == 1 else "people")
def _thread_mark(d, m, ch):
    """40×40 rounded-square mark. Channels use # on the inbox color. A 1:1 uses a photo or initials."""
    if ch.startswith("dm:"):
        parts = ch.split(":")
        other = int(parts[2]) if int(parts[1]) == m["id"] else int(parts[1])
        person = d.execute("SELECT first, last, preferred_first, photo FROM members WHERE id=?", (other,)).fetchone()
        if person and person["photo"]:
            return '<span class="cheadmark sky"><img src="/avatar/%d?v=%s" alt=""></span>' % (other, escape(str(person["photo"])))
        name = _other_dm_name(d, ch, m["id"]) if person else "Someone"
        letters = ("".join(part[:1] for part in name.split()[:2]) or "?").upper()
        return '<span class="cheadmark sky">%s</span>' % escape(letters)
    if ch.startswith("grp:"):
        title = _thread_title(d, m, ch)
        letters = ("".join(part[:1] for part in title.split()[:2]) or "G").upper()
        return '<span class="cheadmark sky">%s</span>' % escape(letters)
    tone = "lime"
    if ch == "board":
        tone = "grape"
    elif ch == "coaches" or ch.startswith("coach:"):
        tone = "sky"
    elif ch.startswith("ch:"):
        tone = {"water-polo": "sun", "social": "mango", "womens-open": "bubble"}.get(ch.split(":", 1)[1], "sun")
    return '<span class="cheadmark %s">#</span>' % tone
def _thread_back():
    place = (request.args.get("place") or "").strip()
    if place == "me":
        return "/inbox?place=me"
    if place == "everything":
        return "/inbox"
    return "/chat?view=list"
def _thread_bar(d, m, ch):
    """Top bar · Type=Chat (library 19:8): ‹ back · chat avatar · name over "N people · team" · ⋯ (chat actions)."""
    title = _thread_title(d, m, ch)
    attrs = _action_attrs(ch, title)
    chevron = '<svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M12.5 4.5 7 10l5.5 5.5" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    return ('<div class=chead><a class=cheadback href="%s" aria-label="Back">%s</a>%s'
            '<button type=button class=cheadname id=threadName %s><b>%s</b><small>%s</small></button>'
            '<button type=button class=cheadmore id=threadMore aria-label="Chat actions" %s>%s</button></div>'
            ) % (escape(_thread_back()), components.icon("chevron_left"), _thread_mark(d, m, ch), attrs, escape(title), escape(_thread_subtitle(d, ch)), attrs, components.icon("more"))
def _actions_bundle():
    """06.35–06.37 Chat actions. Two graphite cards, not one gray menu."""
    token = str(csrf_field())
    def ico(d):
        return ('<svg class=actico width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">'
                '<path d="%s" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>' % d)
    bell = ico("M6.5 9.5a5.5 5.5 0 0 1 11 0c0 6 2.5 6.5 2.5 8.5H4c0-2 2.5-2.5 2.5-8.5M9.5 20.5a2.5 2.5 0 0 0 5 0")
    pin = ico("M8 4h8v6l2 3H6l2-3V4M12 13v7")
    check = ico("M5 12.5 9.5 17 19 7")
    info = ico("M12 20a8 8 0 1 0 0-16 8 8 0 0 0 0 16M12 11v5M12 8h.01")
    pencil = ico("M4 20l4-1L19 8l-3-3L5 16l-1 4")
    leave = ico("M10 5H6v14h4M10 12h10M16 8l4 4-4 4")
    trash = ico("M5 7h14M9 7V5h6v2M8 7l1 13h6l1-13")
    user = ico("M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8M5 20c1.5-3 4-4.5 7-4.5S17.5 17 19 20")
    block = ico("M6 6l12 12M18 6 6 18")
    def item(tag, ident, label, icon_name, attrs="", destructive=False, sub_id=""):
        """Menu item (library 108:1050) inside the chat actions sheet; forms post with the chat in their hidden c."""
        href = ""
        if tag == "a":
            href = attrs.split('href="', 1)[1].split('"', 1)[0]
            attrs = attrs.replace('href="%s"' % href, "").strip()
        return str(components.menu_item(label, icon_name, href, ("id=%s %s" % (ident, attrs)).strip(), destructive, sub_id))
    def posted(action, button):
        return '<form method=post action=%s>%s<input type=hidden name=c>%s</form>' % (action, token, button)
    # Chat actions (A5 · 18, 34): Menu · Sheet — grabber, items, divider, the destructive item last. Items show by chat
    # kind (openActions). Mute pushes its choices into the same sheet (A5 · 19).
    mutes = (str(components.choice("mute", "1h", "1 hour")) + str(components.choice("mute", "8h", "8 hours", checked=True))
             + str(components.choice("mute", "tomorrow", "Until tomorrow", "8 AM")) + str(components.choice("mute", "on", "Until I turn it back on"))
             + '<span id=actUnmuteWrap hidden>' + str(components.choice("mute", "off", "Unmute")) + '</span>')
    mute_foot = ('<div class=rg-shacts><button type=button class="rg-btn secondary" id=actMuteCancel>Back</button>'
                 + str(components.button("Mute", "primary")) + '</div>')
    views = (str(components.sheet_view("actMutes", "Mute", mutes, mute_foot, back_id="actMuteBack", form_action="/chat/mute",
                                       hidden=token + '<input type=hidden name=c>', title_id="actMuteTitle"))
             + '<form method=post action=/chat/channel-delete id=actDeleteForm class="newcard actcard" hidden>' + token + '<input type=hidden name=c>'
             '<p id=actDeleteCopy></p><label>Type the channel name<input name=confirm autocomplete=off></label>'
             '<p class="ty-muted ty-sm" id=actDeleteHelp></p><button class="rg-btn primary full">Delete channel</button></form>')
    html = str(components.menu("chatActions", [
        '<span hidden><b id=actTitle>Chat</b><small id=actSub></small><span id=actMark></span></span>',
        item("a", "actInfo", "Channel info", "info", 'href="/chat/info"'),
        item("a", "actProfile", "View profile", "person", 'href="/" hidden'),
        item("button", "actMuteOpen", "Mute", "bell_off", "", sub_id="actMuteLabel"),
        posted("/chat/pin", item("button", "actPin", "Pin to top", "pin_top", "name=pin value=on type=submit", sub_id="actPinLabel")),
        posted("/chat/read", item("button", "actRead", "Mark as read", "check", "name=read value=1 type=submit")),
        item("a", "actPolls", "Polls", "poll", 'href="/chat/polls" hidden'),
        item("a", "actChanEdit", "Edit channel", "edit", 'href="/chat/channels" hidden'),
        item("a", "actChannels", "Channels", "chat", 'href="/chat/channels" hidden'),
        posted("/chat/block", item("button", "actBlock", "Block", "close", "hidden type=submit", sub_id="actBlockLabel"))],
        destructive=(posted("/chat/leave", item("button", "actLeave", "Leave channel", "close", "type=submit", True))
                     + posted("/chat/hide", item("button", "actDeleteChat", "Delete chat", "trash", "hidden type=submit", True))
                     + item("button", "actChanDelete", "Delete channel", "trash", "hidden", True)),
        main_id="actMain", divider_id="actDivider", views=views))
    script = (
        '<script>(function(){if(window.grunionsChatActions)return;window.grunionsChatActions=1;'
        'function openBox(el,anchor){if(!el)return;if(window.grunionsOpenSheet)grunionsOpenSheet(el);else el.showModal();'
        'el.classList.remove("popover");el.style.left="";el.style.top="";'
        'if(window.innerWidth>=768&&anchor){el.classList.add("popover");var r=anchor.getBoundingClientRect(),w=340;'
        'el.style.left=Math.max(16,Math.min(r.left,window.innerWidth-w-16))+"px";el.style.top=(r.bottom+8)+"px";}}'
        'function show(id,on){var n=document.getElementById(id);if(n)n.hidden=!on;}'
        'function openActions(src){var box=document.getElementById("chatActions");if(!box||!src)return;'
        'var ch=src.getAttribute("data-ch")||"",kind=src.getAttribute("data-kind")||"",title=src.getAttribute("data-title")||"Chat";'
        'var people=src.getAttribute("data-people")||"",muted=src.getAttribute("data-muted")==="1";'
        'var required=src.getAttribute("data-required")==="1",manage=src.getAttribute("data-manage")==="1",profile=src.getAttribute("data-profile")||"",permanent=src.getAttribute("data-permanent")||"";'
        'var admin=src.getAttribute("data-admin")==="1";'
        'box.setAttribute("data-people", people);box.setAttribute("data-muted", muted?"1":"0");'
        'box.querySelectorAll("input[name=c]").forEach(function(i){i.value=ch});'
        'document.getElementById("actTitle").textContent=title;'
        'var sub=document.getElementById("actSub");'
        'if(kind==="everyone") sub.textContent=people+" people · the whole team";'
        'else if(kind==="direct") sub.textContent="Direct chat · Me › Chat";'
        'else if(src.getAttribute("data-permanent")==="coaches") sub.textContent=people+(people==="1"?" coach":" coaches")+" · Admins & Board can view";'
        'else sub.textContent=people+" people · Grunions Aquatics";'
        'var mark=document.getElementById("actMark");'
        'mark.textContent=kind==="direct"?((title.match(/[A-Za-z]/g)||["?"]).slice(0,2).join("").toUpperCase()):"#";'
        'document.getElementById("actMutes").hidden=true;document.getElementById("actMain").hidden=false;document.getElementById("actDeleteForm").hidden=true;'
        'var channel=kind==="channel"||kind==="everyone"||kind==="group",everyone=kind==="everyone";'
        'var fromThread=src.id==="threadName"||src.id==="threadMore";'
        'show("actInfo", channel);'
        'var info=document.getElementById("actInfo");if(info)info.href="/chat/info?c="+encodeURIComponent(ch)+(fromThread?"&from=thread":"&from=list");'
        'show("actProfile", kind==="direct"&&!!profile);var prof=document.getElementById("actProfile");if(prof)prof.href=profile||"#";'
        'show("actRead", !fromThread);'
        'show("actPolls", /^(team|board|coaches)$|^(ch|practice|coach):/.test(ch));var pl=document.getElementById("actPolls");if(pl)pl.href="/chat/polls?c="+encodeURIComponent(ch);'
        'show("actChanEdit", manage&&kind==="channel"&&!permanent);'
        'show("actChannels", channel&&kind!=="group"&&src.getAttribute("data-channels")==="1");'
        'var edit=document.getElementById("actChanEdit");if(edit)edit.href=ch==="team"?"/chat/channels":"/chat/channels?edit="+encodeURIComponent(ch.split(":").slice(1).join(":"));'
        'show("actBlock", kind==="direct");var blockLabel=document.getElementById("actBlockLabel");if(blockLabel) blockLabel.textContent="Block "+title;'
        # Hidden, not dimmed, when it can't be done (#everyone, required and permanent rooms): no row for a dead action.
        'show("actLeave", channel&&!(everyone||required||permanent));'
        'show("actDeleteChat", kind==="direct");'
        'show("actChanDelete", manage&&kind==="channel"&&!permanent);'
        'show("actDivider", ["actLeave","actDeleteChat","actChanDelete"].some(function(id){var n=document.getElementById(id);return n&&!n.hidden;}));'
        'var status=src.getAttribute("data-mute")||(muted?"Until tomorrow":"");'
        'var ml=document.getElementById("actMuteLabel");if(ml) ml.textContent=muted?("Muted · "+status):"Mute";'
        'document.getElementById("actMuteTitle").textContent="Mute "+title;'
        'show("actUnmuteWrap", muted);'
        'var pinned=src.getAttribute("data-pinned")==="1";'
        'var pin=document.getElementById("actPin");if(pin) pin.value=pinned?"off":"on";'
        'var pinLabel=document.getElementById("actPinLabel");if(pinLabel) pinLabel.textContent=pinned?"Unpin":"Pin to top";'
        'openBox(box, src);}'
        'function openMuteList(){document.getElementById("actMain").hidden=true;document.getElementById("actMutes").hidden=false;}'
        'function closeMuteList(){document.getElementById("actMutes").hidden=true;document.getElementById("actMain").hidden=false;}'
        'function openDeleteConfirm(){var btn=document.getElementById("actChanDelete");if(btn&&btn.classList.contains("actrowdim"))return;'
        'var title=(document.getElementById("actTitle").textContent||"").replace(/^#/,"");'
        'var people=(document.getElementById("chatActions").getAttribute("data-people")||"");'
        'document.getElementById("actMain").hidden=true;document.getElementById("actDeleteForm").hidden=false;'
        'document.getElementById("actDeleteCopy").textContent="Delete #"+title+" for "+people+" people? Messages can\'t be recovered.";'
        'document.getElementById("actDeleteHelp").textContent="Deletes it and its history for all "+people+" people.";}'
        'document.addEventListener("click",function(e){var mute=e.target.closest&&e.target.closest("#actMuteOpen");if(mute){e.preventDefault();openMuteList();return;}'
        'if(e.target.closest&&e.target.closest("#actMuteBack,#actMuteCancel")){e.preventDefault();closeMuteList();return;}'
        'var del=e.target.closest&&e.target.closest("#actChanDelete");if(del){e.preventDefault();openDeleteConfirm();return;}'
        'var t=e.target.closest&&e.target.closest("#threadName,#threadMore,[data-open-request]");'
        'if(t&&(t.id==="threadName"||t.id==="threadMore")){e.preventDefault();openActions(t);return;}'
        'if(t&&t.hasAttribute("data-open-request")){e.preventDefault();var form=document.getElementById("requestForm");'
        'if(!form)return;var to=t.getAttribute("data-to"),about=t.getAttribute("data-about"),subject=t.getAttribute("data-subject"),practice=t.getAttribute("data-practice");'
        'var sp=t.getAttribute("data-sport");if(sp&&form.sport)form.sport.value=sp;if(to)form.audience.value=to;if(about)form.topic.value=about;if(subject)form.subject.value=subject;if(form.practice)form.practice.value=practice||"";'
        'form.dataset.lock=t.getAttribute("data-lock")||"";'
        'if(form.dataset.lock==="board"){form.audience.value="board";form.dataset.kept="1";}if(form.dataset.lock==="sport"){form.audience.value="coaches";form.dataset.kept="1";}'
        'var pk=document.getElementById("pickPeople");if(pk&&pk.open){if(window.grunionsCloseSheet)grunionsCloseSheet(pk);else pk.close();}'
        'if(window.grunionsPaintRequest)grunionsPaintRequest();openBox(document.getElementById("requestSheet"), t);}});'
        'var hold,held=false;document.addEventListener("pointerdown",function(e){var row=e.target.closest&&e.target.closest("a.chatrow[data-ch],a.rg-row[data-ch],a.practcard[data-ch]");if(!row)return;'
        'held=false;hold=setTimeout(function(){held=true;openActions(row);},480);});'
        'document.addEventListener("click",function(e){if(!held)return;if(e.target.closest&&e.target.closest("a.chatrow[data-ch],a.rg-row[data-ch],a.practcard[data-ch]")){e.preventDefault();held=false;}},true);'
        'document.addEventListener("pointerup",function(){clearTimeout(hold);});'
        'document.addEventListener("pointermove",function(){clearTimeout(hold);});'
        'document.addEventListener("contextmenu",function(e){var row=e.target.closest&&e.target.closest("a.chatrow[data-ch],a.rg-row[data-ch],a.practcard[data-ch]");if(!row)return;e.preventDefault();openActions(row);});'
        '})();</script>'
    )
    return html + script

def _mute_until(kind):
    now = dt.datetime.now(dt.timezone.utc)
    if kind == "1h":
        return (now + dt.timedelta(hours=1)).isoformat()
    if kind == "8h":
        return (now + dt.timedelta(hours=8)).isoformat()
    if kind == "tomorrow":
        nxt = dt.datetime.combine(today_pt() + dt.timedelta(days=1), dt.time.min, PT)
        return nxt.astimezone(dt.timezone.utc).isoformat()
    if kind == "on":
        return ""
    return None
def _back_to_chat(ch):
    if ch:
        return redirect("/chat?c=%s" % ch)
    return redirect(request.referrer or "/chat?view=list")
@app.route("/chat/mute", methods=["POST"])
@login_required
def chat_mute():
    ch = parse_channel(request.form.get("c") or "")
    if not can_read(ch): abort(403)
    d = db()
    kind = request.form.get("mute") or ""
    if kind == "off":
        d.execute("DELETE FROM chat_mutes WHERE member_id=? AND channel=?", (me()["id"], ch))
    else:
        until = _mute_until(kind)
        if until is None:
            abort(400)
        d.execute("""INSERT INTO chat_mutes(member_id, channel, until) VALUES(?,?,?)
            ON CONFLICT(member_id, channel) DO UPDATE SET until=excluded.until""", (me()["id"], ch, until))
    d.commit()
    return _back_to_chat(ch)
@app.route("/chat/pin", methods=["POST"])
@login_required
def chat_pin():
    ch = parse_channel(request.form.get("c") or "")
    if not can_read(ch): abort(403)
    d = db()
    if request.form.get("pin") == "off":
        d.execute("DELETE FROM chat_pins WHERE member_id=? AND channel=?", (me()["id"], ch))
    else:
        d.execute("""INSERT INTO chat_pins(member_id, channel, at) VALUES(?,?,?)
            ON CONFLICT(member_id, channel) DO UPDATE SET at=excluded.at""", (me()["id"], ch, utc_stamp()))
    d.commit()
    return redirect("/chat?view=list")
@app.route("/chat/read", methods=["POST"])
@login_required
def chat_mark_read():
    ch = parse_channel(request.form.get("c") or "")
    if not can_read(ch): abort(403)
    mark_chat_read(db(), me()["id"], ch)
    return redirect("/chat?view=list")
@app.route("/chat/leave", methods=["POST"])
@login_required
def chat_leave():
    ch = parse_channel(request.form.get("c") or "")
    if not can_read(ch): abort(403)
    kind, required, _manage, _profile, permanent = _action_meta(ch)
    if permanent or kind == "everyone" or required or kind not in ("channel", "group"):
        abort(400)
    d = db()
    latest = d.execute("SELECT COALESCE(MAX(id),0) FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=?", (ch,)).fetchone()[0]
    d.execute("""INSERT INTO chat_hidden(member_id, channel, reason, at_id) VALUES(?,?, 'leave', ?)
        ON CONFLICT(member_id, channel) DO UPDATE SET reason='leave', at_id=excluded.at_id""", (me()["id"], ch, latest))
    d.commit()
    flash("You left. You can rejoin from Browse channels.")
    return redirect("/chat?view=list")
@app.route("/chat/rejoin", methods=["POST"])
@login_required
def chat_rejoin():
    ch = parse_channel(request.form.get("c") or "")
    if not ch: abort(400)
    db().execute("DELETE FROM chat_hidden WHERE member_id=? AND channel=?", (me()["id"], ch))
    db().commit()
    return redirect("/chat?c=%s" % ch)
@app.route("/chat/hide", methods=["POST"])
@login_required
def chat_hide():
    ch = parse_channel(request.form.get("c") or "")
    if not ch.startswith("dm:") or not can_read(ch): abort(403)
    d = db()
    latest = d.execute("SELECT COALESCE(MAX(id),0) FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=?", (ch,)).fetchone()[0]
    d.execute("""INSERT INTO chat_hidden(member_id, channel, reason, at_id) VALUES(?,?, 'delete', ?)
        ON CONFLICT(member_id, channel) DO UPDATE SET reason='delete', at_id=excluded.at_id""", (me()["id"], ch, latest))
    d.commit()
    return redirect("/inbox?place=me")
@app.route("/chat/block", methods=["POST"])
@login_required
def chat_block():
    ch = parse_channel(request.form.get("c") or "")
    if not ch.startswith("dm:") or not can_read(ch): abort(403)
    parts = ch.split(":")
    other = int(parts[2]) if int(parts[1]) == me()["id"] else int(parts[1])
    d = db()
    d.execute("INSERT OR IGNORE INTO chat_blocks(member_id, other_id) VALUES(?,?)", (me()["id"], other))
    latest = d.execute("SELECT COALESCE(MAX(id),0) FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=?", (ch,)).fetchone()[0]
    d.execute("""INSERT INTO chat_hidden(member_id, channel, reason, at_id) VALUES(?,?, 'block', ?)
        ON CONFLICT(member_id, channel) DO UPDATE SET reason='block', at_id=excluded.at_id""", (me()["id"], ch, latest))
    d.commit()
    return redirect("/inbox?place=me")
@app.route("/chat/person/<int:mid>")
@login_required
def chat_person(mid):
    """2.0 / Person profile (08.72 teammate, 08.73 coach & admin view). Tap any person in chat, Who's going or the roster."""
    d = db(); viewer = me()
    person = d.execute("SELECT * FROM members WHERE id=? AND COALESCE(role,'')!='system'", (mid,)).fetchone()
    if not person: abort(404)
    name = ("%s %s" % (display_first(person), person["last"] or "")).strip()
    role = {"coach": "Coach", "admin": "Admin"}.get(person["role"] or "", "Teammate")
    if person["id"] == viewer["id"]: role = "You"
    line1 = " · ".join(x for x in ((person["pronouns"] or "").strip() if person["show_pronouns"] else "", "Coach" if (person["role"] or "") == "coach" else "") if x)
    since = (person["created"] or "")[:4]
    line2 = " · ".join(x for x in (("%s since %s" % (org_name(), since)) if since else org_name(), (person["other_clubs"] or "").strip()) if x)
    today = today_pt()
    practices = d.execute("SELECT COUNT(*) FROM checkins WHERE member_id=?", (mid,)).fetchone()[0]
    month = d.execute("SELECT COUNT(*) FROM checkins WHERE member_id=? AND substr(practice_date,1,7)=?", (mid, today.isoformat()[:7])).fetchone()[0]
    try:
        events = d.execute("SELECT COUNT(*) FROM lineup_rsvps WHERE member_id=? AND going=1", (mid,)).fetchone()[0]
    except sqlite3.OperationalError:
        events = 0
    show_stats = person["show_attendance"] != 0 or can_host_practice()
    together = [r["t"] for r in d.execute("""SELECT COALESCE(NULLIF(p.title,''), 'Practice') AS t FROM practices p
        JOIN rsvps a ON a.practice_id=p.id AND a.member_id=? AND a.going=1
        JOIN rsvps b ON b.practice_id=p.id AND b.member_id=? AND b.going=1
        WHERE p.date>=? AND COALESCE(p.cancelled,0)=0 ORDER BY p.date LIMIT 2""", (mid, viewer["id"], today.isoformat()))]
    drives = d.execute("SELECT area, seats FROM ride_offers WHERE driver_id=? ORDER BY id DESC LIMIT 1", (mid,)).fetchone() if mid != viewer["id"] else None
    if request.args.get("sheet"):
        # Recipe / Person · Teammate (A5 · 5b): the same person, pushed into the sheet that was tapped from.
        sports = [r["s"] for r in d.execute("""SELECT p.sport AS s, COUNT(*) n FROM checkins c JOIN practices p ON p.date=c.practice_date
            WHERE c.member_id=? AND COALESCE(p.sport,'')!='' GROUP BY p.sport ORDER BY n DESC LIMIT 2""", (mid,))]
        who_line = " · ".join(x for x in ((person["pronouns"] or "").strip() if person["show_pronouns"] else "", *sports) if x)
        acts = ""
        if mid != viewer["id"]:
            acts = components.button("Message", "primary", href="/chat?c=%s" % dm_channel(viewer["id"], mid))
        teams = [(org_name(), " · ".join(x for x in (" · ".join(sports), ("since %s" % since) if since else "") if x))]
        teams += [(x.strip(), "") for x in (person["other_clubs"] or "").split(",") if x.strip()]
        together_rows = []
        if together: together_rows.append(("Going together", " · ".join(together)))
        if drives and drives["area"]: together_rows.append(("Drives to practice", "%s area · %d seat%s" % (drives["area"], drives["seats"] or 0, "" if (drives["seats"] or 0) == 1 else "s")))
        return str(components.person_sheet(
            role, name, initials(person), ("/avatar/%d?v=%s" % (mid, person["photo"])) if person["photo"] else "",
            (who_line, ("%s since %s" % (org_name(), since)) if since else ""), acts,
            ((practices, "Practices"), (month, "This month"), (events, "Events")) if show_stats else (),
            (("Teams & groups", teams), ("", together_rows))))
    ref = request.args.get("back") or ""
    if not ref.startswith("/"):
        r = request.referrer or ""
        ref = urllib.parse.urlparse(r).path + (("?" + urllib.parse.urlparse(r).query) if urllib.parse.urlparse(r).query else "") if r.startswith(request.host_url) else ""
    if not ref or ref.startswith("/chat/person/"): ref = "/chat?view=list"
    av = ('<img src="/avatar/%d?v=%s" alt="">' % (mid, escape(person["photo"]))) if person["photo"] else escape(initials(person))
    acts = ""
    if mid != viewer["id"]:
        acts = ('<div class=rg-pfacts><a class="rg-pfbtn lime" href="/chat?c=%s">%s<span>Message</span></a>%s</div>'
                % (escape(dm_channel(viewer["id"], mid)), components.icon("chat"),
                   ('<a class=rg-pfbtn href="/admin/member/%d">Manage member</a>' % mid) if can_host_practice() else ""))
    stats = ""
    if show_stats:
        stats = ('<div class=rg-pfstats><div class="rg-pfstat on"><b>%d</b><span>PRACTICES</span></div><div class=rg-pfstat><b>%d</b><span>THIS MONTH</span></div>'
                 '<div class=rg-pfstat><b>%d</b><span>EVENTS</span></div></div>' % (practices, month, events))
    rows = [("Teams in common", org_name())]
    if together: rows.append(("Going together", " · ".join(together)))
    if drives and drives["area"]: rows.append(("Drives to practice", "%s area · %d seat%s" % (drives["area"], drives["seats"] or 0, "" if (drives["seats"] or 0) == 1 else "s")))
    card = '<div class=rg-pfcard>%s</div>' % "".join('<div class=rg-pfrow><b>%s</b><small>%s</small></div>' % (escape(a), escape(b)) for a, b in rows)
    html = ('<div class=rg-profile><div class=rg-pftop>%s<span class=rg-pfpill>%s</span></div>'
            '<div class=rg-pfhero><span class="rg-pfav tone-%s">%s</span><div class=rg-pfname><h1>%s</h1>%s%s</div></div>%s%s%s</div>'
            % (components.back_button(ref), escape(role), {"bubble": "bubblegum"}.get(_person_tone(mid), _person_tone(mid)), av, escape(name),
               ('<small>%s</small>' % escape(line1)) if line1 else "", ('<small>%s</small>' % escape(line2)) if line2 else "", acts, stats, card))
    return page(html, tab="chat")
@app.route("/chat/info")
@login_required
def chat_info():
    ch = parse_channel(request.args.get("c") or "")
    if not can_read(ch): abort(403)
    if ch == "team":
        why = "You're in #everyone because you're on the team. It can't be left or deleted."
    elif ch == "coaches":
        why = "This room is for coaches and admins."
    elif ch.startswith("ch:"):
        why = "You're in this channel because a coach or admin added it for the team."
    else:
        why = "This chat follows the people in it."
    back = ("/chat?c=%s" % ch) if request.args.get("from") == "thread" else "/chat?view=list"
    return page("%s<div class=rg-subhead><p class=rg-day>Channel info</p><h1>%s</h1></div><p class='ty-muted ty-sm'>%s</p><p class='ty-muted ty-sm'>Notifications follow mute. A separate mentions setting is not in the app yet.</p>"
                % (components.back_button(back), escape(_thread_title(db(), me(), ch)), escape(why)), tab="chat")
@app.route("/chat/channel-delete", methods=["POST"])
@login_required
def chat_channel_delete():
    """Only an admin, and never #everyone, the board room, or a sport's coaches chat."""
    if not is_club_admin(): abort(403)
    ch = parse_channel(request.form.get("c") or "")
    kind, _required, _manage, _profile, permanent = _action_meta(ch)
    if permanent or kind != "channel" or not ch.startswith("ch:"): abort(400)
    slug = ch.split(":", 1)[1]
    d = db()
    row = d.execute("SELECT title FROM chat_channels WHERE slug=? AND kind='official'", (slug,)).fetchone()
    title = (row["title"] if row else slug)
    if (request.form.get("confirm") or "").strip().lower() not in (title.lower(), slug.lower(), ("#" + slug).lower()):
        flash("Type the channel name to delete it.")
        return redirect("/chat?c=%s" % ch)
    d.execute("DELETE FROM messages WHERE COALESCE(NULLIF(channel,''),'team')=?", (ch,))
    d.execute("DELETE FROM chat_channels WHERE slug=?", (slug,))
    d.execute("DELETE FROM chat_mutes WHERE channel=?", (ch,))
    d.execute("DELETE FROM chat_pins WHERE channel=?", (ch,))
    d.execute("DELETE FROM chat_reads WHERE channel=?", (ch,))
    d.commit()
    flash("Deleted #%s." % slug)
    return redirect("/chat?view=list")
def _request_dialog(d):
    """Ask the club (A5 · 25): Sheet — To (Coaches · The board), Which coaches, Subject (optional), Message;
    Cancel · Send. Rows and buttons that open it can lock the audience (data-lock) or pick the sport (data-sport)."""
    sports = [(sport["slug"], "%s coaches" % sport["name"].capitalize()) for sport in club_sports(d)]
    body = ('<div id=toField class=rg-fieldset><p class=rg-fieldlabel>To</p>%s</div>'
            '<div id=sportField>%s</div>%s%s'
            ) % (
        components.seg_choice("audience", [("coaches", "Coaches"), ("board", "The board")], "coaches"),
        components.select_field("sport", "Which coaches", sports, sports[0][0] if sports else ""),
        components.text_field("subject", "Subject", "", "", "text", "Optional", "maxlength=80"),
        str(components.text_area("message", "Message", "", "", "What do you need?", 2000, autofocus=False)).replace("<textarea ", "<textarea required ", 1))
    foot = ('<div class=rg-shacts><button type=button class="rg-btn secondary" onclick="grunionsCloseSheet(this.closest(\'dialog\'))">Cancel</button>'
            '%s</div>') % components.button("Send", "primary", attrs="id=requestSend")
    hidden = '%s<input type=hidden name=topic value=other><input type=hidden name=practice value="">' % csrf_field()
    return (str(components.sheet("requestSheet", "Ask the club", body, foot, form_action="/chat/requests", hidden=hidden, form_id="requestForm")) +
            '<script>window.grunionsPaintRequest=function(){var form=document.getElementById("requestForm");if(!form)return;'
            'var sportField=document.getElementById("sportField");if(sportField)sportField.hidden=form.audience.value==="board"||form.dataset.lock==="sport";'
            'var toField=document.getElementById("toField");if(toField)toField.hidden=form.dataset.lock==="board"||form.dataset.lock==="sport";};'
            'var form=document.getElementById("requestForm");if(form){form.addEventListener("change",function(e){if(e.target.name==="audience"){form.dataset.kept="1";window.grunionsPaintRequest()}});window.grunionsPaintRequest();}</script>'
            )
def _request_scope():
    return (request.args.get("sport") or "").strip(), (request.args.get("audience") or "").strip()
def _day_word(stamp):
    """Today · Yesterday · Mon D for a stored UTC time (Requests rows, A5 · 24)."""
    try:
        moment = dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00").replace(" ", "T"))
    except (TypeError, ValueError):
        return ""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt.timezone.utc)
    day = moment.astimezone(PT).date()
    today = today_pt()
    if day == today:
        return "Today"
    if day == today - dt.timedelta(days=1):
        return "Yesterday"
    return "%s %d" % (day.strftime("%b"), day.day)
def requests_list_html(d, m):
    sport, audience = _request_scope()
    q = (request.args.get("q") or "").strip().lower()
    rows = _requests_for(d, m)
    staff_list = False
    if sport:
        rows = [row for row in rows if row["audience"] == "coaches" and (row["sport"] or "") == sport and row["member_id"] != m["id"]]
        staff_list = True
    elif audience == "board":
        rows = [row for row in rows if row["audience"] == "board" and row["member_id"] != m["id"]]
        staff_list = True
    elif m["is_admin"]:
        pass
    elif (m["role"] or "") == "coach":
        mine = {item["slug"] for item in _assigned_sports(d, m)}
        rows = [row for row in rows if row["member_id"] == m["id"] or (row["audience"] == "coaches" and ((row["sport"] or "") in mine or not (row["sport"] or "")))]
    elif is_board(m):
        rows = [row for row in rows if row["member_id"] == m["id"] or row["audience"] == "board"]
    else:
        rows = [row for row in rows if row["member_id"] == m["id"]]
    if q:
        def _hay(row):
            who = d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (row["member_id"],)).fetchone()
            return " ".join([row["subject"] or "", (who["first"] or "") if who else "", (who["preferred_first"] or "") if who else "", (who["last"] or "") if who else ""]).lower()
        rows = [row for row in rows if q in _hay(row)]
    open_rows = [row for row in rows if row["status"] != "resolved"]
    done = [row for row in rows if row["status"] == "resolved"]
    def one(row):
        # Requests (A5 · 24): the subject is the title; who it went to (or who asked) and where it stands under it.
        # Lead: ? while open, ✓ once resolved (your own); the asker's initials for coaches and the board.
        ch = "req:%d" % row["id"]
        n = chat_unread_n(d, m["id"], ch)
        author = d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (row["member_id"],)).fetchone()
        mine = row["member_id"] == m["id"]
        dest = "the board" if row["audience"] == "board" else "coaches"
        first_body = d.execute("SELECT body FROM messages WHERE channel=? ORDER BY id LIMIT 1", (ch,)).fetchone()
        title = (row["subject"] or "").strip() or ((first_body["body"] or "").strip()[:60] if first_body else "") or "Request"
        where = ("To %s" % dest) if mine else ("From %s" % (display_first(author) if author else "someone"))
        if row["status"] == "resolved":
            status = _resolved_line(d, row).split(" · ")[0]
            meta = ""
            if row["resolved_at"]:
                try:
                    moment = dt.datetime.fromisoformat(str(row["resolved_at"]).replace("Z", "+00:00"))
                    if moment.tzinfo is None:
                        moment = moment.replace(tzinfo=dt.timezone.utc)
                    local = moment.astimezone(PT)
                    meta = "%s %d" % (local.strftime("%b"), local.day)
                except ValueError:
                    meta = ""
            lead = "✓" if mine else (initials(author) if author else "?")
        else:
            status = _request_status(row, m)
            if mine and status == "Waiting on them":
                status = "Waiting on %s" % dest
            meta = _day_word(row["updated_at"] or row["created_at"])
            lead = "?" if mine else (initials(author) if author else "?")
        return str(components.row(title, "%s · %s" % (where, status), "/chat?c=%s" % ch, lead=lead, lead_tone="avatar",
                                  trail=meta, kind="chat", badge=str(n) if n else ""))
    hidden = ""
    if sport:
        hidden += '<input type=hidden name=sport value="%s">' % escape(sport)
    if audience:
        hidden += '<input type=hidden name=audience value="%s">' % escape(audience)
    head = ('<div class="chathead rg-tbl"><span class=rg-tbltitles><span class=rg-tbleye>Ask the club</span><h1 class=chatdisplay>Requests</h1></span>%s</div>') % (
        "" if staff_list else '<button type=button class="chatplus rg-plus rg-tblplus" data-open-request aria-label="New request">%s</button>' % components.icon("plus"))
    if open_rows:
        body = str(components.group("Open · %d" % len(open_rows), "".join(one(row) for row in open_rows)))
    else:
        body = str(components.empty("No open requests", "Questions you send to the coaches or the board show up here.", icon_name="chat"))
    if done:
        body += str(components.group("Resolved", "".join(one(row) for row in done)))
    if not staff_list:
        body += '<button type=button class="rg-btn primary rg-wide" data-open-request>%s<span>New request</span></button>' % components.icon("plus")
    staff = bool(m["is_admin"] or (m["role"] or "") == "coach" or is_board(m))
    # Coaches and the board can have many: search sits under the lists once there's something to search.
    search = ('<form method=get action=/chat class=searchpill><input type=hidden name=c value=requests>%s'
              '<input name=q value="%s" placeholder="Search all requests" aria-label="Search all requests"></form>' % (hidden, escape(q))) if staff and (open_rows or done or q) else ""
    return head + '<div class="chatlistpage rg-requests">%s%s</div>' % (body, search)
def _request_list_href(row):
    if not row:
        return "/chat?c=requests"
    if row["audience"] == "board":
        return "/chat?c=requests&audience=board"
    if row["sport"]:
        return "/chat?c=requests&sport=%s" % row["sport"]
    return "/chat?c=requests"
def _request_resolve_bar(d, m, ch):
    row = d.execute("SELECT * FROM club_requests WHERE id=?", (int(ch.split(":", 1)[1]),)).fetchone()
    if not row:
        return ""
    if row["status"] == "resolved":
        line = _resolved_line(d, row)
        mine = row["member_id"] == m["id"]
        if not mine and not _staff_view(row, m):
            return '<div class=resolvebar><span>%s</span></div>' % escape(line)
        if not mine:
            later = _replies_after_resolve(d, row)
            if later:
                person = d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (row["member_id"],)).fetchone()
                name = display_first(person) if person else "They"
                asked = any(_looks_like_question(x) for x in later)
                line = "%s %s after it was resolved" % (name, "asked something" if asked else "replied")
        label = "Still need help? Reopen" if mine else "Reopen"
        return ('<div class=resolvebar><span>%s</span><form method=post action="/chat/requests/%d/reopen">%s'
                '<button class=ghost>%s</button></form></div>') % (escape(line), row["id"], csrf_field(), label)
    if _staff_view(row, m):
        ids = _request_assignees(row)
        names = [display_first(p) for p in (d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (i,)).fetchone() for i in ids) if p]
        status = ("%s is on it" % names[0]) if len(names) == 1 else ("%s are on it" % " and ".join(names)) if names else ""
        return ('<div class=resolvebar><span>%s</span>%s'
                '<form method=post action="/chat/requests/%d/resolve">%s<button>%sMark resolved</button></form></div>'
                ) % (escape(status), components.button("Assign", "secondary", submit=False, attrs="data-open-dialog=assignSheet"),
                     row["id"], csrf_field(), components.icon("check", "sm")) + _assign_sheet(d, row)
    # The person who asked (A5 · 26): one Secondary button over the composer; where it stands is in the top bar.
    return ('<div class="resolvebar rg-resolve"><form method=post action="/chat/requests/%d/resolve">%s%s</form></div>'
            ) % (row["id"], csrf_field(), components.button("Mark resolved", "secondary"))
def _request_assignees(row):
    """Who picked a request up: the assignees list, else the single assignee_id from before A5 · 36."""
    try:
        ids = [int(x) for x in json.loads((row["assignees"] if "assignees" in row.keys() else "") or "[]")]
    except (ValueError, TypeError):
        ids = []
    if not ids and row["assignee_id"]:
        ids = [row["assignee_id"]]
    return ids
def _assignable(d):
    """People who can pick a request up: coaches and admins, then the board. Subtitle = their role."""
    leads = {r[0] for r in d.execute("SELECT DISTINCT member_id FROM series_coaches WHERE is_lead=1")}
    rows = d.execute("""SELECT id, first, last, preferred_first, photo, role, is_admin, board_member FROM members
        WHERE COALESCE(role,'')!='system' AND COALESCE(joined,1)=1 AND (is_admin=1 OR role='coach' OR COALESCE(board_member,0)=1)
        ORDER BY first, last""").fetchall()
    coaches, board = [], []
    for r in rows:
        if r["role"] == "coach" or r["is_admin"]:
            line = "Head coach" if r["id"] in leads else ("Coach" if r["role"] == "coach" else "Admin")
            coaches.append((r, line))
        else:
            board.append((r, "Board"))
    return coaches, board
_PEOPLE_PICK_JS = ('<script>(function(){if(window.grunionsPeoplePick)return;window.grunionsPeoplePick=1;'
    'document.addEventListener("input",function(e){var q=e.target;if(!q.matches||!q.matches("[data-people-search]"))return;'
    'var box=q.closest(".peoplepick"),t=q.value.trim().toLowerCase(),n=0;'
    'box.querySelectorAll(".rg-choice").forEach(function(r){var on=!t||(r.dataset.name||"").indexOf(t)>=0;r.hidden=!on;if(on)n++;});'
    'box.querySelectorAll(".chatsec").forEach(function(s){s.hidden=!s.querySelector(".rg-choice:not([hidden])");});'
    'box.querySelector(".peoplenone").hidden=n>0;});})();</script>')
def _people_pick(name, groups, chosen):
    """Body / People · Mode=Pick (library 119:2335): Search, then caps groups of person rows (Avatar S · name · role)
    with checkboxes, chosen first. groups = [(label, [(member row, line)])]; rows filter as you type."""
    def rows(people):
        return "".join(str(components.choice(name, r["id"], ("%s %s" % (display_first(r), r["last"] or "")).strip(), line,
                                             checked=r["id"] in chosen, type="checkbox", lead=("/avatar/%d?v=%s" % (r["id"], r["photo"])) if r["photo"] else initials(r),
                                             label_attrs='data-name="%s"' % escape(("%s %s" % (display_first(r), r["last"] or "")).lower())))
                       for r, line in sorted(people, key=lambda item: item[0]["id"] not in chosen))
    return '<div class=peoplepick>%s%s<p class=peoplenone hidden>No one by that name.</p></div>' % (
        components.text_field("q", "", "", "Search people", type="search", lead_icon="search",
                              attrs='aria-label="Search people" autocomplete=off data-people-search'),
        "".join(str(components.group(label, Markup(rows(people)), list_class="")) for label, people in groups if people))
def _assign_sheet(d, row):
    """Assign (A5 · 36): Sheet over the request, eyebrow = the request. Body / People (Coaches, Board) with checkboxes
    (several can pick it up), Cancel · Assign."""
    coaches, board = _assignable(d)
    body = _people_pick("assignee", [("Coaches", coaches), ("Board", board)], set(_request_assignees(row)))
    return str(components.sheet("assignSheet", "Assign", Markup(body), components.sheet_footer("Assign", value="assign"),
                                eyebrow=row["subject"] or "Request", form_action="/chat/requests/%d/assign" % row["id"],
                                hidden=Markup(str(csrf_field())), form_id="assignForm")) + _PEOPLE_PICK_JS
_QUESTION_START = re.compile(r"^(can|could|would|will|is|are|do|does|did|how|what|when|where|who|why|which|should|any)\b", re.I)
def _looks_like_question(text):
    """A hint for coaches only. It never changes a request's status: the person who asked decides that with Reopen."""
    t = " ".join((text or "").split())
    return "?" in t or any(_QUESTION_START.match(part.strip()) for part in re.split(r"[.,;!\n]", t))
def _replies_after_resolve(d, row):
    """What the person who asked wrote after the request was resolved (text only)."""
    if not row["resolved_at"]:
        return []
    last = d.execute("SELECT MAX(id) FROM messages WHERE channel=? AND COALESCE(event,0)=1 AND body LIKE 'Resolved by %'",
                     ("req:%d" % row["id"],)).fetchone()[0]
    if not last:
        last = d.execute("SELECT MAX(id) FROM messages WHERE channel=? AND body LIKE 'Resolved by %'", ("req:%d" % row["id"],)).fetchone()[0]
    if not last:
        return []
    return [r["body"] for r in d.execute("""SELECT body FROM messages WHERE channel=? AND id>? AND member_id=? AND COALESCE(deleted,0)=0
        AND COALESCE(event,0)=0 AND COALESCE(body,'')!=''""", ("req:%d" % row["id"], last, row["member_id"]))]
REQ_EMAIL_SHOW = 8
def email_request_resolved(d, person, row, resolver):
    """Tell the person who asked that their request was resolved: the conversation, and a button to comment
    (they can reopen it from the thread). Built here, sent on a background thread so Mark resolved stays fast."""
    if not person["email"] or not smtp_ready():
        return
    ch = "req:%d" % row["id"]
    msgs = d.execute("""SELECT msg.*, mb.first, mb.last, mb.preferred_first FROM messages msg LEFT JOIN members mb ON mb.id=msg.member_id
        WHERE msg.channel=? AND COALESCE(msg.deleted,0)=0 ORDER BY msg.id""", (ch,)).fetchall()
    msgs = [x for x in msgs if not ((x["body"] or "").startswith("Resolved by ") and x["member_id"] != row["member_id"] and not x["image"])]
    shown = msgs[-REQ_EMAIL_SHOW:]
    earlier = len(msgs) - len(shown)
    items = []
    for x in shown:
        nm = (x["preferred_first"] or x["first"] or "").strip()
        who = "You" if x["member_id"] == person["id"] else ("%s %s." % (nm, (x["last"] or "")[:1]) if nm else "Someone")
        body = " ".join((x["body"] or "").split()) or ("Sent a photo" if x["image"] else "")
        if len(body) > 600:
            body = body[:600].rsplit(" ", 1)[0] + "…"
        when = _msg_utc(x["at"])
        items.append((who, when.astimezone(PT).strftime("%I:%M %p").lstrip("0") if when else "", body))
    dest = "the board" if row["audience"] == "board" else "the coaches"
    url = app_base().rstrip("/") + "/chat?c=" + ch
    first = display_first(person)
    subject = "Your request was resolved · %s" % (row["subject"] or "Request")[:60]
    lines = ["Hi %s," % first, "", "%s marked your request to %s as resolved." % (resolver, dest), ""]
    if earlier:
        lines.append("+%d earlier" % earlier)
    lines += ["%s · %s: %s" % it for it in items]
    lines += ["", "Still need help? Open the request and tap Reopen: %s" % url]
    html = mailhtml.request_resolved_html(app_base(), first, resolver, dest, row["subject"] or "", items, earlier, url, org_name())
    to, text = person["email"], "\n".join(lines) + "\n"
    threading.Thread(target=lambda: _send_quiet(to, subject, text, html), daemon=True).start()
def _send_quiet(to, subject, text, html):
    try:
        send_email(to, subject, text, html=html)
    except Exception as exc:
        app.logger.error("email to %s failed: %s", to, exc)
@app.route("/admin/email-test")
@admin_required
def admin_email_test():
    """Admins only: send a preview of one email (sample content) to an address, to check it in a real inbox.
    /admin/email-test lists them; add ?email=<title>&to=<address> to send."""
    catalog = mailhtml.preview_catalog(app_base(), org_name())
    title, to = (request.args.get("email") or "").strip().lower(), (request.args.get("to") or "").strip()
    if not title or not to:
        links = "".join('<li>%s</li>' % escape(t) for _n, t, _h in catalog)
        return Response("<p>Add ?email=&lt;title&gt;&amp;to=&lt;address&gt; to send one of these:</p><ul>%s</ul>" % links, mimetype="text/html")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", to):
        return Response("<p>That address doesn't look right.</p>", mimetype="text/html", status=400)
    hit = [x for x in catalog if x[1].lower() == title]
    if not hit:
        return Response("<p>No email called %s.</p>" % escape(title), mimetype="text/html", status=404)
    if not smtp_ready():
        return Response("<p>Email isn't set up on this server.</p>", mimetype="text/html", status=503)
    _n, name, html = hit[0]
    send_email(to, "[Test] %s" % name, "This is a test of the %s email. Open it in an app that shows HTML.\n" % name, html=html)
    app.logger.info("test email %r sent to %s by member %s", name, to, me()["id"])
    return Response("<p>Sent the %s test email to %s.</p>" % (escape(name), escape(to)), mimetype="text/html")
def _touch_request(d, ch, sender):
    if not (ch or "").startswith("req:"):
        return
    row = d.execute("SELECT * FROM club_requests WHERE id=?", (int(ch.split(":", 1)[1]),)).fetchone()
    if not row:
        return
    side = "member" if sender["id"] == row["member_id"] else "staff"
    replied = 1 if side == "staff" or row["staff_replied"] else 0
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    # A reply never reopens a resolved request ("Got it, thanks!" shouldn't put it back in the queue).
    # Reopening is a choice: the Reopen button (chat_request_reopen).
    d.execute("""UPDATE club_requests SET last_side=?, staff_replied=?, updated_at=? WHERE id=?""", (side, replied, now, row["id"]))
def _load_request(d, rid):
    return d.execute("SELECT * FROM club_requests WHERE id=?", (rid,)).fetchone()
@app.route("/chat/requests", methods=["POST"])
@login_required
def chat_request_create():
    audience = request.form.get("audience") or "coaches"
    if audience not in ("coaches", "board"):
        abort(400)
    topic = request.form.get("topic") or "other"
    if topic not in dict(REQUEST_TOPICS):
        topic = "other"
    if topic in _BOARD_TOPICS and audience == "coaches" and request.form.get("audience") == "coaches":
        pass
    body = (request.form.get("message") or "").strip()[:2000]
    if not body:
        flash("Write a message.")
        return redirect("/chat?c=requests")
    subject = (request.form.get("subject") or "").strip()[:80]
    if not subject:
        subject = body.split("\n", 1)[0][:80]
    practice_id = request.form.get("practice", type=int)
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    d = db()
    sport = (request.form.get("sport") or "").strip()
    import leaders
    if audience == "coaches":
        allowed = {item["slug"] for item in club_sports(d)}
        if sport not in allowed:
            flash("Pick which sport's coaches.")
            return redirect("/chat?c=requests")
        if not leaders.leads_requests_on(d, sport):
            flash("That sport's leads aren't taking requests in the app right now.")
            return redirect("/chat?view=list")
    else:
        sport = ""
        if not leaders.board_requests_on(d):
            flash("The board isn't taking requests in the app right now.")
            return redirect("/chat?view=list")
    rid = d.execute("""INSERT INTO club_requests(member_id, audience, topic, subject, practice_id, sport, status, created_at, updated_at, last_side, staff_replied)
        VALUES(?,?,?,?,?,?, 'open', ?, ?, 'member', 0)""", (me()["id"], audience, topic, subject, practice_id, sport, now, now)).lastrowid
    d.execute("INSERT INTO messages(member_id, body, channel) VALUES(?,?,?)", (me()["id"], body, "req:%d" % rid))
    d.commit()
    _nudge_staff(d, rid, "New request: %s" % subject)
    return redirect("/chat?c=req:%d" % rid)
def _nudge_staff(d, rid, text):
    row = _load_request(d, rid)
    if not row:
        return
    if row["audience"] == "board":
        people = [person for person in d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system' AND id!=?", (row["member_id"],)).fetchall() if is_board(person)]
    else:
        sport = ""
        try:
            sport = row["sport"] or ""
        except (KeyError, IndexError):
            sport = ""
        people = []
        for person in d.execute("""SELECT * FROM members WHERE COALESCE(role,'')!='system' AND id!=?
                AND (is_admin=1 OR role='coach')""", (row["member_id"],)).fetchall():
            if (person["role"] or "") == "coach" and (not sport or any(item["slug"] == sport for item in _assigned_sports(d, person))):
                people.append(person)
    for person in people:
        d.execute("INSERT INTO notices(member_id, body) VALUES(?,?)", (person["id"], text))
        try:
            push_member(d, person, "request", "Requests", text, "/chat?c=req:%d" % rid)
        except Exception:
            pass
    d.commit()
@app.route("/chat/requests/<int:rid>/resolve", methods=["POST"])
@login_required
def chat_request_resolve(rid):
    d = db()
    row = _load_request(d, rid)
    if not row or not _request_visible(row, me()):
        abort(403)
    if row["member_id"] != me()["id"] and not _staff_view(row, me()):
        abort(403)
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    name = display_first(me())
    d.execute("""UPDATE club_requests SET status='resolved', resolved_by=?, resolved_at=?, updated_at=?, last_side='staff' WHERE id=?""",
              (me()["id"], now, now, rid))
    d.execute("INSERT INTO messages(member_id, body, channel, event) VALUES(?,?,?,1)", (me()["id"], "Resolved by %s" % name, "req:%d" % rid))
    if row["member_id"] != me()["id"]:
        d.execute("INSERT INTO notices(member_id, body) VALUES(?,?)", (row["member_id"], "Resolved by %s" % name))
        person = d.execute("SELECT * FROM members WHERE id=?", (row["member_id"],)).fetchone()
        if person:
            try:
                push_member(d, person, "request", "Requests", "Resolved by %s" % name, "/chat?c=req:%d" % rid)
            except Exception:
                pass
            try:
                email_request_resolved(d, person, row, name)
            except Exception as exc:
                app.logger.error("resolved email for request %s failed: %s", rid, exc)
    d.commit()
    return redirect("/chat?c=req:%d" % rid)
@app.route("/chat/requests/<int:rid>/reopen", methods=["POST"])
@login_required
def chat_request_reopen(rid):
    """Put a resolved request back in the open queue. The person who asked, or anyone who can answer it."""
    d = db()
    row = _load_request(d, rid)
    if not row or not _request_visible(row, me()):
        abort(403)
    mine = row["member_id"] == me()["id"]
    if not mine and not _staff_view(row, me()):
        abort(403)
    if row["status"] != "resolved":
        return redirect("/chat?c=req:%d" % rid)
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    name = display_first(me())
    d.execute("""UPDATE club_requests SET status='open', resolved_by=NULL, resolved_at=NULL, updated_at=?, last_side=? WHERE id=?""",
              (now, "member" if mine else "staff", rid))
    d.execute("INSERT INTO messages(member_id, body, channel, event) VALUES(?,?,?,1)", (me()["id"], "Reopened by %s" % name, "req:%d" % rid))
    d.commit()
    if mine:
        _nudge_staff(d, rid, "Reopened: %s" % (row["subject"] or "Request"))
    return redirect("/chat?c=req:%d" % rid)
@app.route("/chat/requests/<int:rid>/assign", methods=["POST"])
@login_required
def chat_request_assign(rid):
    d = db()
    row = _load_request(d, rid)
    if not row or not _staff_view(row, me()):
        abort(403)
    coaches, board = _assignable(d)
    allowed = {r["id"] for r, _line in coaches + board}
    picked = []
    for value in request.form.getlist("assignee"):
        if value.isdigit() and int(value) not in picked:
            if int(value) not in allowed:
                abort(400)
            picked.append(int(value))
    before = set(_request_assignees(row))
    d.execute("UPDATE club_requests SET assignees=?, assignee_id=?, updated_at=? WHERE id=?",
              (json.dumps(picked), picked[0] if picked else None, dt.datetime.now(dt.timezone.utc).isoformat(), rid))
    new_names = [display_first(p) for p in (d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (i,)).fetchone()
                                            for i in picked if i not in before) if p]
    if new_names:
        d.execute("INSERT INTO messages(member_id, body, channel, event) VALUES(?,?,?,1)",
                  (me()["id"], "%s picked this up" % " and ".join(new_names), "req:%d" % rid))
    d.commit()
    return redirect("/chat?c=req:%d" % rid)
def nudge_stale_requests(d):
    """Tell staff once when an open request has had no reply for 48 hours. No email."""
    try:
        rows = d.execute("SELECT * FROM club_requests WHERE status='open' AND COALESCE(staff_replied,0)=0 AND COALESCE(nudged_at,'')=''").fetchall()
    except sqlite3.OperationalError:
        return
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=48)
    for row in rows:
        try:
            created = dt.datetime.fromisoformat(str(row["created_at"]).replace("Z", "+00:00"))
            if created.tzinfo is None:
                created = created.replace(tzinfo=dt.timezone.utc)
        except ValueError:
            continue
        if created > cutoff:
            continue
        _nudge_staff(d, row["id"], "Still open after 48 hours: %s" % row["subject"])
        d.execute("UPDATE club_requests SET nudged_at=? WHERE id=?", (dt.datetime.now(dt.timezone.utc).isoformat(), row["id"]))
    d.commit()
@app.route("/chat/dm", methods=["POST"])
@login_required
def chat_dm_start():
    """Start a 1:1 or a small group. It opens in personal Chat, not the team inbox."""
    chosen = []
    for raw in request.form.getlist("with"):
        try:
            chosen.append(int(raw))
        except (TypeError, ValueError):
            continue
    me_id = me()["id"]
    chosen = sorted({i for i in chosen if i and i != me_id})
    if not chosen:
        flash("Pick someone.")
        return redirect("/inbox?place=me")
    d = db()
    if len(chosen) == 1:
        other = d.execute("SELECT id FROM members WHERE id=? AND COALESCE(role,'')!='system'", (chosen[0],)).fetchone()
        if not other:
            abort(404)
        return redirect("/chat?c=%s&place=me" % dm_channel(me_id, chosen[0]))
    slug = re.sub(r"[^a-z0-9-]", "", ("g%d-" % me_id) + "-".join(str(i) for i in chosen))[:40]
    title = (request.form.get("name") or "").strip()[:40] or "Group"
    d.execute("""INSERT OR IGNORE INTO chat_channels(slug, title, kind, created_by, created_at)
        VALUES(?,?,'group',?,?)""", (slug, title, me_id, utc_stamp()))
    d.commit()
    return redirect("/chat?c=grp:%s&place=me" % slug)
@app.route("/chat/channels", methods=["GET", "POST"])
@login_required
def chat_channels():
    """Coaches and admins add an official channel. Members do not get this page."""
    if not can_make_channel(): abort(403)
    d = db()
    editing = (request.values.get("edit") or "").strip()
    if editing and not is_club_admin(): abort(403)
    if request.method == "POST":
        title = (request.form.get("title") or "").strip().lstrip("#")[:40]
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40]
        if not title or not slug:
            flash("Name the channel.")
            return redirect("/chat?view=list")
        rules = json.dumps({
            "audience": request.form.get("audience") or "everyone",
            "sport": request.form.get("sport") or "",
            "role": request.form.get("role") or "",
            "people": request.form.getlist("person"),
            "auto_add": request.form.get("auto_add") == "1",
            "auto_remove": request.form.get("auto_remove") == "1",
            "can_leave": request.form.get("can_leave") == "1",
            "who_posts": request.form.get("who_posts") or "everyone",
        })
        edit = (request.form.get("edit") or "").strip()
        if edit and _CHANNEL_SLUG.match(edit):
            d.execute("UPDATE chat_channels SET title=?, rules=? WHERE slug=? AND kind='official'", (title or edit, rules, edit))
            d.commit()
            return redirect("/chat?c=ch:%s" % edit)
        d.execute("""INSERT OR IGNORE INTO chat_channels(slug, title, kind, created_by, created_at, rules)
            VALUES(?,?, 'official', ?, ?, ?)""", (slug, title, me()["id"], utc_stamp(), rules))
        d.commit()
        return redirect("/chat?c=ch:%s" % slug)
    edit = (request.args.get("edit") or "").strip()
    current = d.execute("SELECT title, slug, rules FROM chat_channels WHERE slug=? AND kind='official'", (edit,)).fetchone() if edit else None
    if edit and not current:
        abort(404)
    if current:  # Edit channel (A5 · 35) is a sheet over the channel.
        return redirect("/chat?c=ch:%s&edit=1" % current["slug"])
    return page(channels_html(d) + _channel_sheet(d) + _CHAT_PLUS_JS, tab="chat")
CHAT_NOT_STARTED = "You\u2019re a member"  # a channel's second line before its first message (D-053)
def channels_html(d):
    """Channels (A5 · 31), coaches and admins (the ‹ Chat bar comes from nav): a line on what channels are, #everyone then
    each official channel as a Chat row like the Chat list (last message or poll, time, unread; "You're a member" before
    the first message), and Create channel. Rows open the channel; admins edit from its ⋯ (D-053)."""
    mid = me()["id"]
    rows = []
    for ch, title in [("team", "everyone")] + [("ch:%s" % r["slug"], (r["title"] or r["slug"]).lstrip("#"))
                                              for r in d.execute("SELECT title, slug FROM chat_channels WHERE kind='official' ORDER BY title")]:
        preview, when = channel_preview(d, ch)
        rows.append(_chat_row("/chat?c=%s" % escape(ch), "G", "#" + str(escape(title)), preview or CHAT_NOT_STARTED, when,
                              chat_unread_n(d, mid, ch), "sun", chat_muted(d, mid, ch)))
    return ('<div class="chatlistpage rg-channels"><p class=rg-channelsnote>#everyone is always here. Official channels stay in the team; '
              'members can\u2019t create them.</p>%s%s</div>' % ("".join(rows), str(components.button(
                  "Create channel", "primary", icon_name="plus", submit=False, attrs="data-open-channel"))))
def _own_board(rows, ch):
    """A member's note to the board stays private. The board still sees every note."""
    if ch != "ask:board" or is_board():
        return rows
    mid = me()["id"]
    return [r for r in rows if r["member_id"] == mid]
def _notify_chat_later(ch, sender, body, has_image, url=None):
    import threading
    sender = dict(sender) if sender is not None else None
    def run():
        try:
            with app.app_context():
                d2 = open_db()
                try: notify_chat(d2, ch, d2.execute("SELECT * FROM members WHERE id=?", (sender["id"],)).fetchone(), body, has_image, url); d2.commit()
                finally: d2.close()
        except Exception as e:
            app.logger.warning("chat push failed: %s", e)
    if app.config.get("TESTING") or os.environ.get("GRUNIONS_SYNC_PUSH") or "PYTEST_CURRENT_TEST" in os.environ:
        run()
    else:
        threading.Thread(target=run, daemon=True).start()
_PRESENCE_WROTE = {}
def mark_chat_present(d, member_id, ch):
    """Someone has this chat open and on screen (the page polls every few seconds while visible).
    Notifications skip them. Additive table; one row per person per chat, overwritten in place."""
    import time
    now = time.time()
    if now - _PRESENCE_WROTE.get((member_id, ch), 0) < 5:
        return
    _PRESENCE_WROTE[(member_id, ch)] = now
    try:
        d.execute("CREATE TABLE IF NOT EXISTS chat_presence(member_id INTEGER NOT NULL, channel TEXT NOT NULL, at REAL NOT NULL, PRIMARY KEY(member_id, channel))")
        d.execute("INSERT INTO chat_presence(member_id, channel, at) VALUES(?,?,?) ON CONFLICT(member_id, channel) DO UPDATE SET at=excluded.at", (member_id, ch, now))
        d.commit()
    except sqlite3.Error:
        pass
def chat_viewers(d, ch, within=15):
    import time
    try:
        return {r[0] for r in d.execute("SELECT member_id FROM chat_presence WHERE channel=? AND at>=?", (ch, time.time() - within))}
    except sqlite3.Error:
        return set()
@app.route("/api/messages", methods=["GET", "POST"])
@login_required
def api_messages():
    d = db(); ch = parse_channel(request.args.get("c", "team"))
    if not can_read(ch): abort(403)
    if request.method == "GET" and request.args.get("v") == "1":
        mark_chat_present(d, me()["id"], ch)
    if request.method == "POST" and practice_chat_locked(d, ch):
        return jsonify(error="This practice chat is read-only. It closed 7 days after the practice."), 403
    if request.method == "POST":
        image = None
        if request.files.get("image"):
            j = request.form
            try: image = save_image(request.files["image"], CHAT_PHOTO_MAX)
            except ValueError as e: return jsonify(error=str(e)), 400
        else: j = request.get_json(silent=True) or {}
        body = (j.get("body") or "").strip()[:2000]
        draft = None
        if j.get("poll_id"):
            import polls
            polls.ensure(d)
            try: draft = polls.draft_for(d, int(j.get("poll_id")), me()["id"], ch)
            except (TypeError, ValueError): draft = None
            if not draft or not polls.enabled(ch):
                return jsonify(error="That poll can't be posted here."), 400
            if not body: body = "📊 Poll: %s" % draft["title"]
        if not body and not image: abort(400)
        if ch.startswith("dm:") and _dm_blocked(d, me()["id"], ch):
            return jsonify(error="This chat is blocked."), 403
        ann = 1 if (j.get("announcement") in (True, "true", "1") and me()["is_admin"] and ch == "team") else 0
        iw, ih = chat_thumb_size(image) if image else (None, None)
        cur = d.execute("INSERT INTO messages(member_id,body,announcement,channel,image,image_w,image_h,reply_to) VALUES(?,?,?,?,?,?,?,?)",
                  (me()["id"], body, ann, ch, image, iw, ih, reply_target(d, ch, j.get("reply_to"))))
        if draft:
            d.execute("UPDATE messages SET poll_id=? WHERE id=?", (draft["id"], cur.lastrowid))
            d.execute("UPDATE polls SET message_id=? WHERE id=? AND message_id IS NULL", (cur.lastrowid, draft["id"]))
        _touch_request(d, ch, me())
        d.commit()
        if draft:
            _poll_emails_later(ch, draft["id"], me())
        mark_chat_read(d, me()["id"], ch)
        # A poll's push opens the poll to vote; other messages open the chat.
        _notify_chat_later(ch, me(), body, bool(image), "/polls/%d" % draft["id"] if draft else None)  # pushes go out after the reply, so sending feels instant
        return jsonify(ok=True)
    mark_chat_read(d, me()["id"], ch)
    info = latest_seen(d, ch)
    if request.args.get("sync") == "1":
        rows = d.execute("""SELECT m.*, p.first, p.last, p.is_admin, p.preferred_first,
          rm.body AS reply_body, rm.deleted AS reply_deleted, rm.image AS reply_image,
          rp.first AS rfirst, rp.last AS rlast, rp.preferred_first AS rpref """ + MSG_FROM + """
          WHERE COALESCE(NULLIF(m.channel,''),'team')=? AND """ + FRESH_DELETE + """ ORDER BY m.id DESC LIMIT 80""", (ch, deleted_cutoff())).fetchall()
        return messages_json(with_seen(d, ch, _own_board(list(reversed(rows)), ch), info), info)
    raw_limit = request.args.get("limit", type=int)
    limit = 200 if raw_limit is None else max(1, min(raw_limit, 200))
    before = request.args.get("before", type=int)
    msg_sql = """SELECT m.*, p.first, p.last, p.is_admin, p.preferred_first,
      rm.body AS reply_body, rm.deleted AS reply_deleted, rm.image AS reply_image,
      rp.first AS rfirst, rp.last AS rlast, rp.preferred_first AS rpref """ + MSG_FROM
    if before:
        rows = d.execute(msg_sql + """
          WHERE m.id<? AND COALESCE(NULLIF(m.channel,''),'team')=? AND """ + FRESH_DELETE + """ ORDER BY m.id DESC LIMIT ?""",
                         (before, ch, deleted_cutoff(), limit)).fetchall()
    else:
        after = request.args.get("after", 0, type=int)
        rows = d.execute(msg_sql + """
          WHERE m.id>? AND COALESCE(NULLIF(m.channel,''),'team')=? AND """ + FRESH_DELETE + """ ORDER BY m.id DESC LIMIT ?""",
                         (after, ch, deleted_cutoff(), limit)).fetchall()
    return messages_json(with_seen(d, ch, _own_board(list(reversed(rows)), ch), info), info)

def save_last_location(d, m, lat, lng):
    """Keep the member's last location, rounded to ~100 m, for leave-by alerts and travel time. Never shown to anyone."""
    if not m or ("save_location" in m.keys() and not m["save_location"]): return
    a, b = flows2.round_loc(lat, lng)
    d.execute("UPDATE members SET last_lat=?, last_lng=?, last_loc_at=? WHERE id=?", (a, b, wall_pt().replace(tzinfo=None).isoformat(timespec="seconds"), m["id"]))
    d.commit()

@app.route("/api/drive", methods=["POST"])
@login_required
def api_drive():
    """Minutes from the caller's device to an event. The origin is saved as the member's last location (~100 m) unless they turned that off."""
    body = request.get_json(silent=True) or {}
    try:
        eid = int(body.get("id"))
    except (TypeError, ValueError):
        return jsonify(error="event"), 400
    if str(body.get("kind") or "") != "practice":
        resp = jsonify(ok=True, show=False)
        resp.headers["Cache-Control"] = "no-store"
        return resp
    d = db()
    p = d.execute("SELECT * FROM practices WHERE id=?", (eid,)).fetchone()
    if not p:
        return jsonify(error="no location"), 404
    p = ensure_map_coords(d, p)
    if not drive_offer(d, p, me()["id"]):
        resp = jsonify(ok=True, show=False)
        resp.headers["Cache-Control"] = "no-store"
        return resp
    try:
        lat, lng = float(body.get("lat")), float(body.get("lng"))
    except (TypeError, ValueError):
        return jsonify(error="location"), 400
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return jsonify(error="location"), 400
    save_last_location(d, me(), lat, lng)
    now = now_pt()
    start, _end = practice_span(p)
    arrive = start.replace(tzinfo=PT)
    result, age = drive_cached(d, me()["id"], p["id"], (lat, lng), (p["lat"], p["lng"]), now)
    stale = bool(age is not None and age >= routing.CACHE_FOR)
    payload = {"ok": True, "show": True, "text": drive_phrase(result, arrive, now) + live_tag(result, age),
               "chip": "" if result.estimated else leave_by_label(result, arrive, now),
               "minutes": result.minutes, "traffic": result.traffic, "estimated": result.estimated, "stale": stale}
    if not result.estimated and not stale:
        got = drive_service.traffic_line((lat, lng), (p["lat"], p["lng"]), now)
        points, levels = drive_line_public((lat, lng), got[1] if got else [], got[2] if got and len(got) > 2 else None)
        if len(points) >= 1:
            payload["line"] = points
            if levels: payload["congestion"] = levels
        tone = traffic_tone(points, levels)
        payload["note"] = traffic_note(result, tone)
        if tone is not None: payload["tone"] = tone
        if len(points) >= 2:
            km = sum(routing.haversine_km(points[i], points[i + 1]) for i in range(len(points) - 1)) + routing.haversine_km((lat, lng), points[0])
            payload["miles"] = round(km * 0.621, 1)
        app.logger.warning("drive geometry segments=%d congestion=%s", len(points), "yes" if levels else "no")
    resp = jsonify(payload)
    resp.headers["Cache-Control"] = "no-store"
    return resp
# ---------- practices ----------
def note_schedule_gap(d, date, location):
    """Remember a date an admin removed from a place."""
    date, location = str(date or "")[:10], " ".join(str(location or "").split())
    if date and location:
        d.execute("INSERT OR IGNORE INTO schedule_gaps(date, location) VALUES(?,?)", (date, location))
def clear_schedule_gap(d, date, location):
    date, location = str(date or "")[:10], " ".join(str(location or "").split())
    if date and location:
        d.execute("DELETE FROM schedule_gaps WHERE date=? AND location=?", (date, location))
def drop_orphan_checkins(d, date):
    """Check-ins belong to the day. Remove them once nothing is left on that day."""
    date = str(date or "")[:10]
    if not date: return
    if d.execute("SELECT 1 FROM practices WHERE date=?", (date,)).fetchone(): return
    if d.execute("""SELECT 1 FROM lineup_events WHERE COALESCE(status,'')='published'
        AND COALESCE(date_precision,'exact')!='month'
        AND date<=? AND COALESCE(NULLIF(end_date,''), date)>=?""", (date, date)).fetchone():
        return
    d.execute("DELETE FROM checkins WHERE practice_date=?", (date,))
SERIES_HORIZON_DAYS = 183
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
def series_weekday_set(raw):
    return {int(x) for x in str(raw or "").split(",") if str(x).strip().isdigit()}
def _series_val(row, key, default=None):
    try:
        if row is not None and hasattr(row, "keys") and key in row.keys():
            val = row[key]
            return default if val is None else val
    except (AttributeError, TypeError):
        pass
    return default
def series_interval(row):
    """Weekly, or every two weeks. Anything else stays weekly."""
    try: n = int(_series_val(row, "interval_weeks", 1) or 1)
    except (TypeError, ValueError): n = 1
    return 2 if n == 2 else 1
def series_end_count(row):
    raw = _series_val(row, "end_count", None)
    if raw in (None, ""): return None
    try: n = int(raw)
    except (TypeError, ValueError): return None
    return n if n > 0 else None
def series_horizon(row, today):
    """How far ahead to materialize dates. Never keeps a rolling six-month window."""
    start = dt.date.fromisoformat(row["start_date"])
    cap = today + dt.timedelta(days=SERIES_HORIZON_DAYS)
    limit = series_end_count(row)
    if row["end_date"]:
        end = min(dt.date.fromisoformat(row["end_date"]), cap)
    elif limit:
        end = min(start + dt.timedelta(days=7 * series_interval(row) * limit + 14), today + dt.timedelta(days=366))
    else:
        end = cap
    return max(start, today), end
def date_on_series(start, end, weekdays, interval, day):
    """True when day is one of the series meetings. end is None when the series does not stop."""
    wanted = series_weekday_set(weekdays)
    if day.weekday() not in wanted or day < start: return False
    if end is not None and day > end: return False
    start_monday = start - dt.timedelta(days=start.weekday())
    week_index = ((day - dt.timedelta(days=day.weekday())) - start_monday).days // 7
    return week_index >= 0 and week_index % interval == 0
def replace_future_skips(d, sid, dates):
    """Replace skip dates from today forward. Earlier skips stay."""
    today = today_pt().isoformat()
    wanted = []
    for iso in dates or []:
        if iso >= today and iso not in wanted: wanted.append(iso)
    for row in d.execute("SELECT date FROM series_skips WHERE series_id=?", (sid,)):
        if row["date"] >= today and row["date"] not in wanted:
            d.execute("DELETE FROM series_skips WHERE series_id=? AND date=?", (sid, row["date"]))
            d.execute("UPDATE practices SET cancelled=0, skipped=0, cancel_reason='' WHERE series_id=? AND date=? AND skipped=1", (sid, row["date"]))
    for iso in wanted:
        d.execute("INSERT OR IGNORE INTO series_skips(series_id, date) VALUES(?,?)", (sid, iso))
def series_selected_rows(d, sid, raw_ids):
    """Upcoming dates on this series. A past date is left out even if it was posted."""
    today = today_pt().isoformat()
    out, seen = [], set()
    for raw in raw_ids or []:
        try: pid = int(raw)
        except (TypeError, ValueError): continue
        if pid in seen: continue
        seen.add(pid)
        p = d.execute("SELECT * FROM practices WHERE id=? AND series_id=?", (pid, sid)).fetchone()
        if p and p["date"] >= today: out.append(p)
    return out
def apply_series_selected(d, sid, action):
    """Edit, cancel, or delete only the checked upcoming dates. Past dates stay as they are."""
    rows = series_selected_rows(d, sid, request.form.getlist("pick"))
    if not rows: raise ValueError("Select at least one upcoming date.")
    if action == "edit_selected":
        start = (request.form.get("pick_start") or "").strip()
        end = (request.form.get("pick_end") or "").strip()
        loc = " ".join((request.form.get("pick_location") or "").split())[:200]
        if not start and not end and not loc: raise ValueError("Add a time or a location.")
        if start and not re.fullmatch(r"\d{2}:\d{2}", start): raise ValueError("Add a start time.")
        if end and not re.fullmatch(r"\d{2}:\d{2}", end): raise ValueError("Add an end time.")
        for p in rows:
            ns, ne, nl = start or p["start"], end or p["end"], loc or p["location"]
            moved = nl != (p["location"] or "")
            d.execute("UPDATE practices SET start=?, end=?, location=?, series_detached=1" + (", lat=NULL, lng=NULL" if moved else "") + " WHERE id=?",
                      (ns, ne, nl, p["id"]))
            if moved:
                note_schedule_gap(d, p["date"], p["location"])
                clear_schedule_gap(d, p["date"], nl)
    elif action == "cancel_selected":
        reason = " ".join((request.form.get("reason") or "").split())[:300]
        if not reason: raise ValueError("Add a reason.")
        for p in rows:
            if not p["cancelled"]:
                d.execute("UPDATE practices SET cancelled=1, cancel_reason=? WHERE id=?", (reason, p["id"]))
                flag_practice(d, p["id"], "cancel", me()["id"])
    elif action == "delete_selected":
        dates = []
        for p in rows:
            note_schedule_gap(d, p["date"], p["location"])
            d.execute("INSERT OR IGNORE INTO series_skips(series_id, date) VALUES(?,?)", (sid, p["date"]))
            delete_practice_row(d, p["id"])
            dates.append(p["date"])
        for day in sorted(set(dates)):
            drop_orphan_checkins(d, day)
    else:
        raise ValueError("Choose an action.")
def series_dates(row, today=None):
    """Dates still to create. Week 0 starts on the Monday of the start date. Past dates are not created."""
    today = today or today_pt()
    begin, end = series_horizon(row, today)
    if end < begin: return []
    wanted = series_weekday_set(row["weekdays"])
    interval = series_interval(row)
    limit = series_end_count(row)
    start = dt.date.fromisoformat(row["start_date"])
    start_monday = start - dt.timedelta(days=start.weekday())
    last = min(end, dt.date.fromisoformat(row["end_date"])) if row["end_date"] else end
    days, day, seen = [], start, 0
    while day <= last:
        if day.weekday() in wanted and day >= start:
            week_index = ((day - dt.timedelta(days=day.weekday())) - start_monday).days // 7
            if week_index >= 0 and week_index % interval == 0:
                seen += 1
                if begin <= day <= last: days.append(day)
                if limit and seen >= limit: break
        day += dt.timedelta(days=1)
    return days
def delete_practice_row(d, pid):
    d.execute("DELETE FROM practice_coaches WHERE practice_id=?", (pid,))
    d.execute("DELETE FROM rsvps WHERE practice_id=?", (pid,))
    d.execute("DELETE FROM social_joins WHERE practice_id=?", (pid,))
    d.execute("DELETE FROM social2_joins WHERE practice_id=?", (pid,))
    d.execute("DELETE FROM practice_notices WHERE practice_id=?", (pid,))
    d.execute("DELETE FROM practices WHERE id=?", (pid,))
def replace_series_coaches(d, sid, raw, lead=None):
    allowed = {r["id"] for r in coach_candidates(d)}
    chosen = []
    for x in raw or []:
        try: i = int(x)
        except (TypeError, ValueError): continue
        if i in allowed and i not in chosen: chosen.append(i)
    try: lead_id = int(lead) if lead else None
    except (TypeError, ValueError): lead_id = None
    if lead_id not in chosen: lead_id = None
    d.execute("DELETE FROM series_coaches WHERE series_id=?", (sid,))
    if chosen:
        d.executemany("INSERT INTO series_coaches(series_id, member_id, is_lead) VALUES(?,?,?)",
                      [(sid, i, 1 if i == lead_id else 0) for i in chosen])
def copy_series_coaches(d, sid, pid):
    rows = d.execute("SELECT member_id, is_lead FROM series_coaches WHERE series_id=?", (sid,)).fetchall()
    save_practice_coaches(d, pid, [r["member_id"] for r in rows], lead=next((r["member_id"] for r in rows if r["is_lead"]), None),
                          focuses={r["member_id"]: "" for r in rows})
def practice_has_rsvps(d, pid):
    return d.execute("SELECT COUNT(*) FROM rsvps WHERE practice_id=?", (pid,)).fetchone()[0] > 0
def sync_series(d, sid, today=None):
    """Create missing occurrences and drop dates the series no longer includes. A skipped date with RSVPs stays, marked Cancelled."""
    row = d.execute("SELECT * FROM practice_series WHERE id=?", (sid,)).fetchone()
    if not row: return
    today = today or today_pt()
    wanted = series_weekday_set(row["weekdays"])
    start_d = dt.date.fromisoformat(row["start_date"])
    end_d = dt.date.fromisoformat(row["end_date"]) if row["end_date"] else None
    skips = {r["date"] for r in d.execute("SELECT date FROM series_skips WHERE series_id=?", (sid,))}
    for p in d.execute("SELECT * FROM practices WHERE series_id=?", (sid,)):
        day = dt.date.fromisoformat(p["date"])
        if day < today: continue
        if p["date"] in skips:
            if practice_has_rsvps(d, p["id"]):
                if not p["cancelled"]: d.execute("UPDATE practices SET cancelled=1, skipped=1 WHERE id=?", (p["id"],))
            elif not p["skipped"]:
                delete_practice_row(d, p["id"])
            continue
        if p["series_detached"]: continue
        outside = day.weekday() not in wanted or day < start_d or (end_d is not None and day > end_d)
        if outside:
            if practice_has_rsvps(d, p["id"]):
                d.execute("UPDATE practices SET cancelled=1, skipped=1 WHERE id=?", (p["id"],))
                d.execute("INSERT OR IGNORE INTO series_skips(series_id, date) VALUES(?,?)", (sid, p["date"]))
            else:
                delete_practice_row(d, p["id"])
            continue
        if p["cancelled"]: continue
        try:
            sp = sports.sports_from_row(row)
            d.execute("""UPDATE practices SET start=?, end=?, location=?, activity_type=?, sport=?, title=?, skill_levels=?,
                divisions=?, division_custom=?, opponent=?, home_away=?, gameplay_notes=?, segments=?, comp_format=? WHERE id=?""",
                (row["start"], row["end"], row["location"], *sports.sports_tuple(sp), p["id"]))
        except sqlite3.IntegrityError:
            pass
    for day in series_dates(row, today):
        iso = day.isoformat()
        if iso in skips: continue
        if d.execute("SELECT 1 FROM practices WHERE series_id=? AND date=?", (sid, iso)).fetchone(): continue
        if d.execute("SELECT 1 FROM practices WHERE date=? AND location=?", (iso, row["location"])).fetchone(): continue
        try:
            sp = sports.sports_from_row(row)
            cur = d.execute("""INSERT INTO practices(date,start,end,location,series_id,activity_type,sport,title,skill_levels,divisions,division_custom,opponent,home_away,gameplay_notes,segments,comp_format)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (iso, row["start"], row["end"], row["location"], sid, *sports.sports_tuple(sp)))
        except sqlite3.IntegrityError:
            continue
        clear_schedule_gap(d, iso, row["location"])
        copy_series_coaches(d, sid, cur.lastrowid)
        d.execute("UPDATE practices SET color=(SELECT color FROM practice_series WHERE id=?) WHERE id=?", (sid, cur.lastrowid))
def restore_series_date(d, sid, iso):
    """Put back the single date an admin restored. No other date is created."""
    iso = str(iso or "")[:10]
    if not iso: return
    if d.execute("SELECT 1 FROM practices WHERE series_id=? AND date=?", (sid, iso)).fetchone(): return
    row = d.execute("SELECT * FROM practice_series WHERE id=?", (sid,)).fetchone()
    if not row: return
    if d.execute("SELECT 1 FROM practices WHERE date=? AND location=?", (iso, row["location"])).fetchone(): return
    try:
        sp = sports.sports_from_row(row)
        cur = d.execute("""INSERT INTO practices(date,start,end,location,series_id,activity_type,sport,title,skill_levels,divisions,division_custom,opponent,home_away,gameplay_notes,segments,comp_format)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (iso, row["start"], row["end"], row["location"], sid, *sports.sports_tuple(sp)))
    except sqlite3.IntegrityError:
        return
    clear_schedule_gap(d, iso, row["location"])
    copy_series_coaches(d, sid, cur.lastrowid)
    d.execute("UPDATE practices SET color=(SELECT color FROM practice_series WHERE id=?) WHERE id=?", (sid, cur.lastrowid))
def series_end_mode(row):
    if series_end_count(row): return "count"
    if row is not None and row["end_date"]: return "date"
    return "never"
def series_form_values(row=None, form=None, coaches=None):
    labels = [(str(i), WEEKDAYS[i]) for i in range(7)]
    if form is not None:
        mode = (form.get("recur_end") or "").strip()
        if mode not in ("never", "date", "count"): mode = "date" if (form.get("end_date") or form.get("recur_until")) else "never"
        return {"weekdays": form.getlist("weekday"), "start": form.get("start") or "19:00", "end": form.get("end") or "20:30",
                "location": form.get("location") or "", "start_date": form.get("start_date") or form.get("date") or "",
                "end_date": form.get("end_date") or form.get("recur_until") or "",
                "coaches": [int(x) for x in form.getlist("coach") if str(x).isdigit()], "lead": form.get("lead") or "", "labels": labels,
                "end_mode": mode, "end_count": form.get("recur_count") or "", "interval": form.get("recur_interval") or "1",
                "skips": form.getlist("skip_date")}
    if row:
        chosen = [r["member_id"] for r in (coaches or [])]
        lead = next((str(r["member_id"]) for r in (coaches or []) if r["is_lead"]), "")
        return {"weekdays": [x for x in str(row["weekdays"]).split(",") if x], "start": row["start"], "end": row["end"],
                "location": row["location"], "start_date": row["start_date"], "end_date": row["end_date"] or "",
                "coaches": chosen, "lead": lead, "labels": labels, "end_mode": series_end_mode(row),
                "end_count": series_end_count(row) or "", "interval": str(series_interval(row)), "skips": []}
    return {"weekdays": [], "start": "19:00", "end": "20:30", "location": "", "start_date": "", "end_date": "",
            "coaches": [], "lead": "", "labels": labels, "end_mode": "never", "end_count": "", "interval": "1", "skips": []}
def save_series(d, sid=None):
    picked = []
    for x in request.form.getlist("weekday"):
        if str(x).isdigit() and 0 <= int(x) <= 6 and int(x) not in picked: picked.append(int(x))
    if not picked: raise ValueError("Choose at least one weekday.")
    start_t = (request.form.get("start") or "").strip()
    end_t = (request.form.get("end") or "").strip()
    if not re.fullmatch(r"\d{2}:\d{2}", start_t) or not re.fullmatch(r"\d{2}:\d{2}", end_t): raise ValueError("Add a start and end time.")
    loc = " ".join((request.form.get("location") or "").split())[:200]
    if not loc: raise ValueError("Add a location.")
    start = parse_date(request.form.get("start_date") or request.form.get("date"))
    if not start: raise ValueError("Add a start date.")
    weekdays = ",".join(str(n) for n in sorted(picked))
    prev = d.execute("SELECT * FROM practice_series WHERE id=?", (sid,)).fetchone() if sid else None
    interval = series_interval(prev) if prev else 1
    raw_interval = (request.form.get("recur_interval") or request.form.get("interval_weeks") or "").strip()
    if raw_interval in ("1", "2"): interval = int(raw_interval)
    end_mode = (request.form.get("recur_end") or "").strip()
    end_count = series_end_count(prev) if prev else None
    if end_mode == "never":
        end_iso, end_count, end = None, None, None
    elif end_mode == "count":
        try: end_count = int(request.form.get("recur_count") or "")
        except ValueError: end_count = 0
        if end_count < 1 or end_count > 104: raise ValueError("Choose how many times it repeats.")
        end_iso, end = None, None
    else:
        end_raw = (request.form.get("recur_until") or request.form.get("end_date") or "").strip()
        if end_mode == "date" and not end_raw: raise ValueError("Add an end date.")
        end = parse_date(end_raw) if end_raw else None
        if end_raw and not end: raise ValueError("Add an end date.")
        if end and end < start: raise ValueError("End date must be on or after the start date.")
        end_iso = end.isoformat() if end else None
        if end_mode == "date" or end_raw or not prev: end_count = None
    skips = []
    if request.form.get("skip_dates_present"):
        today = today_pt()
        for raw in request.form.getlist("skip_date"):
            day = parse_date(raw)
            if not day or day < today: continue
            if not date_on_series(start, end, weekdays, interval, day):
                raise ValueError("Skip dates have to fall on a day this series meets.")
            iso = day.isoformat()
            if iso not in skips: skips.append(iso)
    sp = _sports_form()
    tup = sports.sports_tuple(sp)
    if sid:
        d.execute("""UPDATE practice_series SET weekdays=?, start=?, end=?, location=?, start_date=?, end_date=?, interval_weeks=?, end_count=?,
            activity_type=?, sport=?, title=?, skill_levels=?, divisions=?, division_custom=?, opponent=?, home_away=?, gameplay_notes=?, segments=?, comp_format=? WHERE id=?""",
                  (weekdays, start_t, end_t, loc, start.isoformat(), end_iso, interval, end_count, *tup, sid))
    else:
        sid = d.execute("""INSERT INTO practice_series(weekdays, start, end, location, start_date, end_date, interval_weeks, end_count,
            activity_type, sport, title, skill_levels, divisions, division_custom, opponent, home_away, gameplay_notes, segments, comp_format)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (weekdays, start_t, end_t, loc, start.isoformat(), end_iso, interval, end_count, *tup)).lastrowid
    replace_series_coaches(d, sid, request.form.getlist("coach"), request.form.get("lead"))
    if request.form.get("skip_dates_present"):
        replace_future_skips(d, sid, skips)
    sync_series(d, sid)
    return sid
def _write_series_template(d, sid, start, end, loc, sp):
    if sp:
        d.execute("""UPDATE practice_series SET start=?, end=?, location=?, activity_type=?, sport=?, title=?, skill_levels=?,
            divisions=?, division_custom=?, opponent=?, home_away=?, gameplay_notes=?, segments=?, comp_format=? WHERE id=?""",
            (start, end, loc, *sports.sports_tuple(sp), sid))
    else:
        d.execute("UPDATE practice_series SET start=?, end=?, location=? WHERE id=?", (start, end, loc, sid))
def _apply_series_rows(d, rows, start, end, loc, coach_ids, lead, sp):
    for p in rows:
        try:
            if sp:
                d.execute("""UPDATE practices SET start=?, end=?, location=?, series_detached=0, activity_type=?, sport=?, title=?, skill_levels=?,
                    divisions=?, division_custom=?, opponent=?, home_away=?, gameplay_notes=?, segments=?, comp_format=? WHERE id=?""",
                    (start, end, loc, *sports.sports_tuple(sp), p["id"]))
            else:
                d.execute("UPDATE practices SET start=?, end=?, location=?, series_detached=0 WHERE id=?", (start, end, loc, p["id"]))
        except sqlite3.IntegrityError:
            continue
        prev = {r["member_id"]: (r["focus"] or "") for r in d.execute("SELECT member_id, focus FROM practice_coaches WHERE practice_id=?", (p["id"],))}
        save_practice_coaches(d, p["id"], coach_ids, lead=lead, focuses={i: prev.get(int(i), "") for i in coach_ids if str(i).isdigit()})
def series_scope_cut(opened_iso, scope, today=None):
    """First date this and following, or all, may change. Dates before today stay as they are."""
    today = today or today_pt()
    opened = dt.date.fromisoformat(str(opened_iso)[:10])
    if scope == "all": return today
    if scope == "following": return max(opened, today)
    return opened
def apply_series_following(d, sid, from_date, start, end, loc, coach_ids, lead, sp=None):
    """Change this date and later occurrences. Earlier dates, and anything already past, stay as they are."""
    _write_series_template(d, sid, start, end, loc, sp)
    cut = series_scope_cut(from_date, "following").isoformat()
    today = today_pt().isoformat()
    d.execute("UPDATE practices SET series_detached=1 WHERE series_id=? AND date<? AND date>=? AND COALESCE(series_detached,0)=0", (sid, from_date, today))
    replace_series_coaches(d, sid, coach_ids, lead)
    rows = d.execute("SELECT id FROM practices WHERE series_id=? AND date>=? AND COALESCE(cancelled,0)=0 AND COALESCE(skipped,0)=0", (sid, cut))
    _apply_series_rows(d, rows, start, end, loc, coach_ids, lead, sp)
def apply_series_all(d, sid, start, end, loc, coach_ids, lead, sp=None):
    """Change every occurrence that has not already happened."""
    _write_series_template(d, sid, start, end, loc, sp)
    cut = series_scope_cut("1970-01-01", "all").isoformat()
    replace_series_coaches(d, sid, coach_ids, lead)
    rows = d.execute("SELECT id FROM practices WHERE series_id=? AND date>=? AND COALESCE(cancelled,0)=0 AND COALESCE(skipped,0)=0", (sid, cut))
    _apply_series_rows(d, rows, start, end, loc, coach_ids, lead, sp)
def stop_series_before(d, sid, cut):
    """Keep past dates. Do not generate anything on or after cut."""
    end = (cut - dt.timedelta(days=1)).isoformat()
    d.execute("UPDATE practice_series SET end_date=?, end_count=NULL WHERE id=?", (end, sid))
def cancel_series_from(d, sid, opened_iso, scope, reason):
    cut = series_scope_cut(opened_iso, scope)
    stop_series_before(d, sid, cut)
    for p in d.execute("SELECT * FROM practices WHERE series_id=? AND date>=?", (sid, cut.isoformat())):
        if practice_ended(p): continue
        if not p["cancelled"]:
            d.execute("UPDATE practices SET cancelled=1, cancel_reason=? WHERE id=?", (reason, p["id"]))
            flag_practice(d, p["id"], "cancel", me()["id"])
def delete_series_from(d, sid, opened_iso, scope):
    cut = series_scope_cut(opened_iso, scope)
    stop_series_before(d, sid, cut)
    rows = list(d.execute("SELECT * FROM practices WHERE series_id=? AND date>=?", (sid, cut.isoformat())))
    dates = []
    for p in rows:
        if practice_ended(p): continue
        note_schedule_gap(d, p["date"], p["location"])
        d.execute("INSERT OR IGNORE INTO series_skips(series_id, date) VALUES(?,?)", (sid, p["date"]))
        delete_practice_row(d, p["id"])
        dates.append(p["date"])
    for day in sorted(set(dates)):
        drop_orphan_checkins(d, day)
def fmt_t(t): h, m = map(int, t.split(":")); return f"{(h-1)%12+1}:{m:02d}{'pm' if h>=12 else 'am'}"
def fmt_clock(t):
    """7:00 PM, for the Home next-practice title."""
    h, m = map(int, str(t).split(":")[:2])
    return f"{(h-1)%12+1}:{m:02d} {'PM' if h >= 12 else 'AM'}"
def fmt_span(start, end):
    """7:00 – 8:30 PM. The first meridiem shows only when the two times differ."""
    def parts(t):
        h, m = map(int, str(t).split(":")[:2])
        return (h - 1) % 12 + 1, m, "PM" if h >= 12 else "AM"
    sh, sm, sa = parts(start)
    eh, em, ea = parts(end)
    left = "%d:%02d" % (sh, sm)
    if sa != ea: left += " " + sa
    return "%s – %d:%02d %s" % (left, eh, em, ea)
def weekday_abbr(s):
    return dt.date.fromisoformat(str(s)[:10]).strftime("%a").upper()
def month_abbr(s):
    return dt.date.fromisoformat(str(s)[:10]).strftime("%b").upper()
def month_label(s):
    return dt.date.fromisoformat(str(s)[:10]).strftime("%B %Y")
def day_num(s):
    return dt.date.fromisoformat(str(s)[:10]).day
def short_place(name):
    """Westminster High School becomes Westminster HS."""
    name = " ".join(str(name or "").split())
    for long, short in (("High School", "HS"), ("Middle School", "MS"), ("Elementary School", "ES")):
        if name.endswith(long): return (name[:-len(long)].strip() + " " + short).strip()
    return name
def fmt_d(s):
    d = dt.date.fromisoformat(s); return d.strftime("%a %b ") + str(d.day)
def fmt_card_date(s):
    """Tue, Nov 3. The comma sits on the Home time row."""
    d = dt.date.fromisoformat(str(s)[:10]); return d.strftime("%a, %b ") + str(d.day)
def practice_is_month(p):
    if not p or not hasattr(p, "keys") or "date_precision" not in p.keys(): return False
    return (p["date_precision"] or "exact") == "month"
def practice_when(p):
    """Mid March 2027. An exact practice keeps the weekday and the clock span."""
    if not practice_is_month(p):
        return "%s · %s – %s" % (fmt_card_date(p["date"]), fmt_clock(p["start"]), fmt_clock(p["end"]))
    day = dt.date.fromisoformat(str(p["date"])[:10])
    part = (p["date_part"] or "").strip().lower() if "date_part" in p.keys() else ""
    label = day.strftime("%B") + " " + str(day.year)
    if part in ("early", "mid", "late"): return part[:1].upper() + part[1:] + " " + label
    return label + " · Dates TBA"
def practice_chip(p):
    if not practice_is_month(p): return relative_day(p["date"])
    part = (p["date_part"] or "").strip().lower() if "date_part" in p.keys() else ""
    return {"early": "EARLY", "mid": "MID", "late": "LATE"}.get(part, "TBA")
def tile_weekday(iso):
    """TODAY replaces the weekday abbreviation on the date square."""
    day = str(iso or "")[:10]
    if day == today_pt().isoformat(): return "TODAY"
    return weekday_abbr(day)
def has_social_address_text(addr):
    addr = " ".join(str(addr or "").split())
    return bool(addr) and not addr.lower().startswith(("http://", "https://"))
def has_social_address(p):
    if not p or not hasattr(p, "keys") or "social_address" not in p.keys(): return False
    return has_social_address_text(p["social_address"])
def practice_start_epoch(p):
    """Unix start of a dated practice in Pacific time. 0 when it has no clock time."""
    if not p or practice_is_month(p): return 0
    try:
        start, _end = practice_span(p)
    except (TypeError, ValueError):
        return 0
    return int(start.replace(tzinfo=PT).timestamp())
def practice_span(p):
    day = dt.date.fromisoformat(str(p["date"])[:10])
    def hm(raw, default):
        parts = str(raw or default).split(":")
        return int(parts[0]), int(parts[1] if len(parts) > 1 else 0)
    sh, sm = hm(p["start"], "19:00")
    eh, em = hm(p["end"], "20:30")
    return dt.datetime.combine(day, dt.time(sh, sm)), dt.datetime.combine(day, dt.time(eh, em))
PAST_EVENT_MSG = "This event has already ended, so it can't be canceled or deleted."
@app.template_global()
def season_count(p):
    """How many practices the signed-in member has checked in to this calendar year, up to this one."""
    m = me()
    if not m or not p: return 0
    day = str(p["date"])[:10]
    return db().execute("SELECT COUNT(DISTINCT practice_date) FROM checkins WHERE member_id=? AND practice_date>=? AND practice_date<=?",
                        (m["id"], day[:4] + "-01-01", day)).fetchone()[0]
def me_checked_in(pid):
    """Did the signed-in member check in at this practice (same day)?"""
    m = me()
    if not m or not pid: return False
    d = db()
    p = d.execute("SELECT date FROM practices WHERE id=?", (pid,)).fetchone()
    return bool(p and d.execute("SELECT 1 FROM checkins WHERE member_id=? AND practice_date=?", (m["id"], str(p["date"])[:10])).fetchone())
def practice_ended(p, now=None):
    """True once the practice end has passed in Pacific time. A month session lasts through its last date."""
    if not p: return False
    now = wall_pt(now)
    if practice_is_month(p):
        raw = ""
        if "end_date" in p.keys() and p["end_date"]: raw = str(p["end_date"])[:10]
        elif p["date"]: raw = str(p["date"])[:10]
        try: end = dt.date.fromisoformat(raw)
        except ValueError: return False
        return now.date() > end
    try:
        _start, end = practice_span(p)
    except (TypeError, ValueError):
        return False
    return now > end
def practice_live_chip(p, now=None):
    """Upcoming until the session starts, In progress through its end, then After practice for the social hour."""
    if not p or practice_is_month(p): return "Upcoming"
    now = wall_pt(now)
    start, end = practice_span(p)
    if start <= now <= end: return "In progress"
    if has_social_address(p) and end < now <= end + dt.timedelta(hours=1): return "After practice"
    return "Upcoming"
def social_after_window(p, now=None):
    if not p or practice_is_month(p) or not has_social_address(p): return False
    now = wall_pt(now)
    _start, end = practice_span(p)
    return end < now <= end + dt.timedelta(hours=1)
def practice_tile(p):
    if practice_is_month(p):
        day = dt.date.fromisoformat(str(p["date"])[:10])
        return {"wd": practice_chip(p), "dn": day.strftime("%b").upper(), "mo": str(day.year)}
    return {"wd": tile_weekday(p["date"]), "dn": str(day_num(p["date"])), "mo": month_abbr(p["date"])}
def month_window(month, part):
    """First and last day for Early, Mid, Late, or a whole month."""
    month = (month or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}", month): raise ValueError("Choose a month.")
    year, mon = int(month[:4]), int(month[5:7])
    if not 1 <= mon <= 12: raise ValueError("Choose a month.")
    first = dt.date(year, mon, 1)
    last = dt.date(year + 1, 1, 1) - dt.timedelta(days=1) if mon == 12 else dt.date(year, mon + 1, 1) - dt.timedelta(days=1)
    part = (part or "").strip().lower()
    if part == "early": return first, dt.date(year, mon, min(10, last.day)), "early"
    if part == "mid": return dt.date(year, mon, min(11, last.day)), dt.date(year, mon, min(20, last.day)), "mid"
    if part == "late": return dt.date(year, mon, min(21, last.day)), last, "late"
    return first, last, "all"
def _row_val(row, *keys):
    if row is None or not hasattr(row, "keys"): return ""
    for key in keys:
        if key in row.keys() and row[key] not in (None, ""): return row[key]
    return ""
def _month_last(day):
    if day.month == 12: return dt.date(day.year, 12, 31)
    return dt.date(day.year, day.month + 1, 1) - dt.timedelta(days=1)
def effective_sort_date(row):
    """Where a month-only event sits among real dates. Early is the 5th, Mid the 15th, Late the 25th, All month the last day."""
    raw = str(_row_val(row, "date") or "")[:10]
    try:
        day = dt.date.fromisoformat(raw)
    except ValueError:
        return raw or "9999-99-99"
    precision = str(_row_val(row, "date_precision", "precision") or "exact").strip().lower()
    if precision != "month": return day.isoformat()
    part = str(_row_val(row, "date_part", "part") or "").strip().lower()
    if part == "early": n = 5
    elif part == "mid": n = 15
    elif part == "late": n = min(25, _month_last(day).day)
    else: return _month_last(day).isoformat()
    return dt.date(day.year, day.month, n).isoformat()
def _sports_form():
    sport = " ".join((request.form.get("sport") or "").split()) or "Water Polo"
    extra = []
    try:
        import clubadmin
        extra = clubadmin.level_slugs(db(), sport, include_archived=True)
    except Exception:
        extra = []
    return sports.sports_from_form(request.form, extra)
def practice_title(p):
    """Live title is Sport + type. A custom title wins. Unset rows are Water Polo Practice."""
    if not p: return "Water Polo Practice"
    data = sports.sports_from_row(p)
    return sports.session_title(data["sport"], data["activity_type"], data["opponent"], data["segments"], data["title"])
def level_catalog(sport, selected=""):
    try:
        import clubadmin
        rows = clubadmin.level_rows(db(), sport or "Water Polo", selected or "")
        if rows:
            return rows
    except Exception:
        pass
    return list(sports.LEVELS)
def practice_sports_line(p):
    if not p: return ""
    data = sports.sports_from_row(p)
    return sports.sports_line(data["skill_levels"], data["divisions"], data["division_custom"], data["comp_format"], level_catalog(data.get("sport"), data["skill_levels"]))
def practice_going_line(n, p):
    """People row on a practice card: the going count, then skill and division."""
    parts = ["%d going" % int(n or 0)]
    if p:
        data = sports.sports_from_row(p)
        level = sports.levels_label(data["skill_levels"], level_catalog(data.get("sport"), data["skill_levels"]))
        division = sports.divisions_label(data["divisions"], data["division_custom"])
        if level: parts.append(level)
        if division: parts.append(division)
    return " · ".join(parts)
def _practice_social_cards(p):
    """Figma 63: on the practice page the social card's second line reads 'Then Water polo practice at 7:00'."""
    cards = schedule_social_cards(p)
    try:
        h, m = [int(x) for x in str(p["start"] or "19:00").split(":")[:2]]
        clock = "%d:%02d" % ((h - 1) % 12 + 1, m)
    except ValueError:
        clock = ""
    label = "%s practice%s" % ((p["sport"] or "Water polo").capitalize(), (" at " + clock) if clock else "")
    for c in cards:
        c["practice"] = label
    return cards
def practice_what(p):
    """Figma 63 · 8 WHAT: activity chips, then Name / Sport / Skill levels / Division as rows. Same fields as sports_editor."""
    html = str(sports_editor(p))
    title = re.search(r'<label>Title<input name=title id=actTitle[^>]*></label>', html)
    sport = re.search(r'<label>Sport<input name=sport[^>]*></label>', html)
    seg_end = html.index("</div>") + 6 if html.startswith("<div class=actseg") else 0
    chips, rest = html[:seg_end], html[seg_end:]
    for m in (title, sport):
        if m: rest = rest.replace(m.group(0), "", 1)
    return {"chips": Markup(chips), "title": Markup(title.group(0).replace("<label>Title", "<label class=rg-field><span>NAME</span>", 1)) if title else Markup(""),
            "sport": Markup(sport.group(0).replace("<label>Sport", "<label class=rg-field><span>SPORT</span>", 1)) if sport else Markup(""),
            "rest": Markup(rest)}
app.jinja_env.globals.update(practice_what=practice_what)
def sports_editor(row=None, show_activity=True, show_format=False):
    """Shared activity, level, and division fields. Levels are an exact set."""
    data = sports.sports_from_row(row) if row is not None else {
        "activity_type": "practice", "sport": "Water Polo", "title": "", "skill_levels": "", "divisions": "",
        "division_custom": "", "opponent": "", "home_away": "", "gameplay_notes": "", "segments": "", "comp_format": ""}
    levels = set(data["skill_levels"].split(",")) if data["skill_levels"] else set()
    divs = set(data["divisions"].split(",")) if data["divisions"] else set()
    segs = sports.parse_segments(data["segments"])
    while len(segs) < 3: segs.append({"type": "", "start": "", "end": ""})
    parts = []
    if show_activity:
        parts.append('<div class=actseg role=group aria-label="Activity type">')
        for pid, name in sports.ACTIVITIES:
            checked = " checked" if data["activity_type"] == pid else ""
            parts.append('<label><input type=radio name=activity_type value="%s"%s><span>%s</span></label>' % (pid, checked, name))
        parts.append("</div>")
        parts.append('<label>Title<input name=title id=actTitle value="%s" placeholder="%s" autocomplete=off></label>' % (escape(data["title"]), escape(sports.session_title(data["sport"], data["activity_type"], data["opponent"], data["segments"], ""))))
        parts.append('<label>Sport<input name=sport value="%s" autocomplete=off></label>' % escape(data["sport"] or "Water Polo"))
    catalog = level_catalog(data.get("sport"), data["skill_levels"])
    level_names = [name for pid, name, _short, _full in catalog if pid in levels]
    if level_names and len(level_names) == len(catalog): level_sum = "All levels"
    elif len(level_names) == 1: level_sum = level_names[0]
    elif len(level_names) == 2: level_sum = level_names[0] + " + 1"
    elif level_names: level_sum = "%d selected" % len(level_names)
    else: level_sum = "Not set"
    div_sum = sports.divisions_label(data["divisions"], data["division_custom"]) or "Not set"
    chev = '<svg width="18" height="18" viewBox="0 0 256 256" fill="currentColor" aria-hidden="true"><path d="M181.66,133.66l-80,80a8,8,0,0,1-11.32-11.32L164.69,128,90.34,53.66a8,8,0,0,1,11.32-11.32l80,80A8,8,0,0,1,181.66,133.66Z"/></svg>'
    parts.append('<button type=button class="li selfield" data-open=sheetLevels><span class=selfieldk>Skill levels</span><span class="selfieldv ell" data-for=levels>%s</span>%s</button>' % (escape(level_sum), chev))
    parts.append('<dialog class=botsheet id=sheetLevels><div class=sheet><div class=grab></div><h2>Skill levels</h2><div class=sheetlist data-sum=levels data-empty="Not set">')
    parts.append('<label class=sheetopt data-label="All levels"><input type=checkbox id=allLevels%s><span><b>All levels</b><small>Every skill level</small></span></label>' % (" checked" if level_names and catalog and len(level_names) == len(catalog) else ""))
    for pid, name, short, _full in catalog:
        checked = " checked" if pid in levels else ""
        parts.append('<label class=sheetopt data-label="%s"><input type=checkbox name=level value="%s"%s><span><b>%s</b><small>%s</small></span></label>' % (escape(name), pid, checked, escape(name), escape(short)))
    parts.append('</div><button type=button class="rg-btn primary full" data-sheetdone>Done</button></div></dialog>')
    first_div = next((pid for pid, _name in sports.DIVISIONS if pid in divs), "")
    parts.append('<button type=button class="li selfield" data-open=sheetDivision><span class=selfieldk>Division</span><span class="selfieldv ell" data-for=division>%s</span>%s</button>' % (escape(div_sum), chev))
    parts.append('<dialog class=botsheet id=sheetDivision><div class=sheet><div class=grab></div><h2>Division</h2><div class=sheetlist data-sum=division data-empty="Not set">')
    parts.append('<label class=sheetopt data-label="Not set"><input type=radio name=division value=""%s><span><b>Not set</b></span></label>' % ("" if first_div else " checked"))
    for pid, name in sports.DIVISIONS:
        checked = " checked" if pid == first_div else ""
        parts.append('<label class=sheetopt data-label="%s"><input type=radio name=division value="%s"%s><span><b>%s</b></span></label>' % (escape(name), pid, checked, escape(name)))
    custom_hidden = "" if first_div == "custom" else " hidden"
    parts.append('</div><label id=divCustom%s>Custom label<input name=division_custom value="%s" autocomplete=off></label>' % (custom_hidden, escape(data["division_custom"])))
    parts.append('<button type=button class="rg-btn primary full" data-sheetdone>Done</button></div></dialog>')
    if show_activity:
        parts.append('<div data-act=game><label>Opponent<input name=opponent value="%s" autocomplete=off placeholder="Squid"></label>' % escape(data["opponent"]))
        parts.append('<label>Home / away<select name=home_away><option value="">Not set</option><option value=home%s>Home</option><option value=away%s>Away</option></select></label></div>' % (
            " selected" if data["home_away"] == "home" else "", " selected" if data["home_away"] == "away" else ""))
        parts.append('<div data-act=scrimmage><label>Gameplay notes<textarea class=planfield name=gameplay_notes rows=4>%s</textarea></label></div>' % escape(data["gameplay_notes"]))
        parts.append('<div data-act=hybrid><div class="ty-muted ty-sm xs">Segments</div>')
        for seg in segs[:3]:
            opts = "".join('<option value="%s"%s>%s</option>' % (pid, " selected" if seg["type"] == pid else "", name) for pid, name in sports.ACTIVITIES if pid != "hybrid")
            parts.append('<div class=row><label>Type<select name=segment_type><option value="">—</option>%s</select></label><label>Start<input type=time name=segment_start value="%s"></label><label>End<input type=time name=segment_end value="%s"></label></div>' % (opts, escape(seg["start"]), escape(seg["end"])))
        parts.append("</div>")
    if show_format:
        parts.append('<label>Registration<select name=comp_format><option value="">Not set</option>')
        for pid, name, blurb in sports.FORMATS:
            parts.append('<option value="%s"%s>%s</option>' % (pid, " selected" if data["comp_format"] == pid else "", name))
        parts.append("</select></label>")
        for _pid, name, blurb in sports.FORMATS:
            parts.append('<p class="ty-muted ty-sm sm" style="margin:0 0 4px">%s — %s</p>' % (name, escape(blurb)))
    parts.append("""<script>(function(){
 var boxes=[].slice.call(document.querySelectorAll('input[name=level]'));
 var all=document.getElementById('allLevels');
 function syncAll(){ if(all) all.checked=boxes.length&&boxes.every(function(b){return b.checked}); }
 if(all) all.addEventListener('change', function(){ boxes.forEach(function(b){b.checked=all.checked}); });
 boxes.forEach(function(b){ b.addEventListener('change', syncAll); });
 syncAll();
 function kind(){ var r=document.querySelector('input[name=activity_type]:checked'); return r?r.value:'practice'; }
 function suggest(k){ var sport=((document.querySelector('[name=sport]')||{}).value||'Water Polo').replace(/\\s+/g,' ').trim()||'Water Polo'; if(k==='scrimmage') return sport+' Scrimmage'; if(k==='game') return sport+' Game'; if(k==='hybrid') return 'Practice + Scrimmage'; return sport+' Practice'; }
 document.querySelectorAll('[data-act]').forEach(function(el){ el.hidden=(el.getAttribute('data-act')||'').split(' ').indexOf(kind())<0; });
 document.querySelectorAll('input[name=activity_type]').forEach(function(r){ r.addEventListener('change', function(){
  document.querySelectorAll('[data-act]').forEach(function(el){ el.hidden=(el.getAttribute('data-act')||'').split(' ').indexOf(kind())<0; });
  var title=document.getElementById('actTitle'); if(title && title.dataset.auto!=='0'){ title.value=''; title.placeholder=suggest(kind(), (document.querySelector('[name=opponent]')||{}).value||''); }
 }); });
 var title=document.getElementById('actTitle'); if(title) title.addEventListener('input', function(){ title.dataset.auto=title.value?'0':'1'; });
})();</script>""")
    return Markup("".join(parts))
def fmt_stamp(s):
    """Pacific stamp from stamp_pt, shown as Fri Oct 30, 1:19pm."""
    if not s or "T" not in str(s): return ""
    day, clock = str(s).split("T", 1)
    try: return "%s, %s" % (fmt_d(day[:10]), fmt_t(clock[:5]))
    except (ValueError, IndexError): return ""
SOCIAL_KINDS = ("Dinner", "Drinks", "Social", "Coffee", "Breakfast", "Dessert", "Activities", "Potluck", "Other")
PRACTICE_SOCIAL_KINDS = ("Coffee", "Breakfast", "Drinks", "Dinner")  # Figma 63 · 10
def _field(row, key):
    try:
        if hasattr(row, "keys") and key in row.keys(): return row[key]
    except (AttributeError, TypeError):
        pass
    return None
def social_kinds_of(raw):
    """Canonical type order. A stored single value stays valid. A custom label is kept when it is not one of the types."""
    parts = [p.strip().lower() for p in str(raw or "").split(",") if p.strip()]
    known = [kind for kind in SOCIAL_KINDS if kind.lower() in parts]
    if known: return known
    text = " ".join(str(raw or "").split())
    return [text] if text else []
def migrate_social_kinds(d):
    """Rewrite stored types into Dinner, Drinks, Social, Coffee, Dessert, Activities, Potluck, Other."""
    cols = [r[1] for r in d.execute("PRAGMA table_info(practices)")]
    if "social_kind" not in cols: return
    for row in d.execute("SELECT id, social_kind FROM practices WHERE social_kind IS NOT NULL AND social_kind != ''"):
        pid, raw = (row["id"], row["social_kind"]) if hasattr(row, "keys") else (row[0], row[1])
        canon = ",".join(social_kinds_of(raw))
        if canon != (raw or ""):
            d.execute("UPDATE practices SET social_kind=? WHERE id=?", (canon, pid))
def social_line(p):
    """Short card line, or blank when the practice has no social."""
    kinds = social_kinds_of(_field(p, "social_kind"))
    place = " ".join(str(_field(p, "social_place") or "").split())
    if not kinds or not place: return ""
    names = [kinds[0]] + [k.lower() for k in kinds[1:]]
    return "%s after at %s" % (" & ".join(names), place)
def social_home(p):
    """Home card social row: 'Dinner & drinks after' and the place. None when unset."""
    kinds = social_kinds_of(_field(p, "social_kind"))
    place = " ".join(str(_field(p, "social_place") or "").split())
    if not kinds or not place: return None
    names = [kinds[0]] + [k.lower() for k in kinds[1:]]
    return {"title": " & ".join(names) + " after", "place": place}
def clean_social(form):
    raw = form.getlist("social_kind") if hasattr(form, "getlist") else [form.get("social_kind") or ""]
    custom = " ".join((form.get("social_custom") or "").split())[:40]
    picked = [k for k in SOCIAL_KINDS if k in raw]
    if picked == ["Other"] and custom and custom not in SOCIAL_KINDS:
        kind = custom
    else:
        kind = ",".join(picked)
    place = " ".join((form.get("social_place") or "").split())[:80]
    address = " ".join((form.get("social_address") or "").split())[:300]
    note = (form.get("social_note") or "").replace("\r\n", "\n").replace("\r", "\n").strip()[:500]
    raw = (form.get("social_time") or "").strip()
    social_time = ""
    if raw:
        try:
            hh, mm = raw.split(":", 1)
            h, mnt = int(hh), int(mm[:2])
            if 0 <= h <= 23 and 0 <= mnt <= 59: social_time = "%02d:%02d" % (h, mnt)
        except ValueError:
            social_time = ""
    if not kind: return "", "", "", "", ""
    return kind, place, address, social_time, note
def _clock_minutes(raw, fallback="20:30"):
    text = (raw or fallback or "20:30").strip()
    try:
        hh, mm = text.split(":", 1)
        return int(hh) * 60 + int(mm[:2])
    except (TypeError, ValueError):
        return 20 * 60 + 30
def save_social(d, pid, form):
    kind, place, address, social_time, note = clean_social(form)
    if kind and not place: return False
    end_row = d.execute("SELECT end FROM practices WHERE id=?", (pid,)).fetchone()
    end = ((end_row["end"] if end_row else "") or "20:30")[:5]
    when = (form.get("social_when") or "").strip().lower()
    if when not in ("before", "after"):
        cur = d.execute("SELECT social_when FROM practices WHERE id=?", (pid,)).fetchone()
        when = ((cur["social_when"] if cur else "") or "after").strip().lower()
    if when == "after" and social_time and _clock_minutes(social_time) < _clock_minutes(end):
        social_time = end
    old = d.execute("SELECT social_place, social_address, social_kind FROM practices WHERE id=?", (pid,)).fetchone()
    d.execute("""UPDATE practices SET social_kind=?, social_place=?, social_address=?, social_time=?, social_note=?, social_when=? WHERE id=?""",
              (kind, place, address, social_time, note, when, pid))
    moved = not old or (old["social_place"] or "") != (place or "") or (old["social_address"] or "") != (address or "") or not kind
    if moved or not has_social_address_text(address):
        d.execute("UPDATE practices SET social_lat=NULL, social_lng=NULL, social_route=NULL, social_drive_min=NULL, social_routed=0 WHERE id=?", (pid,))
    if not has_social_address_text(address):
        return True
    row = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
    row = ensure_map_coords(d, row)
    ensure_social_route(d, row)
    return True
# Bare "Westminster High School" geocodes to Westminster, Colorado. These two pools are the California schools.
POOLS = (
    {"name": "Marina High School", "address": "15871 Springdale St, Huntington Beach, CA 92649", "lat": 33.731441, "lng": -118.027846},
    {"name": "Westminster High School", "address": "14325 Goldenwest St, Westminster, CA 92683", "lat": 33.753752, "lng": -118.011052},
)
def pool_place(text):
    """The known California pool for a school name or its street address."""
    key = " ".join(str(text or "").split()).casefold()
    if not key: return None
    for place in POOLS:
        if key in (place["name"].casefold(), place["address"].casefold()): return place
    return None
def pin_known_pools(d):
    """Write the California street address and coordinates. A stored Colorado pin is replaced."""
    cols = [r[1] for r in d.execute("PRAGMA table_info(practices)")]
    if "address" not in cols or "lat" not in cols: return
    for place in POOLS:
        d.execute("""UPDATE practices SET lat=?, lng=?, address=?
            WHERE lower(trim(location))=?
              AND (lat IS NULL OR lng IS NULL OR abs(lat - ?) > 0.02 OR abs(lng - ?) > 0.02 OR COALESCE(address,'') != ?)""",
            (place["lat"], place["lng"], place["address"], place["name"].casefold(), place["lat"], place["lng"], place["address"]))
_GEO_CACHE = {}
def geocode_address(query):
    """Nominatim lookup. Results are cached in memory; the practice row stores the ones we keep.
    The two home pools never go to Nominatim: the bare school name would resolve to Colorado."""
    q = " ".join(str(query or "").split())
    if not q or q.lower().startswith(("http://", "https://")): return None
    place = pool_place(q)
    if place: return (place["lat"], place["lng"])
    if q in _GEO_CACHE: return _GEO_CACHE[q]
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": q, "format": "jsonv2", "limit": "1"})
    req = urllib.request.Request(url, headers={"User-Agent": "GrunionsWaterPolo/1.0 (team practice map)", "Accept": "application/json"})
    hit = None
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode() or "[]")
        if data and data[0].get("lat") and data[0].get("lon"):
            hit = (round(float(data[0]["lat"]), 6), round(float(data[0]["lon"]), 6))
    except Exception as e:
        app.logger.warning("geocode failed: %s", e)
        hit = None
    if not hit and MAPBOX_TOKEN:  # Nominatim can refuse cloud hosts; Mapbox's geocoder is the fallback
        try:
            murl = "https://api.mapbox.com/geocoding/v5/mapbox.places/%s.json?%s" % (
                urllib.parse.quote(q), urllib.parse.urlencode({"access_token": MAPBOX_TOKEN, "limit": "1", "country": "us"}))
            with urllib.request.urlopen(murl, timeout=3) as resp:
                feats = (json.loads(resp.read().decode() or "{}") or {}).get("features") or []
            if feats and feats[0].get("center"):
                lng, lat = feats[0]["center"][:2]
                hit = (round(float(lat), 6), round(float(lng), 6))
        except Exception as e:
            app.logger.warning("mapbox geocode failed: %s", e)
    _GEO_CACHE[q] = hit
    return hit
def social_geocode_query(p):
    """Address to geocode for the social pin. A map link is not an address, so the place name is used."""
    if not social_home(p): return ""
    addr = " ".join(str(_field(p, "social_address") or "").split())
    if addr and not addr.lower().startswith(("http://", "https://")): return addr
    return " ".join(str(_field(p, "social_place") or "").split())
def ensure_map_coords(d, p):
    """Fill missing pool and social coordinates. A failed lookup is not written, so a later try can succeed.
    Marina and Westminster always use their California coordinates, never a fresh text search."""
    if not p or "lat" not in p.keys(): return p
    changed = False
    place = pool_place(p["location"])
    if place and (p["lat"] is None or p["lng"] is None or abs(p["lat"] - place["lat"]) > 0.02 or abs(p["lng"] - place["lng"]) > 0.02 or (p["address"] or "") != place["address"]):
        d.execute("UPDATE practices SET lat=?, lng=?, address=? WHERE id=?", (place["lat"], place["lng"], place["address"], p["id"]))
        changed = True
    elif p["lat"] is None or p["lng"] is None:
        hit = geocode_address(p["location"])
        if hit:
            d.execute("UPDATE practices SET lat=?, lng=? WHERE id=?", (hit[0], hit[1], p["id"]))
            changed = True
    sq = social_geocode_query(p)
    if sq and (p["social_lat"] is None or p["social_lng"] is None):
        hit = geocode_address(sq)
        if hit:
            d.execute("UPDATE practices SET social_lat=?, social_lng=? WHERE id=?", (hit[0], hit[1], p["id"]))
            changed = True
    if changed:
        d.commit()
        p = d.execute("SELECT * FROM practices WHERE id=?", (p["id"],)).fetchone()
    ensure_social_route(d, p)
    return d.execute("SELECT * FROM practices WHERE id=?", (p["id"],)).fetchone()
def map_pins(p):
    """Pool pin, plus the social pin when that place has coordinates. No pool pin means no map."""
    if not p or p["lat"] is None or p["lng"] is None: return []
    pins = [{"lat": p["lat"], "lng": p["lng"], "kind": "pool", "label": " ".join(str(p["location"] or "").split())}]
    sh = social_home(p)
    if sh and p["social_lat"] is not None and p["social_lng"] is not None:
        pins.append({"lat": p["social_lat"], "lng": p["social_lng"], "kind": "social", "label": sh["place"]})
    return pins
import contextvars, contextlib
_route_purpose = contextvars.ContextVar("route_purpose", default="maps")
ROUTE_PURPOSES = (("leave_by", "Leave-by times"), ("maps", "Practice maps & drive times"))
@contextlib.contextmanager
def route_purpose(name):
    """Tag map/traffic calls made inside this block for Tools › Usage."""
    tok = _route_purpose.set(name)
    try: yield
    finally: _route_purpose.reset(tok)
class SqliteRouteCap:
    """Counts provider calls per Pacific day. It does not store a place or a person."""

    def __init__(self, limit):
        self.limit = limit

    def try_take(self, now):
        d = db()
        day = as_pt(now).date().isoformat()
        d.execute("INSERT OR IGNORE INTO route_budget(day, calls) VALUES(?,0)", (day,))
        cur = d.execute("UPDATE route_budget SET calls=calls+1 WHERE day=? AND calls<?", (day, self.limit))
        if cur.rowcount == 1:
            try:
                d.execute("""INSERT INTO route_usage(day, purpose, calls) VALUES(?,?,1)
                    ON CONFLICT(day, purpose) DO UPDATE SET calls=calls+1""", (day, _route_purpose.get()))
            except sqlite3.OperationalError:
                pass
        d.commit()
        return cur.rowcount == 1
def _drive_service():
    provider = routing.MapboxProvider(MAPBOX_TOKEN) if MAPBOX_TOKEN else None
    return routing.RoutingService(provider, SqliteRouteCap(MAPBOX_DAILY_CAP))
drive_service = _drive_service()
def _hhmm(value, default):
    raw = str(value or default).strip() or default
    parts = raw.split(":")
    try:
        return int(parts[0]), int(parts[1] if len(parts) > 1 else 0)
    except ValueError:
        h, m = default.split(":")
        return int(h), int(m)
def _aware_on(day, hour, minute):
    return dt.datetime.combine(day, dt.time(hour, minute), PT)
def map_tile_template():
    """Kept for older callers. Maps use mapbox_client when a token is set."""
    return ""
def mapbox_client():
    """Public token and dark style for the browser map. Empty without a token."""
    if not MAPBOX_TOKEN: return {"token": "", "style": ""}
    return {"token": MAPBOX_TOKEN, "style": "mapbox://styles/mapbox/dark-v11"}
def social_route_points(p):
    if not p or not hasattr(p, "keys") or "social_route" not in p.keys() or not p["social_route"]: return []
    try:
        pts = json.loads(p["social_route"])
    except (TypeError, ValueError):
        return []
    return pts if isinstance(pts, list) else []
def map_boot():
    """Map runtime once per response, and only on pages that call this."""
    if getattr(g, "map_boot_sent", False):
        return Markup("")
    g.map_boot_sent = True
    return Markup(ui.map_script(json.dumps(mapbox_client())))
app.jinja_env.globals.update(map_tiles=map_tile_template, mapbox_client=mapbox_client, social_route_points=social_route_points, map_boot=map_boot)
def ensure_social_route(d, p):
    """Fetch the practice-to-social road line once per saved address. Not a per-view call."""
    if not p or "social_routed" not in p.keys(): return
    if not has_social_address(p) or p["lat"] is None or p["lng"] is None or p["social_lat"] is None or p["social_lng"] is None:
        return
    if p["social_route"]: return
    if p["social_routed"] and (drive_service.provider is None or drive_service.auth_failed): return
    now = now_pt()
    got = drive_service.line((p["lat"], p["lng"]), (p["social_lat"], p["social_lng"]), now)
    if not got:
        if drive_service.provider is None or drive_service.auth_failed:
            d.execute("UPDATE practices SET social_routed=1, social_route=NULL, social_drive_min=NULL WHERE id=?", (p["id"],))
            d.commit()
        return
    minutes, points = got
    d.execute("UPDATE practices SET social_routed=1, social_route=?, social_drive_min=? WHERE id=?",
              (json.dumps(points, separators=(",", ":")), minutes, p["id"]))
    d.commit()
def drive_offer(d, p, member_id, now=None):
    """Home drive time only on the practice day, from three hours before start until it starts, if not checked in."""
    if not p or practice_is_month(p) or p["lat"] is None or p["lng"] is None: return False
    if "cancelled" in p.keys() and p["cancelled"]: return False
    now_w = wall_pt(now)
    day = dt.date.fromisoformat(str(p["date"])[:10])
    if day != now_w.date(): return False
    start, _end = practice_span(p)
    if not (start - dt.timedelta(hours=3) <= now_w < start): return False
    if d.execute("SELECT 1 FROM checkins WHERE member_id=? AND practice_date=?", (member_id, day.isoformat())).fetchone():
        return False
    rsvp = d.execute("SELECT going FROM rsvps WHERE practice_id=? AND member_id=?", (p["id"], member_id)).fetchone()
    if rsvp is not None and rsvp[0] == 0:
        return False
    return True
def drive_place_key(lat, lng):
    """Public pool identity for a saved drive time. Not the member's location."""
    return "%.5f,%.5f" % (round(float(lat), 5), round(float(lng), 5))
def _fetched_age(fetched_at, now):
    try:
        fetched = dt.datetime.fromisoformat(fetched_at)
    except (TypeError, ValueError):
        return None
    if fetched.tzinfo is None: fetched = fetched.replace(tzinfo=PT)
    age = as_pt(now) - as_pt(fetched)
    if age < dt.timedelta(0): return None
    return age
def _cache_age(fetched_at, now):
    age = _fetched_age(fetched_at, now)
    if age is None or age >= routing.CACHE_FOR: return None
    return age
def _drive_row(d, member_id, practice_id):
    return d.execute("SELECT minutes, traffic, estimated, fetched_at, place FROM drive_cache WHERE member_id=? AND practice_id=?",
                     (member_id, practice_id)).fetchone()
def drive_remembered(d, member_id, p, now):
    """Last real drive time for this member and pool, including results older than 15 minutes."""
    if not p or p["lat"] is None or p["lng"] is None: return None
    row = _drive_row(d, member_id, p["id"])
    if not row or row["estimated"] or (row["place"] or "") != drive_place_key(p["lat"], p["lng"]): return None
    age = _fetched_age(row["fetched_at"], now)
    if age is None: return None
    return routing.Route(row["minutes"], traffic=bool(row["traffic"]), estimated=False), age
def drive_cached(d, member_id, practice_id, origin, dest, now):
    """Reuse a live result for 15 minutes. A failed refresh keeps the last real one. Coordinates are never written."""
    place = drive_place_key(dest[0], dest[1])
    row = _drive_row(d, member_id, practice_id)
    same = row and not row["estimated"] and (row["place"] or "") == place
    if same:
        age = _cache_age(row["fetched_at"], now)
        if age is not None:
            return routing.Route(row["minutes"], traffic=bool(row["traffic"]), estimated=False), age
    result = drive_service.drive(origin, dest, now)
    if not result.estimated:
        stamp = as_pt(now).replace(microsecond=0).isoformat()
        d.execute("""INSERT INTO drive_cache(member_id, practice_id, minutes, traffic, estimated, fetched_at, place)
            VALUES(?,?,?,?,0,?,?)
            ON CONFLICT(member_id, practice_id) DO UPDATE SET
              minutes=excluded.minutes, traffic=excluded.traffic, estimated=0, fetched_at=excluded.fetched_at, place=excluded.place""",
                  (member_id, practice_id, result.minutes, 1 if result.traffic else 0, stamp, place))
        d.commit()
        return result, dt.timedelta(0)
    if same:
        kept = _fetched_age(row["fetched_at"], now)
        if kept is not None:
            return routing.Route(row["minutes"], traffic=bool(row["traffic"]), estimated=False), kept
    return result, None
def drive_target(d, kind, eid):
    """Destination coordinates and the Pacific arrival time for one event. None when it has no pin."""
    if kind == "practice":
        p = d.execute("SELECT * FROM practices WHERE id=?", (eid,)).fetchone()
        if not p: return None
        p = ensure_map_coords(d, p)
        if p["lat"] is None or p["lng"] is None: return None
        if practice_is_month(p):
            arrive = None
        else:
            day = dt.date.fromisoformat(str(p["date"])[:10])
            hour, minute = _hhmm(p["start"], "19:00")
            arrive = _aware_on(day, hour, minute)
        return {"dest": (p["lat"], p["lng"]), "arrive": arrive, "key": "practice:%d" % p["id"]}
    if kind == "social":
        p = d.execute("SELECT * FROM practices WHERE id=?", (eid,)).fetchone()
        if not p: return None
        p = ensure_map_coords(d, p)
        if p["social_lat"] is None or p["social_lng"] is None: return None
        day = dt.date.fromisoformat(str(p["date"])[:10])
        clock = p["social_time"] or p["end"] or "20:30"
        hour, minute = _hhmm(clock, "20:30")
        return {"dest": (p["social_lat"], p["social_lng"]), "arrive": _aware_on(day, hour, minute), "key": "social:%d" % p["id"]}
    if kind == "lineup":
        row = lineup_event_row(d, eid)
        if not row or not lineup_seen(row, me()): return None
        if "lat" not in row.keys() or row["lat"] is None or row["lng"] is None: return None
        precision = row["date_precision"] if "date_precision" in row.keys() and row["date_precision"] else "exact"
        arrive = None
        if precision != "month":
            start, _end = event_window(row)
            arrive = start.replace(tzinfo=PT)
        return {"dest": (row["lat"], row["lng"]), "arrive": arrive, "key": "lineup:%d" % row["id"]}
    return None
def drive_line_public(origin, points, congestion=None):
    """Road points for the map, without echoing the device coordinate back.
    Congestion stays aligned with the segments that remain, or is dropped."""
    if not points: return [], None
    try:
        olat, olng = float(origin[0]), float(origin[1])
    except (TypeError, ValueError):
        return [], None
    cut = 0
    while cut < len(points):
        try:
            lat, lng = float(points[cut][0]), float(points[cut][1])
        except (TypeError, ValueError, IndexError):
            return [], None
        if abs(lat - olat) < 1e-4 and abs(lng - olng) < 1e-4: cut += 1
        else: break
    kept = []
    for pair in points[cut:]:
        try: kept.append([round(float(pair[0]), 5), round(float(pair[1]), 5)])
        except (TypeError, ValueError, IndexError): return [], None
    levels = None
    if congestion is not None and len(points) >= 2 and len(congestion) == len(points) - 1 and cut <= len(congestion):
        levels = list(congestion[cut:])
        if len(kept) < 2 or len(levels) != len(kept) - 1: levels = None
    return kept, levels
def drive_head(result):
    if result.estimated:
        return "%d min est." % result.minutes
    if result.traffic:
        return "%d min with traffic" % result.minutes
    return "%d min" % result.minutes
def leave_by_label(result, arrive, now):
    """'Leave by 6:24' when a real traffic departure is still ahead. No meridiem."""
    if not result or result.estimated or not result.traffic or arrive is None:
        return ""
    leave = arrive - dt.timedelta(minutes=int(result.minutes))
    if leave <= now:
        return ""
    wall = wall_pt(leave)
    return "Leave by %d:%02d" % ((wall.hour - 1) % 12 + 1, wall.minute)
def traffic_tone(points, levels):
    """By distance along the route: 12.5%+ jammed (heavy/severe) or over 66% slow+jammed → 'jam', else 25%+ slow (moderate) → 'slow', else ''.
    None when there is no congestion to go on."""
    if not points or not levels or len(levels) != len(points) - 1: return None
    total = slow = jam = 0.0
    for i, level in enumerate(levels):
        km = routing.haversine_km(points[i], points[i + 1])
        total += km
        if level == "moderate": slow += km
        elif level in ("heavy", "severe"): jam += km
    if total <= 0: return None
    if jam / total >= 0.125 or (slow + jam) / total > 0.66: return "jam"
    return "slow" if slow / total >= 0.25 else ""
def traffic_note(result, tone):
    """Second line on the drive card; matches the chip and card color."""
    if not result or result.estimated:
        return "Estimate · no live traffic"
    if tone == "jam": return "Heavy traffic"
    if tone == "slow": return "Some traffic"
    if tone == "": return "Light traffic"
    return "With live traffic" if result.traffic else "No traffic data"
def drive_phrase(result, arrive, now):
    """Overlay text is the drive duration. The departure clock is the status chip."""
    return drive_head(result)
def live_tag(result, age):
    """' · Live' while the traffic result is fresh (under 15 min old). Nothing for estimates or older results."""
    if not result or result.estimated or not result.traffic or age is None or age >= routing.CACHE_FOR: return ""
    return " · Live"
def _updated_phrase(age):
    if age is None: return ""
    mins = int(age.total_seconds() // 60)
    if mins <= 0: return " · updated just now"
    if mins == 1: return " · updated 1 min ago"
    return " · updated %d min ago" % mins
def save_coach_note(d, pid, text):
    text = " ".join((text or "").split())[:280]
    old = d.execute("SELECT coach_note FROM practices WHERE id=?", (pid,)).fetchone()
    if not text:
        d.execute("UPDATE practices SET coach_note='', coach_note_by='', coach_note_at='' WHERE id=?", (pid,))
    elif not old or (old["coach_note"] or "") != text:
        who = (display_first(me()) + " " + (me()["last"] or "")).strip()
        d.execute("UPDATE practices SET coach_note=?, coach_note_by=?, coach_note_at=? WHERE id=?", (text, who, stamp_pt("minutes"), pid))
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
def practice_days(d):
    return [r["date"] for r in d.execute("SELECT DISTINCT date FROM practices WHERE cancelled=0 AND COALESCE(date_precision,'exact')!='month' ORDER BY date").fetchall()]
def schedule_days(d):
    """Practice days plus published Lineup days, so Schedule can open either."""
    days = set(practice_days(d))
    for start, end, precision in d.execute("SELECT date, end_date, COALESCE(date_precision,'exact') FROM lineup_events WHERE status='published'"):
        if precision == "month": continue
        try: a = dt.date.fromisoformat(str(start)[:10])
        except ValueError: continue
        try: b = dt.date.fromisoformat(str(end or start)[:10])
        except ValueError: b = a
        if b < a: b = a
        if (b - a).days > 21: b = a + dt.timedelta(days=21)
        cur = a
        while cur <= b:
            days.add(cur.isoformat())
            cur += dt.timedelta(days=1)
    return sorted(days)
def admin_day_events(d, date):
    """Practices and published Lineup events that fall on this calendar day, earliest first."""
    events = []
    practices = d.execute("SELECT * FROM practices WHERE date=? AND cancelled=0 AND COALESCE(date_precision,'exact')!='month' ORDER BY start, id", (date,)).fetchall()
    for p in practices:
        kind = (p["activity_type"] or "practice") if "activity_type" in p.keys() else "practice"
        if kind not in sports.ACTIVITY_IDS: kind = "practice"
        start = p["start"] or "19:00"
        end = p["end"] or "20:30"
        events.append({"key": "p-%d" % p["id"], "kind": "practice", "id": p["id"], "title": practice_title(p),
            "start": start, "when": fmt_span(start, end), "pill": fmt_clock(start),
            "type_label": sports.ACTIVITY_NAME.get(kind, "Practice"), "place": p["location"] or "",
            "map_href": lineup_map_href("", p["location"] or ""),
            "who": "", "tone": components.event_tone(kind, False, components.row_color(p)),
            "detail": "/practices/%d" % p["id"]})
    for e in d.execute("""SELECT e.*, c.chip AS cat_chip, h.first AS host_first, h.last AS host_last, h.preferred_first AS host_preferred
        FROM lineup_events e LEFT JOIN lineup_categories c ON c.id=e.category_id
        LEFT JOIN members h ON h.id=e.host_id
        WHERE e.status='published' AND COALESCE(e.date_precision,'exact')!='month' AND e.date<=? AND COALESCE(NULLIF(e.end_date,''), e.date)>=?""", (date, date)):
        start = (e["start_time"] or "09:00")[:5]
        when = lineup_when_label(e)
        who = ""
        events.append({"key": "l-%d" % e["id"], "kind": "lineup", "id": e["id"], "title": e["title"],
            "start": start, "when": when, "pill": fmt_clock(start), "type_label": e["cat_chip"] or "Event",
            "place": lineup_where(e["city"] or "", e["venue"] or ""),
            "map_href": lineup_map_href(e["city"] or "", e["venue"] or ""), "who": who, "tone": "lavender",
            "detail": "/lineup/%d" % e["id"]})
    events.sort(key=lambda ev: (ev["start"], 0 if ev["kind"] == "practice" else 1, ev["id"]))
    return events
def admin_people(d, date, event, q):
    """RSVP rows for one event. Check-in stays by calendar day, the way the list already works."""
    q = q or ""
    if event and event["kind"] == "lineup":
        rows = d.execute("""SELECT m.*, c.id AS cid, c.visit AS cvisit,
          CASE rv.state WHEN 'going' THEN 1 WHEN 'notgoing' THEN 0 ELSE NULL END AS going,
          (SELECT COUNT(*) FROM checkins WHERE member_id=m.id) AS visits,
          (SELECT status FROM verify_requests WHERE member_id=m.id ORDER BY id DESC LIMIT 1) AS vr_status,
          (SELECT note FROM verify_requests WHERE member_id=m.id ORDER BY id DESC LIMIT 1) AS vr_note
          FROM members m LEFT JOIN checkins c ON c.member_id=m.id AND c.practice_date=?
          LEFT JOIN lineup_rsvps rv ON rv.member_id=m.id AND rv.event_id=?
          WHERE COALESCE(m.role,'')!='system' AND (?='' OR m.first||' '||COALESCE(m.preferred_first,'')||' '||m.last||' '||m.email LIKE '%'||?||'%')""",
          (date, event["id"], q, q)).fetchall()
    else:
        pid = event["id"] if event else -1
        rows = d.execute("""SELECT m.*, c.id AS cid, c.visit AS cvisit, rv.going AS going,
          (SELECT COUNT(*) FROM checkins WHERE member_id=m.id) AS visits,
          (SELECT status FROM verify_requests WHERE member_id=m.id ORDER BY id DESC LIMIT 1) AS vr_status,
          (SELECT note FROM verify_requests WHERE member_id=m.id ORDER BY id DESC LIMIT 1) AS vr_note
          FROM members m LEFT JOIN checkins c ON c.member_id=m.id AND c.practice_date=?
          LEFT JOIN rsvps rv ON rv.member_id=m.id AND rv.practice_id=?
          WHERE COALESCE(m.role,'')!='system' AND (?='' OR m.first||' '||COALESCE(m.preferred_first,'')||' '||m.last||' '||m.email LIKE '%'||?||'%')""",
          (date, pid, q, q)).fetchall()
    def by_name(r): return (display_first(r).casefold(), (r["last"] or "").casefold(), r["id"])
    going = sorted((r for r in rows if r["going"] == 1), key=by_name)
    not_going = sorted((r for r in rows if r["going"] == 0), key=by_name)
    rest = sorted((r for r in rows if r["going"] is None), key=by_name)
    checked = sorted((r for r in rows if r["cid"]), key=by_name)
    return going, not_going, rest, checked
def default_checkin_date(days, today=None):
    """Today's practice if there is one, otherwise the next one, otherwise the most recent."""
    today = (today or today_pt()).isoformat()
    if today in days: return today
    for day in days:
        if day > today: return day
    return days[-1] if days else today
def admin_href(date, ev="", filt="going", q=""):
    """Schedule URL that keeps the selected date and event."""
    parts = [("date", date)]
    if ev: parts.append(("ev", ev))
    if filt and filt != "going": parts.append(("filt", filt))
    if q: parts.append(("q", q))
    return "/admin?" + urllib.parse.urlencode(parts)
def admin_step(d, days, date, events, selected_key, step):
    """Move to the next or previous event, then to the neighboring date.
    Forward lands on the first event of a new date. Back lands on the last."""
    keys = [e["key"] for e in events]
    if keys and selected_key in keys:
        idx = keys.index(selected_key)
        if step > 0 and idx < len(keys) - 1:
            return date, keys[idx + 1]
        if step < 0 and idx > 0:
            return date, keys[idx - 1]
    nxt = neighbor_practice(days, date, step)
    if not nxt:
        return None
    nxt_events = admin_day_events(d, nxt)
    if not nxt_events:
        return nxt, ""
    return nxt, nxt_events[0 if step > 0 else -1]["key"]
def admin_catalog(d, days):
    """Short event lists for the date picker, keyed by day."""
    out = {}
    for day in days or []:
        out[day] = [{"key": e["key"], "title": e["title"], "when": e["when"]} for e in admin_day_events(d, day)]
    return out
def neighbor_practice(days, date, step):
    if date in days:
        i = days.index(date) + step
        return days[i] if 0 <= i < len(days) else None
    earlier = [x for x in days if x < date]
    later = [x for x in days if x > date]
    if step < 0: return earlier[-1] if earlier else None
    return later[0] if later else None
def checkin_month(date_iso, days, today=None):
    """Sunday-first month grid. Cells are None (leading blank) or day dicts."""
    try: cur = dt.date.fromisoformat(date_iso)
    except ValueError: cur = today_pt()
    today = today or today_pt().isoformat()
    first = cur.replace(day=1)
    nxt = dt.date(first.year + 1, 1, 1) if first.month == 12 else dt.date(first.year, first.month + 1, 1)
    have = set(days or [])
    cells, day = [None] * ((first.weekday() + 1) % 7), first
    while day < nxt:
        iso = day.isoformat()
        cells.append({"iso": iso, "day": day.day, "has": iso in have, "on": iso == date_iso, "today": iso == today, "past": iso < today})
        day += dt.timedelta(days=1)
    return {"label": _MONTHS[first.month - 1] + " " + str(first.year), "ym": "%04d-%02d" % (first.year, first.month), "cells": cells}
def add_coaching(d, mid, source):
    d.execute("""INSERT INTO coaching_list(member_id, source, at) VALUES(?,?,?)
        ON CONFLICT(member_id) DO UPDATE SET source=excluded.source, at=excluded.at""", (mid, source, stamp_pt("minutes")))
def add_referee(d, mid, source="manual"):
    d.execute("""INSERT INTO referee_list(member_id, source, at) VALUES(?,?,?)
        ON CONFLICT(member_id) DO UPDATE SET source=excluded.source, at=excluded.at""", (mid, source, stamp_pt("minutes")))
def drop_usawp_coaching(d, mid):
    d.execute("DELETE FROM coaching_list WHERE member_id=? AND source='usawp'", (mid,))
def apply_membership_type(d, mid, membership_type, update_list):
    """Store the USAWP membership type. Change the coaching list only when update_list is set."""
    text = str(membership_type or "").strip()[:120]
    if not text: return
    d.execute("UPDATE members SET membership_type=? WHERE id=?", (text, mid))
    if not update_list: return
    if is_coach_membership(text): add_coaching(d, mid, "usawp")
    else: drop_usawp_coaching(d, mid)
def coach_candidates(d):
    """Assignable to a practice: the coaching list. Active coach access is separate."""
    return d.execute("""SELECT m.id, m.first, m.last, m.preferred_first, m.role, m.is_admin, m.membership_type, m.usawp_status, m.usawp_valid_until
        FROM members m
        WHERE COALESCE(m.role,'')!='system'
          AND m.id IN (SELECT member_id FROM coaching_list)
        ORDER BY lower(CASE WHEN trim(COALESCE(m.preferred_first,''))!='' THEN m.preferred_first ELSE m.first END), lower(m.last), m.id""").fetchall()
def row_lead(r):
    try: return 1 if int(r["is_lead"] or 0) else 0
    except (KeyError, IndexError, TypeError, ValueError): return 0
def coach_labels(rows):
    """First names for the schedule. The lead coach is first, then A–Z. A shared first name keeps the last initial."""
    rows = sorted(rows, key=lambda r: (0 if row_lead(r) else 1, display_first(r).casefold(), (r["last"] or "").casefold(), r["id"]))
    folded = [display_first(r).casefold() for r in rows]
    out = []
    for r, fold in zip(rows, folded):
        name = display_first(r)
        if folded.count(fold) > 1 and r["last"]: name = "%s %s." % (name, r["last"][:1])
        if row_lead(r): name += " (head coach)"
        out.append(name)
    return out
def practice_coach_rows(d, pids):
    out = {pid: [] for pid in pids}
    if not pids: return out
    marks = ",".join("?" * len(pids))
    for r in d.execute("""SELECT pc.practice_id AS pid, pc.is_lead, pc.focus, pc.plan_note, m.id, m.first, m.last, m.preferred_first, m.email,
        m.membership_type, m.usawp_status, m.usawp_valid_until, m.trial_acknowledged_at
        FROM practice_coaches pc JOIN members m ON m.id=pc.member_id
        WHERE pc.practice_id IN (%s) AND COALESCE(m.role,'')!='system'
          AND m.id IN (SELECT member_id FROM coaching_list)""" % marks, tuple(pids)):
        out[r["pid"]].append(r)
    return out
def clean_focus(text):
    return " ".join((text or "").split())[:160]
def clean_plan(text):
    return (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()[:2000]
def focus_map_from_form():
    out = {}
    for key in request.form:
        if not str(key).startswith("focus-"): continue
        try: out[int(str(key).split("-", 1)[1])] = clean_focus(request.form.get(key))
        except ValueError: continue
    return out
def save_coaching_plan(d, pid, text):
    d.execute("UPDATE practices SET coaching_plan=? WHERE id=?", (clean_plan(text), pid))
def save_practice_coaches(d, pid, raw, lead=None, focuses=None):
    """Replace the assigned coaches. Ids outside the coach list are ignored.
    When focuses is omitted, a coach who stays keeps their lead flag and focus group."""
    allowed = {r["id"] for r in coach_candidates(d)}
    chosen = []
    for x in raw or []:
        try: i = int(x)
        except (TypeError, ValueError): continue
        if i in allowed and i not in chosen: chosen.append(i)
    prev = {}
    for r in d.execute("SELECT member_id, is_lead, focus, plan_note FROM practice_coaches WHERE practice_id=?", (pid,)):
        prev[r["member_id"]] = (1 if r["is_lead"] else 0, r["focus"] or "", r["plan_note"] or "")
    explicit = focuses is not None
    lead_id = None
    if explicit and lead:
        try: lead_id = int(lead)
        except (TypeError, ValueError): lead_id = None
        if lead_id not in chosen: lead_id = None
    d.execute("DELETE FROM practice_coaches WHERE practice_id=?", (pid,))
    rows = []
    for i in chosen:
        if explicit:
            old = prev.get(i, (0, "", ""))
            flag, text, note = (1 if i == lead_id else 0), clean_focus((focuses or {}).get(i, "")), old[2]
        else:
            flag, text, note = prev.get(i, (0, "", ""))
        rows.append((pid, i, flag, text, note))
    if rows:
        d.executemany("INSERT INTO practice_coaches(practice_id, member_id, is_lead, focus, plan_note) VALUES(?,?,?,?,?)", rows)
def save_assigned_plan(d, pid, lead, focuses):
    """Update the lead and focus groups without changing who is assigned."""
    ids = [r["member_id"] for r in d.execute("SELECT member_id FROM practice_coaches WHERE practice_id=?", (pid,))]
    try: lead_id = int(lead) if lead else None
    except (TypeError, ValueError): lead_id = None
    if lead_id not in ids: lead_id = None
    for i in ids:
        d.execute("UPDATE practice_coaches SET is_lead=?, focus=? WHERE practice_id=? AND member_id=?",
                  (1 if i == lead_id else 0, clean_focus((focuses or {}).get(i, "")), pid, i))
def hide_coaching_plan(p):
    """Members do not receive the coaches-only plan, even as an empty field on the row."""
    if not p or can_host_practice(): return p
    data = dict(p)
    data["coaching_plan"] = ""
    return data
SHOW_MANAGE_QUICK = False  # Practice / Event / Bulletin tiles on Manage. The header + button still creates events.
SHOW_HOME_SPORT_CHIPS = False  # Home and Schedule share this row. Set True to show All / sport chips again.
def sport_filter_names():
    """Sport chips only when the org runs more than one active sport and the Home row is enabled."""
    if not SHOW_HOME_SPORT_CHIPS:
        return []
    try:
        rows = [row["name"] for row in sportspay.sports(db()) if row["active"] and not row["archived"]]
    except Exception:
        return []
    return rows if len(rows) > 1 else []
def sport_card_status(practice, mine):
    """Going, or whether this person can register, pay, or still needs verification."""
    try:
        return sportspay.card_status(db(), me(), practice, mine, today_pt().isoformat())
    except Exception:
        return ""
app.jinja_env.globals.update(fmt_t=fmt_t, fmt_d=fmt_d, fmt_card_date=fmt_card_date, practice_title=practice_title, practice_sports_line=practice_sports_line, practice_going_line=practice_going_line, practice_is_month=practice_is_month, practice_when=practice_when, practice_chip=practice_chip, practice_live_chip=practice_live_chip, practice_tile=practice_tile, sports_editor=sports_editor, fmt_clock=fmt_clock, fmt_span=fmt_span, fmt_stamp=fmt_stamp, weekday_abbr=weekday_abbr, month_abbr=month_abbr, month_label=month_label, day_num=day_num, short_place=short_place, social_line=social_line, social_home=social_home, SOCIAL_KINDS=SOCIAL_KINDS, PRACTICE_SOCIAL_KINDS=PRACTICE_SOCIAL_KINDS, SPORTS=sports, lineup_type_groups=lineupfeed.type_groups, LINEUP_FILTER_GROUPS=lineupfeed.FILTER_GROUPS, LINEUP_TYPE_MENU=lineupfeed.TYPE_MENU, EVENT_TYPE_LABELS=lineupfeed.EVENT_TYPE_LABELS, MEMBER_TYPE_LABELS=lineupfeed.MEMBER_TYPE_LABELS, sport_filter_names=sport_filter_names, sport_card_status=sport_card_status, level_catalog=level_catalog)
def practice_people(rows):
    return sorted(rows, key=lambda r: (display_first(r).casefold(), (r["last"] or "").casefold(), r["id"]))
def redirect_practice(pid, action):
    ref = request.referrer or ""
    if action in ("social_join", "social_leave") and ref.startswith(request.host_url):
        # Stay on the view you joined from (Schedule list stays Schedule list).
        u = urllib.parse.urlparse(ref)
        path = u.path + (("?" + u.query) if u.query else "")
        if safe_return_path(u.path): return redirect(path)
    if action in ("going", "notgoing", "clear", "social_join", "social_leave") and "/home" in ref: return redirect("/home")
    if action == "delete" or not pid: return redirect("/practices")
    if request.form.get("back") == "home": return redirect("/practices")
    if request.form.get("back") == "page": return redirect("/practices/%s" % pid)
    if (request.form.get("back") or "").startswith("/availability"): return redirect("/availability/fit")
    return redirect("/practices#p%s" % pid)
def rsvp_seq_fresh(key):
    """True when this RSVP is the newest tap for that practice or event.
    A missing sequence still applies, so older clients and tests keep working."""
    raw = request.form.get("rsvp_seq")
    if raw is None or raw == "": return True
    try: seq = int(raw)
    except (TypeError, ValueError): return True
    book = session.get("rsvp_seq") or {}
    # Taps are ordered within one page view. A page drawn from cache (or another tab) starts its count again,
    # so the count only rejects an older tap from the same page view; a new view always wins.
    page_id = (request.form.get("rsvp_page") or "")[:24]
    prev = book.get(key)
    if isinstance(prev, dict):
        if page_id and prev.get("p") == page_id and seq <= int(prev.get("s") or 0): return False
    elif not page_id and seq <= int(prev or 0): return False
    book[key] = {"p": page_id, "s": seq} if page_id else seq
    session["rsvp_seq"] = book
    session.modified = True
    return True
def handle_practice_post(d):
    """RSVP and admin actions for a practice. Returns the redirect."""
    a = request.form.get("action"); pid = request.form.get("pid", type=int)
    if pid and not d.execute("SELECT 1 FROM practices WHERE id=?", (pid,)).fetchone() and a != "add": abort(404)
    if a in ("going", "notgoing", "clear", "social_join", "social_leave") and pid and not rsvp_seq_fresh(("ps%d" % pid) if a in ("social_join", "social_leave") else ("p%d" % pid)):
        return redirect_practice(pid, a)
    new_id = None
    if a in ("going", "notgoing", "clear"):
        if a == "going" and pid and signup_needs(d, me(), pid):
            return redirect("/practices/%d/signup" % pid)
        if a == "going" and sportspay.require_rsvp(d):
            practice = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
            choice = sportspay.decide(d, me(), practice, today_pt().isoformat())
            if not choice["allow"]:
                session["pay_practice"] = pid
                return redirect("/practices/%d/participate" % pid)
        was_going = False
        if a == "going":
            prev = d.execute("SELECT going FROM rsvps WHERE practice_id=? AND member_id=?", (pid, me()["id"])).fetchone()
            was_going = bool(prev and prev["going"] == 1)
        if a in ("clear", "notgoing"): _cancel_rides_when_not_going(d, pid, me()["id"])
        if a == "clear": d.execute("DELETE FROM rsvps WHERE practice_id=? AND member_id=?", (pid, me()["id"]))
        else: d.execute("INSERT INTO rsvps(practice_id,member_id,going) VALUES(?,?,?) ON CONFLICT DO UPDATE SET going=excluded.going, at=CURRENT_TIMESTAMP", (pid, me()["id"], int(a == "going")))
        if a == "going":
            join_practice_chat(d, pid, me()["id"])
            flows2.auto_offer(d, pid, me())
        if a == "going" and not was_going:
            practice = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
            if practice:
                try:
                    send_practice_signup(d, practice, d.execute("SELECT * FROM members WHERE id=?", (me()["id"],)).fetchone())
                except Exception:
                    app.logger.exception("signup confirmation failed")
    elif a in ("social_join", "social_leave") and pid:
        table = "social2_joins" if request.form.get("slot") == "2" else "social_joins"
        if a == "social_leave": d.execute("DELETE FROM %s WHERE practice_id=? AND member_id=?" % table, (pid, me()["id"]))
        else: d.execute("INSERT OR IGNORE INTO %s(practice_id, member_id) VALUES(?,?)" % table, (pid, me()["id"]))
    elif a == "social" and pid:
        if not can_host_practice(): abort(403)
        if not save_social(d, pid, request.form): flash("Add a place for the social.")
    elif a == "message" and pid:
        if not can_host_practice(): abort(403)
        save_coach_note(d, pid, request.form.get("message"))
    elif a == "coaches" and pid:
        # Figma 63 · 4 Edit coaches: coach or admin. Pick coaches, then the head coach; optionally every practice in the series from this one on.
        if not can_host_practice(): abort(403)
        targets = [pid]
        if request.form.get("series_all") == "1":
            cur = d.execute("SELECT series_id, date FROM practices WHERE id=?", (pid,)).fetchone()
            if cur and cur["series_id"]:
                targets = [r["id"] for r in d.execute("SELECT id FROM practices WHERE series_id=? AND date>=? AND COALESCE(cancelled,0)=0", (cur["series_id"], cur["date"]))]
        for tid in targets:
            focuses = {r["member_id"]: r["focus"] or "" for r in d.execute("SELECT member_id, focus FROM practice_coaches WHERE practice_id=?", (tid,))}
            save_practice_coaches(d, tid, request.form.getlist("coach"), lead=request.form.get("lead"), focuses=focuses)
        if len(targets) > 1: flash("Coaches saved for %d practices" % len(targets), "toast")
    elif a == "ask_admin" and pid:
        # Figma 63 · 11 coach ⋯ › Ask an admin: a request to the admins with this practice attached.
        if not can_host_practice(): abort(403)
        body = " ".join((request.form.get("message") or "").split())[:2000]
        if not body: flash("Say what should change."); return redirect("/practices/%d" % pid)
        p_ = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
        now = dt.datetime.now(dt.timezone.utc).isoformat()
        rid = d.execute("""INSERT INTO club_requests(member_id, audience, topic, subject, practice_id, sport, status, created_at, updated_at, last_side, staff_replied)
            VALUES(?, 'board', 'other', ?, ?, '', 'open', ?, ?, 'member', 0)""", (me()["id"], ("Change: %s %s" % (practice_title(p_), fmt_d(p_["date"])))[:80], pid, now, now)).lastrowid
        d.execute("INSERT INTO messages(member_id, body, channel) VALUES(?,?,?)", (me()["id"], body, "req:%d" % rid))
        d.commit(); _nudge_staff(d, rid, "Change request: %s" % practice_title(p_))
        flash("Sent to the admins", "toast")
    elif a == "plan" and pid:
        if not can_host_practice(): abort(403)
        if "lead" in request.form or any(str(k).startswith("focus-") for k in request.form):
            save_assigned_plan(d, pid, request.form.get("lead"), focus_map_from_form())
        save_coaching_plan(d, pid, request.form.get("coaching_plan"))
        if request.form.get("to_coaches") == "1" and (request.form.get("coaching_plan") or "").strip():
            p_ = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
            try:
                import clubadmin
                prog = clubadmin.program_for_label(d, p_["sport"] or "Water Polo")
            except Exception:
                prog = None
            if prog:
                d.execute("INSERT INTO messages(member_id, body, channel) VALUES(?,?,?)", (me()["id"],
                          "Plan for %s %s: %s" % (practice_title(p_), fmt_d(p_["date"]), clean_plan(request.form.get("coaching_plan"))[:1500]), coach_channel(d, prog["slug"])))
                flash("Plan saved · copied to the coaches chat", "toast")
    elif a == "coach_plan" and pid:
        if not can_host_practice(): abort(403)
        cid = request.form.get("coach_id", type=int)
        if not is_club_admin() and cid != me()["id"]: abort(403)
        if not cid or not d.execute("SELECT 1 FROM practice_coaches WHERE practice_id=? AND member_id=?", (pid, cid)).fetchone():
            abort(404)
        focus = clean_focus(request.form.get("focus"))
        note = clean_plan(request.form.get("plan_note"))[:1000]
        if request.form.get("head_coach") == "1":
            d.execute("UPDATE practice_coaches SET is_lead=0 WHERE practice_id=?", (pid,))
            d.execute("UPDATE practice_coaches SET is_lead=1, focus=?, plan_note=? WHERE practice_id=? AND member_id=?", (focus, note, pid, cid))
        else:
            d.execute("UPDATE practice_coaches SET is_lead=0, focus=?, plan_note=? WHERE practice_id=? AND member_id=?", (focus, note, pid, cid))
    elif a == "note" and pid:
        if not can_host_practice(): abort(403)
        old_note = d.execute("SELECT note FROM practices WHERE id=?", (pid,)).fetchone()
        note = request.form.get("note")
        d.execute("UPDATE practices SET note=? WHERE id=?", (note, pid))
        if old_note and (old_note["note"] or "") != (note or ""):
            flag_practice(d, pid, "change", me()["id"])
    elif a == "image" and pid:
        if not can_host_practice(): abort(403)
        try:
            if not apply_practice_image(d, pid): flash("Choose a picture.")
        except ValueError as e:
            flash(str(e))
    elif not is_club_admin(): abort(403)
    elif a == "when" and pid:
        # Figma Q · When & where sheet: just date, time and venue for this practice.
        old = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
        date = parse_date(request.form.get("date") or "")
        start, end = (request.form.get("start") or old["start"])[:5], (request.form.get("end") or old["end"])[:5]
        loc = " ".join((request.form.get("location") or old["location"] or "").split())[:120]
        if not date: flash("Enter the practice date.")
        else:
            try:
                moved = loc != (old["location"] or "")
                d.execute("UPDATE practices SET date=?, start=?, end=?, location=?" + (", lat=NULL, lng=NULL" if moved else "") + (", series_detached=1" if old["series_id"] else "") + " WHERE id=?",
                          (date.isoformat(), start, end, loc, pid))
                if (old["date"], old["start"], old["end"], old["location"]) != (date.isoformat(), start, end, loc): flag_practice(d, pid, "change", me()["id"])
            except sqlite3.IntegrityError:
                d.rollback(); flash("A practice already exists at that place on that date.")
    elif a in ("levels", "divisions") and pid:
        # Practice page sheets: skill levels and division, one at a time; the rest of the session details stay.
        old = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
        if a == "levels":
            try:
                import clubadmin
                extra = clubadmin.level_slugs(d, old["sport"] or "Water Polo", include_archived=True)
            except Exception:
                extra = []
            d.execute("UPDATE practices SET skill_levels=? WHERE id=?", (sports.pack_levels(request.form.getlist("level"), extra), pid))
        else:
            divs, custom = sports.pack_divisions(request.form.getlist("division"), request.form.get("division_custom"))
            d.execute("UPDATE practices SET divisions=?, division_custom=? WHERE id=?", (divs, custom, pid))
        if old["series_id"]: d.execute("UPDATE practices SET series_detached=1 WHERE id=?", (pid,))
    elif a == "add":
        if request.form.get("repeat"):
            try: save_series(d)
            except ValueError as e: flash(str(e))
            except sqlite3.IntegrityError: flash("A practice already exists at that place on that date.")
        else:
            try:
                sp = _sports_form()
                d.execute("""INSERT INTO practices(date,start,end,location,note,activity_type,sport,title,skill_levels,divisions,division_custom,opponent,home_away,gameplay_notes,segments,comp_format)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (request.form["date"], request.form.get("start") or "19:00", request.form.get("end") or "20:30", request.form.get("location") or "TBD", request.form.get("note"), *sports.sports_tuple(sp)))
                clear_schedule_gap(d, request.form["date"], request.form.get("location") or "TBD")
            except sqlite3.IntegrityError: flash("A practice already exists at that place on that date.")
    elif a == "edit" and pid:
        old = d.execute("SELECT date, start, end, location, note, series_id FROM practices WHERE id=?", (pid,)).fetchone()
        raw_date = request.form.get("date")
        date = old["date"] if raw_date is None else (parse_date(raw_date).isoformat() if parse_date(raw_date) else "")
        scope = request.form.get("series_scope") or "once"
        if old and old["series_id"] and scope in ("following", "all"): date = old["date"]
        opened_past = bool(old and old["series_id"] and scope in ("following", "all") and dt.date.fromisoformat(old["date"]) < today_pt())
        start, end, loc, note = request.form.get("start") or old["start"], request.form.get("end") or old["end"], request.form.get("location") or old["location"], request.form.get("note")
        if note is None: note = old["note"]
        if "social_kind" in request.form and clean_social(request.form)[0] and not clean_social(request.form)[1]:
            flash("Add a place for the social.")
            return redirect("/practices/%s?edit=1" % pid if request.form.get("back") == "page" else "/practices#p%s" % pid)
        if not date: flash("Enter the practice date.")
        elif opened_past:
            try:
                sp = _sports_form() if "activity_type" in request.form else None
                if scope == "all":
                    apply_series_all(d, old["series_id"], start, end, loc, request.form.getlist("coach"), request.form.get("lead"), sp)
                else:
                    apply_series_following(d, old["series_id"], old["date"], start, end, loc, request.form.getlist("coach"), request.form.get("lead"), sp)
            except sqlite3.IntegrityError:
                flash("A practice already exists at that place on that date.")
                d.rollback()
                return redirect("/practices/%s?edit=1" % pid if request.form.get("back") == "page" else "/practices#p%s" % pid)
        else:
            try:
                moved = (loc or "") != (old["location"] or "")
                d.execute("UPDATE practices SET date=?, start=?, end=?, location=?, note=?" + (", lat=NULL, lng=NULL" if moved else "") + " WHERE id=?", (date, start, end, loc, note, pid))
                if request.form.get("plan_fields"):
                    save_practice_coaches(d, pid, request.form.getlist("coach"), lead=request.form.get("lead"), focuses=focus_map_from_form())
                    save_coaching_plan(d, pid, request.form.get("coaching_plan"))
                else:
                    save_practice_coaches(d, pid, request.form.getlist("coach"))
                if "social_kind" in request.form: save_social(d, pid, request.form)
                if "message" in request.form: save_coach_note(d, pid, request.form.get("message"))
                try: apply_practice_image(d, pid)
                except ValueError as e: flash(str(e))
                sp = _sports_form() if "activity_type" in request.form else None
                if sp:
                    d.execute("""UPDATE practices SET activity_type=?, sport=?, title=?, skill_levels=?, divisions=?, division_custom=?,
                        opponent=?, home_away=?, gameplay_notes=?, segments=?, comp_format=? WHERE id=?""", (*sports.sports_tuple(sp), pid))
                if old and (old["date"], old["start"], old["end"], old["location"], old["note"] or "") != (date, start, end, loc, note or ""):
                    flag_practice(d, pid, "change", me()["id"])
                if old and old["series_id"]:
                    if scope == "following":
                        apply_series_following(d, old["series_id"], old["date"], start, end, loc, request.form.getlist("coach"), request.form.get("lead"), sp)
                    elif scope == "all":
                        apply_series_all(d, old["series_id"], start, end, loc, request.form.getlist("coach"), request.form.get("lead"), sp)
                    else:
                        d.execute("UPDATE practices SET series_detached=1 WHERE id=?", (pid,))
            except sqlite3.IntegrityError:
                flash("A practice already exists at that place on that date.")
                d.rollback()
                return redirect("/practices/%s?edit=1" % pid if request.form.get("back") == "page" else "/practices#p%s" % pid)
    elif a == "assign" and pid:
        save_practice_coaches(d, pid, request.form.getlist("coach"))
    elif a in ("cancel", "restore") and pid:
        was = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
        if a == "cancel" and practice_ended(was):
            flash(PAST_EVENT_MSG, "toast")
        else:
            reason = " ".join((request.form.get("reason") or "").split())[:300]
            scope = request.form.get("series_scope") or "once"
            if a == "cancel" and was and was["series_id"] and scope in ("following", "all"):
                cancel_series_from(d, was["series_id"], was["date"], scope, reason)
            elif a == "cancel":
                d.execute("UPDATE practices SET cancelled=1, cancel_reason=? WHERE id=?", (reason, pid))
                if not was or not was["cancelled"]: flag_practice(d, pid, "cancel", me()["id"])
            else:
                d.execute("UPDATE practices SET cancelled=0, cancel_reason='' WHERE id=?", (pid,))
                d.execute("DELETE FROM sent_notices WHERE kind IN (?,?)", ("email:practice_cancelled:%s" % pid, "push:practice_cancelled:%s" % pid))
                d.execute("DELETE FROM practice_notices WHERE practice_id=? AND kind='cancel'", (pid,))
                if was and was["cancelled"]: flag_practice(d, pid, "change", me()["id"])
    elif a == "duplicate" and pid:
        return redirect("/events/new?lane=schedule&copy=%d" % pid)
    elif a == "skip" and pid:
        prow = d.execute("SELECT series_id, date FROM practices WHERE id=?", (pid,)).fetchone()
        if not prow or not prow["series_id"]: flash("Only a series date can be skipped.")
        else:
            d.execute("INSERT OR IGNORE INTO series_skips(series_id, date) VALUES(?,?)", (prow["series_id"], prow["date"]))
            if practice_has_rsvps(d, pid):
                d.execute("UPDATE practices SET cancelled=1, skipped=1 WHERE id=?", (pid,))
            else:
                delete_practice_row(d, pid); pid = None
    elif a == "unskip" and pid:
        prow = d.execute("SELECT series_id, date, skipped FROM practices WHERE id=?", (pid,)).fetchone()
        if prow and prow["series_id"]:
            d.execute("DELETE FROM series_skips WHERE series_id=? AND date=?", (prow["series_id"], prow["date"]))
            if prow["skipped"]: d.execute("UPDATE practices SET cancelled=0, skipped=0, cancel_reason='' WHERE id=?", (pid,))
    elif a == "delete" and pid:
        prow = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
        if practice_ended(prow):
            flash(PAST_EVENT_MSG, "toast")
        else:
            scope = request.form.get("series_scope") or "once"
            if prow and prow["series_id"] and scope in ("following", "all"):
                delete_series_from(d, prow["series_id"], prow["date"], scope)
            elif prow:
                note_schedule_gap(d, prow["date"], prow["location"])
                if prow["series_id"]:
                    d.execute("INSERT OR IGNORE INTO series_skips(series_id, date) VALUES(?,?)", (prow["series_id"], prow["date"]))
                day = prow["date"]
                delete_practice_row(d, pid)
                drop_orphan_checkins(d, day)
            else:
                delete_practice_row(d, pid)
            pid = None
    if pid and a in ("going", "notgoing", "clear"):
        mark_practice_seen(d, me()["id"], pid)
        publicfeed.sync_trial_hold(d, me()["id"], pid, today_pt())
    if pid and a in ("cancel", "skip"):
        publicfeed.release_practice_holds(d, pid)
    d.commit()
    if a in ("going", "notgoing", "clear", "edit", "add", "cancel", "restore", "assign", "duplicate", "delete", "skip", "unskip"): sync_practice_sheets(d)
    if a == "cancel" and pid:
        p = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
        if p and p["cancelled"] and not practice_ended(p):
            try: notify_practice_cancelled(d, p)
            except Exception as e: app.logger.warning("cancel notify failed: %s", e)
        if p and p["cancelled"]:
            try: weather_close_for_cancelled(d, p, me())
            except Exception as e: app.logger.warning("weather close failed: %s", e)
    return redirect_practice(pid, a)
def practice_copy_prefill(d, src):
    """Fields for the create editor. The date is a week later. Repeats stays off. Nothing is written."""
    data = sports.sports_from_row(src)
    levels = [part for part in (data["skill_levels"] or "").split(",") if part]
    division = ""
    if data["divisions"]:
        division = data["divisions"].split(",")[0]
    coaches = d.execute("SELECT member_id, is_lead, focus FROM practice_coaches WHERE practice_id=?", (src["id"],)).fetchall()
    kinds = social_kinds_of(src["social_kind"] if "social_kind" in src.keys() else "")
    social_kind, social_custom = "", ""
    if kinds:
        if kinds[0] in SOCIAL_KINDS:
            social_kind = kinds[0]
        else:
            social_kind, social_custom = "Other", kinds[0]
    def col(key):
        return src[key] if key in src.keys() and src[key] else ""
    return {
        "id": src["id"],
        "activity": data["activity_type"],
        "sport": data["sport"] or "Water Polo",
        "title": (data["title"] or "").strip(),
        "date": (dt.date.fromisoformat(str(src["date"])[:10]) + dt.timedelta(days=7)).isoformat(),
        "start": str(src["start"] or "19:00")[:5],
        "end": str(src["end"] or "20:30")[:5],
        "location": src["location"] or "",
        "levels": levels,
        "all_levels": bool(levels) and set(level_catalog(data["sport"], data["skill_levels"]) and [row[0] for row in level_catalog(data["sport"], data["skill_levels"])]) <= set(levels),
        "division": division,
        "division_custom": data["division_custom"] or "",
        "coaches": [r["member_id"] for r in coaches],
        "lead": next((r["member_id"] for r in coaches if r["is_lead"]), None),
        "focuses": {r["member_id"]: (r["focus"] or "") for r in coaches},
        "note": col("note"),
        "image": col("image"),
        "image_src": ("/practice-image/%d?v=%s" % (src["id"], src["image"])) if col("image") else "",
        "social_kind": social_kind,
        "social_custom": social_custom,
        "social_place": col("social_place"),
        "social_address": col("social_address"),
        "social_time": str(col("social_time"))[:5],
        "social_note": col("social_note"),
        "coaching_plan": col("coaching_plan"),
    }
def apply_practice_copy_extras(d, ids):
    """Carry the coaches-only plan and the source picture onto events the editor just created."""
    if "coaching_plan" in request.form:
        for one in ids:
            save_coaching_plan(d, one, request.form.get("coaching_plan"))
    raw = (request.form.get("copy_from") or "").strip()
    if not raw.isdigit() or request.form.get("image_clear"): return
    uploaded = request.files.get("image") if request.files else None
    if uploaded and uploaded.filename: return
    src = d.execute("SELECT image FROM practices WHERE id=?", (int(raw),)).fetchone()
    if src and src["image"]:
        for one in ids:
            d.execute("UPDATE practices SET image=? WHERE id=?", (src["image"], one))
def practice_duration(start, end):
    """1H 30M from two clock times."""
    try:
        sh, sm = [int(part) for part in str(start).split(":")[:2]]
        eh, em = [int(part) for part in str(end).split(":")[:2]]
    except (TypeError, ValueError):
        return ""
    mins = (eh * 60 + em) - (sh * 60 + sm)
    if mins <= 0:
        mins += 24 * 60
    hours, minutes = divmod(mins, 60)
    if minutes:
        return "%dH %dM" % (hours, minutes)
    return "%dH" % hours
def day_chip(s):
    """Event card date chip (04.01): Today · Nov 10, Tomorrow · Nov 11, Fri · Nov 13."""
    day = dt.date.fromisoformat(str(s)[:10]); today = today_pt()
    lead = "Today" if day == today else ("Tomorrow" if day == today + dt.timedelta(days=1) else day.strftime("%a"))
    return "%s · %s %d" % (lead, day.strftime("%b"), day.day)
app.jinja_env.globals.update(day_chip=day_chip)
def weekday_name(s):
    return dt.date.fromisoformat(str(s)[:10]).strftime("%A")
def schedule_rows(d, when):
    """Upcoming, past, or both, for the 04.06 schedule list."""
    today = today_pt().isoformat()
    if when == "past":
        ps = d.execute("SELECT * FROM practices WHERE date < ? ORDER BY date DESC, start DESC LIMIT 30", (today,)).fetchall()
    elif when == "all":
        ps = d.execute("SELECT * FROM practices ORDER BY date DESC, start DESC LIMIT 40").fetchall()
    else:
        ps = list(d.execute("SELECT * FROM practices WHERE " + upcoming_where() + " ORDER BY date, start LIMIT 24", upcoming_bounds()).fetchall())
        ps.sort(key=lambda p: (effective_sort_date(p), p["start"] or "", p["id"]))
    rows = []
    for p in ps:
        row = practice_bundle(d, p)
        k = ((p["activity_type"] if "activity_type" in p.keys() else "") or "practice").lower()
        row["kind"] = k if k in ("practice", "scrimmage", "game") else "practice"
        rows.append(row)
    return rows
app.jinja_env.globals.update(weekday_name=weekday_name, practice_duration=practice_duration)
def practice_bundle(d, p):
    """RSVP lists, check-ins, and assigned coaches for one practice page or card."""
    rv = d.execute("SELECT r.going, m.first, m.last, m.preferred_first, m.id, COALESCE(m.photo,'') AS photo FROM rsvps r JOIN members m ON m.id=r.member_id WHERE practice_id=?", (p["id"],)).fetchall()
    mine = next((r["going"] for r in rv if r["id"] == me()["id"]), None)
    raw_coaches = practice_coach_rows(d, [p["id"]]).get(p["id"], [])
    host = can_host_practice()
    coaches = []
    for c in practice_people(raw_coaches):
        item = dict(c)
        if not host: item["focus"] = ""
        coaches.append(redact_member_status(item))
    shown = hide_coaching_plan(p)
    checked = d.execute("""SELECT m.id, m.first, m.last, m.preferred_first, COALESCE(m.photo,'') AS photo FROM checkins c JOIN members m ON m.id=c.member_id
        WHERE c.practice_date=? AND COALESCE(m.role,'')!='system'""", (p["date"],)).fetchall()
    social_n = d.execute("SELECT COUNT(*) FROM social_joins WHERE practice_id=?", (p["id"],)).fetchone()[0]
    return dict(p=shown, going=practice_people([redact_member_status(r) for r in rv if r["going"]]),
                notgoing=practice_people([redact_member_status(r) for r in rv if not r["going"]]),
                checked=practice_people([redact_member_status(r) for r in checked]), mine=mine, coach_ids={c["id"] for c in coaches}, coach_names=coach_labels(raw_coaches),
                coaches=coaches, social_n=social_n, lead_id=next((c["id"] for c in raw_coaches if row_lead(c)), None),
                focuses={c["id"]: (c["focus"] or "") for c in coaches})
def upcoming_schedule(d, skip_id=None):
    """Schedule cards after the featured next practice. The featured one stays in the home card.
    Month-only sessions stay on the list even when dated practices fill the first page."""
    ps = list(d.execute("SELECT * FROM practices WHERE COALESCE(date_precision,'exact')!='month' AND " + upcoming_where() + " ORDER BY date, start LIMIT 16", upcoming_bounds()).fetchall())
    ps.extend(d.execute("SELECT * FROM practices WHERE COALESCE(date_precision,'exact')='month' AND " + upcoming_where() + " ORDER BY date, start", upcoming_bounds()).fetchall())
    ps.sort(key=lambda p: (effective_sort_date(p), p["start"] or "", p["id"]))
    unseen = unread_for_me()["practices"]
    data = []
    for p in ps:
        if skip_id and p["id"] == skip_id: continue
        row = practice_bundle(d, p)
        row["unseen"] = unseen.get(str(p["id"]), 0)
        data.append(row)
    return data
def _social_card(p, when, kinds, place, address, clock):
    names = [kinds[0]] + [k.lower() for k in kinds[1:]]
    title = " & ".join(names)
    if when == "before":
        title += " before"
    elif len(kinds) > 1:
        title += "."
    else:
        title += " after"
    live = False
    try:
        start, end = practice_span(p)
        now = wall_pt()
        if when == "before":
            live = start - dt.timedelta(hours=2) <= now < start
        else:
            live = social_after_window(p, now)
    except (TypeError, ValueError):
        live = False
    return {"when": when, "title": title, "kind": " & ".join(names).lower(), "place": place, "address": address,
            "clock": clock, "practice_id": p["id"], "practice": practice_title(p), "live": live, "slot": 1}
def _decorate_social(d, card, mid):
    """Faces and the going line for the shared social card. Joins only — not practice RSVPs."""
    table = "social2_joins" if card.get("slot") == 2 else "social_joins"
    rows = d.execute("""SELECT m.id, m.first, m.last, m.preferred_first FROM %s j
        JOIN members m ON m.id=j.member_id WHERE j.practice_id=? ORDER BY m.first LIMIT 6""" % table, (card["practice_id"],)).fetchall()
    people = [{"id": r["id"], "initials": initials(r), "name": display_first(r)} for r in rows]
    card["people"] = people
    card["joined"] = any(person["id"] == mid for person in people)
    others = [person["name"] for person in people if person["id"] != mid]
    n = len(people)
    if card["joined"] and n > 1 and others:
        card["going_line"] = "You + %d going · %s is there" % (n - 1, others[0])
    elif card["joined"]:
        card["going_line"] = "You're going"
    elif n and others:
        card["going_line"] = "%d going · %s is there" % (n, others[0])
    else:
        card["going_line"] = "%d going" % n
    return card
def schedule_social_cards(p):
    """Before and after spots drawn on Schedule home. A practice keeps its existing after social."""
    if not p:
        return []
    cards = []
    when = (_field(p, "social_when") or "after").strip().lower()
    if when not in ("before", "after"):
        when = "after"
    kinds = social_kinds_of(_field(p, "social_kind"))
    place = " ".join(str(_field(p, "social_place") or "").split())
    if kinds and place:
        cards.append(_social_card(p, when, kinds, place, " ".join(str(_field(p, "social_address") or "").split()),
                                  str(_field(p, "social_time") or "")[:5]))
    kinds2 = social_kinds_of(_field(p, "social2_kind"))
    place2 = " ".join(str(_field(p, "social2_place") or "").split())
    if kinds2 and place2:
        second = _social_card(p, "after", kinds2, place2, " ".join(str(_field(p, "social2_address") or "").split()),
                              str(_field(p, "social2_time") or "")[:5])
        second["slot"] = 2
        cards.append(second)
    return cards
def schedule_home_rows(d):
    """14 days for the pulled-up Schedule home. Not the Upcoming / Past / All list."""
    start = today_pt()
    end = (start + dt.timedelta(days=13)).isoformat()
    rows = d.execute("SELECT * FROM practices WHERE date>=? AND date<=? ORDER BY date, start",
                     (start.isoformat(), end)).fetchall()
    packed = []
    for p in rows:
        row = practice_bundle(d, p)
        kind = (p["activity_type"] or "practice") if "activity_type" in p.keys() else "practice"
        if kind not in ("practice", "scrimmage", "game"):
            kind = "practice"
        row["kind"] = kind
        packed.append(row)
    return packed
def combined_view(entry):
    """Home and Schedule are one scrolling page. Schedule opens it already scrolled."""
    m = me(); d = db()
    hist = d.execute("SELECT practice_date, location FROM checkins WHERE member_id=? ORDER BY practice_date DESC", (m["id"],)).fetchall()
    month = today_pt().strftime("%Y-%m")
    picked = next_commitment(d, m["id"])
    next_kind, nextev = "practice", None
    _upcoming = d.execute("SELECT * FROM practices WHERE cancelled=0 AND " + upcoming_where(), upcoming_bounds()).fetchall()
    _upcoming.sort(key=lambda p: (effective_sort_date(p), p["start"] or "", p["id"]))
    practice_row = _upcoming[0] if _upcoming else None
    if picked and picked[0] == "event":
        next_kind = "event"
        full = lineup_event_row(d, picked[1]["id"])
        nextev = lineup_pack(d, [full])[0] if full else None
        if not nextev: next_kind = "practice"
    if picked and picked[0] == "practice":
        practice_row = picked[1]
    nextp = practice_row
    if nextp: nextp = ensure_map_coords(d, nextp)
    nextp_n = d.execute("SELECT COUNT(*) FROM rsvps WHERE practice_id=? AND going=1", (nextp["id"],)).fetchone()[0] if nextp else 0
    nextp_mine = d.execute("SELECT going FROM rsvps WHERE practice_id=? AND member_id=?", (nextp["id"], m["id"])).fetchone() if nextp else None
    nextp_mine = nextp_mine[0] if nextp_mine else None
    next_rows = practice_coach_rows(d, [nextp["id"]]).get(nextp["id"], []) if nextp else []
    next_coaches = ", ".join(coach_labels(next_rows))
    nextp = hide_coaching_plan(nextp)
    next_joined = bool(nextp and d.execute("SELECT 1 FROM social_joins WHERE practice_id=? AND member_id=?", (nextp["id"], m["id"])).fetchone())
    notices = d.execute("SELECT * FROM notices WHERE member_id=? AND seen=0 ORDER BY id DESC", (m["id"],)).fetchall()
    shown = [n for n in notices if "not verified" not in (n["body"] or "").lower()]
    if shown:
        marks = ",".join("?" * len(shown))
        d.execute("UPDATE notices SET seen=1 WHERE id IN (%s)" % marks, [n["id"] for n in shown])
        d.commit()
    notices = shown
    ann = d.execute("SELECT m.*, p.first, p.last, p.preferred_first FROM messages m JOIN members p ON p.id=m.member_id WHERE announcement=1 AND channel='team' AND COALESCE(m.deleted,0)=0 ORDER BY m.id DESC LIMIT 1").fetchone()
    ann_author = ""
    if ann:  # Announcement (library 31:216): "Ana Kim · Head coach"
        try:
            role = d.execute("""SELECT r.name FROM leadership_members lm JOIN leadership_roles r ON r.id=lm.role_id
                WHERE lm.member_id=? ORDER BY (r.program_id IS NOT NULL), r.sort LIMIT 1""", (ann["member_id"],)).fetchone()
        except sqlite3.OperationalError:
            role = None
        ann_author = ("%s %s" % (display_first(ann), ann["last"] or "")).strip() + ((" · " + role["name"]) if role else "")
    vr_pending = d.execute("SELECT 1 FROM verify_requests WHERE member_id=? AND status='pending'", (m["id"],)).fetchone() is not None
    pins = map_pins(nextp)
    data = upcoming_schedule(d)
    route = social_route_points(nextp) if nextp else []
    drive_going = "1" if nextp_mine == 1 else ("" if nextp_mine is None else "0")
    drive_on = next_kind == "practice" and bool(nextp) and drive_offer(d, nextp, m["id"])
    drive_until = practice_start_epoch(nextp) if drive_on and nextp else 0
    drive_saved, drive_age, drive_chip, drive_mem = "", 0, "", None
    if drive_on and nextp:
        remembered = drive_remembered(d, m["id"], nextp, now_pt())
        if remembered:
            saved, saved_age = remembered
            drive_mem = saved
            start, _end = practice_span(nextp)
            arrive = start.replace(tzinfo=PT)
            drive_saved = drive_phrase(saved, arrive, now_pt()) + live_tag(saved, saved_age)
            drive_chip = leave_by_label(saved, arrive, now_pt())
            drive_age = int(saved_age.total_seconds())
    social_after = next_kind == "practice" and bool(nextp) and social_after_window(nextp)
    social_mins = int(nextp["social_drive_min"]) if nextp and "social_drive_min" in nextp.keys() and nextp["social_drive_min"] else None
    sched_list = entry == "practices" and request.args.get("view") == "list"
    # /home (place = Everything) uses the Schedule home shell too: map + week drawer (Nov 13 direction).
    sched_home = entry in ("practices", "home") and not sched_list
    sched_when = (request.args.get("when") or "upcoming") if sched_list else ""
    if sched_when not in ("", "upcoming", "past", "all"):
        sched_when = "upcoming"
    sched_rows = schedule_rows(d, sched_when or "upcoming") if (sched_list or sched_home) else []
    if sched_list and sched_when != "past":
        # Before/after socials sit with their practice in the list too, same cards as the week drawer (Nov 13).
        for row in sched_rows:
            if isinstance(row, dict) and not row["p"]["cancelled"]:
                cards = [_decorate_social(d, card, m["id"]) for card in schedule_social_cards(row["p"])]
                row["before"] = [c for c in cards if c["when"] == "before"]
                row["after"] = [c for c in cards if c["when"] != "before"]
    home_rows = schedule_home_rows(d) if sched_home else []
    today = today_pt()
    week_end = (today + dt.timedelta(days=(6 - today.weekday()))).isoformat()
    week_sessions = []
    if sched_home:
        for row in home_rows:
            if str(row["p"]["date"])[:10] > week_end:
                continue
            cards = [_decorate_social(d, card, m["id"]) for card in schedule_social_cards(row["p"])]
            week_sessions.append({"p": row["p"], "going": row["going"], "mine": row["mine"], "kind": row["kind"],
                                  "cancelled": bool(row["p"]["cancelled"]),
                                  "before": [c for c in cards if c["when"] == "before"],
                                  "after": [c for c in cards if c["when"] != "before"]})
    week_label = "This week"
    def _still_on(sess):
        """A session stays on Home until it ends, or until its after-practice social ends (about 3 hours after it starts)."""
        if sess["cancelled"]: return False
        if not practice_ended(sess["p"]): return True
        for card in sess.get("after") or []:
            clock = card.get("clock") or str(sess["p"]["end"] or "")[:5]
            try:
                hh, mm = [int(x) for x in str(clock).split(":")[:2]]
                at = dt.datetime.combine(dt.date.fromisoformat(str(sess["p"]["date"])[:10]), dt.time(hh, mm))
                if wall_pt() < at + dt.timedelta(hours=3): return True
            except (TypeError, ValueError):
                continue
        return False
    if sched_home and week_sessions and not any(_still_on(s) for s in week_sessions):
        week_sessions = []  # everything this week is over: show the next week instead
    if sched_home and not week_sessions:
        # Nothing this week: show the next week that has something, so Home isn't empty when the schedule isn't.
        nxt = d.execute("SELECT date FROM practices WHERE date>? AND COALESCE(cancelled,0)=0 ORDER BY date LIMIT 1", (week_end,)).fetchone()
        later = []
        if nxt:
            f0 = dt.date.fromisoformat(str(nxt["date"])[:10]); s0 = f0 - dt.timedelta(days=f0.weekday())
            for p in d.execute("SELECT * FROM practices WHERE date>=? AND date<=? ORDER BY date, start", (s0.isoformat(), (s0 + dt.timedelta(days=6)).isoformat())):
                row = practice_bundle(d, p)
                k = (p["activity_type"] or "practice") if "activity_type" in p.keys() else "practice"
                row["kind"] = k if k in ("practice", "scrimmage", "game") else "practice"
                later.append(row)
        if later:
            first = dt.date.fromisoformat(str(later[0]["p"]["date"])[:10])
            wk_start = first - dt.timedelta(days=first.weekday())
            wk_end = (wk_start + dt.timedelta(days=6)).isoformat()
            week_label = "Next week" if wk_start == today + dt.timedelta(days=7 - today.weekday()) else "Week of " + fmt_md(wk_start.isoformat())
            for row in later:
                if str(row["p"]["date"])[:10] > wk_end:
                    break
                cards = [_decorate_social(d, card, m["id"]) for card in schedule_social_cards(row["p"])]
                week_sessions.append({"p": row["p"], "going": row["going"], "mine": row["mine"], "kind": row["kind"],
                                      "cancelled": bool(row["p"]["cancelled"]),
                                      "before": [c for c in cards if c["when"] == "before"],
                                      "after": [c for c in cards if c["when"] != "before"]})
    next_sessions = []
    if sched_home and week_sessions and week_label == "This week":
        # Full drawer (Figma 81:127266): next week's sessions as rows under "Next week".
        n0 = dt.date.fromisoformat(week_end) + dt.timedelta(days=1)
        for p in d.execute("SELECT * FROM practices WHERE date>=? AND date<=? AND COALESCE(skipped,0)=0 ORDER BY date, start",
                           (n0.isoformat(), (n0 + dt.timedelta(days=6)).isoformat())):
            row = practice_bundle(d, p)
            k = (p["activity_type"] or "practice") if "activity_type" in p.keys() else "practice"
            next_sessions.append({"p": row["p"], "going": row["going"], "kind": k if k in ("practice", "scrimmage", "game") else "practice",
                                  "cancelled": bool(p["cancelled"])})
    week_n = sum(1 for s in week_sessions if not s["cancelled"])
    kind_n = {"all": week_n, "practice": 0, "scrimmage": 0, "game": 0}
    going_today = next((s for s in week_sessions if str(s["p"]["date"])[:10] == today.isoformat() and s["mine"] == 1 and not s["cancelled"]), None)
    show_rides = bool(sched_home and going_today)
    ride_label = "Need a ride?"
    drive_detail = ""
    drive_note = ""
    drive_num = "–"
    drive_kicker = "ESTIMATED DRIVE TO PRACTICE"
    drive_card_live = False
    drive_fc, drive_card_tone = None, ""
    show_drive = False
    drive_placeholder = False
    home_out = False
    home_coffee = False
    preview_on = os.environ.get("IS_PULL_REQUEST") == "true" and sched_home
    preview_home = (request.args.get("home") or "").strip().lower() if preview_on else ""
    if preview_home not in ("", "soon", "later", "out", "coffee", "uncleared", "empty"):
        preview_home = ""
    preview_drawer = (request.args.get("drawer") or "").strip().lower() if preview_on else ""
    if preview_drawer not in ("", "peek"):
        preview_drawer = ""
    now = wall_pt()
    focus = going_today
    if preview_home in ("soon", "coffee") and not focus:
        focus = next((s for s in week_sessions if s["mine"] == 1 and not s["cancelled"]), None) or (week_sessions[0] if week_sessions else None)
    if focus and preview_home not in ("out", "empty", "later"):
        target = focus["p"]
        joined_before = next((c for c in focus["before"] if c.get("joined")), None)
        if preview_home == "coffee" and focus["before"]:
            joined_before = focus["before"][0]
            joined_before["joined"] = True
            joined_before["live"] = True
            home_coffee = True
        if preview_home == "soon":
            show_rides = True
        social_at = None
        if joined_before and joined_before.get("clock"):
            try:
                hh, mm = [int(x) for x in joined_before["clock"].split(":")[:2]]
                social_at = dt.datetime.combine(today, dt.time(hh, mm), PT)
            except (TypeError, ValueError):
                social_at = None
        coffee_window = bool(joined_before and social_at and now < social_at and social_at - dt.timedelta(hours=3) <= now)
        if preview_home == "coffee" or coffee_window:
            show_drive = True
            home_coffee = True
            ride_label = "Ride to coffee?"
            show_rides = True
            leave = (social_at or now) - dt.timedelta(minutes=16)
            drive_chip = "Leave by %s" % fmt_t(leave.strftime("%H:%M"))
            drive_num = "16"
            drive_saved = "16"
            place = (joined_before or {}).get("place") or "Grind Cafe"
            clock = (joined_before or {}).get("clock") or "06:00"
            drive_kicker = "TO %s · 6.9 MI" % place.upper()
            drive_note = "Coffee %s · practice %s" % (fmt_t(clock), fmt_clock(target["start"]))
            drive_detail = drive_note
            drive_placeholder = True
        elif (drive_on and nextp_mine == 1) or preview_home == "soon":
            # Filled in on the phone: the traffic forecast for your departure, refreshed as practice gets closer,
            # then the live drive from 10 min before leave-by. Never made-up numbers.
            show_drive = True
            drive_detail = "Practice at %s · %s" % (fmt_clock(target["start"]), short_place(target["location"]))
            # The card is the departure forecast; the phone asks for it once it has your location.
            drive_num, drive_note, drive_card_live = "–", "Checking the traffic forecast", True
            drive_fc = forecast_seen(m["id"], target["id"])
            if drive_fc and drive_fc["leave_epoch"] and time.time() >= drive_fc["leave_epoch"] - 600:
                drive_fc = None  # close to leave-by: the card shows the live drive once the phone has it
            if drive_fc:
                drive_num = str(drive_fc["minutes"])
                drive_note = "Estimate · no traffic forecast" if drive_fc["estimated"] else {"slow": "Some traffic expected", "jammed": "Heavy traffic expected"}.get(drive_fc["level"], "Light traffic expected")
                drive_card_tone = {"slow": "slow", "jammed": "jam"}.get(drive_fc["level"], "")
            if preview_home == "soon" and not drive_mem:
                drive_num, drive_note, drive_placeholder, drive_card_live = "18", "Light traffic", True, False
                if not drive_chip:
                    start, _end = practice_span(target)
                    drive_chip = "Leave by %s" % fmt_t((start - dt.timedelta(minutes=18)).strftime("%H:%M"))
    if preview_home == "coffee" and not show_drive and nextp:
        show_drive = True
        show_rides = True
        home_coffee = True
        ride_label = "Ride to coffee?"
        drive_chip = drive_chip or "Leave by 5:40"
        drive_num = "16"
        drive_kicker = "TO GRIND CAFE · 6.9 MI"
        drive_note = "Coffee 6:00 · practice %s" % fmt_clock(nextp["start"])
        drive_detail = drive_note
        drive_placeholder = True
        for sess in week_sessions:
            if sess["before"]:
                sess["before"][0]["joined"] = True
                sess["before"][0]["live"] = True
                break
    if preview_home == "later":
        show_drive = False
        show_rides = True
        ride_label = "Need a ride?"
    elif preview_home == "out":
        show_drive = False
        show_rides = False
        home_out = True
    elif preview_home == "empty":
        week_sessions = []
        week_n = 0
        show_drive = False
        show_rides = False
    if sched_home and nextp and nextp["lat"] is not None and preview_home != "empty":
        # Same as the original app: the next practice's pool, its social where it's on the map, and the
        # practice -> social route. The drive line with traffic is drawn from the phone's location (leave-by API).
        pins = map_pins(nextp)
        if pins:
            pins[0]["label"] = "%s · %s" % (short_place(nextp["location"]), fmt_clock(nextp["start"]))
        route = social_route_points(nextp)
    elif preview_home == "empty" and nextp and nextp["lat"] is not None:
        pins = [{"lat": nextp["lat"], "lng": nextp["lng"], "kind": "pool", "label": ""}]
        route = []
    not_cleared, clear_expired = False, ""
    try:
        cl = clearance(m) if sched_home else None
        not_cleared = bool(cl and not cl.ok)
        clear_expired = next((r for r in (cl.reasons if cl else []) if r.endswith("expired")), "")
    except Exception:
        not_cleared, clear_expired = False, ""
    if preview_home == "uncleared":
        not_cleared = True
    pin_label = ""
    if nextp:
        pin_label = "%s · %s" % (short_place(nextp["location"]), fmt_clock(nextp["start"]))
    monday = today_pt() - dt.timedelta(days=today_pt().weekday())
    week_strip = []
    for i in range(7):
        day = monday + dt.timedelta(days=i)
        week_strip.append({"iso": day.isoformat(), "wd": day.strftime("%a")[:1].upper(), "dn": day.day,
                           "on": day == today_pt()})
    return page(T["home"], tab="practices" if entry == "practices" else "home",
        sched_home=sched_home, sched_list=sched_list, sched_when=sched_when or "upcoming", sched_rows=sched_rows,
        home_rows=home_rows, week_n=week_n, kind_n=kind_n, social_cards=[],
        week_sessions=week_sessions, week_label=week_label, show_rides=show_rides, ride_label=ride_label,
        ride_pid=(going_today["p"]["id"] if going_today else (nextp["id"] if (show_rides and nextp) else None)), ride_area=_last_ride_area(d, m), ride_seats=flows2.ride_defaults(m)["seats"], drive_detail=drive_detail, not_cleared=not_cleared, clear_expired=clear_expired,
        show_drive=show_drive, drive_placeholder=drive_placeholder, drive_num=drive_num, drive_note=drive_note, drive_kicker=drive_kicker,
        home_out=home_out, preview_on=preview_on, preview_drawer=preview_drawer, pin_label=pin_label, week_strip=week_strip,
        m=m, hist=hist, nmonth=sum(1 for h in hist if h['practice_date'].startswith(month)), ann=ann, ann_author=ann_author, wx_req=weather_home_request(d, m) if sched_home else None, next_sessions=next_sessions, notices=notices,
        nextp=nextp, next_kind=next_kind, nextev=nextev, nextp_n=nextp_n, nextp_mine=nextp_mine, next_coaches=next_coaches, next_joined=next_joined,
        vr_pending=vr_pending, today=today_pt().isoformat(), pins=pins, route=route, drive_on=drive_on, drive_until=drive_until, drive_saved=drive_saved, drive_card_live=drive_card_live, drive_fc=drive_fc, drive_card_tone=drive_card_tone, drive_age=drive_age, drive_chip=drive_chip, drive_going=drive_going,
        social_after=social_after, social_mins=social_mins, data=data, coach_choices=coach_candidates(d) if m["is_admin"] else [])
@app.route("/practices", methods=["GET", "POST"])
@login_required
def practices():
    d = db()
    if request.method == "POST": return handle_practice_post(d)
    return combined_view("practices")
@app.route("/practices/<int:pid>/event.ics")
@login_required
def practice_ics(pid):
    d = db()
    practice = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
    if not practice:
        abort(404)
    ics = practice_calendar(practice)[0]
    resp = Response(ics, mimetype="text/calendar; charset=utf-8")
    resp.headers["Content-Disposition"] = "attachment; filename=practice.ics"
    return resp
@app.route("/practices/<int:pid>", methods=["GET", "POST"])
@login_required
def practice_page(pid):
    d = db()
    if request.method == "POST":
        if request.form.get("pid", type=int) != pid: abort(400)
        return handle_practice_post(d)
    p = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
    if not p: abort(404)
    p = ensure_map_coords(d, p)
    if not g.get("public_view"): mark_practice_seen(d, me()["id"], pid); d.commit()
    g._unread_mid = None
    host = can_host_practice()
    editing = request.args.get("edit") == "1" and bool(me()["is_admin"])
    plan_editing = request.args.get("edit") == "1" and host and not me()["is_admin"]
    bundle = practice_bundle(d, p)
    if g.get("public_view"):
        for key in ("going", "notgoing", "checked"): bundle[key] = _anon_people(bundle[key])
    going_ids = [r["id"] for r in bundle["going"]]
    to_play = {"ok": 0, "not": 0}
    coin = {}  # Sport dot per person going (hosts only): cleared · attention (expires within 30 days) · not cleared
    if host and going_ids:
        for m in d.execute("SELECT * FROM members WHERE id IN (%s)" % ",".join("?" * len(going_ids)), going_ids).fetchall():
            cl = clearance(d, m)
            to_play["ok" if cl["ok"] else "not"] += 1
            soon = any(c.get("days_left") is not None and c["days_left"] <= 30 for c in cl.get("checks") or [])
            coin[m["id"]] = "not cleared" if not cl["ok"] else ("attention" if soon else "cleared")
    tab = request.args.get("tab") if request.args.get("tab") in ("going", "coaches", "rides", "chat") else "going"
    board, my_rides, chat_rows = None, None, []
    viewer = me() if not g.get("public_view") else None
    if viewer and tab == "rides":
        board, my_rides = flows2.ride_board(d, pid, viewer), flows2.rides_for(d, pid, viewer["id"])
    if viewer and tab == "chat":
        chat_rows = list(reversed(d.execute("""SELECT m.*, p.first, p.last, p.preferred_first FROM messages m JOIN members p ON p.id=m.member_id
            WHERE COALESCE(NULLIF(m.channel,''),'team')=? AND COALESCE(m.deleted,0)=0 ORDER BY m.id DESC LIMIT 40""", ("practice:%d" % pid,)).fetchall()))
    holds = {}
    if host:
        for g_ in bundle["going"]:
            full = d.execute("SELECT m.*, (SELECT status FROM verify_requests WHERE member_id=m.id ORDER BY id DESC LIMIT 1) AS vr_status FROM members m WHERE id=?", (g_["id"],)).fetchone()
            if full: holds[full["id"]] = hold_reason(full)
    lv = set((p["skill_levels"] or "").split(","))
    dv = set((p["divisions"] or "").split(","))
    level_opts = [(pid_, name, short, pid_ in lv) for pid_, name, short, _f in level_catalog(p["sport"], p["skill_levels"] or "")] if host else []
    div_opts = [(k, name, k in dv) for k, name in sports.DIVISIONS] if host else []
    sports_now = {"levels": sports.levels_label(p["skill_levels"] or "", level_catalog(p["sport"], p["skill_levels"] or "")), "division": sports.divisions_label(p["divisions"] or "", p["division_custom"] or "")}
    return page(T["practice"], tab="practice", fx=practice_flows(d, p), x=bundle, to_play=to_play, holds=holds, coin=coin, pq_tab=tab, board=board, my_rides=my_rides, chat_rows=chat_rows, chat_locked=practice_chat_locked(d, 'practice:%d' % pid), level_opts=level_opts, div_opts=div_opts, sports_now=sports_now, editing=editing, plan_editing=plan_editing, pins=map_pins(p), coach_choices=coach_candidates(d) if host else [], from_admin=request.args.get("from") == "admin", social_cards=_practice_social_cards(p))
@app.route("/practices/series/new", methods=["GET", "POST"])
@admin_required
def series_new():
    d = db()
    values = series_form_values()
    if request.method == "POST":
        try:
            save_series(d); d.commit(); flash("Saved", "toast"); return redirect("/practices")
        except ValueError as e:
            flash(str(e)); values = series_form_values(form=request.form)
    return page(T["series_edit"], tab="series_edit", action="/practices/series/new", values=values, series_id=None, skips=[], future_skips=[], occurrences=[], coach_choices=coach_candidates(d), series=None)
@app.route("/practices/series/<int:sid>", methods=["GET", "POST"])
@admin_required
def series_page(sid):
    d = db()
    row = d.execute("SELECT * FROM practice_series WHERE id=?", (sid,)).fetchone()
    if not row: abort(404)
    action = (request.form.get("action") or "") if request.method == "POST" else ""
    if action == "unskip":
        day = (request.form.get("date") or "")[:10]
        if day >= today_pt().isoformat():
            d.execute("DELETE FROM series_skips WHERE series_id=? AND date=?", (sid, day))
            d.execute("UPDATE practices SET cancelled=0, skipped=0, cancel_reason='' WHERE series_id=? AND date=? AND skipped=1", (sid, day))
            restore_series_date(d, sid, day)
            d.commit()
        return redirect("/practices/series/%d" % sid)
    if action in ("edit_selected", "cancel_selected", "delete_selected"):
        try:
            apply_series_selected(d, sid, action); d.commit(); flash("Saved", "toast")
        except ValueError as e:
            flash(str(e)); d.rollback()
        except sqlite3.IntegrityError:
            flash("A practice already exists at that place on that date."); d.rollback()
        return redirect("/practices/series/%d#manage" % sid)
    coaches = d.execute("SELECT member_id, is_lead FROM series_coaches WHERE series_id=?", (sid,)).fetchall()
    values = series_form_values(row, coaches=coaches)
    if request.method == "POST":
        try:
            save_series(d, sid); d.commit(); flash("Saved", "toast"); return redirect("/practices/series/%d" % sid)
        except ValueError as e:
            flash(str(e)); values = series_form_values(form=request.form)
    today = today_pt().isoformat()
    skips = [r["date"] for r in d.execute("SELECT date FROM series_skips WHERE series_id=? ORDER BY date", (sid,))]
    occurrences = d.execute("SELECT id, date, start, end, location, cancelled FROM practices WHERE series_id=? AND date>=? ORDER BY date, id", (sid, today)).fetchall()
    return page(T["series_edit"], tab="series_edit", action="/practices/series/%d" % sid, values=values, series_id=sid, skips=skips, future_skips=[day for day in skips if day >= today], occurrences=occurrences, coach_choices=coach_candidates(d), series=row)
def lineup_where(city, venue):
    """Cards show the city. A venue-only legacy row falls back to that name."""
    city = " ".join(str(city or "").split())
    venue = " ".join(str(venue or "").split())
    if venue.lower().startswith(("http://", "https://")): return city or venue
    return city or venue
def lineup_map_href(city, venue):
    city = " ".join(str(city or "").split())
    venue = " ".join(str(venue or "").split())
    if venue.lower().startswith(("http://", "https://")): return venue
    query = ", ".join(part for part in (venue, city) if part)
    if not query: return ""
    return "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(query)
def lineup_range(start, end):
    start = str(start)[:10]
    end = str(end or start)[:10]
    if end <= start: return fmt_d(start)
    return "%s – %s" % (fmt_d(start), fmt_d(end))
def lineup_span_label(start, end):
    """Nov 13–15, or Sat Nov 21 when it is one day. No icons."""
    try:
        s = dt.date.fromisoformat(str(start)[:10])
        e = dt.date.fromisoformat(str(end or start)[:10])
    except ValueError:
        return ""
    if s == e: return s.strftime("%a") + " " + s.strftime("%b") + " " + str(s.day)
    if s.year == e.year and s.month == e.month:
        return s.strftime("%b") + " " + str(s.day) + "–" + str(e.day)
    return s.strftime("%b") + " " + str(s.day) + "–" + e.strftime("%b") + " " + str(e.day)
def lineup_month(iso):
    day = dt.date.fromisoformat(str(iso)[:10])
    return day.strftime("%B ") + str(day.year)
def _form_last():
    """Last value wins, so a checkbox after a hidden 0 is the one that counts.
    host_org repeats, so every organization name is kept."""
    out = {}
    for k in request.form:
        vals = request.form.getlist(k)
        if k == "cohost_org" or (k == "host_org" and len(vals) > 1):
            out[k] = vals
        else:
            out[k] = vals[-1] if vals else ""
    return out
def apply_volunteer_link(d, eid):
    """Optional volunteer sign-up link (Google Form, SignUpGenius...). Only when the form has the field."""
    if "volunteer_link" not in request.form: return
    link = (request.form.get("volunteer_link") or "").strip()[:500]
    if link and not link.lower().startswith(("http://", "https://")): link = "https://" + link
    d.execute("UPDATE lineup_events SET volunteer_link=? WHERE id=?", (link, eid))
def apply_place_pick(d, eid):
    """The place picked from the suggestions decides the pin, not a fresh lookup of its name (a bar's name alone
    can land in another city). The picker posts <field>_geo (lat,lng) or <field>_addr (the full address).
    Venue is the most exact, then the one Location box (New event), then City (Edit)."""
    for field in ("venue", "location", "city"):
        geo = (request.form.get(field + "_geo") or "").strip()
        m = re.fullmatch(r"(-?\d{1,2}(?:\.\d+)?),(-?\d{1,3}(?:\.\d+)?)", geo)
        hit = (float(m.group(1)), float(m.group(2))) if m else None
        if not hit:
            addr = " ".join((request.form.get(field + "_addr") or "").split())[:300]
            if addr: hit = geocode_address(addr)
        if hit and -90 <= hit[0] <= 90 and -180 <= hit[1] <= 180:
            d.execute("UPDATE lineup_events SET lat=?, lng=? WHERE id=?", (hit[0], hit[1], eid))
            return True
    return False
def ensure_lineup_coords(d, row):
    """Cache a pin for the venue so the event map can draw without another lookup."""
    if not row or "lat" not in row.keys(): return row
    if row["lat"] is not None and row["lng"] is not None: return row
    venue = " ".join(str(row["venue"] or "").split())
    city = " ".join(str(row["city"] or "").split())
    if venue.lower().startswith(("http://", "https://")): venue = ""
    hit = None
    for query in ([", ".join(x for x in (venue, city) if x)] if venue and city else []) + [venue, city]:
        if query:
            hit = geocode_address(query)
            if hit: break
    if not hit: return row
    d.execute("UPDATE lineup_events SET lat=?, lng=? WHERE id=?", (hit[0], hit[1], row["id"]))
    d.commit()
    return lineup_event_row(d, row["id"])
def lineup_event_row(d, eid):
    return d.execute("""SELECT e.*, c.slug AS cat_slug, c.name AS cat_name, c.chip AS cat_chip,
        c.member_ok, c.intent_ok, c.hosting_ok, c.active AS cat_active,
        h.first AS host_first, h.last AS host_last, h.preferred_first AS host_preferred
        FROM lineup_events e
        LEFT JOIN lineup_categories c ON c.id=e.category_id
        LEFT JOIN members h ON h.id=e.host_id WHERE e.id=?""", (eid,)).fetchone()
def lineup_query(d):
    return d.execute("""SELECT e.*, c.slug AS cat_slug, c.name AS cat_name, c.chip AS cat_chip,
        c.member_ok, c.intent_ok, c.hosting_ok, c.active AS cat_active,
        h.first AS host_first, h.last AS host_last, h.preferred_first AS host_preferred
        FROM lineup_events e
        LEFT JOIN lineup_categories c ON c.id=e.category_id
        LEFT JOIN members h ON h.id=e.host_id""").fetchall()
def event_window(e):
    day = dt.date.fromisoformat(str(e["date"])[:10])
    end_day = dt.date.fromisoformat(str(e["end_date"] or e["date"])[:10])
    def hm(v, default):
        raw = (v or default).strip() or default
        parts = raw.split(":")
        return int(parts[0]), int(parts[1] if len(parts) > 1 else 0)
    sh, sm = hm(e["start_time"] if "start_time" in e.keys() else "", "00:00")
    eh, em = hm(e["end_time"] if "end_time" in e.keys() else "", "23:59")
    start = dt.datetime.combine(day, dt.time(sh, sm))
    end = dt.datetime.combine(end_day, dt.time(eh, em))
    if end < start: end = dt.datetime.combine(end_day, dt.time(23, 59))
    return start, end
def lineup_ended(row, now=None):
    """True once a Lineup event's end has passed in Pacific time."""
    if not row: return False
    now = wall_pt(now)
    try:
        _start, end = event_window(row)
    except (TypeError, ValueError):
        return False
    return now > end
app.jinja_env.globals.update(practice_ended=practice_ended, lineup_ended=lineup_ended)
def event_chip_label(start, end, now=None):
    """Upcoming until the event starts, In progress through its end."""
    now = wall_pt(now)
    if start <= now <= end: return "In progress"
    return "Upcoming"
def lineup_public(row):
    return (row["status"] or "") == "published"
def lineup_seen(row, actor):
    if not row: return False
    if lineup_public(row): return True
    if not actor: return False
    if can_host_practice(actor): return True
    if (row["status"] or "") == "canceled": return True   # members can open it from the cancellation email
    return actor["id"] in ((row["created_by"] or 0), (row["host_id"] or 0))
def lineup_tile(row):
    """Date tile for a Lineup card. Month-only events show the month, not a day."""
    precision = row["date_precision"] if "date_precision" in row.keys() and row["date_precision"] else "exact"
    day = dt.date.fromisoformat(str(row["date"])[:10])
    if precision == "month":
        part = (row["date_part"] or "").strip().lower() if "date_part" in row.keys() else ""
        top = {"early": "EARLY", "mid": "MID", "late": "LATE"}.get(part, "")
        return {"wd": top, "dn": day.strftime("%b").upper(), "mo": str(day.year)}
    return {"wd": tile_weekday(day.isoformat()), "dn": str(day.day), "mo": month_abbr(day.isoformat())}
def lineup_dir_href(city, venue):
    """Directions link. A pasted map URL is used as-is."""
    venue = " ".join(str(venue or "").split())
    city = " ".join(str(city or "").split())
    if venue.lower().startswith(("http://", "https://")): return venue
    query = ", ".join(part for part in (venue, city) if part)
    if not query: return ""
    return "https://www.google.com/maps/dir/?api=1&destination=" + urllib.parse.quote(query)
def lineup_when_label(row):
    """Month-only is Mid March 2027 or March 2027. Exact dates are the weekday range, with no start time."""
    precision = row["date_precision"] if "date_precision" in row.keys() and row["date_precision"] else "exact"
    if precision == "month":
        day = dt.date.fromisoformat(str(row["date"])[:10])
        label = day.strftime("%B") + " " + str(day.year)
        part = (row["date_part"] or "").strip().lower() if "date_part" in row.keys() else ""
        if part in ("early", "mid", "late"): label = part[:1].upper() + part[1:] + " " + label
        return label
    start, end = str(row["date"])[:10], str(row["end_date"] or row["date"])[:10]
    if end > start: return lineup_range(start, end)
    return fmt_d(start)
def lineup_card_date(row):
    """Card and row date (Figma A4): Sat, Dec 20 for one exact day; ranges and month-only keep the When label."""
    exact = not ("date_precision" in row.keys() and row["date_precision"] not in (None, "", "exact"))
    if exact and str(row["end_date"] or row["date"])[:10] == str(row["date"])[:10]:
        return fmt_card_date(row["date"])
    return lineup_when_label(row)
def lineup_status_text(row):
    """Dotted status on the event page. Chips do not repeat it."""
    status = row["status"] or "published"
    if status == "pending": return "warn", "Pending approval"
    if status == "canceled": return "bad", "Canceled"
    if status == "declined": return "bad", "Declined"
    if status == "changes_requested": return "warn", "Changes requested"
    if status == "draft": return "warn", "Draft"
    if not row["official"]: return "ok", "Community"
    if (row["team_intent"] or "") == "considering": return "warn", "Considering"
    return "ok", "Official trip"
def lineup_event_type(row):
    stored = row["event_type"] if "event_type" in row.keys() else ""
    return lineupfeed.event_type_from_parts(row["cat_slug"] or "", row["subtype"] or "", row["kind"] or "", stored or "")
def lineup_tag(row):
    hosting = lineupfeed.hosting_chip(row["hosting"])
    return " · ".join(part for part in (hosting, lineup_event_type(row)) if part)
def lineup_card_line(etype, names, mode="other"):
    """Clinic · Hosted by A, or Clinic · Co-hosted with A & B."""
    parts = []
    if etype: parts.append(etype)
    summary = lineupfeed.host_summary(names)
    if mode == "cohost" and summary: parts.append("Co-hosted with %s" % summary)
    elif mode == "other" and summary: parts.append("Hosted by %s" % summary)
    return " · ".join(parts)
def lineup_host_line(row):
    if row["official"]: return "Official club event"
    who = display_first({"first": row["host_first"] or "", "last": row["host_last"] or "", "preferred_first": row["host_preferred"] or ""}) if row["host_first"] else ""
    return "Hosted by %s" % who if who else "Hosted by a member"
def lineup_status_label(row, now=None):
    status = row["status"] or "published"
    if status == "published":
        _start, end = event_window(row)
        if end < wall_pt(now): return "Completed"
    return lineupfeed.STATUS_LABEL.get(status, status)
def lineup_sports(raw):
    """lineup_events.sport holds one sport or several, comma separated."""
    return [x.strip() for x in (raw or "").split(",") if x.strip()]
def lineup_sport_options(selected=()):
    """Sports offered on a Lineup event: every sport the club has set up, plus anything already picked."""
    try:
        import clubadmin
        names = [p["name"] for p in clubadmin.programs(db())]
    except Exception:
        names = []
    if not names: names = ["Water Polo"]
    for s in selected or ():
        if s and s not in names: names.append(s)
    return names
app.jinja_env.globals.update(lineup_sport_options=lineup_sport_options, lineup_sports=lineup_sports)
def all_sport_names():
    """Every sport in the catalog, for picking one the club doesn't run (a charity run, a ride)."""
    import sport_catalog
    return list(sport_catalog.NAMES)
app.jinja_env.globals.update(all_sport_names=all_sport_names)
# Volunteer shifts on Lineup events are hidden for now; data and routes stay so it can come back.
SHOW_SHIFTS = False
app.jinja_env.globals["show_shifts"] = SHOW_SHIFTS
# The "Check interest first" prompt on Lineup events is hidden for now; interest checks already sent still show.
SHOW_INTEREST_CHECK = False
app.jinja_env.globals["show_interest_check"] = SHOW_INTEREST_CHECK
def lineup_pack(d, rows):
    mid = me()["id"] if me() else 0
    organizer = can_host_practice() if me() else False
    ids = [r["id"] for r in rows]
    counts, mine, going_names, interested_names = {}, {}, {}, {}
    if ids:
        marks = ",".join("?" * len(ids))
        for eid, state, n in d.execute("SELECT event_id, state, COUNT(*) FROM lineup_rsvps WHERE event_id IN (%s) GROUP BY event_id, state" % marks, ids):
            counts.setdefault(eid, {})[state or "going"] = n
        for eid, state in d.execute("SELECT event_id, state FROM lineup_rsvps WHERE member_id=? AND event_id IN (%s)" % marks, (mid, *ids)):
            mine[eid] = state
        for eid, state, first, last, preferred, mid_row, photo in d.execute("""SELECT r.event_id, r.state, m.first, m.last, m.preferred_first, m.id, COALESCE(m.photo,'')
            FROM lineup_rsvps r JOIN members m ON m.id=r.member_id
            WHERE r.state IN ('going','interested') AND r.event_id IN (%s)""" % marks, ids):
            bucket = going_names if state == "going" else interested_names
            bucket.setdefault(eid, []).append(redact_member_status({"id": mid_row, "first": first, "last": last, "preferred_first": preferred, "photo": photo}))
    out = []
    for r in rows:
        c = counts.get(r["id"], {})
        going_n, interested_n = c.get("going", 0), c.get("interested", 0)
        wait_n = c.get("waitlist", 0)
        intent = r["team_intent"] or ""
        people = practice_people(going_names.get(r["id"], []))
        interested_people = practice_people(interested_names.get(r["id"], []))
        names = [("%s %s" % (display_first(p), p["last"] or "")).strip() for p in people]
        try:
            span = (dt.date.fromisoformat(str(r["end_date"] or r["date"])[:10]) - dt.date.fromisoformat(str(r["date"])[:10])).days + 1
        except ValueError:
            span = 1
        if span < 1: span = 1
        status_kind, status_text = lineup_status_text(r)
        etype = lineup_event_type(r)
        card_mode, primary, cohosts, host_names = lineupfeed.host_card(
            r["hosting"],
            r["host_org"] if "host_org" in r.keys() else "",
            r["host_orgs"] if "host_orgs" in r.keys() else "",
            r["cohosted"] if "cohosted" in r.keys() else 0)
        pins = []
        if "lat" in r.keys() and r["lat"] is not None and r["lng"] is not None:
            pins = [{"lat": r["lat"], "lng": r["lng"], "kind": "pool", "label": r["venue"] or r["city"] or ""}]
        if intent == "considering":
            count_line = "%d interested" % interested_n
            if going_n: count_line += " · %d going" % going_n
        elif interested_n:
            count_line = "%d going · %d interested" % (going_n, interested_n)
        else:
            count_line = "%d going" % going_n
        if wait_n: count_line += " · %d waitlisted" % wait_n
        cap = r["capacity"]
        full = bool(cap and going_n >= cap)
        start, end = event_window(r)
        out.append({"id": r["id"], "title": r["title"], "slug": r["cat_slug"] or "", "category": r["cat_name"] or r["kind"] or "Event",
            "event_type": etype, "type_name": ((r["type_custom"] if "type_custom" in r.keys() else "") or "").strip() or etype, "tag": lineup_tag(r), "card_line": lineup_card_line(etype, host_names, card_mode), "days": span, "pins": pins,
            "status_kind": status_kind, "status_text": status_text, "people": people, "interested": interested_people,
            "chip": r["cat_chip"] or "", "subtype": r["subtype"] or "", "hosting": lineupfeed.hosting_label(r["hosting"]),
            "official": bool(r["official"]), "intent": intent, "status": r["status"] or "published", "status_label": lineup_status_label(r),
            "host_line": lineup_host_line(r), "member_event": not r["official"], "featured": bool(r["featured"]),
            "where": lineup_where(r["city"] or "", r["venue"] or ""), "map_href": lineup_map_href(r["city"] or "", r["venue"] or ""),
            "dir_href": lineup_dir_href(r["city"] or "", r["venue"] or ""),
            "when": lineup_when_label(r), "span_label": lineup_span_label(r["date"], r["end_date"] or r["date"]),
            "card_date": lineup_card_date(r),
            "date": r["date"], "end_date": r["end_date"] or r["date"], "start": ((r["start_time"] if "start_time" in r.keys() else "") or r["start"] or ""),
            "precision": r["date_precision"] if "date_precision" in r.keys() and r["date_precision"] else "exact",
            "part": (r["date_part"] or "") if "date_part" in r.keys() else "",
            "sort_date": effective_sort_date(r),
            "sports": lineup_sports(r["sport"] if "sport" in r.keys() else ""),
            "tile": lineup_tile(r),
            "venue": r["venue"] or "", "city": r["city"] or "",
            "host_org": primary if card_mode == "other" else "",
            "cohosts": cohosts, "host_names": host_names, "host_mode": card_mode,
            "description": r["description"] or "", "details": r["details"] or "", "link": r["link"] or "",
            "volunteer_link": (r["volunteer_link"] if "volunteer_link" in r.keys() else "") or "",
            "cost": r["cost"] or "", "capacity": cap, "full": full, "reg_deadline": r["reg_deadline"] or "",
            "review_note": r["review_note"] or "", "banner": r["banner"] or "",
            "color": components.row_color(r),
            "going_n": going_n, "interested_n": interested_n, "wait_n": wait_n, "count_line": count_line,
            "roster": names, "mine": mine.get(r["id"]), "created_by": r["created_by"], "host_id": r["host_id"],
            "can_edit": lineupfeed.can_edit_event(me(), r, organizer) if me() else False,
            "can_review": organizer, "chip_label": event_chip_label(start, end),
            "submitted": (r["submitted_at"] or "")[:10],
            "sports_line": sports.sports_line(r["skill_levels"] if "skill_levels" in r.keys() else "", r["divisions"] if "divisions" in r.keys() else "", r["division_custom"] if "division_custom" in r.keys() else "", r["comp_format"] if "comp_format" in r.keys() else ""),
            "levels_raw": r["skill_levels"] if "skill_levels" in r.keys() else ""})
    return out
def lineup_groups(rows):
    groups = []
    for e in rows:
        label = lineup_month(e["date"])
        if not groups or groups[-1]["label"] != label: groups.append({"label": label, "events": []})
        groups[-1]["events"].append(e)
    return groups
def profile_lineup(d, member_id, kind):
    """Events for the profile chips. Interested is Going or Interested. Mine is created or hosted."""
    rows = lineup_query(d)
    if kind == "mine":
        raw = [r for r in rows if r["created_by"] == member_id or r["host_id"] == member_id]
    else:
        wanted = {r[0] for r in d.execute(
            "SELECT event_id FROM lineup_rsvps WHERE member_id=? AND state IN ('interested','going','waitlist')", (member_id,))}
        raw = [r for r in rows if r["id"] in wanted and (r["status"] or "") == "published"]
    packed = lineup_pack(d, raw)
    today = today_pt().isoformat()
    def ends(e):
        return str(e.get("end_date") or e.get("date") or "")[:10]
    upcoming = sorted((e for e in packed if ends(e) >= today), key=lambda e: (e.get("sort_date") or effective_sort_date(e), e["id"]))
    past = sorted((e for e in packed if ends(e) < today), key=lambda e: (e.get("sort_date") or effective_sort_date(e), e["id"]), reverse=True)
    return lineup_groups(upcoming), lineup_groups(past), len(past)
def _lineup_back(raw):
    raw = (raw or "").strip()
    if raw in ("/lineup", "/home", "/profile") or raw.startswith("/lineup/"): return raw
    if raw in ("/profile?tab=general", "/profile?tab=interested", "/profile?tab=mine", "/profile?tab=lineup", "/profile?tab=hosting"): return raw
    return "/lineup"
def notify_lineup_people(d, members, title, body, url="/lineup"):
    for m in members:
        if not m or (m["role"] or "") == "system": continue
        d.execute("INSERT INTO notices(member_id, body) VALUES(?,?)", (m["id"], body))
        try: push_member(d, m, "lineup", title, body, url)
        except Exception as e: app.logger.warning("lineup notify failed: %s", e)
def lineup_rsvp_members(d, eid, states):
    marks = ",".join("?" * len(states))
    return d.execute("""SELECT m.* FROM lineup_rsvps r JOIN members m ON m.id=r.member_id
        WHERE r.event_id=? AND r.state IN (%s) AND COALESCE(m.role,'')!='system'""" % marks, (eid, *states)).fetchall()
def notify_lineup_review(d, event, kind):
    creator = d.execute("SELECT * FROM members WHERE id=?", (event["created_by"],)).fetchone() if event["created_by"] else None
    title = event["title"]
    if kind == "approved":
        body = "Your event %s is on the Lineup." % title
    elif kind == "changes":
        body = "Changes requested for %s. %s" % (title, event["review_note"] or "")
    elif kind == "declined":
        body = "%s was declined. %s" % (title, event["review_note"] or "")
    elif kind == "submitted":
        who = display_first(me()) if me() else "A member"
        body = "%s suggested %s." % (who, title)
        admins = d.execute("SELECT * FROM members WHERE is_admin=1 AND COALESCE(role,'')!='system'").fetchall()
        notify_lineup_people(d, admins, "Lineup suggestion", body.strip(), "/manage/requests")
        return
    elif kind == "official":
        body = "%s is an official Grunions event. Your interest is saved." % title
        notify_lineup_people(d, lineup_rsvp_members(d, event["id"], ("interested",)), "We're official", body, "/lineup/%d" % event["id"])
        return
    elif kind == "dated":
        body = "%s now has dates: %s." % (title, lineup_when_label(event))
        notify_lineup_people(d, lineup_rsvp_members(d, event["id"], ("going", "interested")), "Dates are set", body, "/lineup/%d" % event["id"])
        return
    elif kind == "changed":
        body = "%s has a new date or location." % title
        notify_lineup_people(d, lineup_rsvp_members(d, event["id"], ("going", "interested", "waitlist")), "Event updated", body, "/lineup/%d" % event["id"])
        if creator and (not me() or creator["id"] != me()["id"]):
            notify_lineup_people(d, [creator], "Event updated", body, "/lineup/%d" % event["id"])
        return
    elif kind == "canceled":
        reason = ((event["cancel_reason"] if "cancel_reason" in event.keys() else "") or "").strip()
        body = "%s was cancelled." % title + ((" " + reason) if reason else "")
        people = list(lineup_rsvp_members(d, event["id"], ("going", "interested", "waitlist")))
        if creator and (not me() or creator["id"] != me()["id"]): people.append(creator)
        notify_lineup_people(d, people, "Event cancelled", body, "/lineup/%d" % event["id"])
        return
    else:
        return
    if creator: notify_lineup_people(d, [creator], "Lineup", body.strip(), "/lineup/%d" % event["id"])
def lineup_figure(row):
    """Big figure on the new-event email: Mar 14, or Mar for a month-only date."""
    try: day = dt.date.fromisoformat(str(row["date"])[:10])
    except (TypeError, ValueError): return "New"
    precision = row["date_precision"] if "date_precision" in row.keys() and row["date_precision"] else "exact"
    return day.strftime("%b") if precision == "month" else "%s %d" % (day.strftime("%b"), day.day)
def ensure_lineup_emails(d):
    d.execute("""CREATE TABLE IF NOT EXISTS lineup_emails(id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL,
        sent_at TEXT, sent_by INTEGER, kind TEXT, note TEXT, sent INTEGER DEFAULT 0)""")
def lineup_email_log(d, eid):
    """Every time this event was emailed: when, by whom, how many, and the note."""
    ensure_lineup_emails(d)
    out = []
    for r in d.execute("""SELECT l.*, m.first, m.preferred_first, m.last FROM lineup_emails l LEFT JOIN members m ON m.id=l.sent_by
            WHERE l.event_id=? ORDER BY l.id DESC""", (eid,)):
        who = (display_first(r) + " " + (r["last"] or "")[:1] + ".") if r["first"] else ""
        what = {"auto": "When posted", "manual": "Everyone", "test": "Test", "cancelled": "Cancelled"}.get(r["kind"] or "", "Everyone")
        out.append({"when": fmt_stamp(r["sent_at"]), "who": who, "what": what, "n": r["sent"] or 0, "note": r["note"] or ""})
    return out
app.jinja_env.globals.update(lineup_email_log=lambda eid: lineup_email_log(db(), eid))
def announce_lineup_event(d, eid, actor_id=None, base=None, only=None, manual=False, note=""):
    """A Lineup event just went up: tell the club once (in-app notice, push with the banner, and an email with
    the banner). Everyone gets it, the person who posted it too. Each member gets it at most once per event."""
    row = lineup_event_row(d, eid)
    if not row or (row["status"] or "") != "published": return 0
    base = base or app_base()
    url = "/lineup/%d" % eid
    when = lineup_when_label(row)
    place = (row["venue"] or row["city"] or "").strip()
    image = (base + "/public-image/e/%d" % eid) if _stored_file(row["banner"] or "") else ""
    title = row["title"]
    body = "%s · %s" % (title, when) if when else title
    names = lineupfeed.host_list(row["host_org"] if "host_org" in row.keys() else "")
    if not names and (row["hosting"] or "") == "Hosting": names = [org_name()]
    names += [n for n in lineupfeed.host_list(row["host_orgs"] if "host_orgs" in row.keys() else "") if n not in names]
    hosts = lineupfeed.host_summary(names) if names else ""
    vol = ((row["volunteer_link"] if "volunteer_link" in row.keys() else "") or "").strip()
    kind = mailhtml.new_event_label(((row["type_custom"] if "type_custom" in row.keys() else "") or "").strip()
                                    or (row["event_type"] if "event_type" in row.keys() else ""))
    hero = components.event_tone(row["event_type"] if "event_type" in row.keys() else "lineup", False, components.row_color(row))
    sent = 0
    note = (note or "").strip()[:1000]
    sender = d.execute("SELECT * FROM members WHERE id=?", (actor_id,)).fetchone() if actor_id else None
    note_by = ("Note from %s" % display_first(sender)) if sender else "Note"
    people = d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system'" + (" AND id=?" if only else ""), ((only,) if only else ())).fetchall()
    for m in people:
        if not manual:
            if not claim_notice(d, m["id"], "lineup_new:%d" % eid): continue
            d.execute("INSERT INTO notices(member_id, body) VALUES(?,?)", (m["id"], "New on the Lineup: %s" % body))
            try: push_member(d, m, "lineup", "New on the Lineup", body, url, image)
            except Exception as e: app.logger.warning("lineup push failed: %s", e)
        if m["email"] and (only or not ("lineup_email" in m.keys() and m["lineup_email"] == 0)):
            rows = [("WHEN", when)] + ([("WHERE", place)] if place else [])
            if hosts: rows.append(("HOSTED BY", hosts))
            if row["cost"]: rows.append(("COST", str(row["cost"])))
            text = "%s is on the %s Lineup.\n\n%s%s%s%s\n\nI'm going: %s?rsvp=going\nInterested: %s?rsvp=interested\nView the event: %s%s\n\nTurn Lineup emails off: %s/notifications" % (
                title, org_name(), ("%s: %s\n\n" % (note_by, note)) if note else "", when, ("\n" + place) if place else "",
                ("\nHosted by " + hosts) if hosts else "", base + url, base + url, base + url,
                ("\nVolunteer: " + vol) if vol else "", base)
            try:
                html = mailhtml.lineup_new_html(base, display_first(m), title, lineup_figure(row), rows, image, base + url,
                                                base + "/notifications", org_name(), note=note, note_by=note_by, hero=hero, kind=kind,
                                                volunteer=vol)
                send_email(m["email"], "%s · %s: %s" % (org_name(), kind, title), text, html=html)
                sent += 1
            except Exception as exc:
                app.logger.warning("lineup email to member %s failed: %s", m["id"], exc)
    ensure_lineup_emails(d)
    d.execute("INSERT INTO lineup_emails(event_id, sent_at, sent_by, kind, note, sent) VALUES(?,?,?,?,?,?)",
              (eid, stamp_pt(), actor_id, "test" if only else ("manual" if manual else "auto"), note, sent))
    d.commit()
    app.logger.warning("lineup announce event %s: %d sent%s", eid, sent, " (manual)" if manual else "")
    return sent
def email_lineup_cancelled(d, eid, actor_id=None, base=None):
    """The event was cancelled: email everyone who gets Lineup emails (the same people the event was
    announced to), with the reason. Logged with the event's other emails."""
    row = lineup_event_row(d, eid)
    if not row or (row["status"] or "") != "canceled": return 0
    base = base or app_base()
    url = base + "/lineup/%d" % eid
    when = lineup_when_label(row)
    place = (row["venue"] or row["city"] or "").strip()
    reason = (row["cancel_reason"] or "").strip()
    try: figure = lineup_figure(row)
    except Exception: figure = ""
    sent = 0
    for m in d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system' AND COALESCE(email,'')!=''").fetchall():
        if "lineup_email" in m.keys() and m["lineup_email"] == 0: continue
        text = "Hi %s,\n\n%s has been cancelled.%s\n\n%s%s\n\nView the event: %s\n\nTurn Lineup emails off: %s/notifications\n" % (
            display_first(m), row["title"], ("\n\n" + reason) if reason else "", when, ("\n" + place) if place else "", url, base)
        try:
            html = mailhtml.event_cancelled_html(base, display_first(m), row["title"], when, place, reason, url, org_name(), figure)
            send_email(m["email"], "%s · Cancelled: %s" % (org_name(), row["title"]), text, html=html)
            sent += 1
        except Exception as exc:
            app.logger.warning("lineup cancel email to member %s failed: %s", m["id"], exc)
    ensure_lineup_emails(d)
    d.execute("INSERT INTO lineup_emails(event_id, sent_at, sent_by, kind, note, sent) VALUES(?,?,?,?,?,?)",
              (eid, stamp_pt(), actor_id, "cancelled", reason, sent))
    d.commit()
    return sent
def email_lineup_cancelled_later(eid, actor_id):
    base = app_base()
    def run():
        try:
            with app.app_context():
                d2 = open_db()
                try: email_lineup_cancelled(d2, eid, actor_id, base)
                finally: d2.close()
        except Exception as e:
            app.logger.warning("lineup cancel email failed: %s", e)
    if app.config.get("TESTING") or os.environ.get("GRUNIONS_SYNC_PUSH") or "PYTEST_CURRENT_TEST" in os.environ:
        run()
    else:
        threading.Thread(target=run, daemon=True).start()
def announce_lineup_later(eid, actor_id, only=None, manual=False, note=""):
    """Send after the reply, so publishing feels instant (same pattern as poll emails)."""
    base = app_base()
    def run():
        try:
            with app.app_context():
                d2 = open_db()
                try: announce_lineup_event(d2, eid, actor_id, base, only=only, manual=manual, note=note)
                finally: d2.close()
        except Exception as e:
            app.logger.warning("lineup announce failed: %s", e)
    if app.config.get("TESTING") or os.environ.get("GRUNIONS_SYNC_PUSH") or "PYTEST_CURRENT_TEST" in os.environ:
        run()
    else:
        threading.Thread(target=run, daemon=True).start()
def apply_lineup_side_effects(d, info, before):
    row = lineup_event_row(d, info["id"])
    if info.get("status") == "published" and (not before or (before["status"] or "") != "published"):
        d.commit(); announce_lineup_later(info["id"], me()["id"] if me() else None)
    if info.get("submitted"): notify_lineup_review(d, row, "submitted")
    if info.get("promoted"): notify_lineup_review(d, row, "official")
    if info.get("dates_set"): notify_lineup_review(d, row, "dated")
    elif info.get("date_changed"): notify_lineup_review(d, row, "changed")
    if info.get("canceled"): notify_lineup_review(d, row, "canceled")
    return row
def set_lineup_rsvp(d, row, action):
    if (row["status"] or "") != "published": abort(400)
    eid, mid = row["id"], me()["id"]
    if action == "clear":
        prev = d.execute("SELECT state FROM lineup_rsvps WHERE event_id=? AND member_id=?", (eid, mid)).fetchone()
        d.execute("DELETE FROM lineup_rsvps WHERE event_id=? AND member_id=?", (eid, mid))
        if prev and prev["state"] == "going": _promote_waitlist(d, row)
        return
    if action not in ("interested", "going", "notgoing"): abort(400)
    state = action
    if action == "going":
        deadline = (row["reg_deadline"] or "")[:10]
        if deadline and deadline < today_pt().isoformat():
            raise ValueError("Registration is closed.")
        cap = row["capacity"]
        already = d.execute("SELECT state FROM lineup_rsvps WHERE event_id=? AND member_id=?", (eid, mid)).fetchone()
        going_now = d.execute("SELECT COUNT(*) FROM lineup_rsvps WHERE event_id=? AND state='going' AND member_id!=?", (eid, mid)).fetchone()[0]
        if cap and going_now >= cap and not (already and already["state"] == "going"):
            state = "waitlist"
    going_col = 1 if state == "going" else 0
    prev = d.execute("SELECT state FROM lineup_rsvps WHERE event_id=? AND member_id=?", (eid, mid)).fetchone()
    d.execute("""INSERT INTO lineup_rsvps(event_id, member_id, going, state) VALUES(?,?,?,?)
        ON CONFLICT(event_id, member_id) DO UPDATE SET going=excluded.going, state=excluded.state, at=CURRENT_TIMESTAMP""",
        (eid, mid, going_col, state))
    if prev and prev["state"] == "going" and state != "going": _promote_waitlist(d, row)
def _promote_waitlist(d, row):
    cap = row["capacity"]
    if not cap: return
    going_now = d.execute("SELECT COUNT(*) FROM lineup_rsvps WHERE event_id=? AND state='going'", (row["id"],)).fetchone()[0]
    if going_now >= cap: return
    nxt = d.execute("""SELECT member_id FROM lineup_rsvps WHERE event_id=? AND state='waitlist' ORDER BY at, member_id LIMIT 1""", (row["id"],)).fetchone()
    if not nxt: return
    d.execute("UPDATE lineup_rsvps SET state='going', going=1 WHERE event_id=? AND member_id=?", (row["id"], nxt["member_id"]))
    member = d.execute("SELECT * FROM members WHERE id=?", (nxt["member_id"],)).fetchone()
    notify_lineup_people(d, [member], "You're in", "A spot opened for %s. You're going." % row["title"], "/lineup/%d" % row["id"])
def lineup_template_ctx(d, mode, values, event_id=None, banner=""):
    types = list(lineupfeed.MEMBER_TYPE_LABELS if not can_host_practice() else lineupfeed.EVENT_TYPE_LABELS)
    cities = [r[0] for r in d.execute("SELECT DISTINCT trim(city) FROM lineup_events WHERE trim(COALESCE(city,''))!='' ORDER BY 1")]
    return dict(event_types=types, values=values, mode=mode, event_id=event_id, banner=banner or "",
        organizer=can_host_practice(), save_label=("Submit" if mode == "suggest" else "Save"), sports_row=None, cities=cities)
def _place_fold(text):
    """High School and HS match the same query."""
    n = " ".join(str(text or "").casefold().split())
    return n.replace("high school", "hs").replace("middle school", "ms").replace("elementary school", "es")
def _place_hit(q, name, detail=""):
    needle = _place_fold(q)
    if not needle: return False
    blob = _place_fold(name) + " " + _place_fold(detail)
    if needle in blob: return True
    return all(part in blob for part in needle.split())
def _place_add(rows, name, detail, address="", map_url="", business=None):
    name = " ".join(str(name or "").split())[:120]
    detail = " ".join(str(detail or "").split())[:180]
    address = " ".join(str(address or detail or "").split())[:300]
    map_url = str(map_url or "").strip()[:300]
    business = name if business is None else " ".join(str(business or "").split())[:120]
    if not name: return
    if any(name.casefold() == row["name"].casefold() and detail.casefold() == row["detail"].casefold() for row in rows): return
    rows.append({"name": name, "detail": detail, "address": address, "map": map_url, "business": business, "verified": True})
def local_places(d, q, sport=""):
    """Club venues and pools first, then places the club has already saved."""
    rows = []
    if d is not None:
        try:
            import clubadmin
            for venue in clubadmin.venue_suggestions(d, q, sport):
                _place_add(rows, venue["name"], venue["address"] or "", venue["address"] or "")
        except Exception:
            pass
    for place in POOLS:
        if _place_hit(q, place["name"], place["address"]):
            _place_add(rows, place["name"], place["address"])
    if d is not None:
        for row in d.execute("""SELECT location FROM practices
            WHERE trim(COALESCE(location,''))!='' GROUP BY lower(trim(location))
            ORDER BY MAX(date) DESC LIMIT 24"""):
            known = pool_place(row["location"])
            name = known["name"] if known else row["location"]
            detail = known["address"] if known else ""
            if _place_hit(q, name, detail): _place_add(rows, name, detail)
        for row in d.execute("""SELECT city, venue FROM lineup_events
            WHERE trim(COALESCE(city,''))!='' GROUP BY lower(trim(city))
            ORDER BY MAX(date) DESC LIMIT 24"""):
            if _place_hit(q, row["city"], row["venue"] or ""):
                _place_add(rows, row["city"], row["venue"] or "")
    return rows
# Club home is Huntington Beach / Westminster. Search biases here unless a practice or event pin is known.
HOME_LNG, HOME_LAT = -118.02, 33.75
OC_VIEWBOX = "-118.15,33.95,-117.40,33.40"
_MAPBOX_OPEN = None
def place_proximity(lat, lng):
    """Attribute for a place field. Empty when this practice or event has no pin yet."""
    try:
        if lat is None or lng is None: return Markup("")
        lat, lng = float(lat), float(lng)
    except (TypeError, ValueError):
        return Markup("")
    if not (-90 <= lat <= 90 and -180 <= lng <= 180): return Markup("")
    return Markup(' data-proximity="%.5f,%.5f"' % (lng, lat))
app.jinja_env.globals.update(place_proximity=place_proximity)
def _proximity_pair(raw):
    parts = str(raw or "").split(",")
    if len(parts) != 2: return (HOME_LNG, HOME_LAT)
    try:
        lng, lat = float(parts[0]), float(parts[1])
    except ValueError:
        return (HOME_LNG, HOME_LAT)
    if not (-180 <= lng <= 180 and -90 <= lat <= 90): return (HOME_LNG, HOME_LAT)
    return (lng, lat)
def _session_token(raw):
    token = "".join(ch for ch in str(raw or "") if ch.isalnum() or ch == "-")[:80]
    return token if len(token) >= 8 else ""
def search_session_allowed(session):
    """One Mapbox Search Box session counts as one call against the shared daily cap."""
    token = _session_token(session) or secrets.token_hex(16)
    d = db()
    if d.execute("SELECT 1 FROM search_sessions WHERE token=?", (token,)).fetchone():
        return True
    if not SqliteRouteCap(MAPBOX_DAILY_CAP).try_take(now_pt()):
        return False
    d.execute("INSERT OR IGNORE INTO search_sessions(token, day) VALUES(?,?)", (token, today_pt().isoformat()))
    d.commit()
    return True
def _mapbox_json(url):
    opener = _MAPBOX_OPEN or urllib.request.urlopen
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with opener(req, timeout=4) as resp:
            return json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        code = getattr(e, "code", 0) or 0
        try: e.close()
        except Exception: pass
        app.logger.info("mapbox search failed: %s", code)
    except Exception:
        app.logger.info("mapbox search failed: unavailable")
    return None
def _mapbox_suggest_call(q, session, lng, lat, country):
    params = {
        "q": q, "access_token": MAPBOX_TOKEN, "session_token": _session_token(session),
        "limit": "5", "types": "poi,address", "language": "en",
        "proximity": "%.5f,%.5f" % (lng, lat),
    }
    if country: params["country"] = country
    url = "https://api.mapbox.com/search/searchbox/v1/suggest?" + urllib.parse.urlencode(params)
    data = _mapbox_json(url)
    if data is None: return None
    return data.get("suggestions") or []
def mapbox_suggest(q, session, proximity):
    """Search Box suggestions. None means use Nominatim (no token, daily cap, or outage)."""
    if not MAPBOX_TOKEN: return None
    session = _session_token(session) or secrets.token_hex(16)
    if not search_session_allowed(session): return None
    lng, lat = _proximity_pair(proximity)
    suggestions = _mapbox_suggest_call(q, session, lng, lat, "us")
    if suggestions is None: return None
    if not suggestions:
        suggestions = _mapbox_suggest_call(q, session, lng, lat, "") or []
    rows = []
    for item in suggestions:
        name = " ".join(str(item.get("name_preferred") or item.get("name") or "").split())
        detail = " ".join(str(item.get("place_formatted") or "").split())
        full = " ".join(str(item.get("full_address") or "").split())
        address = full or " ".join(x for x in (str(item.get("address") or "").strip(), detail) if x)
        before = len(rows)
        _place_add(rows, name, detail or address, address, business=item.get("name") or name)
        if len(rows) > before:
            rows[-1]["id"] = str(item.get("mapbox_id") or "")
    return rows
def mapbox_retrieve(mapbox_id, session):
    session = _session_token(session) or secrets.token_hex(16)
    if not MAPBOX_TOKEN or not search_session_allowed(session): return None
    safe = "".join(ch for ch in str(mapbox_id or "") if ch.isalnum() or ch in "._-~")
    if not safe: return None
    params = urllib.parse.urlencode({"access_token": MAPBOX_TOKEN, "session_token": session})
    url = "https://api.mapbox.com/search/searchbox/v1/retrieve/%s?%s" % (urllib.parse.quote(safe), params)
    data = _mapbox_json(url) or {}
    features = data.get("features") or []
    if not features: return None
    props = features[0].get("properties") or {}
    name = " ".join(str(props.get("name") or "").split())
    full = " ".join(str(props.get("full_address") or "").split())
    detail = " ".join(str(props.get("place_formatted") or "").split())
    if not name and not full: return None
    out = {"name": name or full.split(",")[0], "detail": detail, "address": full or detail or name,
           "business": name, "verified": True, "id": safe}
    try:
        lng, lat = (features[0].get("geometry") or {}).get("coordinates")[:2]
        out["lat"], out["lng"] = round(float(lat), 6), round(float(lng), 6)
    except (TypeError, ValueError, IndexError):
        pass
    return out
def mapbox_calls_today():
    row = db().execute("SELECT calls FROM route_budget WHERE day=?", (today_pt().isoformat(),)).fetchone()
    return int(row["calls"]) if row else 0
def nominatim_places(q):
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({
        "q": q, "format": "jsonv2", "limit": "5", "addressdetails": "1",
        "viewbox": OC_VIEWBOX, "bounded": "0"})
    req = urllib.request.Request(url, headers={"User-Agent": "GrunionsWaterPolo/1.0 (team practice map)", "Accept": "application/json"})
    rows = []
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode() or "[]")
        for item in data:
            disp = " ".join(str(item.get("display_name") or "").split())
            business = " ".join(str(item.get("name") or "").split())
            name = business or disp.split(",")[0].strip()
            detail = disp
            if name and detail.casefold().startswith(name.casefold()):
                detail = detail[len(name):].lstrip(" ,")
            lat, lon = item.get("lat"), item.get("lon")
            map_url = ("https://www.google.com/maps/search/?api=1&query=%s,%s" % (lat, lon)) if lat and lon else ""
            _place_add(rows, name, detail, map_url=map_url, business=business)
    except Exception as e:
        app.logger.info("place suggest failed: %s", e)
    return rows
def suggest_places(q, d=None, session="", proximity="", sport=""):
    """Up to five places. Saved club venues come before Mapbox, then Nominatim if the cap is spent."""
    q = " ".join(str(q or "").split())
    if len(q) < 3 or q.lower().startswith(("http://", "https://")): return []
    lng, lat = _proximity_pair(proximity)
    key = "suggest4:%s|%s|%s|%.3f,%.3f" % (_session_token(session) or "-", q.casefold(), (sport or "").casefold(), lng, lat)
    if key in _GEO_CACHE: return _GEO_CACHE[key]
    rows = local_places(d, q, sport)[:5]
    remote = None
    if len(rows) < 5 and MAPBOX_TOKEN:
        remote = mapbox_suggest(q, session, "%.5f,%.5f" % (lng, lat))
    if remote is None and len(rows) < 5:
        remote = nominatim_places(q)
    for item in remote or []:
        if len(rows) >= 5: break
        before = len(rows)
        _place_add(rows, item["name"], item.get("detail") or "", item.get("address") or "", item.get("map") or "", item.get("business"))
        if len(rows) > before and item.get("id"):
            rows[-1]["id"] = item["id"]
    _GEO_CACHE[key] = rows[:5]
    return rows[:5]
def _save_lineup(d, existing=None):
    form = _form_last()
    banner = None
    f = request.files.get("banner") if request.files else None
    if f and f.filename: banner = save_banner(f)
    try:
        info = lineupfeed.save_event(d, form, me(), can_host_practice(), existing=existing, banner=banner,
            banner_clear=form.get("banner_clear") == "1", parse_date=parse_date)
    except PermissionError:
        abort(403)
    apply_place_pick(d, info["id"])
    apply_volunteer_link(d, info["id"])
    apply_lineup_side_effects(d, info, existing)
    cat = d.execute("SELECT slug FROM lineup_categories c JOIN lineup_events e ON e.category_id=c.id WHERE e.id=?", (info["id"],)).fetchone()
    slug = cat["slug"] if cat else ""
    sport = " ".join((request.form.get("sport") or "").split())[:40]
    if form.get("line_sport_on"):
        picked = []
        for x in request.form.getlist("line_sport"):
            x = " ".join(x.split())[:40]
            if x and x not in picked: picked.append(x)
        sport_value = ", ".join(picked)
        sport = picked[0] if picked else ""
    else:
        sport_value = sport or "Water Polo"
    try:
        import clubadmin
        extra_levels = clubadmin.level_slugs(d, sport or "Water Polo", include_archived=True)
    except Exception:
        extra_levels = []
    levels = sports.pack_levels(request.form.getlist("level"), extra_levels)
    divs, custom = sports.pack_divisions(request.form.getlist("division"), request.form.get("division_custom"))
    comp = sports.pack_format(request.form.get("comp_format")) if slug == "travel" else ""
    d.execute("UPDATE lineup_events SET skill_levels=?, divisions=?, division_custom=?, comp_format=?, sport=? WHERE id=?",
              (levels, divs, custom, comp, sport_value, info["id"]))
    d.commit()
    return info
@app.route("/api/places")
@login_required
def api_places():
    return jsonify(suggest_places(request.args.get("q"), db(), request.args.get("session") or "", request.args.get("proximity") or "", request.args.get("sport") or ""))
@app.route("/api/places/retrieve")
@login_required
def api_places_retrieve():
    row = mapbox_retrieve(request.args.get("id") or "", request.args.get("session") or "")
    return jsonify(row or {})
@app.route("/manage/usage")
@login_required
def usage_page():
    if not is_club_admin(): abort(403)
    return redirect(url_for("tools_usage"), 301)
MAPBOX_FREE_MONTHLY = max(1, int(os.environ.get("MAPBOX_FREE_MONTHLY") or 100000))
@app.route("/manage/tools/usage")
@login_required
def tools_usage():
    """Tools › Usage (Figma 61 · M4.4): calls today vs yesterday, last 7 days, this month vs the free tier, by use."""
    if not is_club_admin(): abort(403)
    d = db(); today = today_pt()
    def day_calls(day):
        row = d.execute("SELECT calls FROM route_budget WHERE day=?", (day.isoformat(),)).fetchone()
        return int(row["calls"]) if row else 0
    calls, yday = day_calls(today), day_calls(today - dt.timedelta(days=1))
    diff = calls - yday
    bars = [("MTWTFSS"[(today - dt.timedelta(days=k)).weekday()], day_calls(today - dt.timedelta(days=k))) for k in range(6, -1, -1)]
    month0 = today.replace(day=1).isoformat()
    month_calls = d.execute("SELECT COALESCE(SUM(calls),0) FROM route_budget WHERE day>=?", (month0,)).fetchone()[0]
    rows = dict(d.execute("SELECT purpose, SUM(calls) FROM route_usage WHERE day>=? GROUP BY purpose", (month0,)).fetchall())
    uses = [(label, str(rows.get(key, 0))) for key, label in ROUTE_PURPOSES]
    nxt = (today.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return page(T["usage"], tab="manage", calls=str(calls), delta=("%+d vs yesterday" % diff) if (calls or yday) else "",
                bars=bars, month_calls=str(month_calls), pct=int(round(100.0 * month_calls / MAPBOX_FREE_MONTHLY)),
                free_label=("%dK" % (MAPBOX_FREE_MONTHLY // 1000)) if MAPBOX_FREE_MONTHLY >= 1000 else str(MAPBOX_FREE_MONTHLY),
                uses=uses, uses_tracked=bool(rows), cap=MAPBOX_DAILY_CAP, resets="%s %d" % (nxt.strftime("%b"), nxt.day))
@app.route("/manage/pricing", methods=["GET", "POST"])
@admin_required
def manage_pricing():
    """Regular schedule, prices, and the free-trial offer. Nothing here creates a practice."""
    d = db()
    if request.method == "POST":
        try:
            publicfeed.save_form(d, request.form)
            d.commit()
            flash("Saved", "toast")
            return redirect("/manage/pricing")
        except ValueError as exc:
            flash(str(exc))
    settings = publicfeed.load(d)
    pricing = settings["pricing"]
    return page(ui.ADMIN_NAV + publicfeed.SETTINGS_PAGE, tab="admin", s=settings, slots=publicfeed.form_slots(settings),
        day_names=publicfeed.DAY_SHORT, offer=publicfeed.public_view(settings),
        pass_row=publicfeed._first(pricing.get("passes")), fee_row=publicfeed._first(pricing.get("fees")),
        pay_nav=sportspay.nav("schedule"))
def _pay_page(body, active):
    return page(ui.ADMIN_NAV + "{{ admin_page('Sports & pricing', 'Sports, plans, and paid memberships. The free-trial offer stays on Schedule.') }}" + sportspay.nav(active) + body, tab="admin")
@app.route("/manage/pricing/sports", methods=["GET", "POST"])
@admin_required
def manage_pay_sports():
    d = db()
    if request.method == "POST":
        action = request.form.get("action") or ""
        name = " ".join((request.form.get("name") or "").split())[:40]
        body = request.form.get("governing_body") or "none"
        if body not in dict(sportspay.BODIES):
            body = "none"
        acts = [item for item in request.form.getlist("activity") if item in dict(sportspay.ACTIVITIES)] or ["practice"]
        if action == "add" and name:
            slug = "-".join(name.lower().split())[:40] or "sport"
            d.execute("""INSERT INTO org_sports(slug, name, governing_body, activities, active)
                VALUES(?,?,?,?,1)""", (slug, name, body, ",".join(acts)))
            d.commit()
            flash("Saved", "toast")
        elif action in ("save", "archive"):
            sid = request.form.get("sport_id", type=int)
            if action == "archive":
                d.execute("UPDATE org_sports SET archived=1, active=0, is_default=0 WHERE id=?", (sid,))
            else:
                if request.form.get("is_default") == "1":
                    d.execute("UPDATE org_sports SET is_default=0")
                d.execute("""UPDATE org_sports SET name=?, governing_body=?, activities=?, active=?, is_default=?
                    WHERE id=?""", (name, body, ",".join(acts), 1 if request.form.get("active") == "1" else 0,
                                    1 if request.form.get("is_default") == "1" else 0, sid))
            d.commit()
            flash("Saved", "toast")
        return redirect("/manage/pricing/sports")
    return _pay_page(sportspay.sports_page(sportspay.sports(d, include_archived=False)), "sports")
@app.route("/manage/pricing/plans", methods=["GET", "POST"])
@admin_required
def manage_pay_plans():
    d = db()
    if request.method == "POST":
        pid = request.form.get("plan_id", type=int)
        plan = d.execute("SELECT * FROM payment_plans WHERE id=?", (pid,)).fetchone()
        if plan:
            kind = request.form.get("kind") if request.form.get("kind") in dict(sportspay.PLAN_KINDS) else plan["kind"]
            provider = request.form.get("provider_id", type=int)
            prov = d.execute("SELECT kind FROM payment_providers WHERE id=?", (provider,)).fetchone() if provider else None
            if prov and prov["kind"] == "stripe":
                flash("Stripe is not available.")
            else:
                d.execute("""UPDATE payment_plans SET name=?, kind=?, provider_id=?, external_url=?, sports=?, activities=?, active=?
                    WHERE id=?""", (
                        " ".join((request.form.get("name") or plan["name"]).split())[:80], kind, provider,
                        (request.form.get("external_url") or "").strip()[:300],
                        (request.form.get("sports") or "").strip()[:120],
                        (request.form.get("activities") or "").strip()[:80],
                        1 if request.form.get("active") == "1" else 0, pid))
                raw = (request.form.get("amount") or "").strip().replace("$", "")
                effective = (request.form.get("effective_on") or "").strip()
                if raw and effective:
                    cents = int(round(float(raw) * 100))
                    d.execute("INSERT INTO payment_prices(plan_id, amount_cents, effective_on) VALUES(?,?,?)", (pid, cents, effective))
                d.commit()
                flash("Saved", "toast")
        return redirect("/manage/pricing/plans")
    plan_rows = sportspay.plans(d)
    price_rows = d.execute("SELECT * FROM payment_prices ORDER BY effective_on").fetchall()
    return _pay_page(sportspay.plans_page(plan_rows, price_rows, sportspay.providers(d)), "plans")
@app.route("/manage/pricing/providers", methods=["GET", "POST"])
@admin_required
def manage_pay_providers():
    d = db()
    if request.method == "POST":
        if request.form.get("gate") == "1" or request.form.get("action") == "gate":
            sportspay.set_require_rsvp(d, request.form.get("require_rsvp") == "1")
            d.commit()
            flash("Saved", "toast")
        else:
            pid = request.form.get("provider_id", type=int)
            row = d.execute("SELECT * FROM payment_providers WHERE id=?", (pid,)).fetchone()
            if row and row["kind"] == "stripe":
                flash("Stripe is not available.")
            elif row:
                d.execute("UPDATE payment_providers SET active=? WHERE id=?", (1 if request.form.get("active") == "1" else 0, pid))
                d.commit()
                flash("Saved", "toast")
        return redirect("/manage/pricing/providers")
    return _pay_page(sportspay.providers_page(sportspay.providers(d), sportspay.require_rsvp(d)), "providers")
@app.route("/manage/pricing/membership", methods=["GET", "POST"])
@admin_required
def manage_pay_membership():
    d = db()
    if request.method == "POST" and request.form.get("action") == "verify_check":
        try:
            sportspay.verify_check(d, request.form.get("check_id", type=int), me(), today_pt().isoformat())
            d.commit()
            flash("Saved", "toast")
        except ValueError as exc:
            flash(str(exc))
        return redirect("/manage/pricing/membership")
    checks = []
    for row in sportspay.pending_checks(d):
        who = ("%s %s" % (row["preferred_first"] or row["first"], row["last"] or "")).strip()
        checks.append('<form method=post class=card><input type=hidden name=action value=verify_check><input type=hidden name=check_id value="%d">{{ csrf_field() }}<p>%s · %s</p><button class="rg-btn primary" type=submit>Verify payment</button></form>' % (row["id"], escape(who), escape(row["plan_name"] or "Plan")))
    body = sportspay.membership_page(sportspay.membership_rows(d)) + "".join(checks)
    return _pay_page(body, "membership")
@app.route("/practices/<int:pid>/participate", methods=["GET", "POST"])
@login_required
def participate(pid):
    """Payment choices for one practice. Nothing is charged and no RSVP is written here."""
    d = db()
    practice = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
    if not practice:
        abort(404)
    if request.method == "POST" and request.form.get("action") == "paid":
        sportspay.record_check(d, me()["id"], pid, request.form.get("plan_id", type=int), "Athlete reported payment")
        d.commit()
        flash("Payment verification needed. Once your payment is confirmed, you can complete your registration.")
        return redirect("/practices/%d/participate" % pid)
    choice = sportspay.decide(d, me(), practice, today_pt().isoformat())
    if choice["allow"]:
        return redirect("/practices/%d" % pid)
    pending = d.execute("SELECT 1 FROM payment_checks WHERE member_id=? AND practice_id=? AND status='pending'", (me()["id"], pid)).fetchone()
    when = "%s · %s" % (fmt_d(practice["date"]), fmt_span(practice["start"], practice["end"]))
    body = sportspay.participate_page(choice, practice_title(practice), when)
    if pending:
        body = "<h1>Payment Verification Needed</h1><p>Once your payment is confirmed, you can complete your registration.</p>" + body
    return page(body, tab="")
def _widget_payload(d, event_limit=None):
    payload = publicfeed.build_feed(d, publicfeed.load(d), practice_title, wall_pt(), org_name(), event_limit=event_limit)
    payload["kicker"] = org_name()
    payload["club_title"] = club_display_name() if "club_display_name" in globals() else org_name()
    payload["join_url"] = signup_url()
    payload["join_label"] = "Join the team"
    return payload
@app.route("/api/public/feed")
def public_feed_api():
    """Read-only public cards. Unpublished widgets, names, and photos stay out."""
    d = db()
    data = publicfeed.load(d)
    if not (data.get("widget") or {}).get("enabled"):
        abort(404)
    body = publicfeed.feed_body(d, data, practice_title, wall_pt(), org_name())
    resp = Response(body, mimetype="application/json")
    resp.headers["Cache-Control"] = "public, max-age=30"
    return resp
@app.route("/widget")
def widget_frame():
    """Embeddable schedule. Host page styles cannot reach this document."""
    preview = request.args.get("preview") == "1"
    if preview and not (me() and me()["is_admin"]):
        abort(404)
    d = db()
    data = publicfeed.load(d)
    if not (data.get("widget") or {}).get("enabled") and not preview:
        abort(404)
    theme = request.args.get("theme")
    preview_limit = 4 if preview else None
    html = publicfeed.widget_document(_widget_payload(d, preview_limit), theme if theme in ("night", "day") else None, preview=preview)
    resp = Response(html, mimetype="text/html; charset=utf-8")
    resp.headers["Content-Security-Policy"] = "frame-ancestors *"
    resp.headers["Cache-Control"] = "private, no-store" if preview else "public, max-age=30"
    return resp
@app.after_request
def _security_headers(resp):
    """Standard browser protections. The widget sets its own framing rules, so leave those alone."""
    h = resp.headers
    if request.is_secure: h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    h.setdefault("Permissions-Policy", "camera=(), microphone=(), payment=(), geolocation=(self)")
    if request.path != "/widget" and not request.path.startswith("/e/"):
        h.setdefault("X-Frame-Options", "SAMEORIGIN")
        h.setdefault("Content-Security-Policy", "base-uri 'self'; object-src 'none'; frame-ancestors 'self'; form-action 'self' https://accounts.google.com")
    return resp
@app.after_request
def _widget_can_be_framed(resp):
    # The public schedule and its signed-out event pages live inside the club's website. Neither has anything
    # a signed-in person can act on (a signed-in visitor to /e/ is sent to the real page, which can't be framed).
    if request.path == "/widget" or (request.path.startswith("/e/") and resp.status_code == 200):
        resp.headers["Content-Security-Policy"] = "frame-ancestors *"
        resp.headers.pop("X-Frame-Options", None)
    if request.path.startswith("/static/fonts/") or request.path == "/static/email-mark.png":
        resp.headers["Access-Control-Allow-Origin"] = "*"  # mail clients load the brand fonts cross-origin
    return resp
def _register_practice(d, raw):
    raw = (raw or "").strip()
    if not raw.startswith("p-") or not raw[2:].isdigit():
        return None
    return d.execute("SELECT * FROM practices WHERE id=?", (int(raw[2:]),)).fetchone()
def _register_facts(d, member):
    if not member:
        return None
    pending = d.execute("SELECT 1 FROM verify_requests WHERE member_id=? AND status='pending' LIMIT 1", (member["id"],)).fetchone()
    return publicfeed.member_facts(member, bool(pending))
@app.route("/register", methods=["GET", "POST"])
def register_for_event():
    """Visitor registration for one session. Nothing is charged, emailed, or started on view."""
    d = db()
    raw = (request.values.get("event") or "").strip()
    practice = _register_practice(d, raw)
    if not practice:
        abort(404)
    if request.method == "GET":
        session["next"] = "/register?event=%s" % raw
    who = me()
    trial = publicfeed.normalize_trial(publicfeed.load(d).get("trial"))
    today = today_pt()
    facts = _register_facts(d, who)
    found = publicfeed.eligibility(trial, facts, today, practice["date"])
    balance = publicfeed.session_balance(d, who["id"], trial) if who else None
    going = None
    if who:
        going = d.execute("SELECT going FROM rsvps WHERE practice_id=? AND member_id=?", (practice["id"], who["id"])).fetchone()
    if request.method == "GET" and who and found["status"] == "ineligible" and not (going and going["going"]):
        # The free-trial path doesn't apply to this member, so this page would dead-end. Open the practice
        # itself, where they can say they're going like any other member.
        session.pop("next", None)
        return redirect("/practices/%d" % practice["id"])
    if request.method == "POST":
        if not who:
            return redirect("/login")
        action = (request.form.get("action") or "").strip()
        before = d.execute("SELECT usawp_status, usawp_valid_until, usawp_number, trial_acknowledged_at, membership_type FROM members WHERE id=?", (who["id"],)).fetchone()
        if action == "claim" and found["status"] == "not_started":
            try:
                start = publicfeed._date(request.form.get("claim_start") or today.isoformat(), "the trial start") or today.isoformat()
                until = publicfeed._date(request.form.get("claim_until"), "the trial end")
            except ValueError as exc:
                flash(str(exc)); return redirect("/register?event=%s" % raw)
            number = (request.form.get("usawp_number") or "").strip()
            if number and not re.fullmatch(r"[0-9]{4,10}", number):
                flash("Membership number must be 4-10 digits."); return redirect("/register?event=%s" % raw)
            d.execute("""UPDATE members SET trial_acknowledged_at=? WHERE id=?
                AND (trial_acknowledged_at IS NULL OR trial_acknowledged_at='')
                AND COALESCE(usawp_status,'')!='verified'""", (start, who["id"]))
            if until:
                d.execute("UPDATE members SET trial_claim_until=? WHERE id=?", (until, who["id"]))
            if number and (before["usawp_status"] or "") != "verified":
                d.execute("UPDATE members SET usawp_number=? WHERE id=?", (number, who["id"]))
                create_verify_request(d, who["id"], update_pending=True)
            d.commit()
            return redirect("/register?event=%s" % raw)
        if action == "confirm":
            fresh = d.execute("SELECT * FROM members WHERE id=?", (who["id"],)).fetchone()
            found = publicfeed.eligibility(trial, _register_facts(d, fresh), today, practice["date"])
            balance = publicfeed.session_balance(d, who["id"], trial)
            covered = found["status"] == "active" and publicfeed.activity_ok(trial, practice["activity_type"] or "practice") and not practice["cancelled"]
            if trial.get("mode") == "sessions" and balance["remaining"] <= 0 and not (going and going["going"]):
                covered = False
            if not covered:
                flash("Registration stays closed until the free-trial requirements are met.")
                return redirect("/register?event=%s" % raw)
            already = bool(going and going["going"])
            d.execute("""INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)
                ON CONFLICT(practice_id, member_id) DO UPDATE SET going=1, at=CURRENT_TIMESTAMP""", (practice["id"], who["id"]))
            publicfeed.sync_trial_hold(d, who["id"], practice["id"], today)
            if not already:
                try:
                    send_practice_signup(d, practice, fresh)
                except Exception:
                    app.logger.exception("signup confirmation failed")
            d.commit()
            return redirect("/register?event=%s&done=1" % raw)
        return redirect("/register?event=%s" % raw)
    state = "signin"
    if who and request.args.get("done") == "1" and going and going["going"]:
        state = "confirmed"
    elif who and going and going["going"] and found["status"] == "active":
        state = "confirmed"
    elif not who:
        state = "signin"
    elif practice["cancelled"] or not publicfeed.activity_ok(trial, practice["activity_type"] or "practice"):
        state = "blocked"
        found = {"status": "ineligible", "label": "Not eligible", "reason": "This session is not covered by the free-trial offer.", "start": "", "end": ""}
    elif found["status"] == "not_started":
        state = "claim"
    elif found["status"] == "pending":
        state = "pending"
    elif found["status"] == "active" and (trial.get("mode") != "sessions" or balance["remaining"] > 0 or (going and going["going"])):
        state = "eligible"
    else:
        state = "blocked"
    when = "%s · %s" % (fmt_d(practice["date"]), fmt_span(practice["start"], practice["end"]))
    return page(publicfeed.REGISTER_PAGE, tab="", title=practice_title(practice), when=when, place=practice["location"] or "",
        state=state, reason=found.get("reason") or "", label=found.get("label") or "", start=found.get("start") or "",
        end=found.get("end") or "", balance=balance, event=raw, today=today.isoformat(), trial_url=TRIAL_JOIN_URL)
WIDGET_PLATFORMS = (("squarespace", "Squarespace"), ("wix", "Wix"), ("wordpress", "WordPress"), ("other", "Other site"))
WIDGET_STEPS = (
    ("squarespace", "Squarespace", ("In Squarespace, add a Code block where the schedule goes.", "Paste, then save the page.", "Done. You never need to paste it again.")),
    ("wix", "Wix", ("In Wix, add Embed Code › Embed HTML where the schedule goes.", "Paste the code and click Update.", "Publish. You never need to paste it again.")),
    ("wordpress", "WordPress", ("In WordPress, add a Custom HTML block where the schedule goes.", "Paste, then update the page.", "Done. You never need to paste it again.")),
    ("other", "Other site", ("Open the page where the schedule goes, in HTML or code view.", "Paste the code and save.", "Done. You never need to paste it again.")),
)
_WIDGET_TOGGLES = ("widget_on", "include_schedule", "show_weekly", "show_pricing", "show_trial", "show_counts")


def _widget_autosave(d):
    """One setting at a time (Figma 62 W1). Returns JSON for the autosave fetch."""
    data = publicfeed.load(d)
    w = dict(data.get("widget") or publicfeed.widget_blank())
    field = request.form.get("field") or ""
    if field in _WIDGET_TOGGLES:
        key = "enabled" if field == "widget_on" else field
        w[key] = request.form.get(field) == "1"
    elif field == "chips" or request.form.get("chips_present"):
        chosen = [slug for slug, _l in publicfeed.CHIPS if slug in request.form.getlist("chips")]
        if "all" not in chosen:
            chosen.insert(0, "all")
        w["chips"] = chosen
        if w.get("default_chip") not in chosen:
            w["default_chip"] = "all"
    elif field == "accent":
        pick = (request.form.get("accent") or "lime").strip().lower()
        w["accent"] = pick if pick in publicfeed.ACCENT_HEX else "lime"
    elif field == "default_chip":
        pick = request.form.get("default_chip") or "all"
        w["default_chip"] = pick if pick in (w.get("chips") or ["all"]) else "all"
    else:
        return jsonify(ok=False), 400
    publicfeed.save_sections(d, widget=w)
    d.commit()
    labels = dict(publicfeed.CHIPS)
    return jsonify(ok=True, toast=("Published" if field == "widget_on" and w["enabled"] else "Unpublished" if field == "widget_on" else "Saved"),
                   reload=field == "widget_on", set={"tabs": _tabs_label(w), "opens": labels.get(w.get("default_chip"), "All"),
                        "accent": dict(components.EVENT_COLORS).get(w.get("accent") or "lime", "Lime")})


def _tabs_label(w):
    labels = [label for slug, label in publicfeed.CHIPS if slug in (w.get("chips") or ["all"])]
    return ", ".join(labels[:2]) + (" +%d" % (len(labels) - 2) if len(labels) > 2 else "")


def _changed_label(d):
    try:
        row = d.execute("SELECT updated_at FROM org_settings WHERE id=1").fetchone()
        raw = (row["updated_at"] if row else "") or ""
        when = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if when.tzinfo is None:
            when = when.replace(tzinfo=dt.timezone.utc)
        local = when.astimezone(PT)
        return "%s %d" % (local.strftime("%b"), local.day)
    except Exception:
        return "today"


@app.route("/manage/widget", methods=["GET", "POST"])
@admin_required
def manage_widget():
    d = db()
    if request.method == "POST":
        if request.headers.get("X-Autosave") == "1":
            return _widget_autosave(d)
        if request.form.get("action") == "message":
            w = dict(publicfeed.load(d).get("widget") or publicfeed.widget_blank())
            w["message_title"] = " ".join((request.form.get("message_title") or "").split())[:80]
            w["message"] = (request.form.get("message") or "").strip().replace("\r\n", "\n")[:600]
            publicfeed.save_sections(d, widget=w); d.commit()
            flash("Saved", "toast")
            return redirect("/manage/widget")
        try:
            parsed = publicfeed.parse_widget(request.form)
            old = (publicfeed.load(d).get("widget") or {})
            for key in ("message_title", "message", "show_weekly", "accent"):
                if key in old and key not in request.form: parsed[key] = old[key]
            if "hide_past" in old:
                parsed["hide_past"] = old["hide_past"]
            if "limit" in old:
                parsed["limit"] = old["limit"]
            publicfeed.save_sections(d, widget=parsed)
            d.commit()
            flash("Saved", "toast")
            return redirect("/manage/widget")
        except ValueError as exc:
            flash(str(exc))
    w = publicfeed.load(d)["widget"]
    payload = _widget_payload(d, 4)
    tones = {"practice": "sun", "scrimmage": "aqua", "game": "tangerine", "competitions": "lavender", "camps": "sky", "trips": "aqua", "community": "mango"}
    events = []
    for item in payload.get("events") or []:
        kind = (item.get("activity") or "").lower()
        events.append({"kicker": item.get("sport") if item.get("chip") == "schedule" else item.get("category"),
                       "title": item.get("title"), "count": item.get("count"),
                       "meta": " · ".join(x for x in (item.get("when"), item.get("place"), item.get("price")) if x),
                       "tone": "graphite" if item.get("cancelled") else tones.get(kind) or tones.get(item.get("chip"), "sun")})
    host = (urllib.parse.urlparse(publicfeed.WIDGET_URL).netloc or "").strip() or "your website"
    return page(ui.T["website"], tab="admin", w=w, events=events, host=host, changed=_changed_label(d),
        chip_choices=publicfeed.CHIPS, tabs_label=_tabs_label(w), accent_label=dict(components.EVENT_COLORS).get(w.get("accent") or "lime", "Lime"), opens_label=dict(publicfeed.CHIPS).get(w.get("default_chip"), "All"),
        embed=publicfeed.embed_snippet(), platforms=WIDGET_PLATFORMS, platform_steps=WIDGET_STEPS, share_url=public_schedule_url())
# ---- Email (Figma 62 · E1–E5) -------------------------------------------------------------
def _email_practices(d):
    rows = d.execute("SELECT * FROM practices WHERE date>=? AND COALESCE(cancelled,0)=0 ORDER BY date, start LIMIT 30", (today_pt().isoformat(),)).fetchall()
    return [{"id": r["id"], "label": "%s · %s · %s" % (fmt_d(r["date"]), fmt_t(r["start"]), r["location"] or ""), "row": r} for r in rows]
def _email_practice_lookup(d):
    cache = {}
    def look(pid):
        if not pid: return None
        if pid not in cache:
            r = d.execute("SELECT * FROM practices WHERE id=?", (int(pid),)).fetchone()
            cache[pid] = None if not r else {"when": "%s · %s" % (fmt_long(r["date"]), fmt_span(r["start"], r["end"])),
                                             "where": r["location"] or "", "status": "Cancelled" if r["cancelled"] else ""}
        return cache[pid]
    return look
def _email_audiences(d):
    import clubadmin
    clubadmin.ensure(d)
    today = today_pt().isoformat()
    nxt = d.execute("SELECT * FROM practices WHERE date>=? AND COALESCE(cancelled,0)=0 ORDER BY date, start LIMIT 1", (today,)).fetchone()
    nxt_info = {"id": nxt["id"], "label": dt.date.fromisoformat(nxt["date"]).strftime("%a")} if nxt else None
    return clubemail.audiences(d, lambda m: clearance(d, m)["ok"], club_sports(d), nxt_info,
                               lambda m: clubadmin.payment_view(d, m["id"], today)["paying"])
def _email_people(d, key):
    for k, label, people in _email_audiences(d):
        if k == key: return label, people
    return "Everyone", []
def _email_render(d, row, first="Eli", dark=True, link=None, pixel="", unsub=""):
    return clubemail.render(clubemail.blocks_of(row), first=first, practice_lookup=_email_practice_lookup(d),
                            link=link or (lambda u: u if u.startswith("http") else app_base() + u), pixel=pixel, unsub=unsub,
                            club=org_name(), address=(os.environ.get("CLUB_ADDRESS") or "").strip(), dark=dark)
def _email_sig(token, url):
    import hmac, hashlib
    return hmac.new((app.secret_key or "x").encode() if isinstance(app.secret_key, str) else (app.secret_key or b"x"), ("%s|%s" % (token, url)).encode(), hashlib.sha256).hexdigest()[:20]
def _email_send_one(d, row, rcpt, member, base=None):
    base = base or app_base()
    tok = rcpt["token"]
    def link(u):
        full = u if u.startswith("http") else base + u
        return "%s/e/c/%s?u=%s&s=%s" % (base, tok, urllib.parse.quote(full, safe=""), _email_sig(tok, full))
    first = display_first(member) if member else ""
    html = _email_render(d, row, first=first, link=link, pixel="%s/e/o/%s.gif" % (base, tok), unsub="%s/e/u/%s" % (base, tok))
    text = clubemail.plain_text(clubemail.blocks_of(row), first, _email_practice_lookup(d)) + "\n\nUnsubscribe: %s/e/u/%s" % (base, tok)
    send_email(rcpt["address"], row["subject"] or "News from %s" % org_name(), text, html)
def _email_deliver(eid, only_ids=None, base=None):
    """Send to everyone staged and not yet sent. Runs off the request so a big list doesn't time out."""
    d = open_db()
    try:
        clubemail.ensure(d)
        row = clubemail.get(d, eid)
        q = "SELECT * FROM club_email_recipients WHERE email_id=? AND sent_at IS NULL AND bounced=''"
        for rcpt in d.execute(q, (eid,)).fetchall():
            if only_ids is not None and rcpt["id"] not in only_ids: continue
            member = d.execute("SELECT * FROM members WHERE id=?", (rcpt["member_id"],)).fetchone() if rcpt["member_id"] else None
            try:
                _email_send_one(d, row, rcpt, member, base)
                d.execute("UPDATE club_email_recipients SET sent_at=? WHERE id=?", (clubemail._now(), rcpt["id"]))
            except Exception as exc:
                d.execute("UPDATE club_email_recipients SET bounced=? WHERE id=?", (str(exc)[:120] or "failed", rcpt["id"]))
            d.commit()
        n = d.execute("SELECT COUNT(*) FROM club_email_recipients WHERE email_id=? AND sent_at IS NOT NULL", (eid,)).fetchone()[0]
        d.execute("UPDATE club_emails SET status='sent', sent_at=COALESCE(sent_at, ?), sent_count=? WHERE id=?", (clubemail._now(), n, eid))
        d.commit()
    except Exception:
        app.logger.exception("club email send failed")
    finally:
        d.close()
def _email_start(eid):
    base = app_base()
    if os.environ.get("CLUB_EMAIL_SYNC") == "1" or app.testing:
        _email_deliver(eid, base=base); return
    import threading
    threading.Thread(target=_email_deliver, args=(eid,), kwargs={"base": base}, daemon=True).start()
def run_scheduled_emails(d):
    clubemail.ensure(d)
    now = clubemail._now()
    for row in d.execute("SELECT * FROM club_emails WHERE status='scheduled' AND scheduled_for IS NOT NULL AND scheduled_for<=?", (now,)).fetchall():
        label, people = _email_people(d, row["audience"])
        clubemail.stage_recipients(d, row["id"], people)
        d.execute("UPDATE club_emails SET status='sending' WHERE id=?", (row["id"],)); d.commit()
        _email_deliver(row["id"])
def _email_date(raw):
    try:
        w = dt.datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        if w.tzinfo is None: w = w.replace(tzinfo=dt.timezone.utc)
        w = w.astimezone(PT)
        clock = "%d:%02d %s" % ((w.hour - 1) % 12 + 1, w.minute, "AM" if w.hour < 12 else "PM")
        return "%s %d" % (w.strftime("%b"), w.day), "%s %d, %s" % (w.strftime("%b"), w.day, clock)
    except Exception:
        return "", ""
@app.route("/manage/email", methods=["GET", "POST"])
@admin_required
def email_home():
    d = db(); clubemail.ensure(d)
    if request.method == "POST":
        eid = clubemail.create(d, me()["id"], (request.form.get("template") or "").strip())
        d.commit()
        return redirect("/manage/email/%d" % eid)
    f = request.args.get("f") or "sent"
    if f not in ("sent", "scheduled", "drafts"): f = "sent"
    status = {"sent": ("sent", "sending"), "scheduled": ("scheduled",), "drafts": ("draft",)}[f]
    rows = d.execute("SELECT * FROM club_emails WHERE status IN (%s) ORDER BY COALESCE(sent_at, scheduled_for, updated_at) DESC, id DESC" % ",".join("?" * len(status)), status).fetchall()
    counts = {k: d.execute("SELECT COUNT(*) FROM club_emails WHERE status IN (%s)" % ",".join("?" * len(v)), v).fetchone()[0]
              for k, v in (("sent", ("sent", "sending")), ("scheduled", ("scheduled",)), ("drafts", ("draft",)))}
    labels = {k: l for k, l, _p in _email_audiences(d)}
    items = []
    for r in rows:
        day, _full = _email_date(r["sent_at"] or r["scheduled_for"] or r["updated_at"])
        st = clubemail.stats(d, r["id"])
        href = "/manage/email/%d/report" % r["id"] if r["status"] in ("sent", "sending") else "/manage/email/%d" % r["id"]
        chip = ("%d%% open" % st["rate"]) if r["status"] in ("sent", "sending") else ("Scheduled" if r["status"] == "scheduled" else "Draft")
        items.append({"href": href, "title": r["subject"] or "Untitled", "sub": "%s · %s" % (labels.get(r["audience"], "Everyone"), day), "chip": chip})
    return page(T["email_home"], tab="admin", items=items, f=f, counts=counts, templates=clubemail.TEMPLATES)
@app.route("/manage/email/<int:eid>", methods=["GET", "POST"])
@admin_required
def email_builder(eid):
    d = db(); clubemail.ensure(d)
    row = clubemail.get(d, eid)
    if not row: abort(404)
    if row["status"] in ("sent", "sending"): return redirect("/manage/email/%d/report" % eid)
    if request.method == "POST":
        action = request.form.get("action") or request.form.get("field") or ""
        blocks = clubemail.blocks_of(row)
        if action in ("audience", "subject"):
            clubemail.save(d, eid, **{action: (request.form.get(action) or "").strip()[:200]})
        elif action == "template":
            name, fresh = clubemail.template_blocks(request.form.get("template") or "")
            clubemail.save(d, eid, template=request.form.get("template") or "", blocks=json.dumps(fresh), subject=row["subject"] or name)
        elif action == "add_block":
            kind = request.form.get("kind") or "text"
            if kind in dict((k, l) for k, l, _d in clubemail.BLOCK_KINDS):
                new = {"kind": kind}
                if kind == "header": new.update(tone="lime", kicker="NEWS", big="", title=row["subject"] or "News from the club.")
                at = len(blocks) - 1 if blocks and blocks[-1].get("kind") == "footer" and kind != "footer" else len(blocks)
                blocks.insert(at, new)
                clubemail.save(d, eid, blocks=json.dumps(blocks))
        elif action in ("edit_block", "remove_block", "up", "down"):
            i = request.form.get("index", type=int)
            if i is not None and 0 <= i < len(blocks):
                if action == "remove_block": blocks.pop(i)
                elif action == "up" and i > 0: blocks[i - 1], blocks[i] = blocks[i], blocks[i - 1]
                elif action == "down" and i < len(blocks) - 1: blocks[i + 1], blocks[i] = blocks[i], blocks[i + 1]
                elif action == "edit_block":
                    b = blocks[i]
                    for key in ("kicker", "big", "title", "body", "label", "url", "tone", "alt"):
                        if key in request.form: b[key] = (request.form.get(key) or "")[:2000]
                    up = request.files.get("image") if request.files else None
                    if b.get("kind") == "image" and up and up.filename:
                        try:
                            name = save_email_image(up)
                            b["src"] = app_base().rstrip("/") + "/email-image/" + name
                        except ValueError as e:
                            flash(str(e))
                    if "practice_id" in request.form: b["practice_id"] = request.form.get("practice_id", type=int)
                clubemail.save(d, eid, blocks=json.dumps(blocks))
        elif action == "discard":
            d.execute("DELETE FROM club_emails WHERE id=? AND status='draft'", (eid,)); d.commit()
            flash("Draft deleted", "toast"); return redirect("/manage/email?f=drafts")
        d.commit()
        if request.headers.get("X-Autosave") == "1":
            return jsonify(ok=True, toast="Draft saved")
        return redirect("/manage/email/%d" % eid)
    auds = [(k, "%s · %d" % (l, len(p))) for k, l, p in _email_audiences(d)]
    look = _email_practice_lookup(d)
    blocks = [{"i": i, "kind": b.get("kind"), "label": dict((k, l) for k, l, _d in clubemail.BLOCK_KINDS).get(b.get("kind"), "Block"),
               "summary": clubemail.block_summary(b, look), "b": b} for i, b in enumerate(clubemail.blocks_of(row))]
    tname = dict((t[0], t[1]) for t in clubemail.TEMPLATES).get(row["template"], "Blank")
    return page(T["email_builder"], tab="flow", row=row, auds=auds, blocks=blocks, template_name=tname, templates=clubemail.TEMPLATES,
                kinds=clubemail.BLOCK_KINDS, practices=_email_practices(d), tones=list(clubemail.TONES.keys()))
@app.route("/manage/email/<int:eid>/preview", methods=["GET", "POST"])
@admin_required
def email_preview(eid):
    d = db(); clubemail.ensure(d)
    row = clubemail.get(d, eid)
    if not row: abort(404)
    label, people = _email_people(d, row["audience"])
    if request.method == "POST":
        action = request.form.get("action") or ""
        if not smtp_ready():
            flash("Email isn't set up on this server yet, so nothing was sent."); return redirect("/manage/email/%d/preview" % eid)
        if not (row["subject"] or "").strip():
            flash("Add a subject first."); return redirect("/manage/email/%d" % eid)
        if action == "test":
            try:
                send_email(me()["email"], "[Test] " + row["subject"], clubemail.plain_text(clubemail.blocks_of(row), display_first(me()), _email_practice_lookup(d)),
                           _email_render(d, row, first=display_first(me())))
                flash("Test sent to %s" % me()["email"], "toast")
            except Exception:
                app.logger.exception("test email failed"); flash("The test didn't send. Check the email settings.")
            return redirect("/manage/email/%d/preview" % eid)
        if row["status"] in ("sent", "sending"): return redirect("/manage/email/%d/report" % eid)
        if action == "schedule":
            raw = (request.form.get("when") or "").strip()
            try:
                local = dt.datetime.fromisoformat(raw).replace(tzinfo=PT)
            except ValueError:
                flash("Pick a date and time."); return redirect("/manage/email/%d/preview" % eid)
            if local <= dt.datetime.now(PT):
                flash("Pick a time in the future."); return redirect("/manage/email/%d/preview" % eid)
            clubemail.save(d, eid, status="scheduled", scheduled_for=local.astimezone(dt.timezone.utc).isoformat(timespec="seconds"))
            d.commit(); flash("Scheduled", "toast"); return redirect("/manage/email?f=scheduled")
        if action == "send":
            if not people:
                flash("No one is in that audience."); return redirect("/manage/email/%d" % eid)
            clubemail.stage_recipients(d, eid, people)
            clubemail.save(d, eid, status="sending"); d.commit()
            _email_start(eid)
            flash("Sending to %d %s" % (len(people), "person" if len(people) == 1 else "people"), "toast")
            return redirect("/manage/email/%d/report" % eid)
    mode = request.args.get("mode") or "phone"
    html = _email_render(d, row, first=display_first(me()), dark=(mode != "light"))
    return page(T["email_preview"], tab="admin", row=row, n=len(people), audience=label, mode=mode, email_html=html, smtp=smtp_ready())
@app.route("/manage/email/<int:eid>/report", methods=["GET", "POST"])
@admin_required
def email_report(eid):
    d = db(); clubemail.ensure(d)
    row = clubemail.get(d, eid)
    if not row: abort(404)
    if request.method == "POST":
        if request.form.get("action") == "duplicate":
            new = clubemail.duplicate(d, eid, me()["id"]); d.commit(); return redirect("/manage/email/%d" % new)
        if request.form.get("action") == "resend":
            if not smtp_ready():
                flash("Email isn't set up on this server yet, so nothing was sent."); return redirect("/manage/email/%d/report" % eid)
            quiet = d.execute("SELECT member_id FROM club_email_recipients WHERE email_id=? AND sent_at IS NOT NULL AND opened_at IS NULL", (eid,)).fetchall()
            ids = [r[0] for r in quiet if r[0]]
            if not ids:
                flash("Everyone opened it."); return redirect("/manage/email/%d/report" % eid)
            new = clubemail.duplicate(d, eid, me()["id"])
            people = d.execute("SELECT * FROM members WHERE id IN (%s)" % ",".join("?" * len(ids)), ids).fetchall()
            clubemail.stage_recipients(d, new, people)
            clubemail.save(d, new, status="sending", audience=row["audience"]); d.commit()
            _email_start(new)
            flash("Resending to %d" % len(ids), "toast"); return redirect("/manage/email/%d/report" % new)
    st = clubemail.stats(d, eid)
    label, _p = _email_people(d, row["audience"])
    _day, full = _email_date(row["sent_at"] or row["updated_at"])
    def names(q):
        return [r for r in d.execute("""SELECT r.address, r.bounced, m.first, m.preferred_first, m.last FROM club_email_recipients r
            LEFT JOIN members m ON m.id=r.member_id WHERE r.email_id=? AND %s ORDER BY m.last, m.first""" % q, (eid,)).fetchall()]
    unopened = names("r.sent_at IS NOT NULL AND r.opened_at IS NULL")
    bounced = names("r.bounced!=''")
    return page(T["email_report"], tab="admin", row=row, st=st, audience=label, when=full, unopened=unopened, bounced=bounced,
                email_html=_email_render(d, row, first=display_first(me())), sending=row["status"] == "sending")
_PIXEL = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")
@app.route("/e/o/<token>.gif")
def email_open(token):
    d = db(); clubemail.ensure(d)
    clubemail.mark(d, token, "open"); d.commit()
    resp = Response(_PIXEL, mimetype="image/gif"); resp.headers["Cache-Control"] = "no-store"; return resp
@app.route("/e/c/<token>")
def email_click(token):
    url = request.args.get("u") or ""
    if not url or request.args.get("s") != _email_sig(token, url) or not url.startswith(("http://", "https://")):
        return redirect("/")
    d = db(); clubemail.ensure(d)
    clubemail.mark(d, token, "click"); d.commit()
    return redirect(url)
@app.route("/e/u/<token>", methods=["GET", "POST"])
def email_unsub(token):
    d = db(); clubemail.ensure(d)
    row = d.execute("SELECT * FROM club_email_recipients WHERE token=?", (token,)).fetchone()
    if not row: abort(404)
    if request.method == "POST" and row["member_id"]:
        d.execute("UPDATE members SET news_opt_out=1 WHERE id=?", (row["member_id"],)); d.commit()
        return page(T["email_unsub"], tab="", done=True, token=token)
    return page(T["email_unsub"], tab="", done=False, token=token)
@app.route("/lineup", methods=["GET", "POST"])
@login_required
def lineup():
    d = db()
    if request.method == "POST":
        action = (request.form.get("action") or "").strip()
        eid = request.form.get("event_id", type=int)
        row = lineup_event_row(d, eid) if eid else None
        if not row: abort(404)
        back = _lineup_back(request.form.get("back"))
        if action == "official":
            if not can_host_practice(): abort(403)
            if (row["team_intent"] or "") == "considering":
                d.execute("UPDATE lineup_events SET team_intent='official', team_plan='committed', stage='going', status=CASE WHEN status IS NULL OR status='' OR status='draft' THEN 'published' ELSE status END WHERE id=?", (eid,))
                d.commit(); notify_lineup_review(d, lineup_event_row(d, eid), "official"); d.commit()
                if (row["status"] or "") in ("", "draft"): announce_lineup_later(eid, me()["id"])
            return redirect(back if back.startswith("/lineup/") else "/lineup/%d" % eid)
        if action in ("interested", "going", "notgoing", "clear") and not rsvp_seq_fresh("e%d" % eid):
            return redirect(back)
        try: set_lineup_rsvp(d, row, action)
        except ValueError as e:
            flash(str(e)); return redirect(back)
        d.commit()
        return redirect(back)
    group, group_types = lineupfeed.filter_group((request.args.get("group") or "").strip())
    cat = "" if group_types else lineupfeed.filter_type((request.args.get("cat") or "").strip())
    raw = lineup_query(d)
    now = wall_pt()
    rows = lineup_pack(d, raw)
    by_id = {r["id"]: r for r in raw}
    def still_on(e):
        return event_window(by_id[e["id"]])[1] >= now
    def shown(e):
        if group_types: return e["event_type"] in group_types
        return not cat or e["event_type"] == cat
    public = [e for e in rows if e["status"] == "published" and shown(e)]
    def feed_key(e): return (e.get("sort_date") or effective_sort_date(e), e["id"])
    upcoming = sorted((e for e in public if still_on(e)), key=feed_key)
    past = sorted((e for e in public if not still_on(e)), key=feed_key, reverse=True)
    # Pinned events lead the list (Figma A4 · Lineup · upcoming), with or without a type filter.
    featured = [e for e in upcoming if e["featured"]]
    rest = [e for e in upcoming if not e["featured"]]
    shown_now = featured + rest
    registered = sum(1 for e in shown_now if e.get("mine") == "going")
    to_decide = sum(1 for e in shown_now if e.get("mine") not in ("going", "notgoing"))
    when = request.args.get("when") if request.args.get("when") in ("upcoming", "past", "all") else "upcoming"
    hours = 0
    try:  # Lineup metric "Hours": volunteer shift hours done (the same total as Volunteer › Hours)
        hours = flows2.service_hours(d, me()["id"], today_pt())["hours"]
    except Exception:
        hours = 0
    return page(T["lineup"], tab="lineup", featured=featured, upcoming=lineup_groups(rest), past=lineup_groups(past), past_n=len(past), when=when,
        cat=cat, group=group, filter_groups=[(slug, label) for slug, label, _types in lineupfeed.FILTER_GROUPS], empty_public=not upcoming and not past,
        lineup_registered=registered, lineup_decide=to_decide, lineup_hours=hours)
@app.route("/lineup/new", methods=["GET", "POST"])
@login_required
def lineup_new():
    d = db()
    mode = (request.args.get("mode") or request.form.get("mode") or ("create" if can_host_practice() else "suggest")).strip()
    if not can_host_practice() and mode not in ("suggest", "propose"): abort(403)
    if not can_host_practice() and mode == "propose": mode = "suggest"
    values = lineupfeed.form_values(mode=mode)
    asked = (request.args.get("event_type") or "").strip()
    if request.method == "GET" and asked in lineupfeed.EVENT_TYPES:
        values["event_type"] = asked
    if request.method == "POST":
        try:
            info = _save_lineup(d)
            flash("Submitted" if info["status"] == "pending" else "Saved", "toast")
            return redirect("/lineup/%d" % info["id"] if info["status"] == "published" else "/lineup")
        except ValueError as e:
            flash(str(e)); values = lineupfeed.form_values(_form_last(), mode=mode)
    ctx = lineup_template_ctx(d, mode, values)
    return page(T["lineup_edit"], tab="lineup_edit", action="/lineup/new", **ctx)
@app.route("/lineup/<int:eid>", methods=["GET", "POST"])
@login_required
def lineup_detail(eid):
    d = db()
    row = lineup_event_row(d, eid)
    if not row or not lineup_seen(row, me()): abort(404)
    if request.method == "POST":
        action = (request.form.get("action") or "").strip()
        if action == "official":
            if not can_host_practice(): abort(403)
            if (row["team_intent"] or "") == "considering":
                d.execute("UPDATE lineup_events SET team_intent='official', team_plan='committed', stage='going', status=CASE WHEN status IS NULL OR status='' OR status='draft' THEN 'published' ELSE status END WHERE id=?", (eid,))
                d.commit(); notify_lineup_review(d, lineup_event_row(d, eid), "official"); d.commit()
                if (row["status"] or "") in ("", "draft"): announce_lineup_later(eid, me()["id"])
            return redirect("/lineup/%d" % eid)
        if action == "publish":
            if not _ic_host(d, row): abort(403)
            if (row["status"] or "") == "draft":
                d.execute("UPDATE lineup_events SET status='published' WHERE id=?", (eid,)); d.commit()
                announce_lineup_later(eid, me()["id"])
                flash("Posted · the club is getting an email", "toast")
            return redirect("/lineup/%d" % eid)
        if action == "cancel_event":
            if not can_host_practice(): abort(403)
            if (row["status"] or "") != "published" or lineup_ended(row):
                flash(PAST_EVENT_MSG if lineup_ended(row) else "Only posted events can be cancelled."); return redirect("/lineup/%d" % eid)
            reason = (request.form.get("reason") or "").strip()[:1000]
            if not reason:
                flash("Add a reason so people know why."); return redirect("/lineup/%d#cancel" % eid)
            d.execute("UPDATE lineup_events SET status='canceled', cancel_reason=? WHERE id=?", (reason, eid)); d.commit()
            row = lineup_event_row(d, eid)
            notify_lineup_review(d, row, "canceled"); d.commit()
            if request.form.get("email") == "1":
                email_lineup_cancelled_later(eid, me()["id"])
                flash("Event cancelled · emailing the club", "toast")
            else:
                flash("Event cancelled", "toast")
            return redirect("/lineup/%d" % eid)
        if action in ("interested", "going", "notgoing", "clear") and not rsvp_seq_fresh("e%d" % eid):
            return redirect("/lineup/%d" % eid)
        try: set_lineup_rsvp(d, row, action)
        except ValueError as e:
            flash(str(e)); return redirect("/lineup/%d" % eid)
        d.commit(); return redirect("/lineup/%d" % eid)
    row = ensure_lineup_coords(d, row)
    packed = lineup_pack(d, [row])[0]
    if g.get("public_view"):
        for key, val in list(packed.items()):
            if key not in ("hosts", "host_line") and isinstance(val, list) and val and all(hasattr(v, "keys") and ("first" in v.keys() or "initials" in v.keys()) for v in val):
                packed[key] = _anon_people(val)
    sh = flows2.shifts_for(d, eid, me()["id"])
    packed["shifts_open"] = sum(x["open"] for x in sh); packed["shifts_n"] = len(sh); packed["shift_mine"] = next((x for x in sh if x["mine"]), None)
    import interest
    ic = interest.get(d, eid) if (row["team_intent"] or "") == "considering" or interest.get(d, eid) else None
    ic_res = interest.results(d, eid) if ic else None
    # Who's going sheet (Figma A4 81:1611): everyone Interested / Going / Waitlist with when they answered.
    who = []
    if not g.get("public_view"):
        for r in d.execute("""SELECT r.state, r.at, m.id, m.first, m.last, m.preferred_first, COALESCE(m.photo,'') AS photo
                FROM lineup_rsvps r JOIN members m ON m.id=r.member_id WHERE r.event_id=? AND r.state IN ('going','interested','waitlist')
                ORDER BY r.at DESC""", (eid,)).fetchall():
            who.append({"state": r["state"], "name": ((r["preferred_first"] or r["first"] or "") + " " + (r["last"] or "")).strip(),
                        "initials": initials(r), "photo": r["photo"], "ago": days_ago(r["at"]) if r["at"] else "", "id": r["id"]})
    # Clearance coins in Who's going (Q-007 → D-043): coaches and admins only, so they can see who is cleared and paying.
    if who and (is_staff() or is_club_admin()):
        code = sport_short(packed["sports"][0] if packed.get("sports") else "Water Polo")
        for w in who:
            m = d.execute("SELECT * FROM members WHERE id=?", (w["id"],)).fetchone()
            cl = clearance(d, m)
            soon = any(c.get("days_left") is not None and c["days_left"] <= 30 for c in cl.get("checks") or [])
            w["coins"] = [(code, "not cleared" if not cl["ok"] else ("attention" if soon else "cleared"))]
    packed["end"] = (row["end_time"] if "end_time" in row.keys() else "") or ""
    try: packed["deadline_short"] = (lambda x: x.strftime("%b ") + str(x.day))(dt.date.fromisoformat((row["reg_deadline"] or "")[:10])) if row["reg_deadline"] else ""
    except ValueError: packed["deadline_short"] = row["reg_deadline"] or ""
    draft_back = {}
    if (row["status"] or "") == "draft" and _ic_host(d, row) and ("draft_form" in row.keys() and row["draft_form"]):
        draft_back = {"nav_back_href": "/events/new?lane=lineup&draft=%d" % eid, "nav_back_title": "New event", "draft_back": "/events/new?lane=lineup&draft=%d" % eid}
    return page(T["lineup_event"], tab="lineup_event", e=packed, **draft_back, from_admin=request.args.get("from") == "admin", admin_date=(request.args.get("date") or row["date"] or "")[:10],
                ic=ic, ic_res=ic_res, ic_mine=interest.mine(d, eid, me()["id"]) if ic else None, ic_host=bool(packed.get("can_edit") or packed.get("can_review")),
                ic_considering=(row["team_intent"] or "") == "considering",
                can_cancel=can_host_practice() and (row["status"] or "") == "published" and not lineup_ended(row),
                cancel_reason=(row["cancel_reason"] if "cancel_reason" in row.keys() else "") or "", shifts=sh, who=who)
@app.route("/lineup/<int:eid>/email", methods=["POST"])
@login_required
def lineup_email(eid):
    """Email this event now (from its Edit page): a test to me, or everyone, with an optional note."""
    d = db()
    row = lineup_event_row(d, eid)
    if not row or not lineup_seen(row, me()): abort(404)
    if not _ic_host(d, row): abort(403)
    if (row["status"] or "") != "published": abort(400)
    note = (request.form.get("note") or "").strip()[:1000]
    if request.form.get("action") == "test":
        announce_lineup_later(eid, me()["id"], only=me()["id"], manual=True, note=note)
        flash("Test sent to %s" % me()["email"], "toast")
    else:
        announce_lineup_later(eid, me()["id"], manual=True, note=note)
        flash("Emailing everyone", "toast")
    return redirect("/lineup/%d" % eid)
def _ic_host(d, row):
    p = lineup_pack(d, [row])[0]
    return bool(p.get("can_edit") or p.get("can_review"))
@app.route("/lineup/<int:eid>/interest", methods=["GET", "POST"])
@login_required
def lineup_interest(eid):
    """Figma 62 · I1 the question, I2 member answer, I3 organizer results."""
    import interest
    d = db(); interest.ensure(d)
    row = lineup_event_row(d, eid)
    if not row or not lineup_seen(row, me()): abort(404)
    host = _ic_host(d, row)
    if request.method == "POST":
        a = request.form.get("action") or ""
        try:
            if a == "setup":
                if not host: abort(403)
                interest.save(d, eid, request.form, me()["id"])
                if (row["team_intent"] or "") != "considering" and not d.execute("SELECT 1 FROM lineup_rsvps WHERE event_id=? LIMIT 1", (eid,)).fetchone():
                    d.execute("UPDATE lineup_events SET team_intent='considering', team_plan='considering' WHERE id=?", (eid,))
                d.commit(); flash("Question saved · members can answer now", "toast")
                return redirect("/lineup/%d" % eid)
            if a == "answer":
                # Your answer (Figma A4 81:1609): Interested · Going · Pass, plus the dates that work.
                # Stored as the interest answer (Going = in, Interested = maybe, Pass = no) and the Lineup answer.
                choice = request.form.get("choice") or ""
                val = {"going": "in", "interested": "maybe", "pass": "no"}.get(choice)
                if not choice and (request.form.get("answer") or "") in interest.ANSWERS:  # older clients
                    val = request.form.get("answer"); choice = {"in": "interested", "maybe": "interested", "no": "pass"}[val]
                if not val:
                    flash("Pick Interested, Going or Pass."); return redirect("/lineup/%d" % eid)
                interest.answer(d, eid, me()["id"], val, request.form.getlist("pick"))
                if (row["status"] or "") == "published":
                    try: set_lineup_rsvp(d, row, {"going": "going", "interested": "interested", "pass": "notgoing"}[choice])
                    except ValueError as e:
                        flash(str(e)); return redirect("/lineup/%d" % eid)
                d.commit(); flash({"going": "Going · no one is charged yet", "interested": "Saved · Interested", "pass": "Saved · Pass"}[choice], "toast")
                return redirect("/lineup/%d" % eid)
            if not host: abort(403)
            if a == "nudge":
                maybes = [p["id"] for p in interest.results(d, eid)["people"] if p["answer"] == "maybe"]
                people = d.execute("SELECT * FROM members WHERE id IN (%s)" % ",".join("?" * len(maybes)), maybes).fetchall() if maybes else []
                notify_lineup_people(d, people, "Still thinking?", "%s: are you in? Answer when you can." % row["title"], "/lineup/%d" % eid)
                d.execute("UPDATE interest_checks SET nudged_at=? WHERE event_id=?", (dt.datetime.now().isoformat(timespec="seconds"), eid))
                d.commit(); flash("Nudged %d %s" % (len(people), "person" if len(people) == 1 else "people"), "toast")
            elif a == "close":
                d.execute("UPDATE interest_checks SET status='closed' WHERE event_id=?", (eid,))
                d.commit(); flash("Called off · answers are kept. Cancel the event from Edit if it's not happening.", "toast")
            elif a == "official":
                pick = (request.form.get("option") or "").strip()[:40]
                d.execute("UPDATE interest_checks SET status='decided' WHERE event_id=?", (eid,))
                if (row["team_intent"] or "") == "considering":
                    note = ("Picked: %s. " % pick) if pick else ""
                    d.execute("UPDATE lineup_events SET team_intent='official', team_plan='committed', stage='going', status=CASE WHEN status IS NULL OR status='' OR status='draft' THEN 'published' ELSE status END WHERE id=?", (eid,))
                    d.commit(); notify_lineup_review(d, lineup_event_row(d, eid), "official")
                    if (row["status"] or "") in ("", "draft"): announce_lineup_later(eid, me()["id"])
                    if pick:
                        notify_lineup_people(d, lineup_rsvp_members(d, eid, ("interested",)), "It's happening", "%s · %s. Dates and cost come next." % (row["title"], pick), "/lineup/%d" % eid)
                d.commit(); flash("Official%s" % (" · " + pick if pick else ""), "toast")
                return redirect("/lineup/%d" % eid)
            else:
                abort(400)
        except ValueError as exc:
            d.rollback(); flash(str(exc), "toast")
        return redirect("/lineup/%d/interest" % eid if host else "/lineup/%d" % eid)
    if not host: return redirect("/lineup/%d" % eid)
    res = interest.results(d, eid)
    if not res["check"]: return redirect("/lineup/%d" % eid)
    return page(T["interest_results"], tab="lineup_event", e=row, r=res)
def _shift_range(s):
    """'10–12' + 'AM' (07.16): the numbers carry the card; the meridiem is small. Mixed ranges keep both."""
    def f(v):
        h, mi = divmod(flows2._hm(v), 60); return "%d%s" % ((h - 1) % 12 + 1, (":%02d" % mi) if mi else "")
    a, b = flows2._hm(s["start"]), flows2._hm(s["end"])
    same = (a < 720) == (b <= 720 or b < 720)
    if same:
        return "%s–%s" % (f(s["start"]), f(s["end"])), ("AM" if b <= 720 else "PM")
    return "%s %s–%s" % (f(s["start"]), "AM" if a < 720 else "PM", f(s["end"])), ("PM" if b > 720 else "AM")

@app.route("/lineup/<int:eid>/shifts", methods=["GET", "POST"])
@login_required
def lineup_shifts(eid):
    """07.16 Pick a shift (members) + Manage shifts (whoever can edit the event)."""
    d = db(); m = me()
    row = lineup_event_row(d, eid)
    if not row or not lineup_seen(row, m): abort(404)
    can_edit = bool(lineup_pack(d, [row])[0].get("can_edit"))
    if request.method == "POST":
        a = request.form.get("action"); sid = request.form.get("shift", type=int)
        if a in ("add", "delete", "goal") and not can_edit: abort(403)
        if a == "signup":
            why = flows2.sign_up_shift(d, sid, m["id"])
            if why: flash(why); return redirect("/lineup/%d/shifts" % eid)
            d.commit(); return redirect("/lineup/%d/shifts/%d" % (eid, sid))
        if a == "leave":
            d.execute("DELETE FROM shift_signups WHERE shift_id=? AND member_id=?", (sid, m["id"]))
        elif a == "add":
            w = flows2.clean_window(0, request.form.get("start"), request.form.get("end"))
            title = " ".join((request.form.get("title") or "").split())[:60]
            cap = max(1, min(200, request.form.get("capacity", type=int) or 1))
            if not w or not title: flash("Add what the shift is, and an end after the start."); return redirect("/lineup/%d/shifts" % eid)
            d.execute("INSERT INTO lineup_shifts(event_id, start, end, title, capacity, created) VALUES(?,?,?,?,?,?)", (eid, w[1], w[2], title, cap, flows2._now()))
        elif a == "delete":
            d.execute("DELETE FROM shift_signups WHERE shift_id=?", (sid,))
            d.execute("DELETE FROM lineup_shifts WHERE id=? AND event_id=?", (sid, eid))
        elif a == "goal":
            flows2.set_pref(d, "service_hours_goal", max(0, min(200, request.form.get("goal", type=int) or 0)))
        d.commit(); return redirect("/lineup/%d/shifts" % eid)
    shifts = flows2.shifts_for(d, eid, m["id"])
    for s in shifts: s["nums"], s["ampm"] = _shift_range(s); s["range"] = s["nums"] + " " + s["ampm"]
    day = dt.date.fromisoformat(str(row["date"])[:10]) if row["date"] else today_pt()
    return page(flows2.SHIFTS, tab="flow", e=row, shifts=shifts, can_edit=can_edit, day=day.day, dow=day.strftime("%a").upper(),
                mon=day.strftime("%b").upper(), where=row["venue"] or row["city"] or "", goal=int(flows2.pref(d, "service_hours_goal", "0") or 0))

@app.route("/lineup/<int:eid>/shifts/<int:sid>")
@login_required
def lineup_shift_done(eid, sid):
    """07.17 Confirmed + your service hours."""
    d = db(); m = me()
    row = lineup_event_row(d, eid)
    s = d.execute("SELECT * FROM lineup_shifts WHERE id=? AND event_id=?", (sid, eid)).fetchone()
    if not row or not s or not lineup_seen(row, m): abort(404)
    if not d.execute("SELECT 1 FROM shift_signups WHERE shift_id=? AND member_id=?", (sid, m["id"])).fetchone():
        return redirect("/lineup/%d/shifts" % eid)
    s = dict(s); s["nums"], s["ampm"] = _shift_range(s); s["range"] = s["nums"] + " " + s["ampm"]
    return page(flows2.SHIFT_DONE, tab="flow", e=row, s=s, when=fmt_d(row["date"]), share_url=request.url_root.rstrip("/") + "/lineup/%d" % eid,
                goal=int(flows2.pref(d, "service_hours_goal", "0") or 0), hours=flows2.service_hours(d, m["id"], today_pt()), org=org_name())

@app.route("/lineup/<int:eid>/shifts/<int:sid>.ics")
@login_required
def lineup_shift_ics(eid, sid):
    d = db(); row = lineup_event_row(d, eid)
    s = d.execute("SELECT * FROM lineup_shifts WHERE id=? AND event_id=?", (sid, eid)).fetchone()
    if not row or not s or not row["date"] or not lineup_seen(row, me()): abort(404)
    day = str(row["date"])[:10].replace("-", "")
    ics = "\r\n".join(["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Regulars//Grunions//EN", "BEGIN:VEVENT",
        "UID:shift-%d@regulars" % sid, "DTSTAMP:%sT000000Z" % day,
        "DTSTART;TZID=America/Los_Angeles:%sT%s00" % (day, s["start"].replace(":", "")),
        "DTEND;TZID=America/Los_Angeles:%sT%s00" % (day, s["end"].replace(":", "")),
        "SUMMARY:%s · %s" % ((row["title"] or "Volunteer").replace(",", "\\,"), s["title"].replace(",", "\\,")),
        "LOCATION:%s" % (row["venue"] or row["city"] or "").replace(",", "\\,"), "END:VEVENT", "END:VCALENDAR", ""])
    resp = Response(ics, mimetype="text/calendar; charset=utf-8")
    resp.headers["Content-Disposition"] = "attachment; filename=shift.ics"
    return resp

@app.route("/lineup/<int:eid>/edit", methods=["GET", "POST"])
@login_required
def lineup_edit(eid):
    d = db()
    row = lineup_event_row(d, eid)
    if not row: abort(404)
    if not lineupfeed.can_edit_event(me(), row, can_host_practice()): abort(403)
    if request.method == "POST" and request.form.get("action") in ("delete", "cancel") and lineup_ended(row):
        flash(PAST_EVENT_MSG, "toast")
        return redirect("/lineup/%d/edit" % eid)
    if request.method == "POST" and request.form.get("action") == "delete":
        if not can_host_practice() and (row["status"] or "") not in ("draft", "declined", "changes_requested", "canceled"): abort(403)
        days = []
        try:
            start = dt.date.fromisoformat(str(row["date"])[:10])
            end_raw = (row["end_date"] or "")[:10] if "end_date" in row.keys() else ""
            end = dt.date.fromisoformat(end_raw) if end_raw else start
            if end < start: end = start
            day = start
            while day <= end and len(days) < 21:
                days.append(day.isoformat())
                day += dt.timedelta(days=1)
        except ValueError:
            days = [str(row["date"])[:10]]
        d.execute("DELETE FROM lineup_rsvps WHERE event_id=?", (eid,))
        d.execute("DELETE FROM lineup_events WHERE id=?", (eid,))
        for day in days: drop_orphan_checkins(d, day)
        d.commit(); flash("Deleted", "toast"); return redirect("/lineup")
    values = lineupfeed.form_values(row=row, cat_slug=row["cat_slug"] or "", mode="edit")
    if request.method == "POST":
        try:
            info = _save_lineup(d, row)
            if "event_color_line" in request.form:
                d.execute("UPDATE lineup_events SET color=? WHERE id=?", (_picked_color("event_color_line") or None, eid)); d.commit()
            flash("Submitted" if info["status"] == "pending" else "Saved", "toast")
            return redirect("/lineup/%d" % eid if info["status"] == "published" else "/lineup")
        except ValueError as e:
            flash(str(e)); values = lineupfeed.form_values(_form_last(), mode="edit")
    ctx = lineup_template_ctx(d, "edit", values, event_id=eid, banner=row["banner"] or "")
    ctx["sports_row"] = row
    ctx["event_color"] = components.row_color(row)
    ctx["line_sport"] = (row["sport"] if "sport" in row.keys() else "") or ""
    ended = lineup_ended(row)
    ctx["show_cancel"] = can_host_practice() and (row["status"] or "") == "published" and not ended
    ctx["show_delete"] = (not ended) and (can_host_practice() or (row["created_by"] == me()["id"] and (row["status"] or "") in ("draft", "declined", "changes_requested")))
    return page(T["lineup_edit"], tab="lineup_edit", action="/lineup/%d/edit" % eid, **ctx)
def _anon_people(rows):
    """Same count, no one in it: for the public event page, which never names athletes."""
    out = []
    for i, r in enumerate(rows or []):
        item = {k: "" for k in (r.keys() if hasattr(r, "keys") else [])}
        item.update({"id": -(i + 1), "first": "", "last": "", "preferred_first": "", "photo": "", "name": "", "initials": ""})
        out.append(item)
    return out
def _guest_viewer():
    """A stand-in for a visitor who isn't signed in: an ordinary participant with no id, so every page renders
    the participant view and nothing of anyone's own (RSVPs, chats, unread) can match."""
    cols = [r[1] for r in db().execute("PRAGMA table_info(members)")]
    me_row = {c: None for c in cols}
    me_row.update({"id": 0, "first": "Guest", "last": "", "role": "guest", "is_admin": 0, "joined": 1, "email": ""})
    return me_row
_PUBLIC_SHELL = """<style>
nav.nav3,.nav3,#crestMenu,.tabs,.bottomnav{display:none !important}
body{--rail-w:0px !important;padding-left:0 !important}
.pubbar{position:sticky;top:0;z-index:30;display:flex;align-items:center;gap:8px;justify-content:flex-end;padding:12px 16px;background:var(--ink,#0B0B0C)}
.pubbar a{display:inline-flex;align-items:center;height:36px;padding:0 14px;border-radius:999px;background:var(--graphite,#24262A);color:var(--paper,#F6F4EF);font:700 13px/1 var(--font-sans,system-ui);text-decoration:none}
.pubbar a.join{background:var(--lime,#C8FF3C);color:#0B0B0C}
.pubbar a.pubback{width:44px;height:44px;padding:0;justify-content:center;flex:none}
.pubbar .pubtitle{margin-right:auto;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font:700 22px/1 var(--font-display,system-ui);letter-spacing:-.03em;color:var(--paper,#F6F4EF)}
.rg-topbar,header.profilebar{display:none !important}
/* Inside the club's website the frame is sized to the page, so nothing may stretch to the frame's height. */
html,body,main{min-height:0 !important}
main,body{padding-bottom:16px !important}
</style>
<script>(function(){
 var GATE=%s, BACK=%s;
 function topGo(u){ try{ if(window.top!==window){ window.top.location.href=new URL(u, location.href).href; return; } }catch(e){} location.href=u; }
 // Every tap on the page goes to joining or signing in, then back to this event. Only the bar's own links work.
 function gate(e){
  var t=e.target; if(!t||!t.closest) return;
  if(t.closest('.pubbar')) return;
  var hit=t.closest('a,button,[role=button],input,select,textarea,label,summary,.mpin,[data-open-dialog],[data-sheet]');
  if(!hit) return;
  e.preventDefault(); e.stopImmediatePropagation();
  if(hit.closest('.rg-topbar') && hit.matches('.rg-tbdisc:first-child,.rg-tbtitle')){ location.href=BACK; return; }
  topGo(GATE);
 }
 window.addEventListener('click', gate, true);
 window.addEventListener('submit', function(e){ e.preventDefault(); e.stopImmediatePropagation(); topGo(GATE); }, true);
 // Height of what's actually on the page (not the frame), so the frame shrinks back after the long list.
 function pageH(){ var h=0; [].forEach.call(document.body.children, function(el){ if(el.tagName==="SCRIPT"||el.tagName==="STYLE"||el.tagName==="DIALOG") return; var cs=getComputedStyle(el); if(cs.display==="none"||cs.position==="fixed") return; var r=el.getBoundingClientRect(); if(r.height) h=Math.max(h, r.bottom+window.scrollY); }); return Math.ceil(h+24); }
 function report(){ try{ parent.postMessage({type:"regulars-widget",height:pageH()},"*"); }catch(e){} }
 window.addEventListener('load', report); window.addEventListener('resize', report); setTimeout(report, 600);
 // Inside the club's website the page was opened from further down the list: bring its top into view.
 function toTop(){ if(window.top===window) return; try{ parent.postMessage({type:"regulars-widget",top:true,height:pageH()},"*"); }catch(e){} try{ document.documentElement.scrollIntoView({block:"start"}); }catch(e){} }
 if(document.readyState==="loading") document.addEventListener("DOMContentLoaded", toTop); else toTop();
})();</script>"""
@app.route("/e/<ref>")
def public_event_page(ref):
    """The event page as a participant sees it, for anyone (the website embed opens it). Athletes are never
    named; coaches are. Every action leads to joining or signing in and back here, then to the real page."""
    m = re.fullmatch(r"([pe])-(\d+)", ref or "")
    if not m: abort(404)
    kind, rid = m.group(1), int(m.group(2))
    d = db()
    if me():
        return redirect(("/practices/%d" % rid) if kind == "p" else ("/lineup/%d" % rid))
    if kind == "p":
        row = d.execute("SELECT id FROM practices WHERE id=? AND COALESCE(skipped,0)=0", (rid,)).fetchone()
        gate, back = "/register?event=p-%d" % rid, "/widget"
    else:
        row = d.execute("SELECT id FROM lineup_events WHERE id=? AND status='published'", (rid,)).fetchone()
        gate, back = "/join?next=/lineup/%d" % rid, "/widget"
    if not row: abort(404)
    g.me = _guest_viewer(); g.public_view = True
    resp = practice_page.__wrapped__(rid) if kind == "p" else lineup_detail.__wrapped__(rid)
    if not isinstance(resp, Response) or not resp.mimetype.startswith("text/html"): abort(404)
    html = resp.get_data(as_text=True)
    signin = "/login?next=" + urllib.parse.quote(gate if kind == "p" else "/lineup/%d" % rid, safe="/")
    # One bar: back + page name on the left, Sign in / Join on the right. The app's own top bar is hidden.
    tm = re.search(r'class=rg-tbtitle[^>]*>([^<]*)<', html) or re.search(r'<header class=profilebar>.*?<h1[^>]*>([^<]*)<', html, re.S)
    title = tm.group(1) if tm else ("Practice" if kind == "p" else "Event")
    bar = ('<div class=pubbar><a class=pubback href="%s" aria-label="Back to the schedule"><svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">'
           '<path d="M12.5 4.5L7 10l5.5 5.5" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg></a>'
           '<span class=pubtitle>%s</span><a href="%s" target=_top>Sign in</a>'
           '<a class=join href="%s" target=_top>Join the team</a></div>') % (back, title, signin, gate if kind == "p" else "/join?next=/lineup/%d" % rid)
    html = re.sub(r"(<body[^>]*>)", lambda mm: mm.group(1) + bar, html, count=1)
    # No launch animation inside the website, and pictures come from the public image route.
    html = html.replace("<head>", "<head><script>try{sessionStorage.setItem('grunionsBoot','1')}catch(e){}</script>", 1)
    html = re.sub(r"/practice-image/(\d+)(\?v=[^\"' )]*)?", lambda mm: "/public-image/p/" + mm.group(1), html)
    html = re.sub(r"/lineup-image/(\d+)(\?v=[^\"' )]*)?", lambda mm: "/public-image/e/" + mm.group(1), html)
    html = html.replace("</body>", (_PUBLIC_SHELL % (json.dumps(gate), json.dumps(back))) + "</body>", 1)
    accent = publicfeed.accent_hex(publicfeed.load(d).get("widget"))
    if accent != publicfeed.ACCENT_HEX["lime"]:
        html = html.replace("</body>", "<style>:root,html body{--lime:%s;--color-lime:%s;--accent-text:%s;--team-lime:%s}</style></body>" % ((accent,) * 4), 1)
    out = Response(html, mimetype="text/html; charset=utf-8")
    out.headers["Cache-Control"] = "no-store"
    return out
@app.route("/public-image/<kind>/<int:rid>")
def public_event_image(kind, rid):
    """Banner for the public schedule: only for events the public schedule shows (upcoming practices and
    published Lineup events). Nothing else is reachable here."""
    d = db()
    if kind == "p":
        r = d.execute("SELECT image AS f, date FROM practices WHERE id=? AND COALESCE(skipped,0)=0", (rid,)).fetchone()
        if r and str(r["date"] or "") < (today_pt() - dt.timedelta(days=1)).isoformat(): r = None
    elif kind == "e":
        r = d.execute("SELECT banner AS f FROM lineup_events WHERE id=? AND status='published'", (rid,)).fetchone()
    else:
        r = None
    fn = _stored_file(r["f"] if r else "")
    if not fn: abort(404)
    resp = send_from_directory(UPLOADS, fn, max_age=3600)
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp
@app.route("/lineup-image/<int:eid>")
@login_required
def lineup_image(eid):
    row = lineup_event_row(db(), eid)
    if not row or not lineup_seen(row, me()): abort(404)
    fn = _stored_file(row["banner"] or "")
    if not fn: abort(404)
    resp = send_from_directory(UPLOADS, fn, max_age=86400)
    resp.headers["Cache-Control"] = "private, max-age=86400"
    return resp
_SCHEDULE_KINDS = {"Practice", "Scrimmage", "Game", "Hybrid"}
def manage_activity_lists(d):
    """Upcoming sessions for Schedule, and lineup events for Lineup. No type tabs."""
    schedule, lineup = [], []
    for g in events_hub_groups(d):
        (schedule if g["label"] in _SCHEDULE_KINDS else lineup).extend(g["items"])
    schedule.sort(key=lambda item: item["sort"])
    lineup.sort(key=lambda item: item["sort"])
    return schedule, lineup
def _micon(path):
    return Markup('<svg width="20" height="20" viewBox="0 0 256 256" fill="currentColor" aria-hidden="true"><path d="%s"/></svg>' % path)
_MANAGE_ICONS = {
 "cal": "M208,32H184V24a8,8,0,0,0-16,0v8H88V24a8,8,0,0,0-16,0v8H48A16,16,0,0,0,32,48V208a16,16,0,0,0,16,16H208a16,16,0,0,0,16-16V48A16,16,0,0,0,208,32ZM72,48v8a8,8,0,0,0,16,0V48h80v8a8,8,0,0,0,16,0V48h24V80H48V48ZM208,208H48V96H208V208Z",
 "people": "M117.25,157.92a60,60,0,1,0-66.5,0A95.83,95.83,0,0,0,3.53,195.63a8,8,0,1,0,13.4,8.74,80,80,0,0,1,134.14,0,8,8,0,0,0,13.4-8.74A95.83,95.83,0,0,0,117.25,157.92ZM40,108a44,44,0,1,1,44,44A44.05,44.05,0,0,1,40,108Zm210.14,98.7a8,8,0,0,1-11.07-2.33A79.83,79.83,0,0,0,172,168a8,8,0,0,1,0-16,44,44,0,1,0-16.34-84.87,8,8,0,1,1-5.94-14.85,60,60,0,0,1,55.53,105.64,95.83,95.83,0,0,1,47.22,37.71A8,8,0,0,1,250.14,206.7Z",
 "user": "M128,40a40,40,0,1,0,40,40A40,40,0,0,0,128,40Zm0,64a24,24,0,1,1,24-24A24,24,0,0,1,128,104Zm72,48H56a8,8,0,0,0-8,8v8a48,48,0,0,0,48,48h64a48,48,0,0,0,48-48v-8A8,8,0,0,0,200,152Zm-8,16a32,32,0,0,1-32,32H96a32,32,0,0,1-32-32v-8H192Z",
 "shield": "M208,40H48A16,16,0,0,0,32,56v56c0,52.72,25.52,84.67,46.93,102.19,23.06,18.86,46,25.26,47,25.53a8,8,0,0,0,4.2,0c1-.27,23.91-6.67,47-25.53C198.48,196.67,224,164.72,224,112V56A16,16,0,0,0,208,40Zm0,72c0,37.07-13.66,67.16-40.6,89.42A129.3,129.3,0,0,1,128,223.62a128.25,128.25,0,0,1-38.92-21.81C61.82,179.51,48,149.3,48,112l0-56,160,0Z",
 "tray": "M208,32H48A16,16,0,0,0,32,48V208a16,16,0,0,0,16,16H208a16,16,0,0,0,16-16V48A16,16,0,0,0,208,32Zm0,176H48V168H76.69a8,8,0,0,1,5.65,2.34l19.32,19.32a8,8,0,0,0,5.65,2.34h41.38a8,8,0,0,0,5.65-2.34l19.32-19.32a8,8,0,0,1,5.65-2.34H208Z",
 "swap": "M213.66,181.66l-32,32a8,8,0,0,1-11.32-11.32L188.69,184H48a8,8,0,0,1,0-16H188.69l-18.35-18.34a8,8,0,0,1,11.32-11.32l32,32A8,8,0,0,1,213.66,181.66Zm-139.32-96L56,104H216a8,8,0,0,0,0-16H67.31L85.66,69.66A8,8,0,0,0,74.34,58.34l-32,32a8,8,0,0,0,0,11.32l32,32A8,8,0,0,0,74.34,145.66Z",
 "rules": "M88,48V16a8,8,0,0,1,16,0V48h48V16a8,8,0,0,1,16,0V48h16a16,16,0,0,1,16,16V208a16,16,0,0,1-16,16H72a16,16,0,0,1-16-16V64A16,16,0,0,1,72,48ZM72,64V208H184V64Zm36,40a8,8,0,0,1,8-8h48a8,8,0,0,1,0,16H116A8,8,0,0,1,108,104Zm0,32a8,8,0,0,1,8-8h48a8,8,0,0,1,0,16H116A8,8,0,0,1,108,136Z",
 "qr": "M104,40H56A16,16,0,0,0,40,56v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V56A16,16,0,0,0,104,40Zm0,64H56V56h48Zm96-64H152a16,16,0,0,0-16,16v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V56A16,16,0,0,0,200,40Zm0,64H152V56h48ZM104,136H56a16,16,0,0,0-16,16v48a16,16,0,0,0,16,16h48a16,16,0,0,0,16-16V152A16,16,0,0,0,104,136Zm0,64H56V152h48Zm96-64H152a8,8,0,0,0-8,8v48a8,8,0,0,0,8,8h16v16a8,8,0,0,0,16,0V184h24a8,8,0,0,0,0-16H184V152h16a8,8,0,0,0,0-16Z",
 "seal": "M128,24A104,104,0,1,0,232,128,104.11,104.11,0,0,0,128,24Zm45.66,85.66-56,56a8,8,0,0,1-11.32,0l-24-24a8,8,0,0,1,11.32-11.32L112,148.69l50.34-50.35a8,8,0,0,1,11.32,11.32Z",
 "flag": "M42.76,50A8,8,0,0,0,40,56V224a8,8,0,0,0,16,0V179.77c26.79-21.16,49.87-9.75,76.45,3.41,16.4,8.11,31.32,15.51,48.22,15.51,13.93,0,28.54-4.75,43.82-18a8,8,0,0,0,2.76-6.25V56A8,8,0,0,0,218.76,50c-28,24.23-51.72,12.49-79.21-1.12C111.07,34.76,78.78,18.79,42.76,50ZM216,172.25c-26.79,21.16-49.87,9.74-76.45-3.41-25-12.35-50.81-25.11-83.55-8.93V59.79c26.79-21.16,49.87-9.75,76.45,3.4,25,12.35,50.81,25.12,83.55,8.94Z",
 "widget": "M216,40H40A16,16,0,0,0,24,56V200a16,16,0,0,0,16,16H216a16,16,0,0,0,16-16V56A16,16,0,0,0,216,40Zm0,160H40V104H216ZM216,88H40V56H216Z",
 "pin": "M128,16a88.1,88.1,0,0,0-88,88c0,75.3,80,132.17,83.41,134.55a8,8,0,0,0,9.18,0C136,236.17,216,179.3,216,104A88.1,88.1,0,0,0,128,16Zm0,56a32,32,0,1,1-32,32A32,32,0,0,1,128,72Z",
 "key": "M216.57,39.43A80,80,0,0,0,83.91,120.78L28.69,176A15.86,15.86,0,0,0,24,187.31V216a16,16,0,0,0,16,16H72a8,8,0,0,0,8-8V208H96a8,8,0,0,0,8-8V184h16a8,8,0,0,0,5.66-2.34l9.56-9.57A79.73,79.73,0,0,0,160,176h.1A80,80,0,0,0,216.57,39.43ZM224,104a63.7,63.7,0,0,1-18.26,45.1,8,8,0,0,1-5.66,2.34H160a8,8,0,0,0-5.66,2.34L144,164.69V176H128a8,8,0,0,0-8,8v16H104a8,8,0,0,0-8,8v8H40V187.31l55.06-55.07A8,8,0,0,0,97.5,122,64,64,0,1,1,224,104Zm-56-24a16,16,0,1,1-16-16A16,16,0,0,1,168,80Z",
}
_TILES = {
 "Schedule": "sun", "Lineup": "sky", "Bulletin": "tangerine", "Requests": "lavender", "Board chat": "lavender",
 "Participants": "sun", "Members": "sky", "Coaches": "tangerine", "Admins": "lavender", "Referees": "lime",
 "Sports": "sun", "Venues": "tangerine", "Plans & passes": "lavender", "Permissions": "lime",
 "Website & sharing": "aqua", "Leadership": "mango", "Integrations": "bubblegum",
 "QR codes": "sun", "Data transfer": "sky", "Usage": "tangerine", "People": "sky",
}
_NUM_TILES = {"Participants", "Members", "Coaches", "Admins", "Referees", "Compliance", "Requests", "Usage"}
def _manage_row(title, desc, href, icon, count=0, tone="info"):
    tile = _TILES.get(title, "carbon")
    if title == "Compliance" and "Shared" in (desc or ""): tile = "sky"
    elif title == "Compliance": tile = "aqua"
    return {"title": title, "desc": desc, "href": href, "icon": _micon(_MANAGE_ICONS[icon]),
            "count": count or 0, "tone": tone, "tile": tile, "num": title in _NUM_TILES}
def expiring_people_count(d):
    ids = set()
    for bucket in expiry_report(d, EXPIRING_DAYS).values():
        for item in bucket:
            ids.add(item["id"])
    return len(ids)
def roster_sets(d, rows=None):
    """Who belongs on Members, Coaches, Admins, and Referees."""
    if rows is None:
        rows = d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system'").fetchall()
    listed = {r[0] for r in d.execute("SELECT member_id FROM coaching_list")}
    referees = {r[0] for r in d.execute("SELECT member_id FROM referee_list")}
    coach_ids = {r["id"] for r in rows if coach_eligibility(d, r)["eligible"]}
    ref_ids = {r["id"] for r in rows if referee_eligibility(d, r)["eligible"]}
    # Coaches = people whose Coach switch is on. Being eligible (credentials done) or on the old coaching list
    # doesn't put someone on the Coaches list; turning Coach off takes them off it.
    coaches = {r["id"] for r in rows if (r["role"] or "") == "coach"}
    refs = {r["id"] for r in rows if r["id"] in referees or r["id"] in ref_ids}
    admins = {r["id"] for r in rows if r["is_admin"] or (r["board_member"] if "board_member" in r.keys() else 0)}
    return {"rows": rows, "listed": listed, "referees": referees, "coach_ids": coach_ids, "ref_ids": ref_ids,
            "coaches": coaches, "refs": refs, "admins": admins}
def manage_home_groups(d):
    """Rows the signed-in coach or admin is allowed to open."""
    host, staff, admin = can_host_practice(), is_staff(), is_club_admin()
    activities, people, club = [], [], []
    if staff or admin:
        activities.append(_manage_row("Schedule", "Practices, scrimmages & games", "/admin", "cal"))
    if host:
        activities.append(_manage_row("Lineup", "Events, tournaments, camps & socials", "/manage/lineup", "people"))
        activities.append(_manage_row("Requests", "Member-submitted events", "/manage/requests", "tray", approval_count(), "info"))
    if admin:
        sets = roster_sets(d)
        people.append(_manage_row("Members", "Everyone on the roster", "/members", "people", len(sets["rows"])))
        people.append(_manage_row("Coaches", "Active coaches", "/members?view=coaches", "user", len(sets["coaches"])))
        people.append(_manage_row("Admins", "Club administrators", "/members?view=admins", "seal", len(sets["admins"])))
        people.append(_manage_row("Referees", "Referee list and referee eligible", "/members?view=referees", "flag", len(sets["refs"])))
        people.append(_manage_row("Compliance", "Memberships & certifications", "/expiring", "shield", expiring_people_count(d), "warn"))
        club.append(_manage_row("Sports & pricing", "Sports, prices, and a free trial", "/manage/pricing", "cal"))
        club.append(_manage_row("Website widget", "Embed the public schedule", "/manage/widget", "widget"))
        club.append(_manage_row("Usage", "Mapbox calls today", "/manage/tools/usage", "rules"))
        club.append(_manage_row("Data transfer", "Import & export", "/manage/tools/transfer", "swap"))
        club.append(_manage_row("Rules", "Policies & requirements", "/requirements", "rules"))
        club.append(_manage_row("QR codes", "Join the club", "/manage/tools/qr", "qr"))
    groups = []
    if activities: groups.append({"label": "Activities", "rows": activities})
    if people: groups.append({"label": "People", "rows": people})
    if club: groups.append({"label": "Club settings", "rows": club})
    return groups
def events_hub_groups(d):
    """Upcoming practices and Lineup events, one group per type."""
    now = wall_pt()
    buckets = {}
    def add(label, item):
        buckets.setdefault(label, []).append(item)
    today = today_pt().isoformat()
    for p in d.execute("""SELECT * FROM practices WHERE cancelled=0 AND (
            (COALESCE(date_precision,'exact')!='month' AND date>=?)
            OR (COALESCE(date_precision,'exact')='month' AND COALESCE(NULLIF(end_date,''), date)>=?)
        ) ORDER BY date, start, id""", (today, today)):
        kind = (p["activity_type"] or "practice") if "activity_type" in p.keys() else "practice"
        if kind not in sports.ACTIVITY_IDS: kind = "practice"
        add(sports.ACTIVITY_NAME.get(kind, "Practice"), {
            "title": practice_title(p),
            "when": practice_when(p) if practice_is_month(p) else "%s · %s" % (fmt_d(p["date"]), fmt_span(p["start"] or "19:00", p["end"] or "20:30")),
            "place": p["location"] or "",
            "href": "/practices/%d?from=admin" % p["id"],
            "going": d.execute("SELECT COUNT(*) FROM rsvps WHERE practice_id=? AND going=1", (p["id"],)).fetchone()[0],
            "sport": p["sport"] if "sport" in p.keys() and p["sport"] else "Water Polo",
            "tone": components.event_tone(kind, False, components.row_color(p)),
            "sort": (effective_sort_date(p), p["start"] or "", p["id"]),
        })
    raw = []
    for r in lineup_query(d):
        if (r["status"] or "") != "published": continue
        try:
            if event_window(r)[1] < now: continue
        except (TypeError, ValueError):
            continue
        raw.append(r)
    for e in lineup_pack(d, raw):
        add(e.get("event_type") or "Event", {
            "title": e["title"],
            "when": e["when"],
            "place": e["where"],
            "href": "/lineup/%d?from=admin" % e["id"],
            "sort": (e.get("sort_date") or effective_sort_date(e), e["id"]),
        })
    order = ["Practice", "Scrimmage", "Game", "Hybrid", "Clinic", "Tournament", "Competition", "Trip", "Social", "Volunteer", "Fundraiser", "Meeting", "Other"]
    groups = []
    for label in order:
        if label in buckets:
            groups.append({"label": label, "items": sorted(buckets.pop(label), key=lambda item: item["sort"])})
    for label in sorted(buckets):
        groups.append({"label": label, "items": sorted(buckets[label], key=lambda item: item["sort"])})
    return groups
class _FormWrap:
    """Request form plus a few keys the lineup saver expects."""
    def __init__(self, form, **over):
        self.form, self.over = form, over
    def get(self, key, default=None):
        if key in self.over: return self.over[key]
        return self.form.get(key, default)
    def getlist(self, key):
        return self.form.getlist(key)
def _picked_color(field):
    v = (request.form.get(field) or "").strip().lower()
    return v if v in dict(components.EVENT_COLORS) else ""
def _own_draft(d, eid):
    """A Lineup draft this person can keep editing from the create form (Back from Preview)."""
    if not eid: return None
    row = lineup_event_row(d, eid)
    if not row or (row["status"] or "") != "draft" or not _ic_host(d, row): return None
    return row
def _event_draft_back(url):
    """A create error goes back to the form with everything the person typed, on the step to fix."""
    form = {k: request.form.getlist(k) for k in request.form if k not in ("csrf", "action")}
    msgs = [m for _c, m in session.get("_flashes", [])] if session.get("_flashes") else []
    last = (msgs[-1] if msgs else "").lower()
    step = 1 if any(w in last for w in ("name", "description", "type", "sport")) else (2 if any(w in last for w in ("date", "location", "place", "days", "repeat")) else 3)
    session["event_draft"] = {"form": form, "step": step}
    did = request.form.get("draft_id", type=int)
    if did: url += ("&" if "?" in url else "?") + "draft=%d" % did
    return redirect(url)
@app.route("/events/new", methods=["GET", "POST"])
@login_required
def event_new():
    """One create screen. Team schedule lands on Home. Lineup events land on Lineup."""
    staff = can_host_practice()
    activity = (request.form.get("activity_type") or request.args.get("type") or "practice").strip().lower()
    if activity not in ("practice", "scrimmage", "game"): activity = "practice"
    lane = (request.form.get("lane") or request.args.get("lane") or "").strip().lower()
    if not staff:
        if (request.args.get("lane") or request.form.get("lane") or "").strip().lower() == "schedule":
            abort(403)
        lane = "lineup"
    elif lane not in ("schedule", "lineup"):
        lane = "lineup" if request.args.get("event_type") else "schedule"
    dup = None
    if request.method == "GET" and staff and request.args.get("copy", type=int):
        lane = "schedule"
        src = db().execute("SELECT * FROM practices WHERE id=?", (request.args.get("copy", type=int),)).fetchone()
        if src: dup = practice_copy_prefill(db(), src)
        if dup: activity = dup["activity"]
    line_types = list(lineupfeed.MEMBER_TYPE_LABELS if not staff else lineupfeed.EVENT_TYPE_LABELS)
    if request.method == "POST":
        action = (request.form.get("action") or "").strip()
        if action not in ("preview", "create_schedule"): abort(400)
        if request.form.get("lane") == "schedule" and not staff: abort(403)
        if not staff:
            posted_type = (request.form.get("event_type") or "").strip()
            if posted_type and posted_type not in lineupfeed.MEMBER_TYPES: abort(403)
        day = parse_date(request.form.get("date"))
        loc = " ".join((request.form.get("location") or "").split())[:300]
        lane_now = (request.form.get("lane") or ("lineup" if not staff else lane))
        precision = (request.form.get("date_precision") or "exact").strip().lower()
        if precision not in ("exact", "month", "recur"): precision = "exact"
        if not staff and precision in ("month", "recur"):
            flash("Add a specific date.")
            return _event_draft_back("/events/new?lane=lineup")
        if lane_now != "lineup" and precision == "month":
            flash("Pick exact dates or a repeat.")
            return _event_draft_back("/events/new")
        if lane_now == "lineup" and precision == "recur":
            flash("Add a specific date.")
            return _event_draft_back("/events/new?lane=lineup")
        month_mode = lane_now == "lineup" and staff and precision == "month"
        recur_mode = lane_now != "lineup" and staff and precision == "recur"
        if not loc or (not month_mode and not day):
            flash("Add a location." if month_mode else "Add a date and a location.")
            return _event_draft_back("/events/new" + ("?lane=lineup" if month_mode else ""))
        d = db()
        if (request.form.get("lane") or lane) != "lineup" and staff:
            try:
                sp = _sports_form()
                sp["activity_type"] = activity
                if request.form.get("title_mode") != "custom": sp["title"] = ""
                note = request.form.get("note") or ""
                if recur_mode:
                    sid = save_series(d)
                    if request.form.get("title_mode") != "custom":
                        d.execute("UPDATE practice_series SET title='' WHERE id=?", (sid,))
                    ids = [r["id"] for r in d.execute("SELECT id FROM practices WHERE series_id=? ORDER BY date, id", (sid,))]
                    if not ids: raise ValueError("Those days fall outside the dates you picked.")
                    if note: d.execute("UPDATE practices SET note=? WHERE series_id=?", (note, sid))
                    if request.form.get("title_mode") != "custom":
                        d.execute("UPDATE practices SET title='' WHERE series_id=?", (sid,))
                    pid = ids[0]
                    if _picked_color("event_color_schedule"):
                        d.execute("UPDATE practice_series SET color=? WHERE id=?", (_picked_color("event_color_schedule"), sid))
                        d.execute("UPDATE practices SET color=? WHERE series_id=?", (_picked_color("event_color_schedule"), sid))
                    for one in ids:
                        if request.form.getlist("social_kind") and not save_social(d, one, request.form):
                            flash("Add a place for the social.")
                    try:
                        if apply_practice_image(d, pid):
                            img = d.execute("SELECT image FROM practices WHERE id=?", (pid,)).fetchone()
                            if img and img["image"]:
                                d.execute("UPDATE practices SET image=? WHERE series_id=? AND id!=?", (img["image"], sid, pid))
                    except ValueError as e: flash(str(e))
                    apply_practice_copy_extras(d, ids)
                    d.commit()
                    flash("Preview", "toast")
                    return redirect("/practices/%d" % pid)
                start = (request.form.get("start") or "19:00").strip() or "19:00"
                end = (request.form.get("end") or "20:30").strip() or "20:30"
                cur = d.execute("""INSERT INTO practices(date,start,end,location,note,activity_type,sport,title,skill_levels,divisions,division_custom,opponent,home_away,gameplay_notes,segments,comp_format)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (day.isoformat(), start, end, loc, note, *sports.sports_tuple(sp)))
                clear_schedule_gap(d, day.isoformat(), loc)
                pid = cur.lastrowid
                save_practice_coaches(d, pid, request.form.getlist("coach"), lead=request.form.get("lead"), focuses=focus_map_from_form())
                if _picked_color("event_color_schedule"):
                    d.execute("UPDATE practices SET color=? WHERE id=?", (_picked_color("event_color_schedule"), pid))
                if request.form.getlist("social_kind"):
                    if not save_social(d, pid, request.form): flash("Add a place for the social.")
                try: apply_practice_image(d, pid)
                except ValueError as e: flash(str(e))
                apply_practice_copy_extras(d, [pid])
                d.commit()
                flash("Preview", "toast")
                return redirect("/practices/%d" % pid)
            except ValueError as e:
                flash(str(e))
                return _event_draft_back("/events/new")
            except sqlite3.IntegrityError:
                flash("A practice already exists at that place on that date.")
                return _event_draft_back("/events/new")
        title = " ".join((request.form.get("line_title") or "").split())
        if not title:
            flash("Add an event name.")
            return _event_draft_back("/events/new?lane=lineup")
        raw_hosting = (request.form.get("hosting") or "").strip()
        hosting_now = "Hosting" if raw_hosting in ("Cohost", "Co-hosting", "Co-host") else lineupfeed.normalize_hosting(raw_hosting, "Attending")
        plan_now = (request.form.get("team_plan") or "").strip() if staff and hosting_now == "Attending" else ""
        if not staff:
            intent_now = ""
        elif hosting_now == "Hosting":
            intent_now, plan_now = "official", "committed"
        else:
            intent_now = "official" if plan_now == "committed" else "considering"
            if plan_now not in lineupfeed.TEAM_PLANS: plan_now = "considering"
        raw_type, type_custom = (request.form.get("event_type") or "Social").strip(), ""
        if staff and ("|" in raw_type or raw_type.startswith("__other__")):
            raw_type, type_custom = lineupfeed.type_choice(raw_type, request.form.get("type_custom"))
        wrapped = _FormWrap(request.form, title=title, start_time=request.form.get("start") or "19:00", end_time=request.form.get("end") or "",
            mode="create" if staff else "suggest", event_type=raw_type,
            hosting=hosting_now, team_intent=intent_now, team_plan=plan_now, action="draft" if staff else "save")
        banner = None
        f = request.files.get("image") if request.files else None
        draft_row = _own_draft(d, request.form.get("draft_id", type=int)) if staff else None
        try:
            if f and f.filename: banner = save_banner(f)
            info = lineupfeed.save_event(d, wrapped, me(), staff, existing=draft_row, banner=banner, parse_date=parse_date)
        except ValueError as e:
            flash(str(e))
            return _event_draft_back("/events/new?lane=lineup")
        except PermissionError:
            abort(403)
        if info and info.get("id"): apply_place_pick(d, info["id"]); apply_volunteer_link(d, info["id"])
        if info and info.get("id"): d.execute("UPDATE lineup_events SET type_custom=? WHERE id=?", (type_custom, info["id"]))
        if info and info.get("id") and staff and info.get("status") == "draft":
            keep = {k: request.form.getlist(k) for k in request.form if k not in ("csrf", "action", "draft_id")}
            d.execute("UPDATE lineup_events SET draft_form=? WHERE id=?", (json.dumps(keep)[:20000], info["id"]))
        if info and info.get("id") and _picked_color("event_color_line"):
            d.execute("UPDATE lineup_events SET color=? WHERE id=?", (_picked_color("event_color_line"), info["id"]))
        if info and info.get("id") and request.form.get("line_sport_on"):
            picked = []
            for x in request.form.getlist("line_sport"):
                x = " ".join(x.split())[:40]
                if x and x not in picked: picked.append(x)
            d.execute("UPDATE lineup_events SET sport=? WHERE id=?", (", ".join(picked), info["id"]))
        d.commit()
        if not staff:
            flash("Sent to admins for review", "toast")
            return redirect("/lineup")
        flash("Preview · nothing is posted until you save", "toast")
        return redirect("/lineup/%d" % info["id"] if info["status"] in ("published", "draft") else "/lineup")
    practice_days = []
    if staff:
        practice_days = [r[0] for r in db().execute(
            "SELECT DISTINCT date FROM practices WHERE cancelled=0 AND date>=? ORDER BY date",
            (today_pt().isoformat(),)).fetchall()]
    event_draft = session.pop("event_draft", None) if request.method == "GET" else None
    draft_id = None
    back_draft = _own_draft(db(), request.args.get("draft", type=int)) if staff and request.method == "GET" else None
    if back_draft:
        try: saved = json.loads(back_draft["draft_form"] or "{}")
        except ValueError: saved = {}
        if saved:
            event_draft = event_draft or {"form": saved, "step": 3}
            draft_id, lane = back_draft["id"], "lineup"
    return page(T["event_new"], tab="event_new", event_draft=event_draft, draft_id=draft_id, staff=staff, lane=lane, activity=activity, line_types=line_types,
        coaches=coach_candidates(db()) if staff else [], dup=dup, practice_days=practice_days,
        plan_back=("/practices/%d" % dup["id"]) if dup else (("/manage/lineup" if lane == "lineup" else ("/admin" if is_staff() else "/manage/schedule")) if staff else "/lineup"),
        plan_title=("Create event" if staff else "Suggest an event"),
        plan_save=("Save" if dup else ("Preview" if staff else "Submit")))
@app.route("/admin/approvals", methods=["GET", "POST"])
@login_required
def approvals():
    if not can_host_practice(): abort(403)
    d = db()
    if request.method == "POST":
        action = (request.form.get("action") or "").strip()
        if action == "category_add":
            name = " ".join((request.form.get("name") or "").split())[:80]
            chip = " ".join((request.form.get("chip") or "").split())[:40]
            if not name or not chip: flash("Add a name and a short filter label."); return redirect("/admin/approvals")
            slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "category"
            base, n = slug, 2
            while d.execute("SELECT 1 FROM lineup_categories WHERE slug=?", (slug,)).fetchone():
                slug = "%s-%d" % (base, n); n += 1
            sort = (d.execute("SELECT COALESCE(MAX(sort),0) FROM lineup_categories").fetchone()[0] or 0) + 1
            d.execute("""INSERT INTO lineup_categories(slug, name, chip, member_ok, intent_ok, hosting_ok, sort, active)
                VALUES(?,?,?,?,?,?,?,1)""", (slug, name, chip, 1 if request.form.get("member_ok") else 0,
                1 if request.form.get("intent_ok") else 0, 1 if request.form.get("hosting_ok") else 0, sort))
            d.commit(); flash("Category added", "toast"); return redirect("/admin/approvals")
        if action == "category_toggle":
            cid = request.form.get("category_id", type=int)
            if cid: d.execute("UPDATE lineup_categories SET active=CASE WHEN active=1 THEN 0 ELSE 1 END WHERE id=?", (cid,)); d.commit()
            return redirect("/admin/approvals")
        if action == "create_session":
            activity = (request.form.get("activity_type") or "practice").strip().lower()
            if activity not in ("practice", "scrimmage", "game"): activity = "practice"
            day = parse_date(request.form.get("date"))
            loc = " ".join((request.form.get("location") or "").split())[:300]
            if not day: flash("Add a date."); return redirect("/admin/approvals")
            if not loc: flash("Add a location."); return redirect("/admin/approvals")
            start = (request.form.get("start") or "19:00").strip() or "19:00"
            end = (request.form.get("end") or "20:30").strip() or "20:30"
            try:
                sp = _sports_form()
                sp["activity_type"] = activity
                d.execute("""INSERT INTO practices(date,start,end,location,note,activity_type,sport,title,skill_levels,divisions,division_custom,opponent,home_away,gameplay_notes,segments,comp_format)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (day.isoformat(), start, end, loc, "", *sports.sports_tuple(sp)))
                clear_schedule_gap(d, day.isoformat(), loc)
                d.commit(); flash("Created", "toast")
            except sqlite3.IntegrityError:
                flash("A practice already exists at that place on that date.")
            return redirect("/admin/approvals")
        eid = request.form.get("event_id", type=int)
        row = lineup_event_row(d, eid) if eid else None
        if not row: abort(404)
        if action == "approve":
            d.execute("UPDATE lineup_events SET status='published', official=0, review_note='' WHERE id=?", (eid,))
            d.commit(); notify_lineup_review(d, lineup_event_row(d, eid), "approved"); d.commit()
            if (row["status"] or "") != "published": announce_lineup_later(eid, row["created_by"])
            flash("Published", "toast")
        elif action == "changes":
            note = (request.form.get("note") or "").strip()[:500]
            if not note: flash("Add a note for the host."); return redirect("/admin/approvals")
            d.execute("UPDATE lineup_events SET status='changes_requested', review_note=? WHERE id=?", (note, eid))
            d.commit(); notify_lineup_review(d, lineup_event_row(d, eid), "changes"); d.commit()
            flash("Sent back", "toast")
        elif action == "decline":
            note = (request.form.get("note") or "").strip()[:500]
            if not note: flash("Add a reason."); return redirect("/admin/approvals")
            d.execute("UPDATE lineup_events SET status='declined', review_note=? WHERE id=?", (note, eid))
            d.commit(); notify_lineup_review(d, lineup_event_row(d, eid), "declined"); d.commit()
            flash("Declined", "toast")
        else: abort(400)
        return redirect("/manage/requests")
    return redirect("/manage/requests")
def _request_people(d, packed):
    ids = sorted({e["created_by"] for e in packed if e.get("created_by")})
    names = {}
    if ids:
        marks = ",".join("?" * len(ids))
        for m in d.execute("SELECT id, first, last, preferred_first FROM members WHERE id IN (%s)" % marks, ids):
            names[m["id"]] = "%s %s" % (display_first(m), m["last"] or "")
    for e in packed:
        e["submitter"] = names.get(e.get("created_by"), "")
    return packed
def _request_rows(d, view):
    if view == "approved":
        wanted = lambda e: (e["status"] or "") == "published" and (e.get("submitted") or "")
    elif view == "declined":
        wanted = lambda e: (e["status"] or "") == "declined"
    else:
        view = "pending"
        wanted = lambda e: (e["status"] or "") in ("pending", "changes_requested")
    packed = _request_people(d, lineup_pack(d, list(lineup_query(d))))
    rows = [e for e in packed if wanted(e)]
    rows.sort(key=lambda e: (e.get("submitted") or e.get("sort_date") or effective_sort_date(e), e["id"]), reverse=(view != "pending"))
    return view, rows
def signup_days(d):
    """(first seen, cleared) days. First seen = the account being made, their first check-in, or the first
    practice they said they were going to, whichever is earliest (see first_seen_days)."""
    joined = list(first_seen_days(d).values())
    verified = []
    for r in d.execute("SELECT usawp_verified_at FROM members WHERE COALESCE(role,'')!='system'"):
        vday = _stamp_day(r["usawp_verified_at"], utc=False)
        if vday: verified.append(vday)
    return joined, verified
def first_seen_days(d):
    """{member_id: first day seen}: the earliest of the account being made, their first check-in, or the first
    practice they said they were going to. People who came before the app count from their first practice."""
    first = {}
    for r in d.execute("SELECT id, created FROM members WHERE COALESCE(role,'')!='system'"):
        first[r["id"]] = _stamp_day(r["created"], utc=True)
    for sql in ("SELECT member_id, MIN(practice_date) AS day FROM checkins GROUP BY member_id",
                """SELECT v.member_id, MIN(p.date) AS day FROM rsvps v JOIN practices p ON p.id=v.practice_id WHERE v.going=1 GROUP BY v.member_id"""):
        for r in d.execute(sql):
            try: day = dt.date.fromisoformat(str(r["day"] or "")[:10])
            except ValueError: continue
            if r["member_id"] in first and (first[r["member_id"]] is None or day < first[r["member_id"]]): first[r["member_id"]] = day
    return {mid: day for mid, day in first.items() if day}
def _manage_catalog(d):
    """Destinations the signed-in person may open. Counts stay off when they are zero."""
    host, staff, admin = can_host_practice(), is_staff(), is_club_admin()
    board = is_board()
    rows = []
    def add(area, title, desc, href, icon, keywords, count=0, tone="info"):
        rows.append({"area": area, "title": title, "desc": desc, "href": href, "icon": icon,
                     "keywords": keywords, "count": count or 0, "tone": tone})
    if board:
        add("activities", "Board chat", "Private to the board. It can't be deleted.", "/chat?c=board", "tray", "board chat room")
    if staff or admin:
        add("activities", "Schedule", "Practices, scrimmages, and games", "/admin", "cal", "practice scrimmage game schedule")
    if admin:
        add("activities", "Weekly schedule", "Each sport's regular weekly times, for your website", "/manage/usual-schedule", "cal", "usual regular weekly hours times general schedule website embed")
    if host:
        add("activities", "Lineup", "Events, tournaments, camps, and socials", "/manage/lineup", "people", "event tournament camp trip lineup")
        # Bulletin hidden for now (Nov 13).
        add("activities", "Requests", "Member-submitted events", "/manage/requests", "tray", "approval pending request")
    if admin:
        add("activities", "Email", "Send news to members. See what went out.", "/manage/email", "tray", "email newsletter news announcement send")
        add("people", "People", "Participants, members, coaches, admins, and referees", "/manage/area/people", "people", "participant member coach admin referee roster compliance membership certification expiring", expiring_people_count(d), "warn")
        # Nov 13: Compliance is covered per sport, so it's folded into Sports (its route stays for old links).
        add("club", "Sports", "Club supported sports, sports insurance and requirements", "/manage/club/programs", "cal",
            "sport program water polo swimming requirement safesport usawp usms eligibility division compliance insurance credentials background screening certification")
        # Club list (Figma 61 · M3): Sports, Plans & payments, Venues, Documents, Roles & permissions, Website & sharing, Reminders.
        add("club", "Plans & payments", "Memberships, drop-ins, pricing and how members pay", "/manage/club/plans", "seal", "pricing payment trial free trial drop-in drop in plan pass integration club assistant provider payment link")
        add("club", "Venues", "Manage locations and assign them to sports", "/manage/club/venues", "pin", "venue pool location address marina westminster")
        add("club", "Documents", "Waiver and agreements members sign on their first Going", "/manage/club/documents", "shield", "waiver liability agreement sign version document code of conduct")
        add("club", "Staff", "The board, sport leads, coaches, and referees", "/manage/club/leaders", "key", "staff coaches coach leaders leadership board president treasurer secretary sport leads head coach captain permission admin admin lite sport admin who can manage role")
        add("club", "Website & sharing", "Public schedule and the website widget", "/manage/widget", "widget", "embed website widget preview")
        add("club", "Reminders", "Emails and notifications before a practice. Off until you turn them on.", "/manage/club/reminders", "tray", "practice reminder email hours before")
        add("tools", "QR codes", "Join the club", "/manage/tools/qr", "qr", "qr code join check-in")
        add("tools", "Data transfer", "Import and export", "/manage/tools/transfer", "swap", "csv import export export csv")
        add("tools", "Usage", "Mapbox calls today", "/manage/tools/usage", "rules", "mapbox usage", mapbox_calls_today())
        add("tools", "Weather tracking", "On · severe weather near practices goes to coaches" if weather_tracking_on(d) else "Off · turn on to warn coaches about severe weather",
            "/manage/tools/weather", "flag", "weather storm lightning thunder heat wind alert forecast")
    return rows
_AREA_COPY = {
    "activities": ("Activities", "Schedule, Lineup, requests and email"),
    "people": ("People", "Participants, members, coaches, admins, and referees"),
    "club": ("Club", "Sports, plans, and sharing"),
    "tools": ("Tools", "QR codes, data transfer, usage, and weather tracking"),
}
def _manage_week(d, admin):
    """This week's sessions for Manage home. Preview data only; no new rows."""
    today = today_pt()
    start, end = today.isoformat(), (today + dt.timedelta(days=6)).isoformat()
    items = []
    for p in d.execute("""SELECT * FROM practices WHERE cancelled=0 AND date>=? AND date<=?
        ORDER BY date, start, id""", (start, end)):
        n = d.execute("SELECT COUNT(*) FROM rsvps WHERE practice_id=? AND going=1", (p["id"],)).fetchone()[0]
        kind = ((p["activity_type"] if "activity_type" in p.keys() else "") or "practice").lower()
        label = {"scrimmage": "Scrimmage", "game": "Game"}.get(kind, "Practice")
        tone = components.event_tone(kind, bool(p["cancelled"]) if "cancelled" in p.keys() else False, components.row_color(p))
        wd = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][dt.date.fromisoformat(p["date"]).weekday()]
        place = ((p["location"] or "").split(",")[0] or "Pool")
        if admin:
            action, href = "Edit", "/practices/%d?edit=1" % p["id"]
            meta = "%s · %d going" % (place, n)
        elif p["date"] == start:
            action, href = "Check in", "/admin?date=%s" % p["date"]
            meta = "You coach · %d going" % n
        else:
            action, href = "Edit", "/practices/%d?edit=1" % p["id"]
            meta = "You coach · %d going" % n
        items.append({"title": "%s %s · %s" % (wd, fmt_t(p["start"] or "19:00"), label),
                      "meta": meta, "href": href, "action": action, "tone": tone, "sort": (p["date"], p["start"] or "", p["id"])})
    try:
        cols = {r[1] for r in d.execute("PRAGMA table_info(lineup_events)")}
        if "date" in cols and "title" in cols:
            status = "AND COALESCE(status,'published')='published'" if "status" in cols else ""
            for e in d.execute("SELECT * FROM lineup_events WHERE date>=? AND date<=? %s ORDER BY date, id" % status, (start, end)):
                try:
                    place = (e["venue"] if "venue" in e.keys() and e["venue"] else "") or (e["city"] if "city" in e.keys() else "") or (e["location"] or "")
                    kind = (e["event_type"] if "event_type" in e.keys() and e["event_type"] else "") or (e["subtype"] if "subtype" in e.keys() else "") or "Event"
                    wd = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][dt.date.fromisoformat(str(e["date"])[:10]).weekday()]
                    items.append({"title": "%s · %s" % (wd, e["title"]), "meta": "%s · %s" % (kind, place or "Lineup"),
                                  "href": "/lineup/%d/edit" % e["id"], "action": "Edit", "tone": components.event_tone(e["event_type"] if "event_type" in e.keys() else "lineup", False, components.row_color(e)),
                                  "sort": (str(e["date"]), "", e["id"])})
                except (TypeError, ValueError):
                    continue
    except sqlite3.OperationalError:
        pass
    items.sort(key=lambda item: item["sort"])
    return items
def _manage_people_preview(d):
    """A short roster for the Manage People chip. Not cleared floats first."""
    people, needs = [], 0
    rows = d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system' ORDER BY last, first, id").fetchall()
    for person in rows:
        try:
            cl = clearance(d, person)
            bad = not cl["ok"]
        except Exception:
            bad = False
        if bad: needs += 1
        if person["is_admin"]: sub = "Admin"
        elif (person["role"] or "") == "coach": sub = "Coach"
        else: sub = "Member"
        if bad: sub = "USAWP missing · " + sub
        people.append({
            "name": ("%s %s" % (display_first(person), person["last"] or "")).strip(),
            "sub": sub, "chip": "Not cleared" if bad else "Cleared",
            "tone": "tang" if bad else "lime", "href": "/profile/%d" % person["id"],
            "rank": 0 if bad else 1,
        })
    people.sort(key=lambda row: (row["rank"], row["name"]))
    return people[:8], needs, len(rows)
@app.route("/manage")
@login_required
def manage_home():
    if not can_open_manage(): abort(403)
    d = db()
    catalog = _manage_catalog(d)
    admin = is_club_admin()
    club_rows = [_manage_row(row["title"], row["desc"], row["href"], row["icon"], row["count"], row["tone"]) for row in catalog if row["area"] == "club"]
    tool_rows = [_manage_row(row["title"], row["desc"], row["href"], row["icon"], row["count"], row["tone"]) for row in catalog if row["area"] == "tools"]
    growth = ""
    people_preview, needs_n, people_n = [], 0, 0
    if admin:
        growth = chart_card(growth_chart(*signup_days(d)), attendance_chart(recent_checkins(d)))
        people_preview, needs_n, people_n = _manage_people_preview(d)
    return page(T["manage"], tab="manage", growth=growth, club_admin=admin, club_rows=club_rows, tool_rows=tool_rows,
        week=_manage_week(d, admin), people_preview=people_preview, needs_n=needs_n, people_n=people_n, stat=manage_stat(d), charts=manage_charts(d))
def manage_stat(d):
    """08.13 Avg checked in: check-ins per practice day over the last 4 weeks, the change vs the 4 weeks
    before, and the average for each weekday (Mon–Sun) over the last 8 weeks."""
    today = today_pt()
    since = (today - dt.timedelta(days=56)).isoformat()
    rows = d.execute("""SELECT p.date, (SELECT COUNT(*) FROM checkins c WHERE c.practice_date=p.date) AS n
        FROM practices p WHERE COALESCE(p.cancelled,0)=0 AND p.date>=? AND p.date<=? GROUP BY p.date""", (since, today.isoformat())).fetchall()
    if not rows:
        return None
    cut = (today - dt.timedelta(days=28)).isoformat()
    recent = [r["n"] for r in rows if r["date"] > cut]
    before = [r["n"] for r in rows if r["date"] <= cut]
    avg = lambda xs: (sum(xs) / len(xs)) if xs else 0
    value = round(avg(recent) if recent else avg(before))
    delta = ""
    if recent and before:
        diff = round(avg(recent) - avg(before))
        delta = ("+%d vs last" % diff) if diff >= 0 else ("%d vs last" % diff)
    by_day = {i: [] for i in range(7)}
    for r in rows:
        by_day[dt.date.fromisoformat(r["date"]).weekday()].append(r["n"])
    bars = [(lab, avg(by_day[i])) for i, lab in enumerate("MTWTFSS")]
    return {"value": value, "delta": delta, "bars": bars}
def _bucket_plan(first, today):
    """Membership bars (08.13): months when there are 8 months of history, else half-months when there are
    8 of those, else the last 8 weeks. Returns [(label, end_date, tip_label)] oldest first, at most 8."""
    def month_end(y, m):
        return (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1))
    months_back = (today.year - first.year) * 12 + (today.month - first.month)
    out = []
    if months_back >= 7:
        y, m = today.year, today.month
        for _ in range(8):
            end = min(month_end(y, m), today)
            out.append((dt.date(y, m, 1).strftime("%b"), end, end.strftime("%B %Y") if end != today else "Now"))
            y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    elif (today - first).days >= 120:
        end = today
        for _ in range(8):
            out.append(("%d/%d" % (end.month, end.day), end, "%s %d" % (end.strftime("%b"), end.day) if end != today else "Now"))
            end = dt.date(end.year, end.month, 15) if end.day > 15 else dt.date(end.year, end.month, 1) - dt.timedelta(days=1)
            if end < first - dt.timedelta(days=16): break
    else:
        end = today
        for _ in range(8):
            out.append(("%d/%d" % (end.month, end.day), end, "Week of %s %d" % ((end - dt.timedelta(days=6)).strftime("%b"), (end - dt.timedelta(days=6)).day) if end != today else "Now"))
            end -= dt.timedelta(days=7)
    out.reverse()
    return out


def manage_charts(d, today=None):
    """08.13 Manage chart card. Two views, real data only.
    Practices: average checked in per practice day this year; bars are the latest 8 practice days.
    Members: current count; bars are the member count at the end of each bucket, split by whether the
    member was cleared (USAWP verified) by then. Past expiries aren't recorded, so there's no 'expired' split."""
    today = today or today_pt()
    year0 = dt.date(today.year, 1, 1).isoformat()
    days = d.execute("""SELECT p.date, (SELECT COUNT(*) FROM checkins c WHERE c.practice_date=p.date) AS n FROM practices p
        WHERE COALESCE(p.cancelled,0)=0 AND p.date>=? AND p.date<=? GROUP BY p.date ORDER BY p.date""", (year0, today.isoformat())).fetchall()
    # Today's practice counts toward the average once someone is checked in; until then it's only a bar.
    counted = [r for r in days if r["date"] < today.isoformat() or r["n"] > 0]
    avg = (sum(r["n"] for r in counted) / len(counted)) if counted else 0
    last = days[-8:]
    att_bars = []
    for r in last:
        day = dt.date.fromisoformat(r["date"])
        att_bars.append({"label": "%d/%d" % (day.month, day.day), "segs": [int(r["n"])],
                         "tip": "%s %s %d · %d checked in" % (day.strftime("%a"), day.strftime("%b"), day.day, r["n"])})
    practices = {"key": "practices", "kicker": "AVG CHECKED IN · %d" % today.year, "value": ("%.1f" % avg).rstrip("0").rstrip(".") if counted else "–",
                 "title": "People", "sub": ("per practice · %d practice%s this year" % (len(counted), "" if len(counted) == 1 else "s")) if counted else "No practices yet this year",
                 "bars": att_bars, "series": [("Checked in", "")], "empty": "No practices yet this year."}
    joined, verified = signup_days(d)
    joined = sorted(x for x in joined if x <= today)
    total = len(joined)
    mem_bars = []
    if joined:
        for label, end, tip in _bucket_plan(joined[0], today):
            n = sum(1 for x in joined if x <= end)
            c = min(n, sum(1 for x in verified if x <= end))
            mem_bars.append({"label": label, "segs": [c, n - c], "tip": "%s · %d member%s, %d cleared" % (tip, n, "" if n == 1 else "s", c)})
    this_year = sum(1 for x in joined if x.isoformat() >= year0)
    cleared_now = mem_bars[-1]["segs"][0] if mem_bars else 0
    members = {"key": "members", "kicker": "PARTICIPANTS · %d" % today.year, "value": str(total), "title": "Participants",
               "sub": "%+d since Jan 1" % this_year, "bars": mem_bars,
               "series": [("Cleared", cleared_now), ("Not cleared yet", total - cleared_now)], "empty": "No participants yet."}
    import clubadmin
    # Members vs participants: everyone on the roster by then, split by who held a membership on that date
    # (a monthly membership, or a pass that applies on its own, like the coach pass).
    people = [(mid, day.isoformat()) for mid, day in first_seen_days(d).items()]
    # Members count from the day their membership started (valid from; else when it was recorded or first
    # paid; else today, so an undated membership never fills in the past). Same rule as
    # clubadmin.has_monthly_membership otherwise, read once instead of per person per bar.
    spans = {}
    try:
        paid_at = {r["entitlement_id"]: str(r["at"] or "")[:10] for r in d.execute(
            "SELECT entitlement_id, MIN(at) AS at FROM payment_records WHERE entitlement_id IS NOT NULL GROUP BY entitlement_id")}
        for e in d.execute("""SELECT e.id, e.member_id, e.valid_from, e.paid_through, e.created_at FROM access_entitlements e
                JOIN payment_plans p ON p.id=e.plan_id WHERE p.kind='monthly' AND e.status='active'"""):
            start = str(e["valid_from"] or "")[:10] or str(e["created_at"] or "")[:10] or paid_at.get(e["id"], "") or today.isoformat()
            spans.setdefault(e["member_id"], []).append((start, str(e["paid_through"] or "")[:10]))
    except Exception:
        pass
    # Coaches on an automatic pass count from the day that pass started applying.
    if d.execute("SELECT 1 FROM payment_plans WHERE COALESCE(audience,'')='coaches' AND active=1 AND COALESCE(archived,0)=0").fetchone():
        for mid, _made in people:
            got = clubadmin.auto_passes(d, mid, today.isoformat())
            if got:
                spans.setdefault(mid, []).append((min(clubadmin.auto_pass_since(d, p, today.isoformat()) for p in got), ""))
    def is_member(mid, day):
        return any(not (start and start > day) and not (through and through < day) for start, through in spans.get(mid, []))
    paid_bars = []
    if joined:
        for label, end, tip in _bucket_plan(joined[0], today):
            day = end.isoformat()
            n = len([x for x in joined if x <= end])
            m = min(n, sum(1 for mid, made in people if made <= day and is_member(mid, day)))
            paid_bars.append({"label": label, "segs": [m, n - m],
                              "tip": "%s · %d member%s of %d participant%s" % (tip, m, "" if m == 1 else "s", n, "" if n == 1 else "s")})
    members_now = paid_bars[-1]["segs"][0] if paid_bars else 0
    paid = {"key": "membership", "kicker": "MEMBERS · %d" % today.year, "value": str(members_now), "title": "Dues-Paying Members",
            "sub": "of %d participant%s" % (total, "" if total == 1 else "s"), "bars": paid_bars,
            "series": [("Members", members_now), ("Not members", total - members_now)], "empty": "No participants yet."}
    return [practices, members, paid]
def _search_words(q):
    needle = " ".join((q or "").split()).casefold()
    return needle, needle.split()
def _search_hit(hay, needle, words):
    hay = (hay or "").casefold()
    return bool(needle) and (needle in hay or all(word in hay for word in words))
def _manage_search(d, q, admin):
    """Settings for anyone who can open Manage. People only for an admin, from this org's roster."""
    needle, words = _search_words(q)
    settings = []
    if needle:
        for row in _manage_catalog(d):
            hay = " ".join([row["title"], row["desc"], row["keywords"]])
            if _search_hit(hay, needle, words):
                settings.append({"title": row["title"], "desc": row["desc"], "href": row["href"]})
    people = []
    if needle and admin:
        refs = {row[0] for row in d.execute("SELECT member_id FROM referee_list")}
        for person in d.execute("""SELECT * FROM members WHERE COALESCE(role,'')!='system' ORDER BY last, first, id"""):
            name = ("%s %s" % (display_first(person), person["last"] or "")).strip()
            # Names match anywhere; the email address only when the search looks like one, so "eli" doesn't
            # pull in someone whose address happens to contain those letters.
            hay = " ".join(part for part in (person["first"], person["preferred_first"], person["last"], name,
                                             person["email"] if "@" in q or "." in q else "") if part)
            if not _search_hit(hay, needle, words): continue
            roles = []
            if person["is_admin"]: roles.append("Admin")
            if (person["role"] or "") == "coach": roles.append("Coach")
            if person["id"] in refs: roles.append("Referee")
            try:
                status = list_status(d, person, "members")["word"]
            except Exception:
                status = ""
            people.append({
                "name": name, "role": " · ".join(roles) or "Member", "status": status,
                "initials": initials(person),
                "photo": ("/avatar/%d?v=%s" % (person["id"], person["photo"])) if person["photo"] else "",
                "href": "/profile/%d" % person["id"],
            })
            if len(people) >= 24: break
    return {"people": people, "settings": settings}
@app.route("/manage/search")
@login_required
def manage_search():
    if not can_open_manage(): abort(403)
    q = " ".join((request.args.get("q") or "").split())
    if not q or len(q) > 80:
        return jsonify(people=[], settings=[])
    return jsonify(**_manage_search(db(), q, is_club_admin()))
def _club_page(title, subtitle, body, back):
    import clubadmin
    clubadmin.ensure(db())
    return page(ui.ADMIN_NAV + "{{ admin_page(title, subtitle) }}<div class=pageactrow>{% if add_href %}<a class=\"btn btn-secondary\" href=\"{{ add_href }}\">{{ add_label }}</a>{% endif %}</div>{{ club_body|safe }}",
        tab="admin", admin_back=back, title=title, subtitle=subtitle, club_body=body, add_href="", add_label="")
@app.route("/manage/club/programs/new", methods=["GET", "POST"])
@admin_required
def club_program_new():
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    if request.method == "POST":
        try:
            slug = clubadmin.create_program(d, request.form)
            before = d.execute("SELECT COUNT(*) FROM practices").fetchone()[0]
            d.commit()
            if d.execute("SELECT COUNT(*) FROM practices").fetchone()[0] != before:
                raise RuntimeError("adding a sport must not create sessions")
            flash("Saved", "toast")
            return redirect("/manage/club/programs/" + slug)
        except ValueError as exc:
            flash(str(exc))
    return page(ui.ADMIN_NAV + "{{ admin_page('Add sport', 'Starts off. Saving does not add sessions.') }}{{ club_body|safe }}",
        tab="admin", admin_back="/manage/club/programs", club_body=clubadmin.add_program_html(d, csrf_field()))
@app.route("/manage/club/programs", methods=["GET"])
@admin_required
def club_programs():
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    body = clubadmin.programs_html(d) + '<p style="margin-top:16px"><a class="rg-btn primary full" href="/manage/club/programs/new">Add sport</a></p>'
    # The Compliance page is retired into here: shared requirement definitions, defined once, applied per sport.
    # Club requirements hidden on Sports for now (Nov 13).
    if False: body += '<section id=requirements><h3 class=rg-day>Club requirements</h3>' + clubadmin.compliance_html(d) + '</section>'
    return page(ui.ADMIN_NAV + "{{ admin_page('Sports', 'Club supported sports, sports insurance and requirements.') }}{{ club_body|safe }}",
        tab="admin", club_body=body)
@app.route("/manage/club/programs/<slug>", methods=["GET", "POST"])
@admin_required
def club_program(slug):
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    program = clubadmin.program_by_slug(d, slug)
    if not program:
        abort(404)
    if request.method == "POST":
        try:
            before = d.execute("SELECT COUNT(*) FROM practices").fetchone()[0]
            rsvps = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
            action = request.form.get("action") or ""
            if action == "active":
                clubadmin.set_active(d, slug, request.form.getlist("active")[-1:] == ["1"])
            elif action == "body":
                clubadmin.save_body(d, slug, request.form)
            elif action == "sex_options":
                clubadmin.save_sex_options(d, slug, request.form)
            elif action == "add_body":
                made = clubadmin.add_body(d, slug, request.form)
                d.commit()
                flash(("Added. Now pick who needs " + " and ".join(made) + ".") if made else "Governing body added", "toast")
                return redirect("/manage/club/programs/%s/roles/athlete" % slug if made else "/manage/club/programs/" + slug)
            else:
                clubadmin.set_active(d, slug, request.form.get("active") == "1")
            if action in ("active", "body", "sex_options"):
                pass
            elif request.form.get("activity_practice") or request.form.get("activity_scrimmage") or request.form.get("activity_game"):
                clubadmin.save_overview(d, slug, request.form)
                clubadmin.save_schedule(d, slug, request.form)
            else:
                clubadmin.save_sport_identity(d, slug, request.form)
            d.commit()
            if d.execute("SELECT COUNT(*) FROM practices").fetchone()[0] != before or d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] != rsvps:
                raise RuntimeError("a sport template must not change sessions or RSVPs")
            flash("Saved", "toast")
        except ValueError as exc:
            flash(str(exc))
        return redirect("/manage/club/programs/" + slug)
    return page(ui.ADMIN_NAV + "{{ admin_page(title, 'Who needs what, and skill divisions.') }}{{ club_body|safe }}",
        tab="admin", admin_back="/manage/club/programs", title=program["name"], club_body=clubadmin.program_detail_html(d, program, csrf_field()))
@app.route("/manage/club/programs/<slug>/requirements/new", methods=["GET", "POST"])
@admin_required
def club_program_requirement_new(slug):
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    program = clubadmin.program_by_slug(d, slug)
    if not program:
        abort(404)
    if request.method == "POST":
        try:
            clubadmin.save_requirement(d, None, request.form)
            d.commit()
            flash("Saved", "toast")
            return redirect("/manage/club/programs/" + slug)
        except ValueError as exc:
            flash(str(exc))
    role = (request.args.get("role") or "").strip()
    if role not in ("athlete", "coach", "referee"):
        role = ""
    return page(ui.ADMIN_NAV + "{{ admin_page('Add requirement', subtitle) }}{{ club_body|safe }}",
        tab="admin", admin_back="/manage/club/programs/" + slug, subtitle="Starts checked for %s. Check another sport to share it." % program["name"],
        club_body=clubadmin.requirement_edit_html(d, None, None, csrf_field(), preset_ids=[program["id"]], sport=slug, preset_role=role))
@app.route("/manage/club/programs/<slug>/roles/<role>", methods=["GET"])
@admin_required
def sport_role_rules(slug, role):
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    program = clubadmin.program_by_slug(d, slug)
    if not program or role not in dict(clubadmin.REQ_GROUPS):
        abort(404)
    label = dict(clubadmin.REQ_GROUPS)[role]
    return page(ui.ADMIN_NAV + "{{ admin_page(title, subtitle) }}{{ club_body|safe }}",
        tab="admin", admin_back="/manage/club/programs/" + slug, title=label,
        subtitle="Requirements for %s in %s." % (label.lower(), program["name"]),
        club_body=clubadmin.role_rules_html(d, program, role))
@app.route("/manage/club/programs/<slug>/rules/new", methods=["GET", "POST"])
@admin_required
def sport_rule_new(slug):
    return _sport_rule_form(slug, None)
@app.route("/manage/club/programs/<slug>/rules/<int:rule_id>", methods=["GET", "POST"])
@admin_required
def sport_rule_edit(slug, rule_id):
    return _sport_rule_form(slug, rule_id)
def _sport_rule_form(slug, rule_id):
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    program = clubadmin.program_by_slug(d, slug)
    if not program:
        abort(404)
    row = None
    if rule_id:
        row = d.execute("SELECT * FROM program_rules WHERE id=? AND program_id=?", (rule_id, program["id"])).fetchone()
        if not row:
            abort(404)
    role = (request.args.get("role") or (row["roles"].split(",")[0] if row and row["roles"] else "athlete")).strip()
    if role not in dict(clubadmin.REQ_GROUPS):
        role = "athlete"
    back = "/manage/club/programs/%s/roles/%s" % (slug, role)
    if request.method == "POST":
        action = request.form.get("action") or "save"
        try:
            before = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
            if action == "remove" and row:
                clubadmin.remove_program_rule(d, program, row["id"])
            else:
                clubadmin.save_program_rule(d, program, row["id"] if row else None, request.form)
            d.commit()
            if d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] != before:
                raise RuntimeError("a compliance rule must not change RSVPs")
            flash("Saved", "toast")
            return redirect(back)
        except ValueError as exc:
            flash(str(exc))
    title = row["name"] if False else ("Edit requirement" if row else "Add requirement")
    if row:
        named = d.execute("SELECT name FROM requirements WHERE id=?", (row["requirement_id"],)).fetchone()
        title = named["name"] if named else "Edit requirement"
    return page(ui.ADMIN_NAV + "{{ admin_page(title, 'This rule applies to this sport only.') }}{{ club_body|safe }}",
        tab="admin", admin_back=back, title=title, club_body=clubadmin.rule_edit_html(d, program, row, csrf_field(), preset_role=role))
@app.route("/manage/club/programs/<slug>/divisions", methods=["GET"])
@admin_required
def sport_divisions(slug):
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    program = clubadmin.program_by_slug(d, slug)
    if not program:
        abort(404)
    return page(ui.ADMIN_NAV + "{{ admin_page('Divisions', 'Skill levels for this sport. All levels stays available on each session.') }}{{ club_body|safe }}",
        tab="admin", admin_back="/manage/club/programs/" + slug, club_body=clubadmin.divisions_html(d, program))
@app.route("/manage/club/compliance", methods=["GET"])
@admin_required
def club_compliance():
    """Retired (Nov 13): covered by Sports. Shared definitions are listed on the Sports page."""
    return redirect("/manage/club/programs#requirements", 301)
@app.route("/manage/club/compliance/new", methods=["GET", "POST"])
@admin_required
def club_compliance_new():
    return _definition_form(None)
@app.route("/manage/club/compliance/<int:req_id>", methods=["GET", "POST"])
@admin_required
def club_compliance_edit(req_id):
    return _definition_form(req_id)
def _definition_form(req_id):
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    req = None
    if req_id:
        req = d.execute("SELECT * FROM requirements WHERE id=?", (req_id,)).fetchone()
        if not req:
            abort(404)
    if request.method == "POST":
        try:
            before = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
            saved = clubadmin.save_definition(d, req["id"] if req else None, request.form)
            d.commit()
            if d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] != before:
                raise RuntimeError("a requirement definition must not change RSVPs")
            flash("Saved", "toast")
            return redirect("/manage/club/compliance/%d" % saved)
        except ValueError as exc:
            flash(str(exc))
    title = req["name"] if req else "Add requirement"
    return page(ui.ADMIN_NAV + "{{ admin_page(title, 'Defined once. Each sport sets its own rule.') }}{{ club_body|safe }}",
        tab="admin", admin_back="/manage/club/compliance", title=title, club_body=clubadmin.definition_edit_html(d, req, csrf_field()))
@app.route("/manage/club/venues", methods=["GET"])
@admin_required
def club_venues():
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    return page(ui.ADMIN_NAV + "{{ admin_page('Venues', 'Places used when a session or event is created.') }}<div style=\"padding-bottom:120px\">{{ club_body|safe }}</div>",
        tab="admin", admin_back="/manage/area/club", club_body=clubadmin.venues_html(d))
@app.route("/manage/club/venues/new", methods=["GET", "POST"])
@admin_required
def club_venue_new():
    return _venue_form(None)
@app.route("/manage/club/venues/<int:venue_id>", methods=["GET", "POST"])
@admin_required
def club_venue_edit(venue_id):
    return _venue_form(venue_id)
def _venue_form(venue_id):
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    row = None
    if venue_id:
        row = d.execute("SELECT * FROM venues WHERE id=?", (venue_id,)).fetchone()
        if not row:
            abort(404)
    if request.method == "POST":
        action = request.form.get("action") or "save"
        try:
            before = d.execute("SELECT COUNT(*) FROM practices").fetchone()[0]
            rsvps = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
            if action == "remove" and row:
                clubadmin.remove_venue(d, row["id"])
                d.commit()
                flash("Saved", "toast")
                return redirect("/manage/club/venues")
            saved = clubadmin.save_venue(d, row["id"] if row else None, request.form)
            d.commit()
            if d.execute("SELECT COUNT(*) FROM practices").fetchone()[0] != before or d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] != rsvps:
                raise RuntimeError("a venue must not change sessions or RSVPs")
            flash("Saved", "toast")
            return redirect("/manage/club/venues/%d" % saved)
        except ValueError as exc:
            flash(str(exc))
    title = row["name"] if row else "Add venue"
    return page(ui.ADMIN_NAV + "{{ admin_page(title, 'Name, address, and which sports use it.') }}{{ club_body|safe }}",
        tab="admin", admin_back="/manage/club/venues", title=title, club_body=clubadmin.venue_edit_html(d, row, csrf_field()))
@app.route("/manage/club/reminders", methods=["GET", "POST"])
@admin_required
def club_reminders():
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    if request.method == "POST":
        if request.headers.get("X-Autosave") == "1":
            field = request.form.get("field") or ""
            try:
                clubadmin.save_reminder_choice(d, field, request.form.get(field) or "0"); d.commit()
            except ValueError as exc:
                return jsonify({"ok": False, "toast": str(exc)})
            s = clubadmin.reminder_settings(d)
            return jsonify({"ok": True, "toast": ("Reminders on" if s["enabled"] else "Reminders off") if field == "enabled" else "Saved", "reload": field == "enabled"})
        try:
            clubadmin.save_reminder_settings(d, request.form)
            d.commit()
            flash("Saved", "toast")
        except ValueError as exc:
            flash(str(exc))
        return redirect("/manage/club/reminders")
    s = clubadmin.reminder_settings(d)
    nxt = d.execute("""SELECT * FROM practices WHERE COALESCE(cancelled,0)=0 AND date>=? AND COALESCE(date_precision,'exact')!='month'
        ORDER BY date, start LIMIT 1""", (today_pt().isoformat(),)).fetchone()
    if nxt:
        clock, place = practice_clock_place(nxt)
        lead = "Practice tonight" if nxt["date"] == today_pt().isoformat() and (nxt["start"] or "19:00") >= "17:00" else "Practice " + ("today" if nxt["date"] == today_pt().isoformat() else fmt_d(nxt["date"]))
        sample = ("%s, %s" % (lead, fmt_clock(nxt["start"] or "19:00")), "%s · You're going" % (nxt["location"] or place or "The pool"))
    else:
        sample = ("Practice tonight, 7:00 PM", "The pool · You're going")
    return page(T["reminders"], tab="admin", s=s, when=clubadmin.REMINDER_WHEN, who=clubadmin.REMINDER_WHO, sample=sample)
def next_practice_today(d, now=None):
    """The next practice today that has not started. Cancelled and month-only sessions are skipped."""
    now = wall_pt(now)
    today = now.date().isoformat()
    rows = d.execute("""SELECT * FROM practices WHERE date=? AND COALESCE(cancelled,0)=0
        AND COALESCE(date_precision,'exact')!='month' ORDER BY start, id""", (today,)).fetchall()
    for practice in rows:
        try:
            start = dt.datetime.fromisoformat(practice["date"] + "T" + (practice["start"] or "19:00")[:5])
        except ValueError:
            continue
        if start > now:
            return practice
    return None
@app.route("/api/practice-reminder/tonight", methods=["POST"])
def api_practice_reminder_tonight():
    """Send the one team reminder for today's next practice. The automatic switch stays off."""
    key = request.args.get("key") or ""
    cron = CRON_KEY or ""
    once = os.environ.get("REMINDER_ONCE") or ""
    allowed = (cron and secrets.compare_digest(key, cron)) or (once and secrets.compare_digest(key, once))
    if not allowed:
        abort(403)
    d = db()
    practice = next_practice_today(d)
    if not practice:
        return jsonify(sent=False, reason="no upcoming practice today")
    result = _deliver_practice_reminder(d, practice)
    email_n = d.execute("SELECT COUNT(*) FROM sent_notices WHERE kind=?", ("email:practice_team:%s" % practice["id"],)).fetchone()[0]
    push_n = d.execute("SELECT COUNT(*) FROM sent_notices WHERE kind=?", ("push:practice_reminder:%s" % practice["id"],)).fetchone()[0]
    return jsonify(sent=result.get("skipped") == "", practice={
        "id": practice["id"], "date": practice["date"], "start": practice["start"], "end": practice["end"],
        "location": practice["location"], "sport": practice["sport"] if "sport" in practice.keys() else "",
    }, result=result, recorded={"email": email_n, "inapp": push_n})
@app.route("/manage/club/reminders/send/<int:pid>", methods=["POST"])
@admin_required
def club_reminder_send(pid):
    """One session, even while automatic reminders are off. Does not change RSVPs."""
    d = db()
    practice = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
    if not practice:
        abort(404)
    result = _deliver_practice_reminder(d, practice)
    if result.get("skipped") == "cancelled":
        flash("That session is cancelled.")
    elif result.get("skipped") == "already":
        flash("A reminder was already sent for that session.")
    else:
        flash("Reminder sent", "toast")
    return redirect("/manage/club/reminders")
@app.route("/practice-reminders/off/<token>")
def practice_reminder_off(token):
    mid = practice_reminder_member_id(token)
    if not mid:
        return Response("<p>This link is not valid.</p>", mimetype="text/html")
    d = db()
    row = d.execute("SELECT practice_reminder FROM members WHERE id=?", (mid,)).fetchone()
    if row:
        current = practice_reminder_choice(row)
        nxt = "inapp" if current == "both" else ("off" if current == "email" else current)
        d.execute("UPDATE members SET practice_reminder=? WHERE id=?", (nxt, mid))
        d.commit()
    return Response("<p>Practice reminder emails are off. You can turn them back on in Notification settings.</p>", mimetype="text/html")
@app.route("/manage/club/leaders", methods=["GET"])
@admin_required
def club_leaders():
    """Figma 62 · L1 Leaders ‹ Club: the board, each sport's leads, then who can manage what."""
    import clubadmin, leaders
    d = db(); clubadmin.ensure(d); leaders.ensure(d)
    progs = clubadmin.programs(d)
    sport_cards = []
    for p in progs:
        rs = leaders.roles(d, p["id"])
        n_lead = len({r["member_id"] for r in rs if not r["open"]})
        n_coach = len(sport_coach_list(d, p))
        n_ref = len(sport_ref_list(d, p))
        sub = " · ".join(["%d lead%s" % (n_lead, "" if n_lead == 1 else "s"), "%d coach%s" % (n_coach, "" if n_coach == 1 else "es"), "%d referee%s" % (n_ref, "" if n_ref == 1 else "s")])
        sport_cards.append({"slug": p["slug"], "name": p["public_name"] or p["name"], "sub": sub, "chat": bool(n_coach) and leaders.chat_on(d, "coach:" + p["slug"]), "requests": leaders.leads_requests_on(d, p["slug"]) and bool(n_coach)})
    return page(T["leaders"], tab="admin", ov=leaders.overview(d, progs), access=leaders.access_counts(d), sport_cards=sport_cards)
def sport_coach_list(d, program):
    """A sport's coaches: assigned to the sport here, or coaching it on the schedule (series or practice).
    Only program assignments can be removed from this list; schedule ones follow the schedule."""
    import clubadmin
    assigned = {r[0] for r in d.execute("SELECT member_id FROM program_coaches WHERE program_id=?", (program["id"],))}
    out = []
    for m in d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system' ORDER BY lower(COALESCE(NULLIF(preferred_first,''), first)), lower(last)"):
        here = m["id"] in assigned
        if not here:
            if (m["role"] or "") != "coach": continue
            try:
                if program["slug"] not in clubadmin.coached_slugs(d, m["id"]): continue
            except Exception:
                continue
        name = ("%s %s" % (display_first(m), m["last"] or "")).strip()
        photo = (m["photo"] if "photo" in m.keys() else "") or ""
        out.append({"id": m["id"], "name": name, "assigned": here, "active": (m["role"] or "") == "coach",
                    "line": ("Coach" if (m["role"] or "") == "coach" else "Not an active coach yet") if here else "Coaches on the schedule",
                    "photo": ("/avatar/%d?v=%s" % (m["id"], photo)) if photo else ""})
    return out
def sport_ref_list(d, program):
    """A sport's referees (program_referees). Adding one also puts them on the club referee list."""
    import leaders
    leaders.ensure(d)
    out = []
    for m in d.execute("""SELECT m.* FROM program_referees r JOIN members m ON m.id=r.member_id
            WHERE r.program_id=? AND COALESCE(m.role,'')!='system' ORDER BY lower(COALESCE(NULLIF(m.preferred_first,''), m.first)), lower(m.last)""", (program["id"],)):
        photo = (m["photo"] if "photo" in m.keys() else "") or ""
        out.append({"id": m["id"], "name": ("%s %s" % (display_first(m), m["last"] or "")).strip(), "assigned": True, "line": "Referee",
                    "photo": ("/avatar/%d?v=%s" % (m["id"], photo)) if photo else ""})
    return out
def _sport_pick_people(d, skip):
    out = []
    for m in d.execute("""SELECT * FROM members WHERE COALESCE(role,'')!='system' AND COALESCE(joined,1)=1
            ORDER BY lower(COALESCE(NULLIF(preferred_first,''), first)), lower(last)"""):
        if m["id"] in skip: continue
        nm = ("%s %s" % (display_first(m), m["last"] or "")).strip()
        photo = (m["photo"] if "photo" in m.keys() else "") or ""
        out.append({"id": m["id"], "name": nm, "q": nm.casefold(), "line": "Coach" if (m["role"] or "") == "coach" else ("Admin" if m["is_admin"] else "Member"),
                    "photo": ("/avatar/%d?v=%s" % (m["id"], photo)) if photo else ""})
    return out
@app.route("/manage/club/coaches/<slug>")
@admin_required
def club_coaches_sport(slug):
    return redirect("/manage/club/leaders/%s#coaches" % slug)
def _leaders_group(slug):
    import clubadmin, leaders
    d = db(); clubadmin.ensure(d); leaders.ensure(d)
    program = None
    if slug != "board":
        program = clubadmin.program_by_slug(d, slug)
        if not program: abort(404)
    pid = program["id"] if program else None
    flag_key = ("leads_requests:" + program["slug"]) if program else "board_requests"
    back = request.path
    if request.method == "POST":
        if request.headers.get("X-Autosave") == "1":
            if request.form.get("field") == "chat":
                on = request.form.get("chat") == "1"
                leaders.set_flag(d, "chat:" + (("coach:" + program["slug"]) if program else "board"), on); d.commit()
                return jsonify({"ok": True, "toast": ("Chat on" if on else "Chat off · messages kept")})
            on = request.form.get("requests") == "1"
            leaders.set_flag(d, flag_key, on); d.commit()
            return jsonify({"ok": True, "toast": "Member requests on" if on else "Member requests off"})
        a = request.form.get("action") or ""
        try:
            if a == "assign":
                role = leaders.assign(d, request.form.get("role_id", type=int), request.form.get("person", type=int), request.form.get("access"))
                d.commit(); sync_practice_sheets(d)
                flash("Saved · %s" % role["name"], "toast")
            elif a == "clear":
                role = leaders.clear(d, request.form.get("role_id", type=int), request.form.get("member_id", type=int))
                d.commit(); sync_practice_sheets(d)
                flash("%s is open" % role["name"], "toast")
            elif a == "add_role":
                leaders.add_role(d, request.form.get("name"), pid, request.form.get("access") or "none", request.form.get("board") == "1")
                d.commit(); flash("Role added", "toast")
            elif a == "role_board" and program:
                on = request.form.get("board") == "1"
                role = leaders.set_board(d, request.form.get("role_id", type=int), on)
                d.commit(); sync_practice_sheets(d)
                flash("%s is %s board role" % (role["name"], "a" if on else "not a"), "toast")
            elif a == "delete_role":
                leaders.delete_role(d, request.form.get("role_id", type=int))
                d.commit(); flash("Role removed", "toast")
            elif a in ("coach_add", "ref_add") and program:
                ids = [int(x) for x in request.form.getlist("member_id") if str(x).isdigit()]
                n = 0
                for mid in ids:
                    if not d.execute("SELECT 1 FROM members WHERE id=? AND COALESCE(role,'')!='system'", (mid,)).fetchone(): continue
                    if a == "coach_add":
                        d.execute("INSERT OR IGNORE INTO program_coaches(program_id, member_id) VALUES(?,?)", (pid, mid))
                        d.execute("UPDATE members SET role='coach' WHERE id=? AND COALESCE(role,'')!='coach'", (mid,))
                    else:
                        d.execute("INSERT OR IGNORE INTO program_referees(program_id, member_id) VALUES(?,?)", (pid, mid))
                        add_referee(d, mid)
                    n += 1
                d.commit(); sync_practice_sheets(d)
                what = "coach" if a == "coach_add" else "referee"
                flash("Added %d %s%s" % (n, what, "" if n == 1 else ("es" if what == "coach" else "s")), "toast")
            elif a == "coach_remove" and program:
                d.execute("DELETE FROM program_coaches WHERE program_id=? AND member_id=?", (pid, request.form.get("member_id", type=int) or 0))
                d.commit(); sync_practice_sheets(d); flash("Removed from coaches", "toast")
            elif a == "ref_remove" and program:
                d.execute("DELETE FROM program_referees WHERE program_id=? AND member_id=?", (pid, request.form.get("member_id", type=int) or 0))
                d.commit(); flash("Removed from referees", "toast")
            else:
                abort(400)
        except ValueError as exc:
            d.rollback(); flash(str(exc), "toast")
        return redirect(back)
    rows = leaders.roles(d, pid)
    if program:
        name = program["public_name"] or program["name"]
        chat_n = len(coach_room_members(d, program["slug"]))
        chat = {"label": "%s coaches" % name, "n": chat_n, "href": ("/chat?c=%s" % coach_channel(d, program["slug"])) if program["slug"] in {s["slug"] for s in _assigned_sports(d, me())} else ""}
        info = {"title": name, "sub": "Leadership, coaches, and referees for %s." % name,
                "toggle": "Members can ask %s leads" % name, "toggle_sub": "Questions about practices, gear, teams",
                "empty": "No %s leads yet." % name, "role_hint": "Head coach, Assistant, Captain…"}
    else:
        chat_n = len(leaders.board_people(d))
        chat = {"label": "#board", "n": chat_n, "href": "/chat?c=board" if is_board() else ""}
        info = {"title": "Board", "sub": "Club-wide roles. Everyone here is in #board and can open Manage.",
                "toggle": "Members can message the board", "toggle_sub": "Arrives in Board requests as a thread",
                "empty": "No board yet.", "role_hint": "President, Treasurer, Secretary…"}
    seats = {r["role_id"] for r in rows if r["role_id"]}
    coaches = sport_coach_list(d, program) if program else []
    refs = sport_ref_list(d, program) if program else []
    return page(T["leaders_group"], tab="admin", rows=rows, n_roles=len(rows), program=program, chat=chat, info=info,
                requests_on=leaders.flag(d, flag_key), people=leaders.people_for_pick(d), back_label="Staff",
                chat_on=leaders.chat_on(d, ("coach:" + program["slug"]) if program else "board"),
                coaches=coaches, refs=refs,
                coach_pick=_sport_pick_people(d, {c["id"] for c in coaches if c["assigned"]}) if program else [],
                ref_pick=_sport_pick_people(d, {r["id"] for r in refs}) if program else [])
@app.route("/manage/club/leaders/board", methods=["GET", "POST"])
@admin_required
def club_leaders_board():
    return _leaders_group("board")
@app.route("/manage/club/leaders/<slug>", methods=["GET", "POST"])
@admin_required
def club_leaders_sport(slug):
    return _leaders_group(slug)
@app.route("/manage/club/permissions", methods=["GET"])
@admin_required
def club_permissions():
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    # Leadership + Permissions merged (Figma 61 · M3): club roles first, then who can manage what.
    return page(ui.ADMIN_NAV + "{{ admin_page('Roles & permissions', 'Club roles, who holds them, and who can manage the club, sports and schedule.') }}"
                "<section id=roles>{{ rg_label('Club roles') }}{{ roles_body|safe }}</section>"
                "<section id=access>{{ rg_label('Who can manage') }}<div style=\"padding-bottom:120px\">{{ club_body|safe }}</div></section>",
        tab="admin", club_body=clubadmin.permissions_html(d), roles_body=clubadmin.leadership_list_html(d))
@app.route("/manage/club/permissions/new", methods=["GET", "POST"])
@admin_required
def club_permission_new():
    return _permission_form(None)
@app.route("/manage/club/permissions/<int:member_id>", methods=["GET", "POST"])
@admin_required
def club_permission_edit(member_id):
    return _permission_form(member_id)
def _permission_form(member_id):
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    member = None
    if member_id:
        member = d.execute("SELECT * FROM members WHERE id=? AND COALESCE(role,'')!='system'", (member_id,)).fetchone()
        if not member:
            abort(404)
    if request.method == "POST":
        try:
            before_admin = d.execute("SELECT id FROM members WHERE is_admin=1").fetchall()
            saved = clubadmin.save_permission_assignment(d, member["id"] if member else None, request.form)
            d.commit()
            after = {row["id"] for row in d.execute("SELECT id FROM members WHERE is_admin=1").fetchall()}
            if not {row["id"] for row in before_admin} <= after:
                raise RuntimeError("saving permissions must not remove an admin")
            flash("Saved", "toast")
            return redirect("/manage/club/permissions/%d" % saved)
        except ValueError as exc:
            flash(str(exc))
    title = clubadmin._person_name(member) if member else "Assign"
    return page(ui.ADMIN_NAV + "{{ admin_page(title, 'Admin, Admin lite, or Sport admin.') }}{{ club_body|safe }}",
        tab="admin", admin_back="/manage/club/permissions", title=title, club_body=clubadmin.permission_edit_html(d, member, csrf_field()))
@app.route("/manage/club/leadership", methods=["GET"])
@admin_required
def club_leadership():
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    return redirect("/manage/club/permissions#roles", 301)  # merged into Roles & permissions
@app.route("/manage/club/leadership/new", methods=["GET", "POST"])
@admin_required
def club_leadership_new():
    return _leadership_form(None, None)
@app.route("/manage/club/leadership/<int:role_id>", methods=["GET", "POST"])
@admin_required
def club_leadership_edit(role_id):
    return _leadership_form(role_id, None)
@app.route("/manage/club/programs/<slug>/leadership/new", methods=["GET", "POST"])
@admin_required
def sport_leadership_new(slug):
    return _leadership_form(None, slug)
@app.route("/manage/club/programs/<slug>/leadership/<int:role_id>", methods=["GET", "POST"])
@admin_required
def sport_leadership_edit(slug, role_id):
    return _leadership_form(role_id, slug)
def _leadership_form(role_id, slug):
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    program = clubadmin.program_by_slug(d, slug) if slug else None
    if slug and not program:
        abort(404)
    role = None
    if role_id:
        role = d.execute("SELECT * FROM leadership_roles WHERE id=?", (role_id,)).fetchone()
        if not role:
            abort(404)
    back = ("/manage/club/programs/" + program["slug"]) if program else "/manage/club/leadership"
    if request.method == "POST":
        try:
            clubadmin.save_leadership_role(d, role["id"] if role else None, request.form, program["id"] if program else None)
            d.commit()
            flash("Saved", "toast")
            return redirect(back)
        except ValueError as exc:
            flash(str(exc))
    title = role["name"] if role else "Add role"
    return page(ui.ADMIN_NAV + "{{ admin_page(title, 'A role is a title plus a permission. It does not change an RSVP.') }}{{ club_body|safe }}",
        tab="admin", admin_back=back, title=title, club_body=clubadmin.leadership_edit_html(d, role, csrf_field(), program))
@app.route("/manage/club/programs/<slug>/schedule/new", methods=["GET", "POST"])
@admin_required
def sport_schedule_day_new(slug):
    return _schedule_day_form(slug, None)
@app.route("/manage/club/programs/<slug>/schedule/<int:day_id>", methods=["GET", "POST"])
@admin_required
def sport_schedule_day_edit(slug, day_id):
    return _schedule_day_form(slug, day_id)
def _schedule_day_form(slug, day_id):
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    program = clubadmin.program_by_slug(d, slug)
    if not program:
        abort(404)
    row = None
    if day_id:
        row = d.execute("SELECT * FROM program_schedule_days WHERE id=? AND program_id=?", (day_id, program["id"])).fetchone()
        if not row:
            abort(404)
    back = "/manage/club/programs/" + program["slug"]
    attempt = None
    if request.method == "POST":
        action = request.form.get("action") or "save"
        try:
            before = d.execute("SELECT COUNT(*) FROM practices").fetchone()[0]
            rsvps = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
            if action == "remove" and row:
                clubadmin.remove_schedule_day(d, program, row["id"])
            else:
                clubadmin.save_schedule_day(d, program, row["id"] if row else None, request.form)
            d.commit()
            if d.execute("SELECT COUNT(*) FROM practices").fetchone()[0] != before or d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] != rsvps:
                raise RuntimeError("a schedule day must not change sessions or RSVPs")
            flash("Saved", "toast")
            return redirect(back)
        except ValueError as exc:
            flash(str(exc))
            attempt = request.form
    title = "Edit day" if row else "Add day"
    return page(ui.ADMIN_NAV + "{{ admin_page(title, 'One weekday and its times. Saving does not add a session.') }}{{ club_body|safe }}",
        tab="admin", admin_back=back, title=title, club_body=clubadmin.schedule_day_edit_html(program, row, csrf_field(), attempt))
@app.route("/manage/club/programs/<slug>/divisions/new", methods=["GET", "POST"])
@admin_required
def sport_division_new(slug):
    return _division_form(slug, None)
@app.route("/manage/club/programs/<slug>/divisions/<int:div_id>", methods=["GET", "POST"])
@admin_required
def sport_division_edit(slug, div_id):
    return _division_form(slug, div_id)
def _division_form(slug, div_id):
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    program = clubadmin.program_by_slug(d, slug)
    if not program:
        abort(404)
    row = None
    if div_id:
        row = d.execute("SELECT * FROM program_divisions WHERE id=? AND program_id=?", (div_id, program["id"])).fetchone()
        if not row:
            abort(404)
    back = "/manage/club/programs/" + program["slug"] + "/divisions"
    if request.method == "POST":
        action = request.form.get("action") or "save"
        try:
            if action == "remove" and row:
                d.execute("UPDATE program_divisions SET archived=1 WHERE id=?", (row["id"],))
            elif action in ("up", "down") and row:
                clubadmin.move_division(d, program, row["id"], action)
            else:
                clubadmin.save_division(d, program, row["id"] if row else None, request.form)
            d.commit()
            flash("Saved", "toast")
            return redirect(back)
        except ValueError as exc:
            flash(str(exc))
    title = row["name"] if row else "Add division"
    body = clubadmin.division_edit_html(d, program, row, csrf_field()) if row else clubadmin.division_edit_html(d, program, None, csrf_field())
    return page(ui.ADMIN_NAV + "{{ admin_page(title, 'Sessions keep a removed division if they already use it.') }}{{ club_body|safe }}",
        tab="admin", admin_back=back, title=title, club_body=body)
@app.route("/manage/club/plans", methods=["GET", "POST"])
@admin_required
def club_plans():
    if request.method == "POST":
        import clubadmin, passes
        d = db(); clubadmin.ensure(d)
        try:
            before = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
            plan_id = passes.create(d, request.form); d.commit()
            if d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] != before: raise RuntimeError("saving a pass must not change RSVPs")
            flash("Pass created · it's off until you turn it on", "toast")
            return redirect("/manage/club/plans/%d" % plan_id)
        except ValueError as exc:
            d.rollback(); flash(str(exc), "toast")
            return redirect("/manage/club/plans")
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    # "How members pay" (payment providers) is hidden for now (Nov 13). clubadmin.integrations_html still exists.
    import passes
    cards = [passes.card(d, p) for p in clubadmin.visible_plans(d)]
    return page(T["passes"], tab="admin", cards=cards, kinds=passes.NEW_KINDS)
@app.route("/manage/club/plans/new", methods=["GET", "POST"])
@admin_required
def club_plan_new():
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    if request.method == "POST":
        try:
            before = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
            plan_id = clubadmin.save_pass(d, None, request.form)
            d.commit()
            if d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] != before:
                raise RuntimeError("saving a pass must not change RSVPs")
            flash("Saved", "toast")
            return redirect("/manage/club/plans/%d" % plan_id)
        except ValueError as exc:
            flash(str(exc))
    return page(ui.ADMIN_NAV + "{{ admin_page('Create pass', 'Access only. No card is collected.') }}{{ club_body|safe }}",
        tab="admin", admin_back="/manage/club/plans", club_body=clubadmin.plan_edit_html(d, None, csrf_field()))
@app.route("/manage/club/plans/<int:plan_id>", methods=["GET", "POST"])
@admin_required
def club_plan(plan_id):
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    plan = d.execute("SELECT * FROM payment_plans WHERE id=? AND COALESCE(archived,0)=0", (plan_id,)).fetchone()
    if not plan:
        abort(404)
    import passes
    if request.method == "POST":
        section = request.form.get("section") or ""
        auto = request.headers.get("X-Autosave") == "1"
        try:
            before = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
            if section == "price":
                passes.add_price(d, plan_id, request.form.get("price"), request.form.get("effective_on"))
            elif section == "duplicate":
                f = passes.form_from_plan(d, plan); f["name"] = ("Copy of " + plan["name"])[:80]; f.pop("active", None)
                new_id = clubadmin.save_pass(d, None, f)
                for r in d.execute("SELECT amount_cents, effective_on FROM payment_prices WHERE plan_id=?", (plan_id,)).fetchall():
                    d.execute("INSERT INTO payment_prices(plan_id, amount_cents, effective_on) VALUES(?,?,?)", (new_id, r["amount_cents"], r["effective_on"]))
                d.commit(); flash("Duplicated · the copy is off", "toast")
                return redirect("/manage/club/plans/%d" % new_id)
            elif section == "public":
                d.execute("UPDATE payment_plans SET show_public=? WHERE id=?", (1 if request.form.get("show_public") else 0, plan_id))
            elif section == "archive":
                d.execute("UPDATE payment_plans SET archived=1, active=0 WHERE id=?", (plan_id,))
                d.commit(); flash("Pass removed. Anyone who has it keeps it.", "toast")
                return redirect("/manage/club/plans")
            elif section:
                form = request.form
                if auto:
                    form = request.form.copy(); form["active"] = request.form.get("active") or "0"
                passes.save_section(d, plan, section, form)
            else:
                clubadmin.save_pass(d, plan_id, request.form)
            d.commit()
            if d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] != before:
                raise RuntimeError("saving a pass must not change RSVPs")
            if auto:
                on = request.form.get("active") == "1"
                return jsonify({"ok": True, "toast": "Pass is on" if on else "Pass is off"})
            flash("Saved", "toast")
        except ValueError as exc:
            d.rollback()
            if auto: return jsonify({"ok": False, "toast": str(exc)})
            flash(str(exc), "toast")
        return redirect("/manage/club/plans/%d" % plan_id)
    plan = d.execute("SELECT * FROM payment_plans WHERE id=?", (plan_id,)).fetchone()
    if request.args.get("classic") == "1":
        return page(ui.ADMIN_NAV + "{{ admin_page(title, 'Access only. Saving does not charge a card or change an RSVP.') }}{{ club_body|safe }}",
            tab="admin", admin_back="/manage/club/plans", title=plan["name"], club_body=clubadmin.plan_edit_html(d, plan, csrf_field()))
    people = d.execute("""SELECT id, first, preferred_first, last FROM members WHERE COALESCE(role,'')!='system' AND COALESCE(joined,0)=1
        ORDER BY lower(COALESCE(NULLIF(preferred_first,''), first)), lower(last)""").fetchall()
    return page(T["pass"], tab="admin", admin_back="/manage/club/plans", plan=plan, c=passes.card(d, plan), sections=passes.detail(d, plan), f=passes.form_from_plan(d, plan),
                progs=clubadmin.programs(d), acts=clubadmin.ACTIVITIES, cats=clubadmin.LINEUP_CATS, kinds=clubadmin.PASS_KINDS,
                people=people, pay=passes.pay_mode(d, plan), today_iso=today_pt().isoformat())
@app.route("/manage/club/requirements/new", methods=["GET", "POST"])
@admin_required
def club_requirement_new():
    return redirect("/manage/club/programs")
@app.route("/manage/club/requirements", methods=["GET"])
@admin_required
def club_requirements():
    return redirect("/manage/club/programs#requirements", 301)
@app.route("/manage/club/requirements/<int:req_id>", methods=["GET", "POST"])
@admin_required
def club_requirement(req_id):
    import clubadmin
    d = db()
    clubadmin.ensure(d)
    req = d.execute("SELECT * FROM requirements WHERE id=?", (req_id,)).fetchone()
    if not req:
        abort(404)
    sport = (request.values.get("sport") or "").strip()
    back = "/manage/club/programs/" + sport if sport and clubadmin.program_by_slug(d, sport) else "/manage/club/programs"
    if request.method == "POST":
        try:
            clubadmin.save_requirement(d, req_id, request.form)
            d.commit()
            flash("Saved", "toast")
        except ValueError as exc:
            flash(str(exc))
        return redirect("/manage/club/requirements/%d%s" % (req_id, ("?sport=" + sport) if sport else ""))
    scope = d.execute("SELECT * FROM requirement_scopes WHERE requirement_id=?", (req_id,)).fetchone()
    return page(ui.ADMIN_NAV + "{{ admin_page(title, 'Scope, verification, and clearance.') }}{{ club_body|safe }}",
        tab="admin", admin_back=back, title=req["name"], club_body=clubadmin.requirement_edit_html(d, req, scope, csrf_field(), sport=sport))
@app.route("/manage/club/integrations", methods=["GET"])
@admin_required
def club_integrations():
    """Retired: folded into Plans & payments › How members pay."""
    return redirect("/manage/club/plans", 301)
@app.route("/manage/area/<area>")
@login_required
def manage_area(area):
    if area not in _AREA_COPY: abort(404)
    if not can_host_practice(): abort(403)
    if area == "people":
        if not is_club_admin(): abort(403)
        if request.args.get("view"):
            return redirect("/members?" + request.query_string.decode())
        d = db()
        sets = roster_sets(d)
        def _n(count, one, many):
            return "%d %s" % (count, one if count == 1 else many)
        expiring_n = expiring_people_count(d)
        import clubadmin
        clubadmin.ensure(d)
        today = today_pt().isoformat()
        paying_n = sum(1 for person in sets["rows"] if clubadmin.has_monthly_membership(d, person["id"], today))
        tiles = [
            ("/members", "Participants", _n(len(sets["rows"]), "participant", "participants"), len(sets["rows"]), "sun"),
            ("/members?view=membership", "Members", "%d paying" % paying_n, paying_n, "sky"),
            ("/members?view=coaches", "Coaches", _n(len(sets["coaches"]), "coach", "coaches"), len(sets["coaches"]), "tangerine"),
            ("/members?view=admins", "Admins", _n(len(sets["admins"]), "admin", "admins"), len(sets["admins"]), "lavender"),
            ("/members?view=referees", "Referees", _n(len(sets["refs"]), "referee", "referees"), len(sets["refs"]), "lime"),
            ("/members?view=compliance", "Compliance", _n(expiring_n, "expiring", "expiring"), expiring_n, "aqua"),
        ]
        return page(T["manage_area"], tab="admin", admin_back="/manage", title="People",
            subtitle="Participants, members, coaches, admins, and referees", rows=[], tiles=tiles)
    rows = [row for row in _manage_catalog(db()) if row["area"] == area]
    if not rows: abort(403)
    title, subtitle = _AREA_COPY[area]
    # 08 · Activities / Club / Tools lists: the same tile deck as People. A count when there is one, else an arrow.
    tiles = [(row["href"], row["title"], row["desc"], (row["count"] or None), components.DECK_TONES[i % len(components.DECK_TONES)])
             for i, row in enumerate(rows)]
    return page(T["manage_area"], tab="admin", admin_back="/manage", title=title, subtitle=subtitle, rows=[], tiles=tiles)
@app.route("/manage/usual-schedule")
@admin_required
def manage_usual_schedule():
    """General weekly times per sport for the website (not sessions). Sports that are on, each opens its own page."""
    d = db()
    data = publicfeed.load(d)
    rows = []
    for r in d.execute("SELECT slug, name, public_name FROM programs WHERE COALESCE(active,0)=1 ORDER BY name").fetchall():
        rows.append({"slug": r["slug"], "name": r["public_name"] or r["name"], "summary": publicfeed.regular_summary(publicfeed.regular_for(data, r["slug"]))})
    return page(T["manage_usual"], tab="admin", admin_back="/manage/area/activities", sports=rows)
@app.route("/manage/usual-schedule/<slug>", methods=["GET", "POST"])
@admin_required
def manage_usual_sport(slug):
    d = db()
    r = d.execute("SELECT slug, name, public_name FROM programs WHERE slug=? AND COALESCE(active,0)=1", (slug,)).fetchone()
    if not r: abort(404)
    if request.method == "POST":
        data = publicfeed.load(d)
        regular = dict(data.get("regular") or {})
        regular[slug] = publicfeed.parse_regular_one(request.form)
        publicfeed.save_sections(d, regular=regular); d.commit()
        flash("Saved.", "toast")
        return redirect("/manage/usual-schedule/" + slug)
    reg = publicfeed.regular_for(publicfeed.load(d), slug)
    rows = reg["slots"] or [{"days": [], "start": "", "end": "", "venue": ""}]
    return page(T["manage_usual_sport"], tab="admin", admin_back="/manage/usual-schedule", admin_back_title="Weekly schedule",
                sp={"slug": slug, "name": r["public_name"] or r["name"], "reg": reg, "rows": [dict(x, i=i) for i, x in enumerate(rows)]},
                day_items=[(str(i), n) for i, n in enumerate(publicfeed.DAY_SHORT)], max_slots=publicfeed.REGULAR_MAX)
@app.route("/manage/schedule")
@login_required
def manage_schedule():
    if not can_host_practice(): abort(403)
    # Manage › Schedule is the check-in calendar for coaches and admins alike (Nov 13).
    return redirect("/admin")
@app.route("/manage/lineup")
@login_required
def manage_lineup():
    if not can_host_practice(): abort(403)
    return page(T["manage_lineup"], tab="admin", coming=manage_activity_lists(db())[1])
@app.route("/manage/requests")
@login_required
def manage_requests():
    if not can_host_practice(): abort(403)
    view, rows = _request_rows(db(), (request.args.get("view") or "pending").strip())
    return page(T["manage_requests"], tab="admin", view=view, rows=rows)
@app.route("/manage/requests/<int:eid>")
@login_required
def manage_request(eid):
    if not can_host_practice(): abort(403)
    d = db()
    rows = _request_people(d, lineup_pack(d, [r for r in lineup_query(d) if r["id"] == eid]))
    if not rows: abort(404)
    return page(T["manage_request"], tab="admin", e=rows[0])
def next_commitment(d, mid):
    """Earliest committed thing: an in-progress item beats a later one. Interested and Considering stay off Home."""
    now = wall_pt()
    cands = []
    for p in d.execute("SELECT * FROM practices WHERE cancelled=0 AND " + upcoming_where(), upcoming_bounds()):
        day = dt.date.fromisoformat(p["date"])
        if practice_is_month(p):
            sort_day = dt.date.fromisoformat(effective_sort_date(p))
            start = dt.datetime.combine(sort_day, dt.time(0, 0))
            cands.append((1, start, 0, "practice", p))
            continue
        sh, sm = [int(x) for x in (p["start"] or "19:00").split(":")[:2]]
        eh, em = [int(x) for x in (p["end"] or "20:30").split(":")[:2]]
        start = dt.datetime.combine(day, dt.time(sh, sm))
        end = dt.datetime.combine(day, dt.time(eh, em))
        cands.append((0 if start <= now <= end else 1, start, 0, "practice", p))
    for e in d.execute("""SELECT e.*, c.intent_ok, r.state FROM lineup_events e
        JOIN lineup_categories c ON c.id=e.category_id
        JOIN lineup_rsvps r ON r.event_id=e.id AND r.member_id=? AND r.state='going'
        WHERE e.status='published'""", (mid,)):
        if e["intent_ok"] and (e["team_intent"] or "") != "official": continue
        if (e["date_precision"] or "") == "month": continue
        start, end = event_window(e)
        if end < now: continue
        cands.append((0 if start <= now <= end else 1, start, 1, "event", e))
    if not cands: return None
    cands.sort(key=lambda c: (c[0], c[1], c[2]))
    return cands[0][3], cands[0][4]
@app.route("/api/unread")
@login_required
def api_unread():
    return jsonify(compute_unread(db(), me()))
@app.route("/api/practices/<int:pid>/seen", methods=["POST"])
@login_required
def api_practice_seen(pid):
    d = db()
    if not d.execute("SELECT 1 FROM practices WHERE id=?", (pid,)).fetchone(): abort(404)
    mark_practice_seen(d, me()["id"], pid); d.commit()
    g._unread_mid = None
    return jsonify(ok=True, unread=compute_unread(d, me()))

# ---------- verification requests (bot) ----------
BOT_EMAIL = "bot@grunions.local"
def bot_member_id(d):
    r = d.execute("SELECT id FROM members WHERE email=?", (BOT_EMAIL,)).fetchone()
    if r: return r["id"]
    return d.execute("INSERT INTO members(first,last,email,phone,role) VALUES('Grunions','bot',?,'','system')", (BOT_EMAIL,)).lastrowid
def drop_bot_verify_messages(d):
    """Verification results are not chat. Remove any the bot already posted, on any channel."""
    row = d.execute("SELECT id FROM members WHERE email=?", (BOT_EMAIL,)).fetchone()
    if not row: return
    ids = [r[0] for r in d.execute("SELECT id FROM messages WHERE member_id=? AND body LIKE 'Verification for %'", (row["id"],))]
    if not ids: return
    marks = ",".join("?" * len(ids))
    d.execute("DELETE FROM reactions WHERE message_id IN (%s)" % marks, ids)
    d.execute("DELETE FROM messages WHERE id IN (%s)" % marks, ids)
    d.commit()
def vr_dict(r):
    return {k: r[k] for k in ("id", "member_id", "name", "email", "member_number", "requested_by", "status", "created", "answered", "note")} | {"member_submitted": bool(r["member_submitted"]), "admin_requested": bool(r["admin_requested"]) if "admin_requested" in r.keys() else False, "result": json.loads(r["result"]) if r["result"] else None}
def _person_name(row):
    return ("%s %s" % ((row["first"] or "").strip(), (row["last"] or "").strip())).strip()
def post_verify_webhook(row, preferred_first=None):
    """Automatic Sport:80 lookup is removed (Nov 13). Requests wait for an admin to check by hand; nothing is sent."""
    return "manual"
def create_verify_request(d, mid, update_pending=False, by_admin=False):
    m = d.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone()
    actor = me()
    if by_admin:
        requested_by, submitted, admin_flag = _person_name(actor), 0, 1
    else:
        requested_by = _person_name(actor if actor else m)
        submitted, admin_flag = (1 if actor and actor["id"] == mid else 0), 0
    pending = d.execute("SELECT id FROM verify_requests WHERE member_id=? AND status='pending' ORDER BY id DESC LIMIT 1", (mid,)).fetchone()
    if pending:
        if not update_pending: return "A verification request is already pending."
        if by_admin:
            d.execute("UPDATE verify_requests SET member_number=?, requested_by=?, member_submitted=0, admin_requested=1 WHERE id=?",
                      (m["usawp_number"], requested_by, pending["id"]))
        else:
            d.execute("UPDATE verify_requests SET member_number=? WHERE id=?", (m["usawp_number"], pending["id"]))
        d.commit()
        r = d.execute("SELECT * FROM verify_requests WHERE id=?", (pending["id"],)).fetchone()
        wh = post_verify_webhook(r, m["preferred_first"])
        d.execute("UPDATE verify_requests SET webhook=? WHERE id=?", (wh, pending["id"])); d.commit()
        return f"Updated the pending verification request for {m['first']} {m['last']}. Webhook {wh}."
    now = dt.datetime.now().isoformat(timespec="seconds")
    rid = d.execute("""INSERT INTO verify_requests(member_id,name,email,member_number,requested_by,member_submitted,admin_requested,created)
                    VALUES(?,?,?,?,?,?,?,?)""",
                    (mid, f"{m['first']} {m['last']}", m["email"], m["usawp_number"], requested_by, submitted, admin_flag, now)).lastrowid
    d.commit(); r = d.execute("SELECT * FROM verify_requests WHERE id=?", (rid,)).fetchone(); wh = post_verify_webhook(r, m["preferred_first"])
    d.execute("UPDATE verify_requests SET webhook=? WHERE id=?", (wh, rid)); d.commit()
    try: notify_new_verify_request(d, m)
    except Exception as e: app.logger.warning("verify-request push failed: %s", e)
    return f"Asked an admin to check {m['first']} {m['last']} on Sport:80."
def bot_auth():
    h = request.headers.get("Authorization", "")
    if not BOT_API_KEY or not h.startswith("Bearer ") or not secrets.compare_digest(h[7:], BOT_API_KEY): abort(401)
ATTENDANCE_SINCE = "2026-10-01"
def attendance_membership_type(member):
    """Stored USAWP type. An active trial with no type on file is Trial."""
    stored = ""
    if member and "membership_type" in member.keys():
        stored = (member["membership_type"] or "").strip()
    if stored: return stored
    tw = trial_window(member)
    if tw and tw["active"] and (member["usawp_status"] or "") != "verified": return "Trial"
    return None
def attendance_payload(d):
    """Read-only roster and team-schedule attendance since 2026-10-01. No writes."""
    members = d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system' ORDER BY id").fetchall()
    people = []
    for m in members:
        item = {"id": m["id"], "first_name": m["first"], "last_name": m["last"], "email": m["email"],
                "phone": fmt_phone(m["phone"]), "role": m["role"] or "athlete",
                "usawp_membership_type": attendance_membership_type(m),
                "cleared": bool(clearance(d, m)["ok"])}
        number = (m["usawp_number"] or "").strip()
        if number: item["usawp_number"] = number
        people.append(item)
    practices = d.execute("SELECT * FROM practices WHERE date>=? ORDER BY date, start, id", (ATTENDANCE_SINCE,)).fetchall()
    rsvps, checks = {}, set()
    if practices:
        ids = [p["id"] for p in practices]
        dates = sorted({p["date"] for p in practices})
        for r in d.execute("SELECT practice_id, member_id, going FROM rsvps WHERE practice_id IN (%s)" % ",".join("?" * len(ids)), ids):
            rsvps[(r["practice_id"], r["member_id"])] = r["going"]
        for r in d.execute("SELECT member_id, practice_date FROM checkins WHERE practice_date IN (%s)" % ",".join("?" * len(dates)), dates):
            checks.add((r["member_id"], r["practice_date"]))
    events = []
    for p in practices:
        attendees = []
        for m in members:
            going = rsvps.get((p["id"], m["id"]))
            checked = (m["id"], p["date"]) in checks
            if going is None and not checked: continue
            attendees.append({"person_id": m["id"], "name": ("%s %s" % (display_first(m), m["last"] or "")).strip(),
                              "email": m["email"], "checked_in": checked,
                              "rsvp": "going" if going == 1 else ("not_going" if going == 0 else "none")})
        events.append({"id": p["id"], "title": practice_title(p), "date": str(p["date"])[:10],
                       "start_time": (str(p["start"] or "")[:5] or None), "location": p["location"] or "",
                       "attendees": attendees})
    return {"people": people, "events": events}
def readonly_db():
    path = os.path.abspath(DB)
    d = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(path, safe="/:"), uri=True)
    d.row_factory = sqlite3.Row
    return d
@app.route("/api/attendance")
def api_attendance():
    bot_auth()
    d = readonly_db()
    try: return jsonify(attendance_payload(d))
    finally: d.close()
@app.route("/api/verify-requests")
def api_verify_list():
    return jsonify(error="Automatic USAWP lookup was removed. Admins check Sport:80 by hand."), 410
    bot_auth(); st = request.args.get("status")
    rows = db().execute("SELECT * FROM verify_requests WHERE (? IS NULL OR status=?) ORDER BY id", (st, st)).fetchall()
    return jsonify([vr_dict(r) for r in rows])
@app.route("/api/verify-requests/<int:rid>/result", methods=["POST"])
def api_verify_result(rid):
    return jsonify(error="Automatic USAWP lookup was removed. Admins check Sport:80 by hand."), 410
    bot_auth(); d = db(); j = request.get_json(silent=True)
    if not isinstance(j, dict) or not isinstance(j.get("verified"), bool): return jsonify(error="JSON body with boolean 'verified' required"), 400
    r = d.execute("SELECT * FROM verify_requests WHERE id=?", (rid,)).fetchone()
    if not r: return jsonify(error="not found"), 404
    if r["status"] != "pending": return jsonify(error="already answered"), 409
    now = stamp_pt("minutes"); mid = r["member_id"]
    exp = parse_date(j.get("membership_expires_on")); num = (str(j.get("member_number") or "").strip() or None)
    if j["verified"]:
        st = "expired" if exp and exp < today_pt() else "verified"
        d.execute("""UPDATE members SET usawp_status=?, usawp_raw='Verified by Grunions bot', usawp_number=COALESCE(?,usawp_number),
          usawp_valid_until=COALESCE(?,usawp_valid_until), usawp_updated=?, usawp_verified_by='Grunions bot', usawp_verified_at=? WHERE id=?""",
          (st, num, exp and exp.isoformat(), now, now, mid))
    else:
        d.execute("UPDATE members SET usawp_status='expired', usawp_raw='Bot: not verified', usawp_number=COALESCE(?,usawp_number), usawp_updated=? WHERE id=?", (num, now, mid))
    applied, unknown = [], []
    for item, val in (j.get("compliance") or {}).items():
        q = next((q for q in d.execute("SELECT * FROM requirements") if norm(q["name"]) == norm(item) or any(k and k in norm(item) for k in (q["keywords"] or "").split(","))), None)
        e = parse_date(val)
        if not q or not e: unknown.append(item); continue
        d.execute("""INSERT INTO member_reqs VALUES(?,?,?,?,'bot','Grunions bot',?) ON CONFLICT(member_id,req_id) DO UPDATE SET
          expires_on=excluded.expires_on, completed_on=COALESCE(completed_on,excluded.completed_on), source='bot', by='Grunions bot', at=excluded.at""",
          (mid, q["id"], today_pt().isoformat(), e.isoformat(), now)); applied.append(q["name"])
    mtype = j.get("membership_type")
    if isinstance(mtype, str) and mtype.strip(): apply_membership_type(d, mid, mtype, bool(j["verified"]))
    note = (str(j.get("note") or "")[:500]) or None
    d.execute("UPDATE verify_requests SET status='done', answered=?, result=?, note=? WHERE id=?", (now, json.dumps(j), note, rid))
    expire_sweep(d)
    shown = d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (mid,)).fetchone()
    who = f"{display_first(shown)} {shown['last']}" if shown else r["name"]
    text = f"Verification for {who}: {'verified' if j['verified'] else 'NOT verified'}"
    if exp: text += f", membership expires {exp.isoformat()}"
    if applied: text += f"; updated {', '.join(applied)}"
    if note: text += f". Note: {note}"
    for a in d.execute("SELECT id FROM members WHERE is_admin=1").fetchall(): d.execute("INSERT INTO notices(member_id, body) VALUES(?,?)", (a["id"], text))
    d.commit()
    sync_practice_sheets(d)
    try: notify_verification_result(d, mid, bool(j["verified"]), exp)
    except Exception as e: app.logger.warning("verification push failed: %s", e)
    return jsonify(ok=True, request_id=rid, member_id=mid, applied_compliance=applied, ignored_compliance=unknown)

# ---------- admin ----------
def signup_url(): return (PUBLIC_URL or request.host_url.rstrip("/")) + "/join"
@app.route("/qr.svg")
@admin_required
def qr_svg():
    target = public_schedule_url() if request.args.get("for") == "schedule" else signup_url()
    if not target: abort(404)
    img = qrcode.make(target, image_factory=qrcode.image.svg.SvgPathImage, box_size=20)
    buf = io.BytesIO(); img.save(buf); return Response(buf.getvalue(), mimetype="image/svg+xml")
@app.route("/qr")
@admin_required
def qr_page():
    return redirect(url_for("tools_qr"), 301)
def public_schedule_url():
    """The website schedule, only once it's published (Website & sharing)."""
    try:
        if not (publicfeed.load(db()).get("widget") or {}).get("enabled"): return ""
    except Exception:
        return ""
    return app_base() + "/widget"
@app.route("/manage/tools/qr")
@admin_required
def tools_qr():
    """Tools › QR codes (Figma 61 · M4.2). Practice check-in isn't here: members can't check themselves in yet."""
    return page(T["qr_page"], tab="admin", join_url=signup_url(), schedule_url=public_schedule_url())

DETAIL_ACTIONS = ("verify", "req", "role", "preferred", "background", "recheck", "edit")
def save_req_expiry(d, mid, req, exp, by):
    if not req or not exp: return
    now = stamp_pt("minutes")
    day = exp.isoformat() if hasattr(exp, "isoformat") else str(exp)[:10]
    d.execute("""INSERT INTO member_reqs(member_id,req_id,completed_on,expires_on,source,by,at) VALUES(?,?,?,?,'manual',?,?)
        ON CONFLICT(member_id,req_id) DO UPDATE SET expires_on=excluded.expires_on,
        completed_on=COALESCE(member_reqs.completed_on, excluded.completed_on), source='manual', by=excluded.by, at=excluded.at""",
        (mid, req["id"], today_pt().isoformat(), day, by, now))
def save_sport80_recheck(d, mid, announce=True):
    """Manual Sport:80 result. Coach membership joins the coaching list and does not grant coach access."""
    verified = request.form.get("verified") == "yes"
    now = stamp_pt("minutes")
    who = "%s %s" % (me()["first"], me()["last"])
    vu = parse_date(request.form.get("valid_until"))
    mtype = (request.form.get("membership_type") or "").strip()[:120]
    status = "expired" if (verified and vu and vu < today_pt()) or not verified else "verified"
    num = (request.form.get("number") or "").strip()[:20]
    note = (request.form.get("note") or "").strip()[:500]
    raw = note or "Recorded from Sport:80"
    if num:
        d.execute("""UPDATE members SET usawp_status=?, usawp_raw=?, usawp_number=?, usawp_valid_until=COALESCE(?, usawp_valid_until),
            usawp_updated=?, usawp_verified_by=?, usawp_verified_at=? WHERE id=?""",
            (status, raw, num, vu.isoformat() if vu else None, now, who, now, mid))
    else:
        d.execute("""UPDATE members SET usawp_status=?, usawp_raw=?, usawp_valid_until=COALESCE(?, usawp_valid_until),
            usawp_updated=?, usawp_verified_by=?, usawp_verified_at=? WHERE id=?""",
            (status, raw, vu.isoformat() if vu else None, now, who, now, mid))
    if mtype: apply_membership_type(d, mid, mtype, verified)
    if not verified: drop_usawp_coaching(d, mid)
    for field, req in (("safesport_expires", safesport_req(d)), ("background_expires", background_req(d)), ("referee_expires", referee_req(d))):
        save_req_expiry(d, mid, req, parse_date(request.form.get(field)), who)
    pending = d.execute("SELECT id FROM verify_requests WHERE member_id=? AND status='pending' ORDER BY id DESC LIMIT 1", (mid,)).fetchone()
    if pending:
        d.execute("UPDATE verify_requests SET status='done', answered=?, result=?, note=? WHERE id=?",
                  (now, json.dumps({"verified": verified, "membership_type": mtype, "membership_expires_on": vu.isoformat() if vu else ""}),
                   note or "Recorded by hand from Sport:80", pending["id"]))
    if announce: flash("Saved the Sport:80 result.")
def handle_member_detail(d, mid):
    """Check-in and the members list share these edits. 'ok' saves, 'halt' leaves the row unchanged."""
    act = request.form.get("action")
    if act not in DETAIL_ACTIONS: return None
    if not is_club_admin(): abort(403)
    if act == "verify":
        num = (request.form.get("number") or "").strip()[:20] or None
        vu = parse_date(request.form.get("valid_until")); now = stamp_pt("minutes")
        if vu and vu < today_pt(): flash("That expiration date is in the past, so not marked verified.")
        elif not vu and not request.form.get("no_date"): flash("Please enter the expiration date from Sport:80 (or tick 'no date').")
        else:
            d.execute("""UPDATE members SET usawp_status='verified', usawp_raw='Manually verified', usawp_number=COALESCE(?,usawp_number),
              usawp_valid_until=COALESCE(?,usawp_valid_until), usawp_updated=?, usawp_verified_by=?, usawp_verified_at=? WHERE id=?""",
              (num, vu.isoformat() if vu else None, now, f"{me()['first']} {me()['last']}", now, mid))
    elif act == "req":
        rid = int(request.form["req_id"]); done = parse_date(request.form.get("completed_on")); exp = parse_date(request.form.get("expires_on"))
        q = d.execute("SELECT * FROM requirements WHERE id=?", (rid,)).fetchone()
        if q and q["expires"] and not exp: flash(f"Please enter the expiration date for {q['name']}.")
        elif not (done or exp): flash("Enter a completed or expiration date.")
        else:
            d.execute("""INSERT INTO member_reqs VALUES(?,?,?,?,'manual',?,?) ON CONFLICT(member_id,req_id) DO UPDATE SET completed_on=excluded.completed_on,
              expires_on=excluded.expires_on, source='manual', by=excluded.by, at=excluded.at""", (mid, rid, done and done.isoformat(), exp and exp.isoformat(),
              f"{me()['first']} {me()['last']}", dt.datetime.now().isoformat(timespec="minutes")))
    elif act == "role":
        role = request.form.get("role")
        if role != "admin" and is_last_admin(d, mid):
            flash("Can't remove the last admin.")
            return "halt"
        if role == "admin":
            d.execute("UPDATE members SET is_admin=1 WHERE id=?", (mid,))
        elif role == "coach":
            d.execute("UPDATE members SET role='coach' WHERE id=?", (mid,))
        else:
            d.execute("UPDATE members SET role='athlete', is_admin=0 WHERE id=?", (mid,))
    elif act == "preferred":
        d.execute("UPDATE members SET preferred_first=? WHERE id=?", (clean_preferred(request.form.get("preferred_first")), mid))
    elif act == "background":
        exp = parse_date(request.form.get("expires_on"))
        if not exp: flash("Enter the background screening expiration date.")
        else: save_background_expiry(d, mid, exp, f"{me()['first']} {me()['last']}")
    elif act == "recheck":
        save_sport80_recheck(d, mid)
    elif act == "edit":
        save_sport80_recheck(d, mid, announce=False)
        d.execute("UPDATE members SET preferred_first=? WHERE id=?", (clean_preferred(request.form.get("preferred_first")), mid))
        if save_legal_name(d, mid): flash("Saved.", "toast")
        else: flash("Enter a legal first and last name.", "toast")
        if request.form.get("roles_present"): apply_member_roles(d, mid)
    return "ok"
def apply_member_roles(d, mid):
    """Admin, active coach, and referee are separate. The last bootstrap admin stays an admin."""
    row = d.execute("SELECT email, is_admin FROM members WHERE id=?", (mid,)).fetchone()
    if not row: return
    want_admin = request.form.get("is_admin") == "1"
    want_coach = request.form.get("is_coach") == "1"
    want_ref = request.form.get("is_referee") == "1"
    if row["is_admin"] and not want_admin:
        if is_last_admin(d, mid): flash("The last admin cannot be removed.", "toast")
        elif (row["email"] or "") in ADMIN_EMAILS: flash("That admin is set by ADMIN_EMAIL.", "toast")
        else: d.execute("UPDATE members SET is_admin=0 WHERE id=?", (mid,))
    elif want_admin and not row["is_admin"]:
        d.execute("UPDATE members SET is_admin=1 WHERE id=?", (mid,))
    d.execute("UPDATE members SET role=? WHERE id=?", ("coach" if want_coach else "athlete", mid))
    if want_ref: add_referee(d, mid)
    else: d.execute("DELETE FROM referee_list WHERE member_id=?", (mid,))
def save_legal_name(d, mid):
    """Admins may rename someone from the member page. A blank name is refused. Unchanged names are not audited."""
    if not is_club_admin(): abort(403)
    if "first" not in request.form and "last" not in request.form: return True
    first, last = clean_legal(request.form.get("first")), clean_legal(request.form.get("last"))
    if not first or not last: return False
    row = d.execute("SELECT first, last FROM members WHERE id=?", (mid,)).fetchone()
    if not row: return False
    old_name, new_name = "%s %s" % (row["first"], row["last"]), "%s %s" % (first, last)
    if old_name == new_name: return True
    actor = "%s %s" % (me()["first"], me()["last"])
    d.execute("UPDATE members SET first=?, last=? WHERE id=?", (first, last, mid))
    d.execute("INSERT INTO name_audits(member_id, actor_id, actor, old_name, new_name, at) VALUES(?,?,?,?,?,?)",
              (mid, me()["id"], actor, old_name, new_name, stamp_pt("minutes")))
    return True
@app.route("/admin/member/<int:mid>", methods=["GET", "POST"])
@login_required
def member_page(mid):
    """Full-page member view for an admin or a coach. Manual edits stay admin-only."""
    if not (is_club_admin() or is_staff()): abort(403)
    import clubadmin
    d = db()
    exists = d.execute("SELECT id FROM members WHERE id=? AND COALESCE(role,'')!='system'", (mid,)).fetchone()
    if not exists: abort(404)
    if request.method == "POST" and request.form.get("action") == "paid":
        if not is_club_admin():
            abort(403)
        try:
            before = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
            if request.form.get("paid_action") == "end":
                sportspay.end_entitlement(d, request.form.get("entitlement_id", type=int), mid, me())
            elif request.form.get("paid_action") == "edit":
                status = request.form.get("paid_status") or "inactive"
                sportspay.update_entitlement(d, request.form.get("entitlement_id", type=int), mid, me(),
                    request.form.get("plan_id", type=int), status,
                    (request.form.get("valid_from") or "").strip(), (request.form.get("paid_through") or "").strip(),
                    request.form.get("paid_notes") or "")
            else:
                status = request.form.get("paid_status") or "inactive"
                if request.form.get("paid_action") == "active":
                    status = "active"
                sportspay.save_entitlement(d, mid, me(), request.form.get("plan_id", type=int), status,
                    (request.form.get("valid_from") or "").strip(), (request.form.get("paid_through") or "").strip(),
                    request.form.get("paid_notes") or "")
            d.commit()
            if d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] != before:
                raise RuntimeError("paid membership must not change RSVPs")
            flash("Saved", "toast")
        except ValueError as exc:
            flash(str(exc))
        return redirect(url_for("member_page", mid=mid) + "#paid")
    if request.method == "POST":
        detail = handle_member_detail(d, mid)
        if detail == "ok":
            d.commit()
            if request.form.get("action") in ("verify", "req", "background", "preferred", "role", "recheck", "edit"): sync_practice_sheets(d)
        return redirect(url_for("member_page", mid=mid))
    m = d.execute("""SELECT m.*,
      (SELECT status FROM verify_requests WHERE member_id=m.id ORDER BY id DESC LIMIT 1) AS vr_status,
      (SELECT note FROM verify_requests WHERE member_id=m.id ORDER BY id DESC LIMIT 1) AS vr_note
      FROM members m WHERE m.id=?""", (mid,)).fetchone()
    hist = d.execute("SELECT practice_date FROM checkins WHERE member_id=?", (mid,)).fetchall()
    month = today_pt().strftime("%Y-%m")
    editing = request.args.get("edit") == "1" and bool(me()["is_admin"])
    audits = d.execute("SELECT actor, old_name, new_name, at FROM name_audits WHERE member_id=? ORDER BY id DESC LIMIT 8", (mid,)).fetchall()
    on_referees = bool(d.execute("SELECT 1 FROM referee_list WHERE member_id=?", (mid,)).fetchone())
    return page(T["member"], tab="member", m=m, hist=hist, nmonth=sum(1 for h in hist if (h["practice_date"] or "").startswith(month)), editing=editing, audits=audits, on_referees=on_referees,
        paid_plans=sportspay.plans(d) if me()["is_admin"] else [], paid_ents=sportspay.entitlements(d, mid) if me()["is_admin"] else [],
        paid_details=clubadmin.entitlement_details(d, mid) if me()["is_admin"] else [],
        program_eligibility=clubadmin.program_eligibility_html(d, m, today_pt().isoformat()) if me()["is_admin"] else "",
        paid_audits=sportspay.audits(d, mid) if me()["is_admin"] else [], paid_statuses=sportspay.STATUSES)
def members_back():
    view = request.form.get("list_view") or ""
    if request.form.get("list_coach") == "eligible": view = view or "coaches"
    if request.form.get("list_referee") == "eligible": view = view or "referees"
    q = (request.form.get("q") or "").strip()
    kwargs = {}
    if view == "membership":
        kwargs["view"] = "membership"
    elif view in ("coaches", "admins", "referees", "compliance"): kwargs["view"] = view
    filt = (request.form.get("filt") or "").strip()
    if filt in ("expiring", "uncleared"): kwargs["filt"] = filt
    if q: kwargs["q"] = q
    return redirect(url_for("members", **kwargs))
def checkin_week(date_iso, days):
    """Sunday-first week strip around the picked day (Figma K1). Dots mark days with sessions."""
    try: cur = dt.date.fromisoformat(date_iso)
    except ValueError: cur = today_pt()
    start = cur - dt.timedelta(days=(cur.weekday() + 1) % 7)
    have, today = set(days or []), today_pt().isoformat()
    out = []
    for i in range(7):
        day = start + dt.timedelta(days=i); iso = day.isoformat()
        out.append({"iso": iso, "wd": "SMTWTFS"[i], "day": day.day, "has": iso in have, "on": iso == date_iso, "today": iso == today})
    return out
def checkin_counts(d, date, event):
    """(going, checked in among them) for one session chip."""
    if event["kind"] == "practice":
        going = [r[0] for r in d.execute("SELECT member_id FROM rsvps WHERE practice_id=? AND going=1", (event["id"],))]
    else:
        going = [r[0] for r in d.execute("SELECT member_id FROM lineup_rsvps WHERE event_id=? AND state='going'", (event["id"],))]
    if not going: return 0, 0
    n_in = d.execute("SELECT COUNT(*) FROM checkins WHERE practice_date=? AND member_id IN (%s)" % ",".join("?" * len(going)), [date] + going).fetchone()[0]
    return len(going), n_in
def checkin_card(d, r, pr, event):
    """One Check-in row (Figma K1): roles, a clearance chip and a payment chip on one line, the exact missing item,
    and the flags the K2 sheet lists before a coach checks someone in anyway."""
    import clubadmin
    today = today_pt().isoformat()
    name = ("%s %s" % (display_first(r), r["last"] or "")).strip()
    roles = []
    try: roles += clubadmin.leadership_tags(d, r["id"])
    except Exception: pass
    roles.append("Coach" if (r["role"] or "") == "coach" else ("Admin" if r["is_admin"] and not roles else "Player"))
    sport = (pr["sport"] if pr is not None and "sport" in pr.keys() and pr["sport"] else "") or "Water Polo"
    st = view_list_status(r, "members")
    word = st.get("word") or ""
    pending = word == "Check pending"
    if pending: clear = ("Pending", "interested")
    elif not st.get("ok"): clear = ("Not cleared", "notcleared")
    elif st.get("tone") == "warn": clear = ("Expiring", "expiring")
    else: clear = ("Cleared", "cleared")
    missing = (st.get("rest") or "").lstrip(" ·").strip()
    if missing and clear[0] == "Not cleared":
        missing = missing.replace(" missing", "")
        if missing.startswith("Membership"): missing = missing.replace("Membership", "USA Water Polo #", 1)
        missing = "Missing: " + missing
    flags = []
    if clear[0] == "Not cleared":
        # They should have entered their USA Water Polo membership themselves; the coach can fix it here
        # (USAWP #, SafeSport and the rest live on the same edit screen).
        what = missing.replace("Missing: ", "")
        line = "USA Water Polo # is missing — insurance isn't confirmed." if what.startswith("USA Water Polo") else (("%s is missing or out of date." % what) if what else "Not cleared to play yet.")
        flags.append({"kicker": "USA WATER POLO", "line": line, "fix": "Edit membership", "hint": "",
                      "href": "/admin/member/%d?edit=1" % r["id"]})
    pick, due, pick_kind = "", "", ""
    if pr is not None:
        row = d.execute("""SELECT pl.name, pl.kind, c.status FROM payment_checks c LEFT JOIN payment_plans pl ON pl.id=c.plan_id
            WHERE c.member_id=? AND c.practice_id=? ORDER BY c.id DESC LIMIT 1""", (r["id"], pr["id"])).fetchone()
        if row and row["name"]:
            pick, pick_kind = row["name"], row["kind"] or ""
            if (row["status"] or "") == "pending": due = pick
    try: pay = clubadmin.payment_view(d, r["id"], today)
    except Exception: pay = {"label": "Unpaid", "paying": False}
    # Who they are to the club, not whether a payment is recorded: a current membership is a Member on every
    # list (Going and Everyone else alike); a drop-in for this session is a Drop-In; anyone else is a Guest.
    # Unrecorded payments still show as a PAYMENT flag below.
    visit = (r["cvisit"] if "cvisit" in r.keys() else "") or ""
    member = bool(pay.get("paying") and pay.get("label") not in ("Trial", "Drop-in"))
    if member: pay_chip = ("Member", "paid")
    elif visit == "drop_in" or pick_kind == "drop_in" or (pay.get("paying") and pay.get("label") == "Drop-in"): pay_chip = ("Drop-In", "neutral")
    else: pay_chip = ("Guest", "neutral")
    if due:
        flags.append({"kicker": "PAYMENT", "line": "Picked %s. Not recorded yet." % due, "fix": "Record %s" % due, "hint": "Cash · Venmo",
                      "href": "/admin/member/%d#paid" % r["id"]})
    try:
        if not flows2.accepted_waiver(d, r["id"]):
            flags.append({"kicker": "WAIVER", "line": "Hasn't accepted the club waiver yet.", "fix": "", "hint": "", "href": ""})
    except Exception: pass
    line = " · ".join(x for x in (" · ".join(roles), sport) if x) + ((" · picked %s" % pick.lower()) if pick else "")
    return {"id": r["id"], "name": name, "first": display_first(r), "initials": initials(r), "photo": r["photo"] if "photo" in r.keys() else "",
            "roles": line, "chips": [clear, pay_chip], "missing": missing if clear[0] != "Cleared" else "",
            "flags": flags, "checked": bool(r["cid"]),
            # Members who are cleared check in with one tap; anyone else gets the sheet (Drop-In or Guest,
            # then their USA Water Polo membership).
            "sheet": not (member and clear[0] in ("Cleared", "Expiring")), "ask_visit": not member,
            "visit": "drop_in" if pay_chip[0] == "Drop-In" else ""}
def checkin_filter(raw, n_not, n_in):
    """Going is the default. A Not Going or Checked in view with nobody in it falls back."""
    filt = raw if raw in ("not", "in", "look", "else") else "going"
    if filt == "not" and n_not <= 0: return "going"
    if filt == "in" and n_in <= 0: return "going"
    return filt
def mark_event_going(d, event, mid):
    """Checking in means Going, whether the RSVP was blank or Not going."""
    if event["kind"] == "practice":
        d.execute("""INSERT INTO rsvps(practice_id, member_id, going) VALUES(?,?,1)
            ON CONFLICT(practice_id, member_id) DO UPDATE SET going=1, at=CURRENT_TIMESTAMP""", (event["id"], mid))
    else:
        d.execute("""INSERT INTO lineup_rsvps(event_id, member_id, going, state) VALUES(?,?,1,'going')
            ON CONFLICT(event_id, member_id) DO UPDATE SET going=1, state='going', at=CURRENT_TIMESTAMP""", (event["id"], mid))
def mark_checked_in_going(d, mid, date, ev=None):
    events = admin_day_events(d, date)
    chosen = []
    if ev:
        hit = next((e for e in events if e["key"] == ev), None)
        if hit: chosen = [hit]
    if not chosen: chosen = events
    for event in chosen:
        mark_event_going(d, event, mid)
def backfill_checkin_going(d):
    """Every existing check-in is a Going RSVP. Later undos leave that RSVP in place."""
    d.execute("""INSERT INTO rsvps(practice_id, member_id, going)
        SELECT p.id, c.member_id, 1 FROM checkins c
        JOIN practices p ON p.date=c.practice_date AND COALESCE(p.cancelled,0)=0
          AND COALESCE(p.date_precision,'exact')!='month'
        WHERE NOT EXISTS (
          SELECT 1 FROM rsvps r WHERE r.practice_id=p.id AND r.member_id=c.member_id AND r.going=1)
        ON CONFLICT(practice_id, member_id) DO UPDATE SET going=1, at=CURRENT_TIMESTAMP""")
    d.execute("""INSERT INTO lineup_rsvps(event_id, member_id, going, state)
        SELECT e.id, c.member_id, 1, 'going' FROM checkins c
        JOIN lineup_events e ON COALESCE(e.status,'')='published'
          AND COALESCE(e.date_precision,'exact')!='month'
          AND e.date<=c.practice_date AND COALESCE(NULLIF(e.end_date,''), e.date)>=c.practice_date
        WHERE NOT EXISTS (
          SELECT 1 FROM lineup_rsvps r WHERE r.event_id=e.id AND r.member_id=c.member_id AND r.state='going')
        ON CONFLICT(event_id, member_id) DO UPDATE SET going=1, state='going', at=CURRENT_TIMESTAMP""")
def checkin_required(f):
    """Admins and active coaches open Manage Schedule check-in."""
    @functools.wraps(f)
    def w(*a, **k):
        if not me(): return redirect(url_for("login", next=request.path))
        if not can_host_practice(): abort(403)
        return f(*a, **k)
    return w
@app.route("/admin", methods=["GET", "POST"])
@checkin_required
def admin():
    d = db(); posted = request.values.get("date")
    if request.method == "POST" and request.form.get("action") == "walkin":
        abort(400)
    if request.method == "POST":
        date = posted or today_pt().isoformat()
        mid = int(request.form["member_id"])
        detail = handle_member_detail(d, mid)
        if detail == "halt": return redirect(request.full_path)
        who = d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (mid,)).fetchone()
        if detail is None:
            if request.form.get("action") == "undo":
                d.execute("DELETE FROM checkins WHERE member_id=? AND practice_date=?", (mid, date))
                publicfeed.sync_holds_on_date(d, mid, date, today_pt())
                if who: flash("Undid check-in for %s." % display_first(who), "toast")
            else:
                d.execute("INSERT OR IGNORE INTO checkins(member_id,practice_date,location) VALUES(?,?,?)", (mid, date, location_for(date)))
                visit = request.form.get("visit") or ""
                if visit in ("drop_in", "guest"):
                    d.execute("UPDATE checkins SET visit=? WHERE member_id=? AND practice_date=?", (visit, mid, date))
                mark_checked_in_going(d, mid, date, (request.form.get("ev") or "").strip())
                publicfeed.sync_holds_on_date(d, mid, date, today_pt())
                if who: flash("Checked in %s." % display_first(who), "toast")
        d.commit()
        if request.form.get("action") in ("verify", "req", "background", "preferred", "role", "recheck", "edit", "undo") or not request.form.get("action"): sync_practice_sheets(d)
        q = request.form.get("q", "")
        events = admin_day_events(d, date)
        ev = (request.form.get("ev") or "").strip()
        selected = next((e for e in events if e["key"] == ev), events[0] if events else None)
        going, not_going, rest, checked = admin_people(d, date, selected, q)
        filt = checkin_filter(request.form.get("filt"), len(not_going), len(checked))
        kwargs = {"date": date, "q": q}
        if filt != "going": kwargs["filt"] = filt
        if selected: kwargs["ev"] = selected["key"]
        return redirect(url_for("admin", **kwargs))
    days = schedule_days(d)
    date = posted or default_checkin_date(days)
    week_empty = False
    if request.args.get("week"):  # week swipe: land on the session nearest the same weekday, or say the week is empty
        try:
            wk = dt.date.fromisoformat(request.args.get("week")[:10])
            start = wk - dt.timedelta(days=(wk.weekday() + 1) % 7)
            near = start + dt.timedelta(days=max(0, min(6, request.args.get("near", type=int) or 0)))
            have = set(days or [])
            hits = [start + dt.timedelta(days=i) for i in range(7) if (start + dt.timedelta(days=i)).isoformat() in have]
            if hits:
                date = min(hits, key=lambda x: (abs((x - near).days), x)).isoformat()
            else:
                date, week_empty = near.isoformat(), True
        except ValueError:
            pass
    q = request.args.get("q", "").strip()
    events = admin_day_events(d, date)
    ev = (request.args.get("ev") or "").strip()
    selected = next((e for e in events if e["key"] == ev), events[0] if events else None)
    ev_pinned = bool(ev and selected and selected["key"] == ev)
    going, not_going, rest, checked = admin_people(d, date, selected, q)
    n_not, n = len(not_going), len(checked)
    filt = checkin_filter(request.args.get("filt"), n_not, n)
    pr = d.execute("SELECT * FROM practices WHERE id=?", (selected["id"],)).fetchone() if selected and selected["kind"] == "practice" else None
    evkey = selected["key"] if selected else ""
    ev_i = ([e["key"] for e in events].index(evkey) + 1) if evkey and events else 0
    prev_step = admin_step(d, days, date, events, evkey, -1)
    next_step = admin_step(d, days, date, events, evkey, 1)
    cards = {r["id"]: checkin_card(d, r, pr, selected) for r in list(going) + list(rest) + list(not_going) + list(checked)}
    going_c = [cards[r["id"]] for r in going]
    look = [c for c in going_c if c["flags"] and not c["checked"]]
    clean = [c for c in going_c if not (c["flags"] and not c["checked"])]
    for e in events:
        e["n_going"], e["n_in"] = checkin_counts(d, date, e)
    week = checkin_week(date, days)
    def _shift(n):
        x = dt.date.fromisoformat(date) + dt.timedelta(days=7 * n)
        return checkin_week(x.isoformat(), days)
    weeks = [_shift(-1), week, _shift(1)]
    for wkd in (weeks[0], weeks[2]):
        for c in wkd: c["on"] = False
    week_empty = week_empty or not any(c["has"] for c in week)
    return page(T["admin"], weeks=weeks, week_empty=week_empty,
        tab="admin", date=date, q=q, going=going_c, rest=[cards[r["id"]] for r in rest], not_going=[cards[r["id"]] for r in not_going],
        checked=[cards[r["id"]] for r in checked], n=n, n_not=n_not, filt=filt, look=look, clean=clean, n_look=len(look), week=week,
        n_in_sel=sum(1 for c in going_c if c["checked"]),
        loc=(selected["place"] if selected else ""), pr=pr, sel=selected, events=events, evkey=evkey, ev_pinned=ev_pinned,
        ev_i=ev_i, ev_n=len(events),
        prev_href=admin_href(prev_step[0], prev_step[1], filt, q) if prev_step else "",
        next_href=admin_href(next_step[0], next_step[1], filt, q) if next_step else "",
        days=days, catalog=admin_catalog(d, days), month=checkin_month(date, days), today=today_pt().isoformat(),
        coming=manage_activity_lists(d)[0])

def expiring_roster(d, rep):
    ids = []
    seen = set()
    for bucket in rep.values():
        for item in bucket:
            if item["id"] not in seen:
                seen.add(item["id"]); ids.append(item["id"])
    if not ids: return []
    qmarks = ",".join("?" * len(ids))
    rows = d.execute("""SELECT m.*,
      (SELECT status FROM verify_requests WHERE member_id=m.id ORDER BY id DESC LIMIT 1) AS vr_status,
      (SELECT note FROM verify_requests WHERE member_id=m.id ORDER BY id DESC LIMIT 1) AS vr_note
      FROM members m WHERE m.id IN (%s)""" % qmarks, ids).fetchall()
    by_id = {r["id"]: r for r in rows}
    return [by_id[i] for i in ids if i in by_id]
@app.route("/expiring", methods=["GET", "POST"])
@admin_required
def expiring():
    d = db(); days = request.values.get("days", EXPIRING_DAYS, type=int) or EXPIRING_DAYS
    if request.method == "POST" and request.form.get("member_id") and request.form.get("action") in DETAIL_ACTIONS:
        mid = int(request.form["member_id"])
        detail = handle_member_detail(d, mid)
        if detail == "ok":
            d.commit()
            if request.form.get("action") in ("verify", "req", "background", "preferred", "role", "recheck", "edit"): sync_practice_sheets(d)
        return redirect(url_for("expiring", days=days))
    if request.method == "POST":
        ids = [int(request.form["member_id"])] if request.form.get("member_id") else [x["id"] for k, v in expiry_report(d, days).items() for x in v]
        for mid in ids: remind(d, mid, by=f"{me()['first']} {me()['last']}")
        d.commit(); flash(f"In-app reminder posted to {len(ids)} member(s)."); return redirect(url_for("expiring", days=days))
    rep = expiry_report(d, days)
    return page(T["expiring"], tab="admin", rep=rep, days=days, roster=expiring_roster(d, rep), date="", q="")
@app.route("/requirements", methods=["GET", "POST"])
@admin_required
def requirements_page():
    """Retired list (Nov 13): requirements are managed per sport. POSTs still work for old forms."""
    d = db()
    if request.method == "GET":
        return redirect("/manage/club/programs", 301)
    if request.method == "POST":
        a = request.form.get("action")
        if a == "add" and request.form.get("name", "").strip():
            d.execute("INSERT INTO requirements(name,applies_to,keywords,expires) VALUES(?,?,?,?)", (request.form["name"].strip(), request.form.get("applies_to", "all"),
                      norm(request.form.get("keywords") or request.form["name"].split()[0]), 1 if request.form.get("expires") else 0))
        elif a == "save":
            d.execute("UPDATE requirements SET applies_to=?, expires=?, active=?, keywords=? WHERE id=?", (request.form.get("applies_to", "all"), 1 if request.form.get("expires") else 0,
                      1 if request.form.get("active") else 0, ",".join(norm(k) for k in request.form.get("keywords", "").split(",") if norm(k)), int(request.form["id"])))
        d.commit(); return redirect("/requirements")
    reqs = d.execute("SELECT * FROM requirements ORDER BY id").fetchall()
    return page(T["requirements_page"], tab="admin", reqs=reqs)

@app.route("/api/expiring")
def api_expiring():
    ok = (me() and me()["is_admin"]) or (CRON_KEY and secrets.compare_digest(request.args.get("key", ""), CRON_KEY))
    if not ok: abort(403)
    return jsonify(date=today_pt().isoformat(), window_days=request.args.get("days", EXPIRING_DAYS, type=int), **expiry_report(db(), request.args.get("days", EXPIRING_DAYS, type=int)))

def is_last_admin(d, mid):
    r = d.execute("SELECT is_admin FROM members WHERE id=?", (mid,)).fetchone()
    return bool(r and r["is_admin"]) and d.execute("SELECT COUNT(*) FROM members WHERE is_admin=1").fetchone()[0] <= 1
@app.route("/admins", methods=["GET", "POST"])
@admin_required
def admins():
    if request.method == "GET": return redirect("/members?view=admins")
    d = db()
    if request.method == "POST":
        mid = int(request.form.get("member_id") or 0); act = request.form.get("action")
        m = d.execute("SELECT * FROM members WHERE id=? AND COALESCE(role,'')!='system'", (mid,)).fetchone()
        if not m: abort(404)
        if act == "make_admin": d.execute("UPDATE members SET is_admin=1 WHERE id=?", (mid,))
        elif act == "remove_admin":
            if is_last_admin(d, mid): flash("Can't remove the last admin."); return redirect("/admins")
            if m["email"] in ADMIN_EMAILS: flash(f"{display_first(m)} is set as admin by the ADMIN_EMAIL setting; change it there."); return redirect("/admins")
            d.execute("UPDATE members SET is_admin=0 WHERE id=?", (mid,))
        elif act == "make_coach": d.execute("UPDATE members SET role='coach' WHERE id=?", (mid,))
        elif act == "remove_coach": d.execute("UPDATE members SET role='athlete' WHERE id=?", (mid,))
        elif act == "add_coaching": add_coaching(d, mid, "manual")
        elif act == "remove_coaching":
            d.execute("DELETE FROM coaching_list WHERE member_id=?", (mid,))
        elif act == "add_referee": add_referee(d, mid)
        elif act == "remove_referee": d.execute("DELETE FROM referee_list WHERE member_id=?", (mid,))
        else: abort(400)
        d.commit()
        if act in ("add_coaching", "remove_coaching", "add_referee", "remove_referee", "make_coach", "remove_coach", "make_admin", "remove_admin"): sync_practice_sheets(d)
        flash(f"Updated {display_first(m)} {m['last']}."); return redirect("/members?view=admins")

def _stamp_day(raw, utc=False):
    """Calendar day in Pacific. SQLite created values are UTC; verified_at is already Pacific."""
    if not raw: return None
    if not utc:
        try: return dt.date.fromisoformat(str(raw)[:10])
        except ValueError: return None
    iso = utc_to_pt(raw)
    if not iso: return None
    try: return dt.date.fromisoformat(iso[:10])
    except ValueError: return None
def _growth_kind(span):
    """Daily under about 3 weeks, weekly under about 4 months, monthly under about 2 years."""
    if span < 21: return "day"
    if span < 122: return "week"
    if span < 730: return "month"
    return "quarter"
def _period_end(day, kind, today):
    """Last calendar day of the day, week, month, or quarter that contains day."""
    if kind == "day": end = day
    elif kind == "week": end = day + dt.timedelta(days=(6 - day.weekday()))
    elif kind == "month":
        nxt = dt.date(day.year + 1, 1, 1) if day.month == 12 else dt.date(day.year, day.month + 1, 1)
        end = nxt - dt.timedelta(days=1)
    else:
        q_end = ((day.month - 1) // 3 + 1) * 3
        nxt = dt.date(day.year + 1, 1, 1) if q_end == 12 else dt.date(day.year, q_end + 1, 1)
        end = nxt - dt.timedelta(days=1)
    return min(end, today)
def _bucket_ends(start, today, kind):
    """Last day of each bucket from start through today, always including both ends."""
    ends = [start]
    if kind == "day":
        d = start + dt.timedelta(days=1)
        while d <= today:
            ends.append(d)
            d += dt.timedelta(days=1)
        return ends
    cursor = start
    while True:
        end = _period_end(cursor, kind, today)
        if end > ends[-1]: ends.append(end)
        if end >= today: return ends
        cursor = end + dt.timedelta(days=1)
def _growth_when(kind, start, today):
    if start >= today: return "today"
    if kind == "week" and (today - start).days < 7: return "this week"
    if kind == "month" and start.year == today.year and start.month == today.month: return "this month"
    if kind == "quarter" and start.year == today.year and (start.month - 1) // 3 == (today.month - 1) // 3: return "this quarter"
    if kind in ("day", "week"): return "since %s %d" % (start.strftime("%b"), start.day)
    return "since %s %d" % (start.strftime("%b"), start.year)
def growth_chart(joined, verified, today=None):
    """Cumulative membership from real signup days. Straight segments only, no invented points."""
    today = today or today_pt()
    joined = sorted(d for d in joined if d and d <= today)
    verified = sorted(d for d in verified if d and d <= today)
    if not joined:
        return {"html": Markup('<p class="ty-muted ty-sm sm" style="margin:0">No signups yet.</p>'),
                "kind": "", "total": 0, "delta": 0, "title": "Members", "sub": "No signups yet.", "pts": []}
    start, total = joined[0], len(joined)
    kind = _growth_kind((today - start).days)
    ends = _bucket_ends(start, today, kind)
    before = sum(1 for d in joined if d < start)
    def cum(days, end): return sum(1 for d in days if d <= end)
    points = [(end, cum(joined, end), cum(verified, end)) for end in ends]
    delta = points[-1][1] - before
    noun = "member" if total == 1 else "members"
    title, sub = "Members", "%d %s · %+d %s" % (total, noun, delta, _growth_when(kind, start, today))
    W, H, L, R, T, B = 320, 132, 8, 312, 16, 104
    span = max((today - start).days, 0)
    vmax = max(p[1] for p in points) or 1
    def xy(day, value):
        x = (L + R) / 2 if span == 0 else L + (R - L) * ((day - start).days / span)
        y = B - (B - T) * (value / vmax)
        return round(x, 1), round(y, 1)
    total_pts = " ".join("%s,%s" % xy(day, n) for day, n, _v in points)
    ver_pts = " ".join("%s,%s" % xy(day, v) for day, _n, v in points)
    labels = []
    show = [points[0][0], points[-1][0]]
    if len(points) >= 3:
        show.insert(1, points[len(points) // 2][0])
    seen_x = []
    for day in show:
        x, _y = xy(day, 0)
        if any(abs(x - prev) < 46 for prev in seen_x): continue
        seen_x.append(x)
        text = "%s %d" % (day.strftime("%b"), day.day) if kind in ("day", "week") or day.year == today.year else "%s %s" % (day.strftime("%b"), str(day.year)[2:])
        anchor = "start" if x < 40 else ("end" if x > W - 40 else "middle")
        labels.append('<text x="%s" y="124" text-anchor="%s" fill="#8B8F93" font-size="12">%s</text>' % (x, anchor, escape(text)))
    parts = ['<svg viewBox="0 0 %d %d" role="img" aria-label="%s">' % (W, H, escape("Members. " + sub))]
    for frac in (0, 0.5, 1):
        y = round(B - (B - T) * frac, 1)
        parts.append('<line x1="%d" y1="%s" x2="%d" y2="%s" stroke="#17181A" stroke-width="1"/>' % (L, y, R, y))
    if any(v for _d, _n, v in points):
        if len(points) == 1:
            x, y = xy(points[0][0], points[0][2])
            parts.append('<circle cx="%s" cy="%s" r="2.5" fill="#8B8F93"/>' % (x, y))
        else:
            parts.append('<polyline points="%s" fill="none" stroke="#8B8F93" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/>' % ver_pts)
    if len(points) == 1:
        x, y = xy(points[0][0], points[0][1])
        parts.append('<circle cx="%s" cy="%s" r="3.5" fill="#F6F4EF"/>' % (x, y))
    else:
        parts.append('<polyline points="%s" fill="none" stroke="#F6F4EF" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>' % total_pts)
    parts.append('<line id=growthMark x1="0" y1="%d" x2="0" y2="%d" stroke="#F6F4EF" stroke-width="1" opacity="0" pointer-events="none"/>' % (T, B))
    parts.extend(labels)
    parts.append("</svg>")
    payload = [{"x": xy(day, n)[0], "label": "%s %d" % (day.strftime("%b"), day.day), "total": n, "verified": v} for day, n, v in points]
    return {"html": Markup("".join(parts)), "kind": kind, "total": total, "delta": delta, "title": title, "sub": sub, "pts": payload}
def recent_checkins(d, today=None):
    """Checked-in counts for the latest practice days, oldest first. At most 12."""
    today = today or today_pt()
    dates = [r[0] for r in d.execute(
        "SELECT date FROM practices WHERE COALESCE(cancelled,0)=0 AND date<=? GROUP BY date ORDER BY date DESC LIMIT 12",
        (today.isoformat(),))]
    dates.reverse()
    counts = {}
    if dates:
        q = ",".join("?" * len(dates))
        for day, n in d.execute("SELECT practice_date, COUNT(*) FROM checkins WHERE practice_date IN (%s) GROUP BY practice_date" % q, dates):
            counts[day] = n
    rows = []
    for day in dates:
        try: parsed = dt.date.fromisoformat(day)
        except ValueError: continue
        rows.append((parsed, int(counts.get(day) or 0)))
    return rows
def attendance_chart(rows):
    """Bar chart named Attendance. rows are (date, count); only the latest 12 are kept, oldest on the left. Every bar is the same neutral fill."""
    clean = []
    for day, count in rows or []:
        if hasattr(day, "isoformat"): parsed = day
        else:
            try: parsed = dt.date.fromisoformat(str(day)[:10])
            except ValueError: continue
        clean.append((parsed, max(0, int(count or 0))))
    clean.sort(key=lambda r: r[0])
    if len(clean) > 12: clean = clean[-12:]
    n = len(clean)
    avg = int(round(sum(c for _d, c in clean) / n)) if n else 0
    title = "Attendance"
    if not n:
        html = Markup('<p class="ty-muted ty-sm sm" style="margin:0">No practices yet.</p>')
        return {"html": html, "title": title, "sub": "No practices yet.", "avg": 0, "n": 0, "dates": [], "bars": []}
    sub = "Average %d checked in" % avg
    W, H, L, R, T, B = 320, 132, 8, 312, 16, 104
    vmax = max(c for _d, c in clean) or 1
    slot = (R - L) / n
    bw = round(slot * 0.62, 1)
    parts = ['<svg viewBox="0 0 %d %d" role="img" aria-label="%s">' % (W, H, escape("Attendance. " + sub))]
    bars = []
    for frac in (0, 0.5, 1):
        y = round(B - (B - T) * frac, 1)
        parts.append('<line x1="%d" y1="%s" x2="%d" y2="%s" stroke="#17181A" stroke-width="1"/>' % (L, y, R, y))
    for i, (day, count) in enumerate(clean):
        h = max(2, round((B - T) * (count / vmax), 1)) if count else 2
        x = round(L + slot * i + (slot - bw) / 2, 1)
        y = round(B - h, 1)
        parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3" fill="#8B8F93"/>' % (x, y, bw, h))
        label = "%d/%d" % (day.month, day.day) if n > 6 else "%s %d" % (day.strftime("%b"), day.day)
        size = 10 if n > 6 else 12
        parts.append('<text x="%s" y="124" text-anchor="middle" fill="#8B8F93" font-size="%d">%s</text>' % (round(x + bw / 2, 1), size, escape(label)))
        bars.append({"x": round(x + bw / 2, 1), "label": "%s %d" % (day.strftime("%b"), day.day), "count": count})
    parts.append("</svg>")
    return {"html": Markup("".join(parts)), "title": title, "sub": sub, "avg": avg, "n": n, "dates": [d for d, _c in clean], "bars": bars}
_CHART_PREV = '<svg width="16" height="16" viewBox="0 0 256 256" fill="currentColor" aria-hidden="true"><path d="M165.66,202.34a8,8,0,0,1-11.32,11.32l-80-80a8,8,0,0,1,0-11.32l80-80a8,8,0,0,1,11.32,11.32L91.31,128Z"/></svg>'
_CHART_NEXT = '<svg width="16" height="16" viewBox="0 0 256 256" fill="currentColor" aria-hidden="true"><path d="M181.66,133.66l-80,80a8,8,0,0,1-11.32-11.32L164.69,128,90.34,53.66a8,8,0,0,1,11.32-11.32l80,80A8,8,0,0,1,181.66,133.66Z"/></svg>'
def chart_card(growth, attendance):
    """One Manage card. Arrows switch Members and Attendance. Each view has a title and a subtitle."""
    g_title = escape(growth.get("title") or "Members")
    g_sub = escape(growth.get("sub") or "")
    a_title = escape(attendance.get("title") or "Attendance")
    a_sub = escape(attendance.get("sub") or "")
    pts = escape(json.dumps(growth.get("pts") or []))
    bars = escape(json.dumps(attendance.get("bars") or []))
    kind = escape(growth.get("kind") or "")
    body = (
        '<div class="card growthcard" id=growthCard>'
        '<div class=growthheadrow>'
        '<div class=growthtitles>'
        '<div class="growthhead on" data-chart=growth><div class=growthtitle>%s</div><p class="ty-muted ty-sm sm growthsub">%s</p></div>'
        '<div class=growthhead data-chart=attendance aria-hidden=true><div class=growthtitle>%s</div><p class="ty-muted ty-sm sm growthsub">%s</p></div>'
        '</div>'
        '<div class=growthswitch role=group aria-label=Charts>'
        '<button type=button class=growthchip data-dir=-1 aria-label="Previous chart">%s</button>'
        '<button type=button class=growthchip data-dir=1 aria-label="Next chart">%s</button>'
        '</div></div>'
        '<div class=growthstage>'
        '<a class="growthpane on" data-chart=growth href="/members" data-kind="%s" data-pts="%s">%s</a>'
        '<div class="growthpane" data-chart=attendance data-bars="%s" aria-hidden=true>%s</div>'
        '</div><div class=growthtip hidden></div></div>'
    ) % (g_title, g_sub, a_title, a_sub, _CHART_PREV, _CHART_NEXT, kind, pts, growth.get("html") or "", bars, attendance.get("html") or "")
    script = """<script>(function(){
var card=document.getElementById('growthCard'); if(!card||card.dataset.bound) return; card.dataset.bound='1';
var names=['growth','attendance'], key='grunionsManageChart', tip=card.querySelector('.growthtip');
function show(name){
 if(names.indexOf(name)<0) name='growth';
 card.setAttribute('data-on', name);
 card.querySelectorAll('[data-chart]').forEach(function(el){
  var on=el.getAttribute('data-chart')===name;
  el.classList.toggle('on', on);
  el.setAttribute('aria-hidden', on?'false':'true');
 });
 if(tip) tip.hidden=true;
 try{localStorage.setItem(key, name)}catch(e){}
}
function cycle(dir){
 var i=names.indexOf(card.getAttribute('data-on')||'growth'); if(i<0) i=0;
 show(names[(i+dir+names.length)%names.length]);
}
var saved='growth'; try{saved=localStorage.getItem(key)||'growth'}catch(e){}
show(saved);
card.querySelectorAll('[data-dir]').forEach(function(b){
 b.addEventListener('click', function(e){ e.preventDefault(); e.stopPropagation(); cycle(+b.getAttribute('data-dir')||1); });
});
function place(clientX, svg, x){
 if(!tip||!svg) return;
 var box=svg.getBoundingClientRect(), left=(x/320)*box.width, half=tip.offsetWidth/2;
 tip.hidden=false;
 tip.style.left=Math.max(half+8, Math.min(card.clientWidth-half-8, left))+'px';
}
var gpane=card.querySelector('a[data-chart=growth]'), gsvg=gpane&&gpane.querySelector('svg'), mark=card.querySelector('#growthMark');
var pts=[]; try{pts=JSON.parse((gpane&&gpane.getAttribute('data-pts'))||'[]')}catch(e){}
var drag=false, timer=0;
function showMembers(clientX){
 if(!gsvg||!tip||!pts.length) return;
 var box=gsvg.getBoundingClientRect(), x=(clientX-box.left)/box.width*320, best=pts[0], dist=1e9, i;
 for(i=0;i<pts.length;i++){var d=Math.abs(pts[i].x-x); if(d<dist){dist=d; best=pts[i]}}
 tip.textContent=best.label+' · '+best.total+' member'+(best.total==1?'':'s')+(best.verified?' · '+best.verified+' verified':'');
 place(clientX, gsvg, best.x);
 if(mark){mark.setAttribute('x1', best.x); mark.setAttribute('x2', best.x); mark.setAttribute('opacity','0.45')}
}
if(gsvg){
 gsvg.addEventListener('click', function(e){ e.preventDefault(); });
 gsvg.addEventListener('pointerdown', function(e){drag=true; try{gsvg.setPointerCapture(e.pointerId)}catch(err){} clearTimeout(timer); showMembers(e.clientX)});
 gsvg.addEventListener('pointermove', function(e){if(drag) showMembers(e.clientX)});
 function end(){drag=false; clearTimeout(timer); timer=setTimeout(function(){if(tip) tip.hidden=true; if(mark) mark.setAttribute('opacity','0')}, 1400)}
 gsvg.addEventListener('pointerup', end); gsvg.addEventListener('pointercancel', end);
}
var apane=card.querySelector('[data-chart=attendance].growthpane'), asvg=apane&&apane.querySelector('svg');
var bars=[]; try{bars=JSON.parse((apane&&apane.getAttribute('data-bars'))||'[]')}catch(e){}
function showAttendance(clientX){
 if(!asvg||!tip||!bars.length) return;
 var box=asvg.getBoundingClientRect(), x=(clientX-box.left)/box.width*320, best=bars[0], dist=1e9, i;
 for(i=0;i<bars.length;i++){var d=Math.abs(bars[i].x-x); if(d<dist){dist=d; best=bars[i]}}
 tip.textContent=best.label+' · '+best.count+' checked in';
 place(clientX, asvg, best.x);
}
if(asvg){
 asvg.addEventListener('pointerdown', function(e){drag=true; try{asvg.setPointerCapture(e.pointerId)}catch(err){} clearTimeout(timer); showAttendance(e.clientX)});
 asvg.addEventListener('pointermove', function(e){if(drag) showAttendance(e.clientX)});
 asvg.addEventListener('pointerup', function(){drag=false; clearTimeout(timer); timer=setTimeout(function(){if(tip) tip.hidden=true}, 1400)});
 asvg.addEventListener('pointercancel', function(){drag=false; if(tip) tip.hidden=true});
}
})();</script>"""
    return Markup(body + script)
@app.route("/members", methods=["GET", "POST"])
@admin_required
def members():
    d = db()
    if request.method == "POST":
        mid = int(request.form.get("member_id") or 0)
        m = d.execute("SELECT * FROM members WHERE id=? AND COALESCE(role,'')!='system'", (mid,)).fetchone()
        if not m: abort(404)
        act = request.form.get("action")
        name = "%s %s" % (display_first(m), m["last"])
        detail = handle_member_detail(d, mid)
        if detail == "halt": return members_back()
        if detail == "ok":
            d.commit()
            if act in ("verify", "req", "background", "preferred", "role", "recheck", "edit"): sync_practice_sheets(d)
            return members_back()
        if act == "make_admin":
            d.execute("UPDATE members SET is_admin=1 WHERE id=?", (mid,))
            d.commit(); sync_practice_sheets(d)
            flash("%s is now an admin." % name, "toast")
        elif act == "remove_admin":
            if is_last_admin(d, mid): flash("The last admin cannot be removed.", "toast")
            elif m["email"] in ADMIN_EMAILS: flash("%s is set as admin by ADMIN_EMAIL." % display_first(m), "toast")
            else:
                d.execute("UPDATE members SET is_admin=0 WHERE id=?", (mid,))
                d.commit(); sync_practice_sheets(d)
                flash("%s is no longer an admin." % name, "toast")
        elif act == "make_coach":
            if (m["role"] or "") != "coach":
                d.execute("UPDATE members SET role='coach' WHERE id=?", (mid,))
                d.commit(); sync_practice_sheets(d)
            flash("%s is now an active coach." % name, "toast")
        elif act == "remove_coach":
            if (m["role"] or "") == "coach":
                d.execute("UPDATE members SET role='athlete' WHERE id=?", (mid,))
                d.commit(); sync_practice_sheets(d)
            flash("%s is no longer an active coach." % name, "toast")
        elif act == "add_coaching":
            add_coaching(d, mid, "manual")
            d.commit(); sync_practice_sheets(d)
            flash("%s was added to coaches." % name, "toast")
        elif act == "remove_coaching":
            d.execute("DELETE FROM coaching_list WHERE member_id=?", (mid,))
            d.commit(); sync_practice_sheets(d)
            flash("%s was removed from coaches." % name, "toast")
        elif act == "add_referee":
            add_referee(d, mid)
            d.commit(); sync_practice_sheets(d)
            flash("%s was added to referees." % name, "toast")
        elif act == "remove_referee":
            d.execute("DELETE FROM referee_list WHERE member_id=?", (mid,))
            d.commit(); sync_practice_sheets(d)
            flash("%s was removed from referees." % name, "toast")
        elif act == "membership":
            plan = d.execute("SELECT * FROM payment_plans WHERE id=? AND active=1 AND kind IN ('monthly','annual')", (request.form.get("plan_id", type=int) or 0,)).fetchone()
            through = parse_date(request.form.get("paid_through"))
            no_end = request.form.get("no_end") == "1"
            if not plan: flash("Choose a membership plan.", "toast")
            elif not no_end and (not through or through < today_pt()): flash("Enter a paid-through date from today on, or pick No end date.", "toast")
            else:
                before = d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0]
                sportspay.save_entitlement(d, mid, me(), plan["id"], "active", today_pt().isoformat(), "" if no_end else through.isoformat(),
                                           "Marked paying from People" + (" · no end date" if no_end else ""))
                if d.execute("SELECT COUNT(*) FROM rsvps").fetchone()[0] != before: raise RuntimeError("paid membership must not change RSVPs")
                d.commit()
                flash(("%s is paying · %s · no end date" % (name, plan["name"])) if no_end else ("%s is paying · %s through %s" % (name, plan["name"], fmt_d(through.isoformat()))), "toast")
        elif act == "membership_off":
            # Ends open-ended memberships as of yesterday. The rows stay (history); only the end date is filled in.
            yday = (today_pt() - dt.timedelta(days=1)).isoformat()
            n = d.execute("""UPDATE access_entitlements SET paid_through=? WHERE member_id=? AND status='active'
                AND COALESCE(paid_through,'')=''""", (yday, mid)).rowcount
            if n:
                sportspay.audit(d, mid, me(), "paid membership", "Turned off · ended %s" % yday)
            d.commit()
            flash("%s is no longer paying" % name if n else "Nothing to turn off", "toast")
        elif act == "add_board":
            import clubadmin
            clubadmin.ensure(d)
            role_id = request.form.get("role_id", type=int)
            new_role = " ".join((request.form.get("new_role") or "").split())[:80]
            if new_role:
                if len(new_role) < 2: flash("Add a role name.", "toast"); return members_back()
                hit = d.execute("SELECT id FROM leadership_roles WHERE program_id IS NULL AND lower(name)=lower(?)", (new_role,)).fetchone()
                if hit: role_id = hit["id"]
                else:
                    sort = d.execute("SELECT COALESCE(MAX(sort),0)+1 FROM leadership_roles WHERE program_id IS NULL").fetchone()[0]
                    role_id = d.execute("INSERT INTO leadership_roles(program_id, name, permission, sort, board) VALUES(NULL,?,'none',?,1)", (new_role, sort)).lastrowid
            role = d.execute("SELECT * FROM leadership_roles WHERE id=? AND program_id IS NULL", (role_id or 0,)).fetchone()
            if not role: flash("Choose a role or add one.", "toast"); return members_back()
            d.execute("UPDATE leadership_roles SET board=1 WHERE id=?", (role["id"],))
            d.execute("INSERT OR IGNORE INTO leadership_members(role_id, member_id) VALUES(?,?)", (role["id"], mid))
            d.execute("UPDATE members SET board_member=1 WHERE id=?", (mid,))
            d.commit(); sync_practice_sheets(d)
            flash("%s is in leadership as %s · added to Board chat" % (name, role["name"]), "toast")
        elif act == "remove_board":
            others = d.execute("""SELECT COUNT(*) FROM members WHERE id!=? AND COALESCE(role,'')!='system'
                AND (is_admin=1 OR COALESCE(board_member,0)=1)""", (mid,)).fetchone()[0]
            if not others: flash("The last admin cannot be removed.", "toast"); return members_back()
            d.execute("UPDATE members SET board_member=0 WHERE id=?", (mid,))
            d.execute("DELETE FROM leadership_members WHERE member_id=? AND role_id IN (SELECT id FROM leadership_roles WHERE board=1)", (mid,))
            d.commit(); sync_practice_sheets(d)
            flash("%s is out of leadership and Board chat." % name, "toast")
        else: abort(400)
        return members_back()
    days = practice_days(d)
    focus = default_checkin_date(days)
    pr = d.execute("SELECT id FROM practices WHERE date=? AND cancelled=0 ORDER BY start LIMIT 1", (focus,)).fetchone()
    rows = d.execute("""SELECT m.*, (SELECT COUNT(*) FROM checkins WHERE member_id=m.id) AS visits,
      (SELECT MAX(practice_date) FROM checkins WHERE member_id=m.id) AS lastp,
      (SELECT status FROM verify_requests WHERE member_id=m.id ORDER BY id DESC LIMIT 1) AS vr_status,
      (SELECT note FROM verify_requests WHERE member_id=m.id ORDER BY id DESC LIMIT 1) AS vr_note,
      (SELECT going FROM rsvps WHERE member_id=m.id AND practice_id=?) AS going
      FROM members m WHERE COALESCE(role,'')!='system' ORDER BY last, first""", (pr["id"] if pr else -1,)).fetchall()
    q = (request.args.get("q") or "").strip()
    if request.args.get("view") == "all":
        kept = {key: request.args.get(key) for key in request.args if key != "view" and request.args.get(key)}
        return redirect(url_for("members", **kept))
    view = request.args.get("view") or "members"
    filt = (request.args.get("filt") or "").strip()
    if request.args.get("coach") == "eligible": view = "coaches"
    if request.args.get("referee") == "eligible": view = "referees"
    if view == "expiring": view, filt = "members", "expiring"
    elif view == "uncleared": view, filt = "members", "uncleared"
    if view not in ("members", "coaches", "admins", "referees", "all", "compliance", "membership"): view = "members"
    if filt not in ("", "expiring", "uncleared", "ready", "unpaid", "unpaid_only", "uncleared_only", "both"): filt = ""
    if view == "members" and request.args.get("classic") != "1":
        return _participants_page(d, rows, q, filt)
    card_view = view in ("coaches", "admins", "referees", "compliance") and request.args.get("classic") != "1"
    if filt not in ("", "expiring", "uncleared") and not card_view: filt = ""
    sets = roster_sets(d, rows)
    if view == "coaches": rows = [r for r in rows if r["id"] in sets["coaches"]]
    elif view == "admins": rows = [r for r in rows if r["id"] in sets["admins"]]
    elif view == "referees": rows = [r for r in rows if r["id"] in sets["refs"]]
    elif view == "compliance":
        watch = set()
        for bucket in expiry_report(d, EXPIRING_DAYS).values():
            for item in bucket:
                watch.add(item["id"])
        rows = [r for r in rows if r["id"] in watch]
    elif view == "membership":
        import clubadmin
        clubadmin.ensure(d)
        today = today_pt().isoformat()
        rows = [r for r in rows if clubadmin.has_monthly_membership(d, r["id"], today)]
    if card_view:
        return _participants_page(d, rows, q, filt, view)
    if q:
        needle = q.casefold()
        rows = [r for r in rows if needle in " ".join(x for x in (r["first"], r["preferred_first"], r["last"], r["email"]) if x).casefold()]
    if filt == "expiring":
        rows = [r for r in rows if list_status(d, r, view)["tone"] == "warn"]
    elif filt == "uncleared":
        rows = [r for r in rows if list_status(d, r, view)["tone"] == "bad"]
    c = {s: sum(1 for r in rows if r["usawp_status"] == s) for s in ("verified", "pending", "expired", "unknown")}
    titles = {"members": "Participants", "all": "People", "coaches": "Coaches", "admins": "Admins", "referees": "Referees",
              "compliance": "Compliance", "membership": "Members"}
    return page(T["members"],
        tab="admin", admin_back="/manage/area/people", rows=rows, c=c, view=view, filt=filt, pay="", date=focus, q=q, title=titles[view],
        listed=sets["listed"], referees=sets["referees"], coach_ids=sets["coach_ids"], ref_ids=sets["ref_ids"],
        n_admins=len(sets["admins"]), boot=ADMIN_EMAILS, **_people_sheets(d))
def _participant_card(d, r, sport_name, today, view="members"):
    """Figma 62 S1 row: clearance chip, payment chip, one line on what's missing."""
    import clubadmin, leaders
    st = list_status(d, r, "coaches" if view == "coaches" else ("admins" if view == "admins" else "members"))
    pending = (r["vr_status"] or "") == "pending"
    if pending:
        word, tone = "Pending", "interested"
    elif not st["ok"]:
        word, tone = "Not cleared", "notcleared"
    elif st["tone"] == "warn":
        word, tone = "Expiring", "expiring"
    else:
        word, tone = "Cleared", "cleared"
    paid = clubadmin.has_monthly_membership(d, r["id"], today)
    rest = (st.get("rest") or "").lstrip(" ·")
    note = "Insurance # sent — check it" if pending else (("Missing: " + rest[:-8]) if rest.endswith(" missing") else rest)
    tw = trial_window(r)
    if tw and tw["active"] and (r["usawp_status"] or "") != "verified":
        left = tw.get("days_left") or 0
        note = "Trial · %d day%s left" % (left, "" if left == 1 else "s")
    kind = "Coach" if (r["role"] or "") == "coach" else "Player"
    if kind == "Coach":
        try:
            slugs = clubadmin.coached_slugs(d, r["id"])
            names = [p["public_name"] or p["name"] for p in clubadmin.programs(d) if p["slug"] in slugs]
            if names: sport_name = ", ".join(names)
        except Exception:
            pass
    if view == "admins": kind = "Admin" if r["is_admin"] else "Board"
    elif view == "referees": kind = "Referee"
    name = ("%s %s" % (display_first(r), r["last"] or "")).strip()
    good = st["ok"] and not pending and paid and tone == "cleared" and view == "members"
    photo = (r["photo"] if "photo" in r.keys() else "") or ""
    return {"id": r["id"], "name": name, "photo": ("/avatar/%d?v=%s" % (r["id"], photo)) if photo else "",
            "sub": leaders.member_line(d, r["id"], "%s · %s" % (kind, sport_name)),
            "chips": [(word, tone), ("Paid" if paid else "Unpaid", "paid" if paid else "neutral")],
            "note": "" if good else note, "ok": st["ok"] and not pending, "paid": paid, "expiring": tone == "expiring", "good": good,
            "search": " ".join(x for x in (r["first"], r["preferred_first"], r["last"]) if x).casefold()}
def _participants_page(d, rows, q, filt, view="members"):
    import clubadmin
    clubadmin.ensure(d)
    today = today_pt().isoformat()
    progs = [p for p in clubadmin.programs(d) if p["active"]] or clubadmin.programs(d)
    sport_name = (progs[0]["public_name"] or progs[0]["name"]) if progs else "Water Polo"
    cards = [_participant_card(d, r, sport_name, today, view) for r in rows]
    n = {"all": len(cards), "ready": sum(1 for c in cards if c["ok"] and c["paid"]),
         "unpaid_only": sum(1 for c in cards if c["ok"] and not c["paid"]),
         "uncleared_only": sum(1 for c in cards if not c["ok"] and c["paid"]),
         "both": sum(1 for c in cards if not c["ok"] and not c["paid"]),
         "uncleared": sum(1 for c in cards if not c["ok"]), "unpaid": sum(1 for c in cards if not c["paid"]),
         "expiring": sum(1 for c in cards if c["expiring"])}
    keep = {"ready": lambda c: c["ok"] and c["paid"], "unpaid_only": lambda c: c["ok"] and not c["paid"],
            "uncleared_only": lambda c: not c["ok"] and c["paid"], "both": lambda c: not c["ok"] and not c["paid"],
            "uncleared": lambda c: not c["ok"], "unpaid": lambda c: not c["paid"], "expiring": lambda c: c["expiring"]}
    for c in cards: c["shown"] = keep[filt](c) if filt in keep else True
    titles = {"members": ("Participants", "Cleared to play, and paying."), "coaches": ("Coaches", "Cleared to coach, and paying."),
              "admins": ("Admins", "Who can open Manage."), "referees": ("Referees", "Cleared to ref, and paying."),
              "compliance": ("Compliance", "Expiring soon or past due.")}
    title, blurb = titles.get(view, titles["members"])
    base = "/members" if view == "members" else "/members?view=" + view
    return page(T["participants"], tab="admin", admin_back="/manage/area/people", cards=cards, n=n, filt=filt, q=q,
                view=view, title=title, blurb=blurb, base=base, sep="&" if "?" in base else "?")
@app.route("/members/<int:mid>/status")
@admin_required
def member_status_sheet(mid):
    """Figma 62 S3: what this person needs, fixed right here. Returned as the drawer's inside."""
    return _member_status_html(db(), mid)
@app.route("/members/<int:mid>/roles", methods=["POST"])
@login_required
def member_roles_save(mid):
    """Drawer · Roles: admin, coach (with the sports they coach), and leadership seats.
    Saves one change and returns the refreshed drawer, so coach-only requirements show right away."""
    if not is_club_admin(): abort(403)
    import clubadmin, leaders
    d = db(); clubadmin.ensure(d)
    m = d.execute("SELECT * FROM members WHERE id=? AND COALESCE(role,'')!='system'", (mid,)).fetchone()
    if not m: abort(404)
    act = request.form.get("action") or ""
    note = ""
    try:
        if act == "admin":
            if request.form.get("on") == "1":
                d.execute("UPDATE members SET is_admin=1 WHERE id=?", (mid,))
            elif m["is_admin"]:
                if is_last_admin(d, mid): note = "The last admin can't be removed."
                elif (m["email"] or "") in ADMIN_EMAILS: note = "This admin is set by the ADMIN_EMAIL setting."
                else: d.execute("UPDATE members SET is_admin=0 WHERE id=?", (mid,))
        elif act == "coach":
            d.execute("UPDATE members SET role=? WHERE id=?", ("coach" if request.form.get("on") == "1" else "athlete", mid))
        elif act == "coach_sport":
            prog = d.execute("SELECT id FROM programs WHERE slug=?", (request.form.get("slug") or "",)).fetchone()
            if prog:
                if request.form.get("on") == "1":
                    d.execute("INSERT OR IGNORE INTO program_coaches(program_id, member_id) VALUES(?,?)", (prog["id"], mid))
                else:
                    d.execute("DELETE FROM program_coaches WHERE program_id=? AND member_id=?", (prog["id"], mid))
        elif act == "lead_add":
            role_id = int(request.form.get("role_id") or 0)
            leaders.assign(d, role_id, mid)
        elif act == "lead_remove":
            leaders.clear(d, int(request.form.get("role_id") or 0), mid)
        else:
            abort(400)
        d.commit()
    except ValueError as exc:
        d.rollback(); note = str(exc)
    return _member_status_html(d, mid, note=note)
def _member_roles(d, m):
    """What the Roles section of the drawer shows."""
    import leaders
    sports = []
    try:
        progs = d.execute("SELECT id, slug, COALESCE(NULLIF(public_name,''), name) AS name FROM programs ORDER BY name").fetchall()
    except sqlite3.OperationalError:
        progs = []
    mine = {r[0] for r in d.execute("SELECT program_id FROM program_coaches WHERE member_id=?", (m["id"],))}
    for p in progs:
        sports.append({"slug": p["slug"], "name": p["name"], "on": p["id"] in mine})
    held = d.execute("""SELECT r.id, r.name, r.program_id, COALESCE(NULLIF(p.public_name,''), p.name) AS sport FROM leadership_members lm
        JOIN leadership_roles r ON r.id=lm.role_id LEFT JOIN programs p ON p.id=r.program_id
        WHERE lm.member_id=? ORDER BY (r.program_id IS NOT NULL), sport, r.sort""", (m["id"],)).fetchall()
    held_ids = {r["id"] for r in held}
    seats = [{"role_id": r["id"], "title": r["name"], "sub": ("%s leadership" % r["sport"]) if r["program_id"] else "Board"} for r in held]
    groups = []
    board = [r for r in d.execute("SELECT id, name FROM leadership_roles WHERE program_id IS NULL AND board=1 ORDER BY sort, id") if r["id"] not in held_ids]
    if board: groups.append({"label": "Board", "roles": board})
    for p in progs:
        rs = [r for r in d.execute("SELECT id, name FROM leadership_roles WHERE program_id=? ORDER BY sort, id", (p["id"],)) if r["id"] not in held_ids]
        if rs: groups.append({"label": p["name"], "roles": rs})
    holders = {}
    for r in d.execute("""SELECT lm.role_id, m.first, m.preferred_first, m.last FROM leadership_members lm JOIN members m ON m.id=lm.member_id"""):
        holders[r["role_id"]] = display_first(r)
    return {"is_admin": bool(m["is_admin"]), "is_coach": (m["role"] or "") == "coach", "sports": sports, "seats": seats, "groups": groups, "holders": holders}
def _member_status_html(d, mid, note=""):
    import clubadmin
    clubadmin.ensure(d)
    m = d.execute("SELECT m.*, (SELECT status FROM verify_requests WHERE member_id=m.id ORDER BY id DESC LIMIT 1) AS vr_status FROM members m WHERE id=? AND COALESCE(role,'')!='system'", (mid,)).fetchone()
    if not m: abort(404)
    today = today_pt().isoformat()
    rows = []
    until = (m["usawp_valid_until"] or "")[:10]
    wp_title = "USA Water Polo #" + (m["usawp_number"] or "").strip().lstrip("#")
    if (m["usawp_status"] or "") == "verified" and (not until or until >= today):
        rows.append({"title": wp_title, "sub": ("Current through %s" % fmt_long(until)) if until else "Verified", "chip": ("Done", "cleared")})
    else:
        sub = ("Expired %s" % fmt_long(until)) if until and until < today else ("#%s sent — not checked yet" % m["usawp_number"] if (m["usawp_number"] or "").strip() else "Missing — insurance not confirmed")
        rows.append({"title": wp_title, "sub": sub, "action": "Check", "attrs": "data-sl-open=slVerify"})
    w = flows2.waiver(d)
    if w and w["enabled"]:
        acc = flows2.accepted_waiver(d, mid)
        rows.append({"title": w["title"] or "Liability waiver", "sub": ("Signed v%s · %s" % (w["version"], fmt_d(acc["at"][:10]))) if acc else "Not signed yet — asked at their next Going",
                     "chip": ("Done", "cleared") if acc else ("Not signed", "notcleared")})
    for doc in clubdocs.pending(d, mid):
        rows.append({"title": doc["title"], "sub": "Not accepted yet — asked at their next Going", "chip": ("Not signed", "notcleared")})
    reqs, dates = _people_req_index(d)
    for rq in reqs:
        kind = _req_kind(rq)
        label = _req_label(rq, kind)
        if not _counts_on_list(kind, rq["applies_to"], "coaches" if (m["role"] or "") == "coach" else "members", m):
            if kind == "safesport": rows.append({"title": label, "sub": "Not needed for players", "chip": ("N/A", "neutral")})
            continue
        if not rq["expires"]: continue  # same rules as the row's chip (list_status)
        if _is_usawp_req(rq): continue  # that's the USA Water Polo # row above
        date = dates.get((mid, rq["id"]), "")
        if not date: rows.append({"title": label, "sub": "Missing", "action": "Add", "href": "/admin/member/%d" % mid})
        elif date < today: rows.append({"title": label, "sub": "Expired %s" % fmt_long(date), "action": "Update", "href": "/admin/member/%d" % mid})
        else: rows.append({"title": label, "sub": "Through %s" % fmt_long(date), "chip": ("Done", "cleared")})
    pay = []
    paid = clubadmin.has_monthly_membership(d, mid, today)
    plans = _people_sheets(d)["member_plans"]
    open_ended = d.execute("""SELECT p.name FROM access_entitlements e LEFT JOIN payment_plans p ON p.id=e.plan_id
        WHERE e.member_id=? AND e.status='active' AND COALESCE(e.paid_through,'')='' ORDER BY e.id DESC LIMIT 1""", (mid,)).fetchone()
    if paid and open_ended:
        pay.append({"title": "Paying member", "sub": "%s · no end date" % (open_ended["name"] or "Paid"), "action": "Turn off", "attrs": "data-sl-open=slPayOff"})
    elif paid:
        pay.append({"title": "Paying member", "sub": "Membership is current", "chip": ("Paid", "paid")})
    else:
        pay.append({"title": "Paying member", "sub": "Not paying · the board marks it", "action": "Mark paid" if plans else "", "attrs": "data-sl-open=slPaid"})
    name = ("%s %s" % (display_first(m), m["last"] or "")).strip()
    kind = "Coach" if (m["role"] or "") == "coach" else "Player"
    import leaders
    # Mark paid opens on the regular monthly membership (not a coaches pass).
    default_plan_id = next((p["id"] for p in plans if p["kind"] == "monthly" and "coach" not in (p["name"] or "").lower()), plans[0]["id"] if plans else None)
    return render_template_string(T["member_status"], m=m, name=name, sub=leaders.member_line(d, mid, kind), rows=rows, pay=pay, plans=plans, default_plan_id=default_plan_id,
                                  dm=dm_channel(me()["id"], mid) if me()["id"] != mid else "", today_iso=today,
                                  roles=_member_roles(d, m) if is_club_admin() else None, note=note)
def _people_sheets(d):
    """Data for the People ⋯ sheets: insurance, membership plans (monthly/annual only), board roles."""
    import clubadmin
    clubadmin.ensure(d)
    try:
        # Memberships the board marks by hand. Coaches passes aren't here: they follow the Coach switch.
        plans = d.execute("""SELECT id, name, kind FROM payment_plans WHERE active=1 AND kind IN ('monthly','annual')
            AND COALESCE(audience,'')!='coaches' AND COALESCE(archived,0)=0 ORDER BY kind DESC, name""").fetchall()
    except sqlite3.OperationalError:
        plans = []
    roles = d.execute("SELECT id, name, board FROM leadership_roles WHERE program_id IS NULL ORDER BY board DESC, sort, name").fetchall()
    board = {r[0] for r in d.execute("SELECT id FROM members WHERE COALESCE(board_member,0)=1")}
    return {"member_plans": plans, "board_roles": roles, "board_ids": board, "today_iso": today_pt().isoformat(),
            }
def csv_attachment(filename, header, rows):
    """UTF-8 with a BOM so Excel opens names and punctuation correctly."""
    buf = io.StringIO(); buf.write("\ufeff"); w = csv.writer(buf); w.writerow(header)
    for row in rows: w.writerow(["" if v is None else v for v in row])
    return Response(buf.getvalue().encode("utf-8"), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="%s"' % filename})
def utc_to_pt(raw, with_time=False):
    """SQLite CURRENT_TIMESTAMP is UTC. Return the Pacific date, or date and time."""
    if not raw: return ""
    s = str(raw).strip().replace(" ", "T")
    if len(s) <= 10: return s[:10]
    try: naive = dt.datetime.fromisoformat(s[:19])
    except ValueError: return s[:10]
    pt = naive.replace(tzinfo=dt.timezone.utc).astimezone(PT)
    if not with_time: return pt.date().isoformat()
    return "%04d-%02d-%02d %02d:%02d" % (pt.year, pt.month, pt.day, pt.hour, pt.minute)
def export_status(d, member, pending_ids):
    """Same words as the member card: pending, then trial, then cleared, otherwise not cleared."""
    if member["id"] in pending_ids: return "pending"
    tw = trial_window(member); cl = clearance(d, member)
    if cl["ok"] and tw and tw["active"] and (member["usawp_status"] or "") != "verified": return "trial"
    if cl["ok"]: return "cleared"
    return "not cleared"
def trial_dates(member):
    raw = member["trial_acknowledged_at"] if member and "trial_acknowledged_at" in member.keys() else None
    if not raw: return "", ""
    try: start = dt.date.fromisoformat(str(raw)[:10])
    except ValueError: return "", ""
    return start.isoformat(), (start + dt.timedelta(days=TRIAL_DAYS)).isoformat()
def requirement_expiries(d):
    """Latest SafeSport and background dates on file, keyed by member id."""
    out = {}
    for mid, name, keywords, exp in d.execute("SELECT x.member_id, q.name, q.keywords, x.expires_on FROM member_reqs x JOIN requirements q ON q.id=x.req_id"):
        if not exp: continue
        blob = ((name or "") + " " + (keywords or "")).lower()
        for key in ("safesport", "background"):
            if key in blob:
                prev = out.get((mid, key))
                if not prev or str(exp) > prev: out[(mid, key)] = str(exp)[:10]
    return out
def _gender_identity_text(m):
    keys = m.keys()
    gid = m["gender_identity"] if "gender_identity" in keys else ""
    if gid == "self":
        return (m["gender_self"] if "gender_self" in keys else "") or ""
    return dict(flows2.GENDER_IDENTITIES).get(gid or "", "")
MEMBERS_CSV_HEADER = ["Legal first", "Legal last", "Preferred first", "Email", "Phone", "Sex on sport membership", "Gender identity", "Role", "Admin", "USAWP #", "Status",
                      "Membership expires", "SafeSport expires", "Background screening expires", "Trial start", "Trial end",
                      "Verified date", "Joined date", "Total attendance", "Coach eligible", "Referee eligible", "Background screening"]
@app.route("/members.csv")
@admin_required
def members_csv():
    rows = member_sheet_rows(db())
    return csv_attachment("grunions-members-%s.csv" % today_pt().isoformat(), rows[0], rows[1:])
def export_default_range():
    today = today_pt(); return today - dt.timedelta(days=28), today + dt.timedelta(days=28)
def export_range():
    """Start and end from the query string. A backwards range is swapped. Missing dates use the default window."""
    if not request.args.get("start") and not request.args.get("end"): return export_default_range()
    start, end = parse_date(request.args.get("start")), parse_date(request.args.get("end"))
    if not start or not end: return None
    if end < start: start, end = end, start
    return start, end
PRACTICE_CSV_HEADER = ["Date", "Time", "Location", "Cancelled", "RSVP going", "Checked in", "Coaches", "Coach count", "Eligible coaches", "Cancel reason"]
ATTENDANCE_CSV_HEADER = ["Date", "Time", "Location", "Cancelled", "Name", "USAWP #", "RSVP", "Checked in", "Check-in time"]
PRACTICE_COACHES_HEADER = ["Date", "Time", "Location", "Coach name", "Coach email", "Coach eligible"]
SHEET_PRACTICES = "Practices"
SHEET_PRACTICE_COACHES = "Practice Coaches"
SHEET_MEMBERS = "Members"
SHEET_ATTENDANCE = "Attendance"
SHEET_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
SHEET_DEBOUNCE_SEC = 2.0
def practice_time(p):
    return "%s-%s" % (p["start"] or "", p["end"] or "")
def practice_export_bundle(d, practices):
    """RSVPs, check-ins, and assigned coaches for these practices. Coaches off the coaching list are left out."""
    ids = [p["id"] for p in practices]
    rsvps = {}
    if ids:
        marks = ",".join("?" * len(ids))
        for pid, mid, going in d.execute("SELECT practice_id, member_id, going FROM rsvps WHERE practice_id IN (%s)" % marks, ids):
            rsvps[(pid, mid)] = going
    dates = sorted({p["date"] for p in practices})
    checkins = {}
    if dates:
        qmarks = ",".join("?" * len(dates))
        for mid, day, at in d.execute("SELECT member_id, practice_date, at FROM checkins WHERE practice_date IN (%s)" % qmarks, dates):
            checkins[(mid, day)] = at
    return rsvps, checkins, practice_coach_rows(d, ids)
def practice_summary_row(d, p, rsvps, checkins, coaches):
    going_n = sum(1 for (pid, _), g in rsvps.items() if pid == p["id"] and g == 1)
    checked_n = sum(1 for (_, day) in checkins if day == p["date"])
    names = coach_labels(coaches)
    eligible_n = sum(1 for c in coaches if coach_eligibility(d, c)["eligible"])
    reason = (p["cancel_reason"] or "") if p["cancelled"] else ""
    return [p["date"], practice_time(p), p["location"] or "", "yes" if p["cancelled"] else "no", going_n, checked_n, ", ".join(names), len(names), eligible_n, reason]
def practice_coach_name(c):
    return ("%s %s" % (display_first(c), c["last"] or "")).strip()
def practice_coach_detail_rows(d, practices, assigned):
    rows = []
    for p in practices:
        coaches = sorted(assigned.get(p["id"], []), key=lambda r: (display_first(r).casefold(), (r["last"] or "").casefold(), r["id"]))
        for c in coaches:
            rows.append([p["date"], practice_time(p), p["location"] or "", practice_coach_name(c), c["email"] or "", coach_eligibility(d, c)["text"]])
    return rows
def attendance_rows(d, practices):
    """One row per member per practice: RSVP and check-in. Header is not included."""
    rsvps, checkins, _assigned = practice_export_bundle(d, practices)
    members = d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system' ORDER BY last, first, id").fetchall()
    rows = []
    for p in practices:
        when = practice_time(p); cancelled = "yes" if p["cancelled"] else "no"
        for m in members:
            going = rsvps.get((p["id"], m["id"]))
            rsvp = "going" if going == 1 else ("not going" if going == 0 else "")
            at = checkins.get((m["id"], p["date"]))
            rows.append([p["date"], when, p["location"] or "", cancelled, "%s %s" % (display_first(m), m["last"]),
                         m["usawp_number"] or "", rsvp, "yes" if (m["id"], p["date"]) in checkins else "no",
                         utc_to_pt(at, with_time=True) if at else ""])
    return rows
def member_sheet_rows(d):
    """Same columns as the members CSV, including the background screening line."""
    pending = {r[0] for r in d.execute("SELECT DISTINCT member_id FROM verify_requests WHERE status='pending'")}
    expiries = requirement_expiries(d)
    rows = [MEMBERS_CSV_HEADER]
    for m in d.execute("""SELECT m.*, (SELECT COUNT(*) FROM checkins WHERE member_id=m.id) AS visits FROM members m
            WHERE COALESCE(role,'')!='system' ORDER BY last, first, id"""):
        trial_start, trial_end = trial_dates(m)
        verified = str(m["usawp_verified_at"] or "")[:10]
        rows.append([m["first"], m["last"], m["preferred_first"] or "", m["email"], (m["phone"] or "").strip(),
                     membership_sex_label(m["legal_gender"] if "legal_gender" in m.keys() else ""),
                     _gender_identity_text(m), role_label(m), "yes" if m["is_admin"] else "no", m["usawp_number"] or "", export_status(d, m, pending),
                     m["usawp_valid_until"] or "", expiries.get((m["id"], "safesport"), ""), expiries.get((m["id"], "background"), ""),
                     trial_start, trial_end, verified, utc_to_pt(m["created"]), m["visits"], coach_eligibility(d, m)["text"],
                     referee_eligibility(d, m)["text"], (background_view(d, m) or {}).get("text", "")])
    return rows
def practice_sheet_tabs(d, practices=None):
    """Members, Practices, Attendance, and Practice Coaches."""
    if practices is None:
        practices = d.execute("SELECT * FROM practices ORDER BY date, start, id").fetchall()
        practices = sorted(practices, key=lambda p: (effective_sort_date(p), p["start"] or "", p["id"]))
    rsvps, checkins, assigned = practice_export_bundle(d, practices)
    summary = [PRACTICE_CSV_HEADER]
    for p in practices: summary.append(practice_summary_row(d, p, rsvps, checkins, assigned.get(p["id"], [])))
    detail = [PRACTICE_COACHES_HEADER] + practice_coach_detail_rows(d, practices, assigned)
    return {SHEET_MEMBERS: member_sheet_rows(d), SHEET_PRACTICES: summary,
            SHEET_ATTENDANCE: [ATTENDANCE_CSV_HEADER] + attendance_rows(d, practices),
            SHEET_PRACTICE_COACHES: detail}
def sheet_id():
    return (os.environ.get("GOOGLE_SHEET_ID") or "").strip()
def service_account_info():
    """GOOGLE_SA_JSON is the full service-account JSON. Missing or unreadable JSON disables the sheet."""
    raw = (os.environ.get("GOOGLE_SA_JSON") or "").strip()
    if not raw.startswith("{"): return None
    try: info = json.loads(raw)
    except ValueError:
        app.logger.warning("GOOGLE_SA_JSON is not valid JSON")
        return None
    if not info.get("client_email") or not info.get("private_key"): return None
    return info
def sheet_configured():
    return bool(sheet_id() and service_account_info())
def open_spreadsheet():
    info = service_account_info()
    creds = Credentials.from_service_account_info(info, scopes=SHEET_SCOPES)
    return gspread.authorize(creds).open_by_key(sheet_id())
def push_sheet_tabs(tabs):
    """Replace Members, Practices, Attendance, and Practice Coaches. False when the sheet is not configured."""
    if not sheet_configured() or not tabs: return False
    sh = open_spreadsheet()
    for title, rows in tabs.items():
        try: ws = sh.worksheet(title)
        except gspread.WorksheetNotFound:
            cols = max((len(r) for r in rows), default=1)
            ws = sh.add_worksheet(title=title, rows=max(len(rows), 1), cols=max(cols, 1))
        ws.clear()
        if rows: ws.update(rows, range_name="A1", value_input_option="RAW")
    return True
def _sheet_conn():
    """Use the request connection when a page is saving. A background sync opens its own."""
    try:
        if "db" in g: return g.db, False
    except RuntimeError:
        pass
    d = sqlite3.connect(DB, timeout=5); d.row_factory = sqlite3.Row
    return d, True
def save_sheet_status(ok, detail):
    d, owned = _sheet_conn()
    try:
        d.execute("""INSERT INTO sheet_sync(id, at, ok, detail) VALUES(1,?,?,?)
            ON CONFLICT(id) DO UPDATE SET at=excluded.at, ok=excluded.ok, detail=excluded.detail""",
            (stamp_pt("minutes"), 1 if ok else 0, (detail or "")[:300]))
        d.commit()
    finally:
        if owned: d.close()
def sheet_status():
    """Last sync for the admin page. None when the sheet is not configured."""
    if not sheet_configured(): return None
    d = db()
    row = d.execute("SELECT at, ok, detail FROM sheet_sync WHERE id=1").fetchone()
    if not row: return {"at": "", "ok": None, "label": "Not synced yet", "detail": ""}
    return {"at": row["at"] or "", "ok": row["ok"], "label": "Synced" if row["ok"] else "Failed", "detail": row["detail"] or ""}
def run_sheet_sync():
    """Full rewrite of the sheet. Logs errors and never raises."""
    try:
        d, owned = _sheet_conn()
        try: tabs = practice_sheet_tabs(d)
        finally:
            if owned: d.close()
        ok = push_sheet_tabs(tabs)
        if ok: save_sheet_status(True, "Synced")
        elif sheet_configured(): save_sheet_status(False, "Google Sheet did not update")
    except Exception as e:
        app.logger.exception("Google Sheet sync failed")
        try: save_sheet_status(False, str(e).split("\n")[0][:160])
        except Exception: app.logger.exception("could not store Google Sheet status")
_sheet_lock = threading.Lock()
_sheet_timer = None
def schedule_sheet_sync():
    """Debounce a full sync onto a background thread. Inline mode runs it before returning."""
    global _sheet_timer
    try:
        if os.environ.get("GRUNIONS_SHEET_SYNC") == "inline":
            run_sheet_sync(); return
        if not sheet_configured(): return
        with _sheet_lock:
            if _sheet_timer is not None: _sheet_timer.cancel()
            _sheet_timer = threading.Timer(SHEET_DEBOUNCE_SEC, run_sheet_sync)
            _sheet_timer.daemon = True
            _sheet_timer.start()
    except Exception:
        app.logger.exception("could not schedule Google Sheet sync")
def sync_practice_sheets(d=None):
    """Queue a sheet rewrite. A failure is logged and does not affect the request."""
    schedule_sheet_sync()
def run_daily_sheet_sync():
    if not sheet_configured(): return
    d = open_db()
    try:
        if not claim_job(d, "sheet_daily", 20 * 3600): return
    except Exception:
        app.logger.exception("Google Sheet daily lock failed")
        return
    finally:
        d.close()
    run_sheet_sync()
def render_transfer(stats=None):
    start, end = export_default_range()
    year0 = today_pt().replace(month=1, day=1).isoformat()
    last = flows2.pref(db(), "last_export") if hasattr(flows2, "pref") else ""
    return page(T["transfer"], tab="admin", start=start.isoformat(), end=end.isoformat(), year0=year0, today_iso=today_pt().isoformat(),
                sheet_on=sheet_configured(), sheet_status=sheet_status(), stats=stats, last_export=last or "")
def take_import():
    """Read an uploaded Sport:80 file. None when nothing was saved."""
    f = request.files.get("file")
    if not f or not f.filename:
        flash("Choose a file.")
        return None
    stats = import_roster(f.filename, f.read())
    if stats is None: flash("Couldn't find name/email and status columns in that file.")
    return stats
@app.route("/transfer", methods=["GET", "POST"])
@admin_required
def transfer_page():
    if request.method == "GET": return redirect(url_for("tools_transfer"), 301)
    return render_transfer(take_import())
@app.route("/manage/tools/transfer", methods=["GET", "POST"])
@admin_required
def tools_transfer():
    """Tools › Data transfer (Figma 61 · M4.3). Imports never delete; exports are read-only."""
    return render_transfer(take_import() if request.method == "POST" else None)
@app.route("/export")
@admin_required
def export_page():
    return redirect("/manage/tools/transfer", 301)
@app.route("/export/sheet", methods=["POST"])
@admin_required
def export_sheet_now():
    if not sheet_configured(): abort(404)
    run_sheet_sync()
    st = sheet_status()
    if st and st.get("ok"): flash("Google Sheet synced.", "toast")
    else: flash("Google Sheet sync failed. The error was logged.", "toast")
    return redirect("/manage/tools/transfer")
@app.route("/export/practices.csv")
@admin_required
def practices_csv():
    bounds = export_range()
    if not bounds:
        flash("Choose a start and end date."); return redirect("/manage/tools/transfer")
    start, end = bounds
    d = db()
    practices = d.execute("SELECT * FROM practices WHERE date>=? AND date<=? ORDER BY date, start, id", (start.isoformat(), end.isoformat())).fetchall()
    rsvps, checkins, assigned = practice_export_bundle(d, practices)
    span = "%s-to-%s" % (start.isoformat(), end.isoformat())
    if request.args.get("detail") in ("1", "true", "yes"):
        return csv_attachment("grunions-attendance-%s.csv" % span, ATTENDANCE_CSV_HEADER, attendance_rows(d, practices))
    rows = [practice_summary_row(d, p, rsvps, checkins, assigned.get(p["id"], [])) for p in practices]
    return csv_attachment("grunions-practices-%s.csv" % span, PRACTICE_CSV_HEADER, rows)

PAYMENTS_CSV_HEADER = ["Date", "Member", "Email", "Plan", "Amount", "Status", "Note", "Recorded by"]
def payment_csv_rows(d):
    """Payments recorded in the app (manual / external links). Read-only."""
    try:
        rows = d.execute("""SELECT r.at, m.first, m.preferred_first, m.last, m.email, p.name AS plan, r.amount_cents, r.status, r.note, r.actor
            FROM payment_records r LEFT JOIN members m ON m.id=r.member_id LEFT JOIN payment_plans p ON p.id=r.plan_id ORDER BY r.at, r.id""").fetchall()
    except sqlite3.OperationalError:
        return []
    out = []
    for r in rows:
        amount = "" if r["amount_cents"] is None else "%.2f" % (r["amount_cents"] / 100.0)
        out.append([str(r["at"] or "")[:16], ("%s %s" % (r["preferred_first"] or r["first"] or "", r["last"] or "")).strip(),
                    r["email"] or "", r["plan"] or "", amount, r["status"] or "", r["note"] or "", r["actor"] or ""])
    return out
@app.route("/export/payments.csv")
@admin_required
def payments_csv():
    return csv_attachment("grunions-payments-%s.csv" % today_pt().isoformat(), PAYMENTS_CSV_HEADER, payment_csv_rows(db()))
def _csv_bytes(header, rows):
    buf = io.StringIO(); buf.write("\ufeff"); w = csv.writer(buf); w.writerow(header)
    for row in rows: w.writerow(["" if v is None else v for v in row])
    return buf.getvalue().encode("utf-8")
@app.route("/export/all.zip")
@admin_required
def export_all_zip():
    """Tools › Data transfer › Export everything: members & clearance, practices, attendance, payments. Read-only."""
    import zipfile
    d = db()
    practices = d.execute("SELECT * FROM practices ORDER BY date, start, id").fetchall()
    rsvps, checkins, assigned = practice_export_bundle(d, practices)
    members = member_sheet_rows(d)
    files = {"members.csv": _csv_bytes(members[0], members[1:]),
             "practices.csv": _csv_bytes(PRACTICE_CSV_HEADER, [practice_summary_row(d, p, rsvps, checkins, assigned.get(p["id"], [])) for p in practices]),
             "attendance.csv": _csv_bytes(ATTENDANCE_CSV_HEADER, attendance_rows(d, practices)),
             "payments.csv": _csv_bytes(PAYMENTS_CSV_HEADER, payment_csv_rows(d))}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items(): z.writestr(name, data)
    set_club_pref = getattr(flows2, "set_pref", None)
    if set_club_pref: set_club_pref(d, "last_export", "%s · %s" % (fmt_d(today_pt().isoformat()), display_first(me()))); d.commit()
    resp = Response(buf.getvalue(), mimetype="application/zip")
    resp.headers["Content-Disposition"] = 'attachment; filename="grunions-export-%s.zip"' % today_pt().isoformat()
    return resp
# ---- USAWP (Sport:80 Smart List export) import ----
ALIASES = {  # normalized header -> field. Sport:80 Smart List columns vary by chosen columns, so match loosely.
    "preferred": ["preferredfirstname", "preferredname", "nickname", "knownas"],
    "first": ["firstname", "forename", "givenname", "legalfirstname"],
    "last": ["lastname", "surname", "familyname", "legallastname"],
    "name": ["name", "fullname", "membername", "profilename"],
    "email": ["email", "emailaddress", "primaryemail", "profileemail"],
    "status": ["status", "membershipstatus", "individualmembershipstatus", "addonstatus"],
    "number": ["idnumber", "usawpnumber", "membernumber", "membershipnumber", "membershipid", "memberid", "usawpid", "individualmembershipmembernumber"],
    "contact": ["contactid", "sportcontactid", "profileid"],
    "valid": ["validuntil", "membershipexpirydate", "membershipexpirationdate", "membershipvaliduntil", "expiry", "validthrough", "expirydate", "expirationdate", "expires", "enddate", "individualmembershipvaliduntil", "individualmembershipexpirydate"],
    "mtype": ["membertype", "membershiptype", "individualmembershiptype", "membershiptypename"],
}
EXCLUDE_KW = [k for r in DEFAULT_REQS for k in r[2].split(",")]
def map_headers(headers):
    m = {}
    for i, h in enumerate(headers):
        n = norm(h)
        if any(k in n for k in EXCLUDE_KW): continue  # e.g. "Background Screening Expiration Date" is not membership expiry
        for field, al in ALIASES.items():
            if field == "first" and "preferred" in n: continue  # "Preferred First Name" is not the legal first name
            if field not in m and (n in al or any(n.endswith(a) for a in al if len(a) > 5)): m[field] = i
    return m
def parse_date(v):
    if isinstance(v, (dt.date, dt.datetime)): return v.date() if isinstance(v, dt.datetime) else v
    v = (str(v or "")).strip()[:10]
    for f in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%m/%d/%y"):
        try: return dt.datetime.strptime(v, f).date()
        except ValueError: pass
def classify(raw, valid):
    s = norm(raw)
    if valid and valid < today_pt(): return "expired"
    if s in ("current", "active", "valid", "approved", "paid"): return "verified"
    if s in ("expired", "lapsed", "cancelled", "canceled", "inactive", "suspended", "revoked"): return "expired"
    if s in ("pendingapproval", "actionrequired", "pending"): return "pending"
    return "unknown"
def read_rows(fname, data):
    if fname.lower().endswith((".xlsx", ".xlsm")):
        import openpyxl
        ws = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True).active
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
    else:
        rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig", errors="replace"))))
    # header row = first row containing a name-ish column (skips title rows in exports)
    for i, r in enumerate(rows[:10]):
        hm = map_headers([str(c or "") for c in r])
        if ("email" in hm or "name" in hm or "last" in hm) and ("status" in hm or "number" in hm or "valid" in hm): return hm, rows[i + 1:], [str(c or "") for c in r]
    return None, rows, []
def import_roster(fname, data):
    hm, rows, hdr = read_rows(fname, data)
    if not hm: return None
    d = db()
    global EXCLUDE_KW; EXCLUDE_KW = req_keywords(d)
    reqcols = {}  # req_id -> {"exp": col, "done": col, "status": col}
    for q in d.execute("SELECT * FROM requirements WHERE active=1"):
        for i, h in enumerate(hdr):
            n = norm(h)
            if not any(k and k in n for k in (q["keywords"] or "").split(",")): continue
            kind = "exp" if any(x in n for x in ("expir", "validthrough", "validuntil", "validto", "enddate")) else "done" if any(x in n for x in ("complet", "date", "signed")) else "status" if "status" in n else None
            if kind: reqcols.setdefault(q["id"], {}).setdefault(kind, i)
    now = stamp_pt("minutes")
    members = d.execute("SELECT id, first, last, email FROM members").fetchall()
    by_email = {m["email"]: m["id"] for m in members}
    by_name = {}
    for m in members: by_name.setdefault(norm(m["first"]) + "|" + norm(m["last"]), []).append(m["id"])
    stats = {"rows": 0, "matched": 0, "unmatched": []}; best = {}
    cell = lambda r, k: (r[hm[k]] if k in hm and hm[k] < len(r) else None)
    for r in rows:
        if not any(r): continue
        stats["rows"] += 1
        first, last = str(cell(r, "first") or "").strip(), str(cell(r, "last") or "").strip()
        if not (first and last) and cell(r, "name"):
            parts = str(cell(r, "name")).strip().split()
            first, last = parts[0], parts[-1] if len(parts) > 1 else ""
        email = str(cell(r, "email") or "").strip().lower()
        raw = str(cell(r, "status") or "").strip(); valid = parse_date(cell(r, "valid"))
        mtype = str(cell(r, "mtype") or "").strip() if "mtype" in hm else ""
        mid = by_email.get(email) if email else None
        if not mid:
            ids = by_name.get(norm(first) + "|" + norm(last), [])
            mid = ids[0] if len(ids) == 1 else None
        if not mid: stats["unmatched"].append(f"{first} {last} <{email}> {raw}"); continue
        for rid, cols in reqcols.items():
            g_ = lambda k: r[cols[k]] if k in cols and cols[k] < len(r) else None
            exp, done, sraw = parse_date(g_("exp")), parse_date(g_("done")), norm(str(g_("status") or ""))
            if not done and sraw in ("current", "complete", "completed", "valid", "passed", "approved", "yes", "signed"): done = today_pt()
            if exp or done:
                d.execute("""INSERT INTO member_reqs VALUES(?,?,?,?,'Sport:80 import','import',?) ON CONFLICT(member_id,req_id) DO UPDATE SET
                  completed_on=COALESCE(excluded.completed_on,completed_on), expires_on=COALESCE(excluded.expires_on,expires_on), source=excluded.source, at=excluded.at""",
                  (mid, rid, done.isoformat() if done else None, exp.isoformat() if exp else None, now))
                stats["req_updates"] = stats.get("req_updates", 0) + 1
        if cell(r, "contact"): d.execute("UPDATE members SET sport80_contact_id=? WHERE id=?", (str(cell(r, "contact")).strip(), mid))
        if "preferred" in hm and clean_preferred(cell(r, "preferred")): d.execute("UPDATE members SET preferred_first=? WHERE id=?", (clean_preferred(cell(r, "preferred")), mid))
        st = classify(raw, valid)
        if st == "unknown" and not raw and valid and valid >= today_pt(): st = "verified"  # no status column: future expiry = current
        rank = {"verified": 3, "pending": 2, "expired": 1, "unknown": 0}[st]
        if mid not in best or rank > best[mid][0]:  # keep best status if someone appears twice
            best[mid] = (rank, st, raw, str(cell(r, "number") or ""), valid.isoformat() if valid else None, mtype)
    for mid, (_, st, raw, num, valid, mtype) in best.items():
        d.execute("UPDATE members SET usawp_status=?,usawp_raw=?,usawp_number=?,usawp_valid_until=COALESCE(?,usawp_valid_until),usawp_updated=? WHERE id=?", (st, raw, num, valid, now, mid))
        if st == "verified": d.execute("UPDATE members SET usawp_verified_by='Sport:80 import', usawp_verified_at=? WHERE id=?", (now, mid))
        if mtype: apply_membership_type(d, mid, mtype, True)
    expire_sweep(d)
    d.commit(); stats["matched"] = len(best)
    sync_practice_sheets(d)
    return stats

@app.route("/import", methods=["GET", "POST"])
@admin_required
def import_page():
    if request.method == "POST": return render_transfer(take_import())
    return redirect("/manage/tools/transfer", 301)

# ---------- notifications (web push + email) ----------
import base64, threading
NOTIFY_PUSH = (
    ("team_chat", "Team chat messages", "all"),
    ("coaches_chat", "Coaches chat", "staff"),
    ("practice_reminder", "Practice reminder (~3 hours before)", "all"),
    ("verification_result", "Verification result", "all"),
    ("practice_cancelled", "Practice cancelled", "all"),
    ("ride", "Rides: requests, pickups, and changes", "all"),
    ("lineup", "Lineup: new events, and changes to ones you're in", "all"),
    ("leave_by", "Leave-by: 3 hours out, and when traffic moves it 5+ min", "all"),
    ("expiry", "Trial, membership, SafeSport, and background screening expiring or expired", "all"),
    ("verify_request", "New verification requests", "admin"),
)
VAPID = None
VAPID_PUBLIC = ""
VAPID_PATH = os.path.join(DATA_DIR, "vapid_private.pem")
_vapid_lock = threading.Lock()
_scheduler = None

def public_b64(v):
    from cryptography.hazmat.primitives import serialization
    raw = v.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")
def vapid_from_private(raw):
    from py_vapid import Vapid
    s = (raw or "").strip()
    if "\\n" in s: s = s.replace("\\n", "\n")
    if "BEGIN" in s: return Vapid.from_pem(s.encode())
    return Vapid.from_string(s)
def ensure_vapid():
    """Use VAPID_PUBLIC_KEY / VAPID_PRIVATE_KEY when set. Otherwise generate once and keep the key under DATA_DIR."""
    global VAPID, VAPID_PUBLIC
    if VAPID is not None: return
    with _vapid_lock:
        if VAPID is not None: return
        from py_vapid import Vapid
        env = os.environ.get("VAPID_PRIVATE_KEY")
        if env: v = vapid_from_private(env)
        elif os.path.isfile(VAPID_PATH): v = Vapid.from_file(VAPID_PATH)
        else:
            v = Vapid(); v.generate_keys()
        os.makedirs(DATA_DIR, exist_ok=True)
        v.save_key(VAPID_PATH)
        try: os.chmod(VAPID_PATH, 0o600)
        except OSError: pass
        pub = public_b64(v)
        open(os.path.join(DATA_DIR, "vapid_public.txt"), "w").write(pub)
        given = (os.environ.get("VAPID_PUBLIC_KEY") or "").strip().rstrip("=")
        if given and given != pub: app.logger.warning("VAPID_PUBLIC_KEY does not match the private key; using the public key derived from the private key")
        VAPID, VAPID_PUBLIC = v, pub
def vapid_public_key():
    ensure_vapid(); return VAPID_PUBLIC
def vapid_subject():
    src = "%s %s" % (SMTP.get("MAIL_FROM") or "", ADMIN_EMAIL or "")
    m = re.search(r"[\w.+-]+@[\w.-]+", src)
    return "mailto:" + (m.group(0) if m else "grunions@localhost")
app.jinja_env.globals.update(vapid_public_key=vapid_public_key)
def notify_prefs(m):
    raw = None
    try:
        if m and "notify_prefs" in m.keys() and m["notify_prefs"]: raw = json.loads(m["notify_prefs"])
    except (TypeError, ValueError, AttributeError): raw = None
    return raw if isinstance(raw, dict) else {}
def wants_push(m, kind):
    prefs = notify_prefs(m)
    return True if kind not in prefs else bool(prefs[kind])
def wants_email_reminders(m):
    try:
        if m and "email_reminders" in m.keys() and m["email_reminders"] is not None: return int(m["email_reminders"]) != 0
    except (TypeError, ValueError, AttributeError): pass
    return True
def notify_types_for(m):
    out = []
    staff = is_active_coach(m); admin = bool(m and m["is_admin"])
    for key, label, who in NOTIFY_PUSH:
        if who == "staff" and not staff: continue
        if who == "admin" and not admin: continue
        out.append((key, label))
    return out
def app_base():
    if PUBLIC_URL: return PUBLIC_URL.rstrip("/")
    try:
        if request: return request.host_url.rstrip("/")
    except RuntimeError: pass
    return "http://localhost:%s" % os.environ.get("PORT", "5055")
app.jinja_env.globals.update(app_base=app_base)
def open_db():
    d = sqlite3.connect(DB, timeout=30); d.row_factory = sqlite3.Row
    d.executescript(SCHEMA); migrate_members(d); migrate_messages(d); migrate_notices(d); migrate_practices(d); migrate_lineup(d); migrate_series(d)
    seed_chat_reads(d); d.commit(); return d
def claim_notice(d, member_id, kind):
    cur = d.execute("INSERT OR IGNORE INTO sent_notices(member_id, kind, sent_at, delivered, attempts) VALUES(?,?,?,1,0)", (member_id, kind, dt.datetime.now().isoformat(timespec="seconds")))
    d.commit(); return cur.rowcount == 1
def release_notice(d, member_id, kind):
    d.execute("DELETE FROM sent_notices WHERE member_id=? AND kind=?", (member_id, kind)); d.commit()
_NOTICE_BACKOFF_MIN = (30, 120, 480, 1440)
_NOTICE_MAX_ATTEMPTS = 5
def notice_due(d, member_id, kind):
    """True when this notice should be sent now. A delivered row is never sent again.
    The row is reserved for the first backoff window so a second caller does not send a duplicate."""
    now = dt.datetime.now()
    now_s = now.isoformat(timespec="seconds")
    hold = (now + dt.timedelta(minutes=_NOTICE_BACKOFF_MIN[0])).isoformat(timespec="seconds")
    d.execute("INSERT OR IGNORE INTO sent_notices(member_id, kind, sent_at, delivered, attempts, next_at) VALUES(?,?,?,0,0,?)",
              (member_id, kind, now_s, now_s))
    cur = d.execute("""UPDATE sent_notices SET next_at=?
        WHERE member_id=? AND kind=? AND COALESCE(delivered,0)=0 AND COALESCE(attempts,0)<?
          AND (next_at IS NULL OR next_at<=?)""",
                    (hold, member_id, kind, _NOTICE_MAX_ATTEMPTS, now_s))
    d.commit()
    return cur.rowcount == 1
def notice_sent(d, member_id, kind):
    d.execute("UPDATE sent_notices SET delivered=1, sent_at=? WHERE member_id=? AND kind=?", (dt.datetime.now().isoformat(timespec="seconds"), member_id, kind))
    d.commit()
def notice_failed(d, member_id, kind):
    """Record a failed try and wait longer before the next one. The row stays, so a later success is not duplicated."""
    now = dt.datetime.now()
    row = d.execute("SELECT attempts FROM sent_notices WHERE member_id=? AND kind=?", (member_id, kind)).fetchone()
    attempts = ((row["attempts"] if row else 0) or 0) + 1
    wait = _NOTICE_BACKOFF_MIN[min(attempts - 1, len(_NOTICE_BACKOFF_MIN) - 1)]
    nxt = (now + dt.timedelta(minutes=wait)).isoformat(timespec="seconds")
    d.execute("UPDATE sent_notices SET attempts=?, next_at=?, sent_at=?, delivered=0 WHERE member_id=? AND kind=?",
              (attempts, nxt, now.isoformat(timespec="seconds"), member_id, kind))
    d.commit()
    if attempts >= _NOTICE_MAX_ATTEMPTS:
        app.logger.error("expiry notice stopped after %s attempts for member %s", attempts, member_id)
def claim_job(d, name, ttl):
    now = dt.datetime.now()
    try: d.execute("BEGIN IMMEDIATE")
    except sqlite3.OperationalError: return False
    row = d.execute("SELECT locked_at FROM job_locks WHERE name=?", (name,)).fetchone()
    if row:
        try: locked = dt.datetime.fromisoformat(row["locked_at"])
        except ValueError: locked = now - dt.timedelta(days=1)
        if (now - locked).total_seconds() < ttl:
            d.rollback(); return False
        d.execute("UPDATE job_locks SET locked_at=? WHERE name=?", (now.isoformat(timespec="seconds"), name))
    else:
        d.execute("INSERT INTO job_locks(name, locked_at) VALUES(?,?)", (name, now.isoformat(timespec="seconds")))
    d.commit(); return True
def send_push(sub, payload):
    ensure_vapid()
    from pywebpush import webpush
    webpush(subscription_info={"endpoint": sub["endpoint"], "keys": {"p256dh": sub["p256dh"], "auth": sub["auth"]}},
            data=json.dumps(payload), vapid_private_key=VAPID, vapid_claims={"sub": vapid_subject()}, ttl=12 * 60 * 60, timeout=10)
def push_member(d, member, kind, title, body, url, image=""):
    """Push to every subscription for this member. member is a row or an id. Returns how many landed."""
    if isinstance(member, int):
        member = d.execute("SELECT * FROM members WHERE id=?", (member,)).fetchone()
    if not member or not wants_push(member, kind): return 0
    from pywebpush import WebPushException
    try: badge = compute_unread(d, member)["total"]
    except Exception as e:
        app.logger.warning("unread badge failed: %s", e); badge = 0
    payload = {"title": title, "body": body, "url": url, "badge": badge}
    if image: payload["image"] = image
    n = 0
    for s in d.execute("SELECT * FROM push_subscriptions WHERE member_id=?", (member["id"],)):
        try:
            send_push(s, payload); n += 1
        except WebPushException as e:
            if getattr(e, "status_code", None) in (404, 410):
                d.execute("DELETE FROM push_subscriptions WHERE id=?", (s["id"],)); d.commit()
            else: app.logger.warning("push to member %s failed: %s", member["id"], e)
        except Exception as e:
            app.logger.warning("push to member %s failed: %s", member["id"], e)
    return n
def group_member_ids(d, ch):
    """A group's people: the creator and everyone picked (both are in its slug, g<creator>-<id>-<id>),
    plus anyone who has posted in it, minus anyone who left."""
    slug = ch.split(":", 1)[1] if ":" in ch else ch
    ids = set(int(x) for x in re.findall(r"\d+", slug))
    ids |= {r[0] for r in d.execute("SELECT DISTINCT member_id FROM messages WHERE channel=?", (ch,))}
    try:
        ids -= {r[0] for r in d.execute("SELECT member_id FROM chat_hidden WHERE channel=? AND reason='leave'", (ch,))}
    except Exception:
        pass
    return ids
def chat_push_recipients(d, channel, sender_id):
    """Who gets a push for a new message: only people who can read that chat. Never the whole club
    unless it is #everyone (team) or an official club channel."""
    ch = channel or "team"
    base = "SELECT * FROM members WHERE COALESCE(role,'')!='system' AND id!=?"
    if ch == "team" or ch.startswith("ch:"):
        return d.execute(base, (sender_id,)).fetchall()
    if ch == "coaches" or ch.startswith("coach:"):
        slug = legacy_coach_slug(d) if ch == "coaches" else ch.split(":", 1)[1]
        return [m for m in coach_room_members(d, slug) if m["id"] != sender_id]
    if ch.startswith("dm:"):
        try: ids = [int(x) for x in ch.split(":")[1:3]]
        except ValueError: return []
        return d.execute(base + " AND id IN (?,?)", (sender_id, ids[0], ids[1])).fetchall()
    if ch.startswith("grp:"):
        ids = group_member_ids(d, ch)
        return [m for m in d.execute(base, (sender_id,)) if m["id"] in ids]
    if ch.startswith("practice:"):
        try: pid = int(ch.split(":", 1)[1])
        except ValueError: return []
        return d.execute(base + """ AND (id IN (SELECT member_id FROM rsvps WHERE practice_id=? AND going=1)
            OR id IN (SELECT member_id FROM chat_follows WHERE practice_id=?)
            OR id IN (SELECT member_id FROM practice_coaches WHERE practice_id=?))""", (sender_id, pid, pid, pid)).fetchall()
    if ch == "board":
        return [m for m in d.execute(base, (sender_id,)) if is_board_member(m)]
    if ch.startswith("req:"):
        try: row = d.execute("SELECT * FROM club_requests WHERE id=?", (int(ch.split(":", 1)[1]),)).fetchone()
        except ValueError: row = None
        if row and row["status"] == "resolved" and row["member_id"] == sender_id:
            return []  # a reply after it's resolved shows as unread in Requests, without a push
        return [m for m in d.execute(base, (sender_id,)) if row and _request_visible(row, m)] if row else []
    return []  # coach:<sport>, ask:… and anything new: no push until its audience is defined
def notify_chat(d, channel, sender, body, has_image, url=None):
    ch = channel or "team"
    kind = "coaches_chat" if (ch == "coaches" or ch.startswith("coach:")) else "team_chat"
    text = (body or "").strip()
    if not text and has_image: text = "Sent a photo"
    if not text: return
    text = text[:140]
    who = "%s %s." % (display_first(sender), (sender["last"] or "")[:1])
    if ch.startswith("dm:"):
        title, line = who, text
    elif ch == "team":
        title, line = "#everyone", "%s: %s" % (who, text)
    else:
        try: title = _plain_chat_title(_thread_title(d, sender, ch)) or "Chat"
        except Exception: title = "Chat"
        line = "%s: %s" % (who, text)
    url = url or ("/chat?c=" + ch)
    try: left = {r[0] for r in d.execute("SELECT member_id FROM chat_hidden WHERE channel=? AND reason='leave'", (ch,))}
    except Exception: left = set()
    watching = chat_viewers(d, ch)  # already looking at this chat: no notification
    for m in chat_push_recipients(d, ch, sender["id"]):
        if m["id"] in left or m["id"] in watching or chat_muted(d, m["id"], ch): continue
        push_member(d, m, kind, title, line, url)

# ---------- weather tracking (Manage › Tools › Weather tracking) ----------
WEATHER_EMAIL = "weather@regulars.local"
WEATHER_LOOKAHEAD_H = 24
def weather_tracking_on(d):
    import clubadmin
    clubadmin.ensure(d)
    return clubadmin._meta(d, "weather_tracking") == "1"
def regulars_member_id(d):
    """The sender of automatic requests: shows as 'Regulars', never a person, never notified."""
    r = d.execute("SELECT id FROM members WHERE email=?", (WEATHER_EMAIL,)).fetchone()
    if r: return r["id"]
    return d.execute("INSERT INTO members(first,last,email,phone,role) VALUES('Regulars','',?,'','system')", (WEATHER_EMAIL,)).lastrowid
def ensure_weather_flags(d):
    d.execute("""CREATE TABLE IF NOT EXISTS weather_flags(practice_id INTEGER NOT NULL, hazard TEXT NOT NULL, request_id INTEGER,
        at TEXT, label TEXT, detail TEXT, PRIMARY KEY(practice_id, hazard))""")
def _practice_window(p):
    start = dt.datetime.strptime("%s %s" % (p["date"], p["start"] or "19:00"), "%Y-%m-%d %H:%M").replace(tzinfo=PT)
    try: end = dt.datetime.strptime("%s %s" % (p["date"], p["end"] or "20:30"), "%Y-%m-%d %H:%M").replace(tzinfo=PT)
    except ValueError: end = start + dt.timedelta(minutes=90)
    if end <= start: end = start + dt.timedelta(minutes=90)
    return start, end
def _practice_sport_slug(d, p):
    name = (p["sport"] or "").split(",")[0].strip().lower() if "sport" in p.keys() else ""
    if not name: return ""
    for item in club_sports(d):
        if name in (item["slug"].lower(), (item["name"] or "").lower()): return item["slug"]
    return ""
def _practice_label(p):
    start, end = _practice_window(p)
    clock = "%s–%s" % (start.strftime("%I:%M").lstrip("0"), end.strftime("%I:%M %p").lstrip("0"))
    return "%s practice (%s)" % (fmt_d(p["date"]), clock), (p["location"] or "the pool")
def weather_upcoming(d, now=None, hours=WEATHER_LOOKAHEAD_H):
    """Practices starting in the next `hours`, not cancelled, with or without a map pin."""
    now = now or dt.datetime.now(dt.timezone.utc)
    today = now.astimezone(PT).date()
    rows = d.execute("""SELECT * FROM practices WHERE COALESCE(cancelled,0)=0 AND COALESCE(skipped,0)=0
        AND COALESCE(date_precision,'exact')!='month' AND date BETWEEN ? AND ? ORDER BY date, start""",
        (today.isoformat(), (today + dt.timedelta(days=hours // 24 + 1)).isoformat())).fetchall()
    out = []
    for p in rows:
        try: start, _end = _practice_window(p)
        except ValueError: continue
        if now <= start <= now + dt.timedelta(hours=hours): out.append(p)
    return out
def run_weather_check(d, now=None, lookup=None):
    """Every 30 minutes while Weather tracking is on: for each practice in the next 24 hours with a map pin,
    ask the National Weather Service about that spot. Something new → a request from Regulars to that
    sport's coaches (one request per practice; a new hazard adds to it)."""
    if not weather_tracking_on(d): return 0
    import weather
    lookup = lookup or weather.hazards
    ensure_weather_flags(d)
    made = 0
    for p in weather_upcoming(d, now):
        if p["lat"] is None or p["lng"] is None: continue
        start, end = _practice_window(p)
        try: found = lookup(float(p["lat"]), float(p["lng"]), start.astimezone(dt.timezone.utc), end.astimezone(dt.timezone.utc))
        except Exception as exc:
            app.logger.warning("weather lookup failed for practice %s: %s", p["id"], exc); continue
        new = [h for h in found if not d.execute("SELECT 1 FROM weather_flags WHERE practice_id=? AND hazard=?", (p["id"], h[0])).fetchone()]
        if not new: continue
        label, place = _practice_label(p)
        lines = ["• %s" % h[1] + (" (%s)" % weather.short_detail(h[1], h[2]) if weather.short_detail(h[1], h[2]) else "") for h in new]
        bot = regulars_member_id(d)
        # One request per practice, ever. Later hazards are added to the practice page (and quietly to an
        # open request's thread) with no new notification, even if coaches already resolved it.
        existing = d.execute("""SELECT * FROM club_requests WHERE topic='weather' AND practice_id=?
            ORDER BY id DESC LIMIT 1""", (p["id"],)).fetchone()
        stamp = dt.datetime.now(dt.timezone.utc).isoformat()
        if existing:
            rid = existing["id"]
            if existing["status"] == "open":
                d.execute("INSERT INTO messages(member_id, body, channel) VALUES(?,?,?)",
                          (bot, "Also for %s at %s:\n" % (label, place) + "\n".join(lines), "req:%d" % rid))
        else:
            subject = ("Weather: %s · %s" % (new[0][1], fmt_d(p["date"])))[:80]
            rid = d.execute("""INSERT INTO club_requests(member_id, audience, topic, subject, practice_id, sport, status, created_at, updated_at, last_side, staff_replied)
                VALUES(?, 'coaches', 'weather', ?, ?, ?, 'open', ?, ?, 'member', 0)""",
                (bot, subject, p["id"], _practice_sport_slug(d, p), stamp, stamp)).lastrowid
            body = "Severe weather for %s at %s:\n" % (label, place) + "\n".join(lines) + "\n\nWant to cancel practice, email everyone in the sport that you're keeping an eye on it, or post a heads-up in a team channel? Or mark it resolved if no action is needed."
            d.execute("INSERT INTO messages(member_id, body, channel) VALUES(?,?,?)", (bot, body, "req:%d" % rid))
        for h in new:
            d.execute("INSERT OR IGNORE INTO weather_flags(practice_id, hazard, request_id, at, label, detail) VALUES(?,?,?,?,?,?)", (p["id"], h[0], rid, stamp, h[1], h[2]))
        d.commit()
        if existing: continue
        made += 1
        _nudge_staff(d, rid, "Weather: %s near %s" % (new[0][1], place))
    return made
def run_weather_job():
    d = open_db()
    try:
        if claim_job(d, "weather_check", 25 * 60): run_weather_check(d)
    except Exception:
        app.logger.exception("weather job failed")
    finally:
        d.close()
def _weather_texts(d, row):
    p = d.execute("SELECT * FROM practices WHERE id=?", (row["practice_id"],)).fetchone() if row["practice_id"] else None
    hazard = (row["subject"] or "").replace("Weather: ", "").split(" · ")[0] or "Weather"
    if not p: return p, "", ""
    label, place = _practice_label(p)
    email = ("Heads up: %s is in the forecast near %s for %s.\n\nWe're keeping an eye on it and will let you know "
             "before practice if anything changes." % (hazard.lower(), place, label))
    post = "Weather heads-up for %s at %s: %s. Coaches are watching it and will post here if anything changes." % (label, place, hazard.lower())
    return p, email, post
def weather_sport_people(d, p):
    """Everyone in this practice's sport: anyone who said Going to a practice in that sport in the last
    6 months or coming up (the club keeps no separate sport roster)."""
    sport = (p["sport"] or "").split(",")[0].strip()
    since = (today_pt() - dt.timedelta(days=183)).isoformat()
    match = "COALESCE(pr.sport,'') LIKE ?" if sport else "COALESCE(pr.sport,'')=''"
    args = [sport + "%"] if sport else []
    return d.execute("""SELECT DISTINCT m.* FROM members m JOIN rsvps r ON r.member_id=m.id JOIN practices pr ON pr.id=r.practice_id
        WHERE r.going=1 AND pr.date>=? AND """ + match + """ AND COALESCE(m.role,'')!='system' AND COALESCE(m.email,'')!=''
        ORDER BY m.first""", [since] + args).fetchall()
def weather_post_channels(d):
    """Team channels a coach can post the heads-up in: #everyone plus the club's official channels."""
    out = [("team", "everyone")]
    try:
        out += [("ch:%s" % r["slug"], r["title"]) for r in d.execute("SELECT slug, title FROM chat_channels WHERE kind='official' ORDER BY title")]
    except Exception:
        pass
    return out
def _weather_sport_name(p):
    return (p["sport"] or "").split(",")[0].strip() or "the team"
def _weather_actions(d, m, row):
    """Coaches' three choices on a weather request: cancel, email the people going, post in #everyone."""
    if not row or row["topic"] != "weather" or row["status"] != "open" or not _staff_view(row, m): return ""
    p, email, post = _weather_texts(d, row)
    if not p: return ""
    people = len(weather_sport_people(d, p))
    rid = row["id"]
    chans = weather_post_channels(d)
    post_label = "Post in #%s" % chans[0][1] if len(chans) == 1 else "Post in a channel"
    if len(chans) == 1:
        pick = '<input type=hidden name=channel value="%s">' % escape(chans[0][0])
    else:
        pick = ('<select name=channel class=wxsheet-pick aria-label="Channel">%s</select>'
                % "".join('<option value="%s">#%s</option>' % (escape(k), escape(t)) for k, t in chans))
    sheet = lambda key, title, action, text, button, extra="": (
        '<dialog id=wx%s%d class="botsheet modal"><div class=sheet><div class=grab aria-hidden=true></div>'
        '<form method=post action="/weather/%d/%s">%s<h3 class=wxsheet-title>%s</h3>%s'
        '<textarea name=message rows=6 class=wxsheet-text maxlength=2000>%s</textarea>'
        '<button class="rg-btn primary rg-wide">%s</button></form></div></dialog>'
        % (key, rid, rid, action, csrf_field(), escape(title), extra, escape(text), escape(button)))
    return ('<div class=wxactions><span class=wxactions-label>WHAT DO YOU WANT TO DO?</span>'
            + ('<a class="rg-btn secondary" href="/practices/%d#cancel">Cancel practice</a>' % p["id"] if m["is_admin"] else "")
            + '<button type=button class="rg-btn secondary" data-open-dialog="wxmail%d">Email %s · %d</button>'
            '<button type=button class="rg-btn secondary" data-open-dialog="wxpost%d">%s</button></div>'
            % (rid, escape(_weather_sport_name(p)), people, rid, escape(post_label))
            + sheet("mail", "Email everyone in %s" % _weather_sport_name(p), "email", email, "Send to %d" % people)
            + sheet("post", post_label, "post", post, "Post", pick))
def _weather_done(d, row, note):
    """Note what was done in the request and close it."""
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    d.execute("INSERT INTO messages(member_id, body, channel) VALUES(?,?,?)", (me()["id"], note, "req:%d" % row["id"]))
    d.execute("UPDATE club_requests SET status='resolved', resolved_by=?, resolved_at=?, updated_at=? WHERE id=?", (me()["id"], now, now, row["id"]))
    d.commit()
def _weather_request(rid):
    d = db(); row = _load_request(d, rid)
    if not row or row["topic"] != "weather" or not _staff_view(row, me()): abort(403)
    return d, row
def _weather_send_email(d, row, p, text):
    """Email everyone in the practice's sport and close the request. Returns how many were emailed."""
    label, place = _practice_label(p)
    people = weather_sport_people(d, p)
    url = app_base().rstrip("/") + "/practices/%d" % p["id"]
    jobs = []
    for person in people:
        html = mailhtml.render_v2(app_base(), "sun", "%s\nWEATHER" % org_name().upper(), "Heads up", label, display_first(person),
                                  [x for x in text.split("\n") if x.strip()], org=org_name(), cta=("View practice", url), fallback=url)
        jobs.append((person["email"], "Weather update: %s" % label, "Hi %s,\n\n%s\n\n%s\n" % (display_first(person), text, url), html))
    if jobs and smtp_ready():
        threading.Thread(target=lambda: [_send_quiet(*j) for j in jobs], daemon=True).start()
    _weather_done(d, row, "%s emailed everyone in %s (%d): %s" % (display_first(me()), _weather_sport_name(p), len(jobs), text))
    return len(jobs)
def _weather_send_post(d, row, text, ch):
    """Post the heads-up in a team channel and close the request. Returns the channel title."""
    chans = dict(weather_post_channels(d))
    if ch not in chans: abort(400)
    d.execute("INSERT INTO messages(member_id, body, channel) VALUES(?,?,?)", (me()["id"], text, ch))
    d.commit()
    try: notify_chat(d, ch, me(), text, False)
    except Exception as exc: app.logger.warning("weather post notify failed: %s", exc)
    _weather_done(d, row, "%s posted in #%s: %s" % (display_first(me()), chans[ch], text))
    return chans[ch]
@app.route("/weather/<int:rid>/email", methods=["POST"])
@login_required
def weather_email(rid):
    d, row = _weather_request(rid)
    p, _e, _p = _weather_texts(d, row)
    text = (request.form.get("message") or "").strip()[:2000]
    if not p or not text: return redirect("/chat?c=req:%d" % rid)
    flash("Email sent to %d" % _weather_send_email(d, row, p, text), "toast")
    return redirect("/chat?c=req:%d" % rid)
@app.route("/weather/<int:rid>/post", methods=["POST"])
@login_required
def weather_post(rid):
    d, row = _weather_request(rid)
    text = (request.form.get("message") or "").strip()[:2000]
    if not text: return redirect("/chat?c=req:%d" % rid)
    flash("Posted in #%s" % _weather_send_post(d, row, text, request.form.get("channel") or "team"), "toast")
    return redirect("/chat?c=req:%d" % rid)
@app.route("/weather/<int:rid>/act", methods=["POST"])
@login_required
def weather_act(rid):
    """Schedule home's weather request (Figma A3 · weather request): pick one and Send, with the default wording.
    Editing the wording stays in the request thread in Chat."""
    d, row = _weather_request(rid)
    if row["status"] != "open": return redirect("/practices")
    p, email, post = _weather_texts(d, row)
    if not p: return redirect("/chat?c=req:%d" % rid)
    choice = request.form.get("choice") or ""
    if choice == "cancel" and me()["is_admin"]:
        return redirect("/practices/%d#cancel" % p["id"])
    if choice == "email":
        flash("Email sent to %d" % _weather_send_email(d, row, p, email), "toast")
    elif choice == "post":
        flash("Posted in #%s" % _weather_send_post(d, row, post, "team"), "toast")
    return redirect("/practices")
def weather_home_request(d, m):
    """The open weather request a coach or admin can act on, for Schedule home (newest upcoming practice first)."""
    if not m or not can_host_practice(): return None
    try:
        rows = d.execute("SELECT * FROM club_requests WHERE topic='weather' AND status='open' ORDER BY id DESC LIMIT 10").fetchall()
    except sqlite3.OperationalError:
        return None
    for row in rows:
        if not _staff_view(row, m): continue
        p, _email, _post = _weather_texts(d, row)
        if not p or p["cancelled"] or practice_ended(p): continue
        hazard = (row["subject"] or "").replace("Weather: ", "").split(" · ")[0] or "Weather"
        return {"id": row["id"], "title": "%s near %s at %s" % (hazard, short_place(p["location"]) or "the pool", fmt_clock(p["start"])),
                "body": "National Weather Service alert for %s. What do you want to do?" % practice_title(p),
                "sport": _weather_sport_name(p), "cancel": bool(m["is_admin"])}
    return None
@app.template_global()
def practice_weather(p):
    """What the practice page shows everyone when Regulars flagged weather for it and it is still on."""
    if not p or p["cancelled"] or practice_ended(p): return None
    d = db()
    if not d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='weather_flags'").fetchone(): return None
    flags = d.execute("SELECT label, detail FROM weather_flags WHERE practice_id=? ORDER BY at, hazard", (p["id"],)).fetchall()
    if not flags: return None
    req = d.execute("SELECT status FROM club_requests WHERE topic='weather' AND practice_id=? ORDER BY id DESC LIMIT 1", (p["id"],)).fetchone()
    decided = bool(req and req["status"] == "resolved")
    title = "Severe weather possible" if len(flags) == 1 else "Severe weather possible · %d alerts" % len(flags)
    import weather
    def one(f):
        short = weather.short_detail(f["label"], f["detail"])
        return (f["label"] or "Weather") + ((" (%s)" % short) if short else "")
    bullets = "".join("<li>%s</li>" % escape(one(f)) for f in flags)
    status = ("Practice is still on for now. Coaches are actively monitoring it and will let you know if anything changes."
              if decided else "Coaches haven't decided yet whether to cancel. You'll be notified if practice is cancelled.")
    return {"title": title, "body": "", "status": Markup("<ul class=wxlist>%s</ul><p>%s</p>" % (bullets, escape(status)))}
def weather_close_for_cancelled(d, p, who):
    """A practice was cancelled: close its open weather request."""
    for row in d.execute("SELECT * FROM club_requests WHERE topic='weather' AND practice_id=? AND status='open'", (p["id"],)).fetchall():
        now = dt.datetime.now(dt.timezone.utc).isoformat()
        d.execute("INSERT INTO messages(member_id, body, channel) VALUES(?,?,?)", (who["id"], "%s cancelled practice" % display_first(who), "req:%d" % row["id"]))
        d.execute("UPDATE club_requests SET status='resolved', resolved_by=?, resolved_at=?, updated_at=? WHERE id=?", (who["id"], now, now, row["id"]))
    d.commit()
@app.route("/manage/tools/weather", methods=["GET", "POST"])
@login_required
def tools_weather():
    if not is_club_admin(): abort(403)
    import clubadmin
    d = db(); clubadmin.ensure(d)
    if request.method == "POST":
        on = request.form.get("enabled") == "1"
        clubadmin._set_meta(d, "weather_tracking", "1" if on else "0"); d.commit()
        if request.headers.get("X-Autosave") == "1":
            return jsonify({"ok": True, "toast": "Weather tracking on" if on else "Weather tracking off", "reload": True})
        return redirect("/manage/tools/weather")
    on = weather_tracking_on(d)
    week = weather_upcoming(d, hours=7 * 24)
    rows = []
    for p in week:
        label, place = _practice_label(p)
        rows.append({"label": label, "place": place, "pinned": p["lat"] is not None and p["lng"] is not None, "href": "/practices/%d" % p["id"]})
    return page(T["tools_weather"], tab="manage", on=on, rows=rows)
# ---------- unread chat emails ----------
CHAT_EMAIL_AFTER_MIN = 30     # nobody has seen the newest messages for this long: email them
CHAT_EMAIL_LOOKBACK_H = 3     # only messages this recent, so a deploy or a long-idle chat never sends a backlog
CHAT_EMAIL_SHOW = 6           # most messages shown in one email; older ones collapse to "+N earlier"
def chat_email_channel(ch):
    """Team chats only: #everyone and club channels, coaches, board, and practice chats. Not DMs, groups or requests."""
    return ch == "team" or ch == "coaches" or ch == "board" or ch.startswith(("ch:", "coach:", "practice:"))
def wants_chat_email(m):
    try: return not ("chat_email" in m.keys() and m["chat_email"] == 0)
    except (AttributeError, TypeError): return True
def chat_email_token(member_id):
    from itsdangerous import URLSafeSerializer
    return URLSafeSerializer(app.secret_key, salt="chat-email-v1").dumps({"id": int(member_id)})
def chat_email_member_id(token):
    from itsdangerous import URLSafeSerializer, BadSignature
    try: data = URLSafeSerializer(app.secret_key, salt="chat-email-v1").loads(token)
    except BadSignature: return None
    return int(data["id"]) if isinstance(data, dict) and str(data.get("id", "")).isdigit() else None
def _msg_utc(at):
    s = str(at or "").replace("Z", "").replace("T", " ")[:19]
    try: return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc)
    except ValueError: return None
def half_text(text, floor=48, ceiling=160):
    """About half of a message, cut on a word, with an ellipsis. Short messages show whole."""
    t = " ".join(str(text or "").split())
    if len(t) <= floor: return t
    cut = min(max(floor, len(t) // 2), ceiling)
    if cut >= len(t): return t
    head = t[:cut]
    sp = head.rfind(" ")
    if sp > floor // 2: head = head[:sp]
    return head.rstrip(" ,.;:-") + "…"
def ensure_chat_email_sent(d):
    d.execute("""CREATE TABLE IF NOT EXISTS chat_email_sent(member_id INTEGER NOT NULL, channel TEXT NOT NULL,
        last_msg_id INTEGER NOT NULL DEFAULT 0, sent_at TEXT, PRIMARY KEY(member_id, channel))""")
def run_chat_emails(d, now=None):
    """Email people about team-chat messages they haven't seen for 30 minutes. One email per batch: the email
    covers every unseen message up to that point, and the next one waits for new messages to age 30 minutes."""
    ensure_chat_email_sent(d)
    now = now or dt.datetime.now(dt.timezone.utc)
    since = (now - dt.timedelta(hours=CHAT_EMAIL_LOOKBACK_H)).strftime("%Y-%m-%d %H:%M:%S")
    due_before = now - dt.timedelta(minutes=CHAT_EMAIL_AFTER_MIN)
    if not smtp_ready(): return 0
    sent = 0
    chans = [r[0] for r in d.execute("""SELECT DISTINCT COALESCE(NULLIF(channel,''),'team') FROM messages
        WHERE COALESCE(deleted,0)=0 AND REPLACE(REPLACE(at,'T',' '),'Z','')>=?""", (since,))]
    for ch in chans:
        if not chat_email_channel(ch): continue
        try: left = {r[0] for r in d.execute("SELECT member_id FROM chat_hidden WHERE channel=? AND reason='leave'", (ch,))}
        except Exception: left = set()
        watching = chat_viewers(d, ch, within=120)
        for m in chat_push_recipients(d, ch, 0):
            if not m["email"] or not wants_chat_email(m) or m["id"] in left or m["id"] in watching or chat_muted(d, m["id"], ch): continue
            r = d.execute("SELECT last_read FROM chat_reads WHERE member_id=? AND channel=?", (m["id"], ch)).fetchone()
            e = d.execute("SELECT last_msg_id FROM chat_email_sent WHERE member_id=? AND channel=?", (m["id"], ch)).fetchone()
            after = max(int(r["last_read"]) if r else 0, int(e["last_msg_id"]) if e else 0)
            rows = d.execute("""SELECT msg.*, mb.first, mb.last, mb.preferred_first FROM messages msg LEFT JOIN members mb ON mb.id=msg.member_id
                WHERE COALESCE(NULLIF(msg.channel,''),'team')=? AND msg.id>? AND msg.member_id!=? AND COALESCE(msg.deleted,0)=0
                  AND REPLACE(REPLACE(msg.at,'T',' '),'Z','')>=? ORDER BY msg.id""", (ch, after, m["id"], since)).fetchall()
            if not rows: continue
            first_at = _msg_utc(rows[0]["at"])
            if not first_at or first_at > due_before: continue   # still inside the 30 minutes
            last_id = rows[-1]["id"]
            if not claim_notice(d, m["id"], "email:chat:%s:%s" % (ch, last_id)): continue
            try:
                send_chat_email(d, m, ch, rows)
                d.execute("""INSERT INTO chat_email_sent(member_id, channel, last_msg_id, sent_at) VALUES(?,?,?,?)
                    ON CONFLICT(member_id, channel) DO UPDATE SET last_msg_id=excluded.last_msg_id, sent_at=excluded.sent_at""",
                          (m["id"], ch, last_id, now.isoformat(timespec="seconds")))
                d.commit(); sent += 1
            except Exception as exc:
                app.logger.error("chat email to %s failed: %s", m["email"], exc)
                release_notice(d, m["id"], "email:chat:%s:%s" % (ch, last_id))
    return sent
def send_chat_email(d, m, ch, rows):
    if ch == "team": title = "#everyone"
    else:
        try: title = _plain_chat_title(_thread_title(d, m, ch)) or "Team chat"
        except Exception: title = "Team chat"
    shown = rows[-CHAT_EMAIL_SHOW:]
    earlier = len(rows) - len(shown)
    items = []
    for r in shown:
        nm = (r["preferred_first"] or r["first"] or "").strip()
        name = "%s %s." % (nm, (r["last"] or "")[:1]) if nm else "Someone"
        body = (r["body"] or "").strip() or ("Sent a photo" if r["image"] else "")
        when = _msg_utc(r["at"])
        clock = when.astimezone(PT).strftime("%I:%M %p").lstrip("0") if when else ""
        items.append((name, clock, half_text(body)))
    n = len(rows)
    url = app_base().rstrip("/") + "/chat?c=" + ch
    unsub = app_base().rstrip("/") + "/chat-emails/off/" + chat_email_token(m["id"])
    subject = "%d new message%s in %s" % (n, "" if n == 1 else "s", title)
    first = display_first(m)
    lines = ["Hi %s," % first, "", "%s you haven't seen yet in %s:" % ("A message" if n == 1 else "%d messages" % n, title), ""]
    if earlier: lines.append("+%d earlier" % earlier)
    for who, clock, text in items: lines.append("%s · %s: %s" % (who, clock, text))
    lines += ["", "View the conversation: %s" % url, "", "Turn off unread chat emails: %s" % unsub]
    html = mailhtml.chat_unread_html(app_base(), first, title, n, items, earlier, url, unsub, org_name())
    send_email(m["email"], subject, "\n".join(lines) + "\n", html=html)
@app.route("/chat-emails/off/<token>")
def chat_emails_off(token):
    mid = chat_email_member_id(token)
    if not mid: return Response("<p>This link is not valid.</p>", mimetype="text/html")
    d = db(); d.execute("UPDATE members SET chat_email=0 WHERE id=?", (mid,)); d.commit()
    return Response("<p>Unread chat emails are off. You can turn them back on in Notification settings.</p>", mimetype="text/html")
def run_chat_email_job():
    d = open_db()
    try:
        if not claim_job(d, "chat_email_scan", 240): return
        run_chat_emails(d)
    except Exception:
        app.logger.exception("chat email job failed")
    finally:
        d.close()
def notify_practice_cancelled(d, p):
    when = "%s, %s-%s" % (fmt_d(p["date"]), fmt_t(p["start"]), fmt_t(p["end"]))
    loc = p["location"] or ""
    reason = " ".join(str(p["cancel_reason"] or "").split())
    url = "/practices/%s" % p["id"]
    subject = "Practice cancelled: %s" % fmt_d(p["date"])
    title = "Practice cancelled"
    body = ("%s at %s" % (when, loc)) if loc else when
    if reason: body = "%s. %s" % (body, reason)
    for m in d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system'"):
        ek, pk = "email:practice_cancelled:%s" % p["id"], "push:practice_cancelled:%s" % p["id"]
        if m["email"] and claim_notice(d, m["id"], ek):
            if not smtp_ready(): release_notice(d, m["id"], ek)
            else:
                text = "Hi %s,\n\nPractice is cancelled.\n\n%s\n%s\n" % (display_first(m), when, loc)
                if reason: text += "\n%s\n" % reason
                text += "\nGrunions Water Polo\n"
                try: send_email(m["email"], subject, text, html=mailhtml.practice_cancelled_html(app_base(), display_first(m), when, loc, reason, app_base() + url, org_name(), p["date"]))
                except Exception as e:
                    app.logger.error("cancel email to %s failed: %s", m["email"], e); release_notice(d, m["id"], ek)
        if wants_push(m, "practice_cancelled") and claim_notice(d, m["id"], pk):
            if not push_member(d, m, "practice_cancelled", title, body, url): release_notice(d, m["id"], pk)
def notify_new_verify_request(d, member):
    who = "%s %s" % (member["first"], member["last"])
    if member["usawp_number"]: who += " #%s" % member["usawp_number"]
    for a in d.execute("SELECT * FROM members WHERE is_admin=1 AND COALESCE(role,'')!='system'"):
        push_member(d, a, "verify_request", "New verification request", who, "/admin")
def notify_verification_result(d, mid, verified, exp):
    if verified:
        body = "Your USAWP membership was verified."
        if exp: body += " Expires %s." % exp.isoformat()
    else:
        body = "Your USAWP membership was not verified."
    push_member(d, mid, "verification_result", "Verification result", body, "/home")
def expiry_when(date_iso, left):
    if left == 0: return "today (%s)" % date_iso
    if left == 1: return "tomorrow (%s)" % date_iso
    return "in %d days (%s)" % (left, date_iso)
def expiry_text(kind, date_iso, left):
    when = expiry_when(date_iso, left)
    if kind == "membership":
        sentence = "Your USA Water Polo membership expires %s." % when
        title = "Membership expires today" if left == 0 else "Membership expiring"
    elif kind == "safesport":
        sentence = "Your SafeSport training expires %s." % when
        title = "SafeSport expires today" if left == 0 else "SafeSport expiring"
    elif kind == "background":
        if left < 0:
            sentence = "Your background screening expired on %s." % date_iso
            title = "Background screening expired"
        else:
            sentence = "Your background screening expires %s." % when
            title = "Background screening expires today" if left == 0 else "Background screening expiring"
    else:
        sentence = "Your 2-week USAWP trial ends %s." % when
        title = "Trial ends today" if left == 0 else "Trial ending"
    return title, sentence, "/home"
def deliver_expiry(d, m, kind, date_iso, left):
    title, sentence, url = expiry_text(kind, date_iso, left)
    base_key = "expiry:%s:%s:%s" % (kind, date_iso, left)
    if wants_email_reminders(m) and m["email"]:
        ek = "email:" + base_key
        if notice_due(d, m["id"], ek):
            if not smtp_ready(): notice_failed(d, m["id"], ek)
            else:
                text = ("Hi %s,\n\n%s\n\nReverify in the app: %s/home\nGet a USAWP membership: %s\n\n"
                        "You can turn off these reminder emails in Notification settings. Practice cancellation emails still send.\n\nGrunions Water Polo\n") % (
                        display_first(m), sentence, app_base(), TRIAL_JOIN_URL)
                try:
                    send_email(m["email"], title, text, html=mailhtml.expiry_html(app_base(), display_first(m), title, sentence, app_base() + "/home", org_name(), mailhtml.expiry_eyebrow(kind), left)); notice_sent(d, m["id"], ek)
                except Exception as e:
                    app.logger.error("expiry email failed at %s: %s", getattr(e, "stage", "send"), getattr(e, "cause", e).__class__.__name__)
                    notice_failed(d, m["id"], ek)
    if wants_push(m, "expiry"):
        pk = "push:" + base_key
        if claim_notice(d, m["id"], pk) and not push_member(d, m, "expiry", title, sentence, url):
            release_notice(d, m["id"], pk)
def trial_end_date(m):
    raw = None
    try:
        if m and "trial_acknowledged_at" in m.keys(): raw = m["trial_acknowledged_at"]
    except AttributeError: raw = None
    if not raw: return None
    try: return dt.date.fromisoformat(str(raw)[:10]) + dt.timedelta(days=TRIAL_DAYS)
    except ValueError: return None
def run_expiry_notices(d, today=None):
    today = today or today_pt()
    for m in d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system'"):
        if m["usawp_valid_until"]:
            try: left = (dt.date.fromisoformat(str(m["usawp_valid_until"])[:10]) - today).days
            except ValueError: left = None
            if left in (7, 1, 0): deliver_expiry(d, m, "membership", str(m["usawp_valid_until"])[:10], left)
        end = trial_end_date(m)
        if end and (m["usawp_status"] or "") != "verified":
            left = (end - today).days
            if left in (7, 1, 0): deliver_expiry(d, m, "trial", end.isoformat(), left)
    for kind, finder in (("safesport", safesport_req), ("background", background_req)):
        q = finder(d)
        if not q: continue
        for m in d.execute("""SELECT m.*, x.expires_on AS item_expires FROM member_reqs x JOIN members m ON m.id=x.member_id
                WHERE x.req_id=? AND x.expires_on IS NOT NULL AND COALESCE(m.role,'')!='system'""", (q["id"],)):
            if kind == "background" and (m["role"] or "") != "coach": continue
            try: left = (dt.date.fromisoformat(str(m["item_expires"])[:10]) - today).days
            except ValueError: continue
            due = left in (7, 1, 0) or (kind == "background" and left == -1)
            if due: deliver_expiry(d, m, kind, str(m["item_expires"])[:10], left)
def practice_reminder_choice(m):
    """Email, in-app push, both, or off. Missing values stay on both."""
    try:
        raw = (m["practice_reminder"] or "").strip().lower() if m and "practice_reminder" in m.keys() else ""
    except (TypeError, AttributeError, KeyError, IndexError):
        raw = ""
    return raw if raw in ("email", "inapp", "both", "off") else "both"
def practice_reminder_token(member_id):
    from itsdangerous import URLSafeSerializer
    return URLSafeSerializer(app.secret_key, salt="practice-reminder-v1").dumps({"id": int(member_id)})
def practice_reminder_member_id(token):
    from itsdangerous import URLSafeSerializer, BadSignature
    try:
        data = URLSafeSerializer(app.secret_key, salt="practice-reminder-v1").loads(token)
    except BadSignature:
        return None
    if isinstance(data, dict) and str(data.get("id", "")).isdigit():
        return int(data["id"])
    return None
def _reminder_sent_table(d):
    d.execute("""CREATE TABLE IF NOT EXISTS practice_reminder_sent(
        practice_id INTEGER PRIMARY KEY, sent_at TEXT NOT NULL)""")
def practice_clock_place(p):
    clock = fmt_clock((p["start"] or "19:00")[:5])
    place = " ".join(str(p["location"] or "").split()) or "the pool"
    return clock, place
def practice_sport_name(p):
    try:
        name = " ".join(str(p["sport"] or "").split()) if p and "sport" in p.keys() else ""
    except (TypeError, AttributeError, KeyError, IndexError):
        name = ""
    return name or "Water Polo"
def reminder_subject(p):
    clock, place = practice_clock_place(p)
    return "%s practice today at %s, %s" % (practice_sport_name(p), clock, place)
def reminder_message(practice, member):
    """One message for the whole team. The button opens this session."""
    clock, place = practice_clock_place(practice)
    first = display_first(member)
    url = app_base().rstrip("/") + "/practices/%d" % practice["id"]
    unsub = app_base().rstrip("/") + "/practice-reminders/off/" + practice_reminder_token(member["id"])
    when = fmt_span(practice["start"] or "19:00", practice["end"] or "20:30")
    subject = reminder_subject(practice)
    sentence = subject + "."
    button = "Sign up for practice"
    sport = practice_sport_name(practice)
    text = "Hi %s,\n\n%s\n\n%s\n%s\n\nTurn off practice reminder emails: %s\n" % (first, sentence, button, url, unsub)
    html = mailhtml.practice_reminder_html(app_base(), first, subject, sentence, sport, when, place, url, button, unsub, org_name(), clock)
    return subject, text, html, "/practices/%d" % practice["id"]
def _practice_span(practice):
    start = dt.datetime.fromisoformat(practice["date"] + "T" + (practice["start"] or "19:00")[:5]).replace(tzinfo=PT)
    end = dt.datetime.fromisoformat(practice["date"] + "T" + (practice["end"] or "20:30")[:5]).replace(tzinfo=PT)
    return start, end
def _ics_text(value):
    return str(value or "").replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")
def practice_calendar(practice):
    """Title, Pacific start and end, venue address, and the event page, as an .ics file and a Google link."""
    start, end = _practice_span(practice)
    sport = practice_sport_name(practice)
    title = "%s practice" % sport
    try:
        custom = " ".join(str(practice["title"] or "").split()) if "title" in practice.keys() else ""
    except (TypeError, AttributeError, KeyError, IndexError):
        custom = ""
    if custom:
        title = custom
    address = ""
    try:
        address = " ".join(str(practice["address"] or "").split()) if "address" in practice.keys() else ""
    except (TypeError, AttributeError, KeyError, IndexError):
        address = ""
    place = address or practice_clock_place(practice)[1]
    url = app_base().rstrip("/") + "/practices/%d" % practice["id"]
    def utc(value):
        return value.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    ics = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Regulars//Grunions//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
        "BEGIN:VEVENT", "UID:practice-%d@grunions.regulars.team" % practice["id"],
        "DTSTAMP:%s" % dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "DTSTART:%s" % utc(start), "DTEND:%s" % utc(end),
        "SUMMARY:%s" % _ics_text(title), "LOCATION:%s" % _ics_text(place),
        "DESCRIPTION:%s" % _ics_text(url), "URL:%s" % url,
        "END:VEVENT", "END:VCALENDAR", "",
    ])
    google = "https://calendar.google.com/calendar/render?" + urllib.parse.urlencode({
        "action": "TEMPLATE", "text": title, "dates": "%s/%s" % (utc(start), utc(end)),
        "details": url, "location": place,
    })
    return ics, google, title, place, url
SIGNUP_BATCH_WAIT = dt.timedelta(minutes=5)
def _signup_tables(d):
    d.execute("""CREATE TABLE IF NOT EXISTS practice_signup_mail(
        practice_id INTEGER NOT NULL, member_id INTEGER NOT NULL, sent_at TEXT NOT NULL,
        PRIMARY KEY(practice_id, member_id))""")
    d.execute("""CREATE TABLE IF NOT EXISTS practice_signup_queue(
        member_id INTEGER NOT NULL, practice_id INTEGER NOT NULL, queued_at TEXT NOT NULL,
        PRIMARY KEY(member_id, practice_id))""")
def send_practice_signup(d, practice, member):
    """A new Going RSVP. The confirmation waits SIGNUP_BATCH_WAIT for more taps, then one email and one push
    cover every practice signed up for in that run (flush_signup_confirmations). Toggling off and on within
    10 minutes of a confirmation does not send again."""
    if not member:
        return
    _signup_tables(d)
    row = d.execute("SELECT sent_at FROM practice_signup_mail WHERE practice_id=? AND member_id=?", (practice["id"], member["id"])).fetchone()
    if row and row["sent_at"]:
        try:
            if dt.datetime.now() - dt.datetime.fromisoformat(row["sent_at"]) < dt.timedelta(minutes=10):
                return
        except ValueError:
            pass
    if practice_reminder_choice(member) == "off":
        return
    d.execute("""INSERT INTO practice_signup_queue(member_id, practice_id, queued_at) VALUES(?,?,?)
        ON CONFLICT(member_id, practice_id) DO UPDATE SET queued_at=excluded.queued_at""",
              (member["id"], practice["id"], dt.datetime.now().isoformat(timespec="seconds")))
def flush_signup_confirmations(d, now=None, wait=SIGNUP_BATCH_WAIT):
    """Send the waiting confirmations of everyone whose last Going tap is at least `wait` old."""
    _signup_tables(d)
    now = now or dt.datetime.now()
    cutoff = (now - wait).isoformat(timespec="seconds")
    sent = 0
    for r in d.execute("SELECT member_id FROM practice_signup_queue GROUP BY member_id HAVING MAX(queued_at) <= ?", (cutoff,)).fetchall():
        mid = r["member_id"]
        member = d.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone()
        practices = d.execute("""SELECT p.* FROM practice_signup_queue q JOIN practices p ON p.id=q.practice_id
            JOIN rsvps r ON r.practice_id=p.id AND r.member_id=q.member_id AND r.going=1
            WHERE q.member_id=? AND COALESCE(p.cancelled,0)=0 ORDER BY p.date, p.start""", (mid,)).fetchall()
        practices = [p for p in practices if not practice_ended(p)]
        d.execute("DELETE FROM practice_signup_queue WHERE member_id=?", (mid,))
        d.commit()
        if not member or not practices:
            continue
        try:
            delivered = _send_signup_single(d, practices[0], member) if len(practices) == 1 else _send_signup_batch(d, practices, member)
        except Exception as exc:
            app.logger.error("signup confirmation for member %s failed: %s", mid, exc)
            continue
        if delivered:
            stamp = dt.datetime.now().isoformat(timespec="seconds")
            for p in practices:
                d.execute("""INSERT INTO practice_signup_mail(practice_id, member_id, sent_at) VALUES(?,?,?)
                    ON CONFLICT(practice_id, member_id) DO UPDATE SET sent_at=excluded.sent_at""", (p["id"], mid, stamp))
            sent += 1
        d.commit()
    return sent
def run_signup_confirm_job():
    d = open_db()
    try:
        if claim_job(d, "signup_confirm", 50): flush_signup_confirmations(d)
    except Exception:
        app.logger.exception("signup confirmation job failed")
    finally:
        d.close()
def _send_signup_single(d, practice, member):
    """11.09 Signup Confirmation for one practice."""
    choice = practice_reminder_choice(member)
    sport = practice_sport_name(practice)
    clock, place = practice_clock_place(practice)
    day = fmt_d(practice["date"])
    headline = "You're signed up: %s practice, %s at %s, %s" % (sport, day, clock, place)
    sentence = headline + "."
    ics, google, _title, _where, url = practice_calendar(practice)
    ics_url = url + "/event.ics"
    when = fmt_span(practice["start"] or "19:00", practice["end"] or "20:30")
    html = mailhtml.practice_signup_html(app_base(), display_first(member), headline, sentence, sport, when, place, url, google, ics_url, org_name(), clock,
                                      dt.date.fromisoformat(practice["date"][:10]).strftime("%A"))
    text = "Hi %s,\n\n%s\n\nView practice\n%s\n\nAdd to Google Calendar\n%s\n\nDownload calendar file\n%s\n" % (
        display_first(member), sentence, url, google, ics_url)
    delivered = choice == "inapp"
    if choice in ("email", "both") and member["email"] and smtp_ready():
        try:
            send_email(member["email"], headline, text, html=html, ics=ics)
            delivered = True
        except Exception as exc:
            app.logger.error("signup confirmation to %s failed: %s", member["email"], exc)
    if choice in ("inapp", "both") and wants_push(member, "practice_reminder"):
        if push_member(d, member, "practice_reminder", "You're signed up", headline, "/practices/%d" % practice["id"]):
            delivered = True
    return delivered
def _send_signup_batch(d, practices, member):
    """One confirmation for several practices signed up for in one go: one email (every practice listed,
    one calendar file with all of them) and one push."""
    choice = practice_reminder_choice(member)
    n = len(practices)
    sports = sorted({practice_sport_name(p) for p in practices})
    sport = sports[0] if len(sports) == 1 else "practice"
    headline = "You're signed up for %d %s practices" % (n, sport) if len(sports) == 1 else "You're signed up for %d practices" % n
    lines, events = [], []
    for p in practices:
        clock, place = practice_clock_place(p)
        lines.append((fmt_d(p["date"]), "%s · %s" % (clock, place) if place else clock))
        ics, _g, _t, _w, _u = practice_calendar(p)
        events.append(ics.split("BEGIN:VEVENT", 1)[1].split("END:VEVENT", 1)[0])
    head = ics.split("BEGIN:VEVENT", 1)[0]
    ics_all = head + "".join("BEGIN:VEVENT%sEND:VEVENT\r\n" % e for e in events) + "END:VCALENDAR\r\n"
    url = app_base().rstrip("/") + "/practices"
    html = mailhtml.practice_signup_batch_html(app_base(), display_first(member), headline, lines, url, org_name(), n)
    text = "Hi %s,\n\n%s:\n\n%s\n\nThe attached calendar file adds them all.\n\nYour schedule\n%s\n" % (
        display_first(member), headline, "\n".join("%s  %s" % l for l in lines), url)
    delivered = choice == "inapp"
    if choice in ("email", "both") and member["email"] and smtp_ready():
        try:
            send_email(member["email"], headline, text, html=html, ics=ics_all)
            delivered = True
        except Exception as exc:
            app.logger.error("signup confirmation to %s failed: %s", member["email"], exc)
    if choice in ("inapp", "both") and wants_push(member, "practice_reminder"):
        days = ", ".join(l[0] for l in lines[:3]) + (" and %d more" % (n - 3) if n > 3 else "")
        if push_member(d, member, "practice_reminder", "You're signed up", "%d practices: %s" % (n, days), "/practices"):
            delivered = True
    return delivered
def reminder_team(d):
    """The active roster. Going, no reply, and declines all receive the same reminder. RSVP rows are not written."""
    return d.execute("SELECT * FROM members WHERE COALESCE(role,'')!='system' ORDER BY last, first, id").fetchall()
def _deliver_practice_reminder(d, practice, who="team"):
    """Send one session's reminder to the whole team (or only people going). A sent flag stops a second send."""
    _reminder_sent_table(d)
    if practice["cancelled"]:
        return {"skipped": "cancelled"}
    if (practice["date_precision"] or "") == "month" if "date_precision" in practice.keys() else False:
        return {"skipped": "month"}
    if d.execute("SELECT 1 FROM practice_reminder_sent WHERE practice_id=?", (practice["id"],)).fetchone():
        return {"skipped": "already"}
    before = d.execute("SELECT going, member_id FROM rsvps WHERE practice_id=? ORDER BY member_id", (practice["id"],)).fetchall()
    email_sent = inapp_sent = skipped_off = 0
    email_failed = []
    going_ids = {r["member_id"] for r in before if r["going"] == 1}
    for member in reminder_team(d):
        if who == "going" and member["id"] not in going_ids:
            continue
        choice = practice_reminder_choice(member)
        if choice == "off":
            skipped_off += 1
            continue
        subject, text, html, path = reminder_message(practice, member)
        if choice in ("email", "both") and member["email"]:
            key = "email:practice_team:%s" % practice["id"]
            if claim_notice(d, member["id"], key):
                if not smtp_ready():
                    release_notice(d, member["id"], key)
                    email_failed.append(member["email"])
                else:
                    try:
                        send_email(member["email"], subject, text, html=html)
                        email_sent += 1
                    except Exception as exc:
                        app.logger.error("practice reminder email to %s failed: %s", member["email"], exc)
                        release_notice(d, member["id"], key)
                        email_failed.append(member["email"])
        if choice in ("inapp", "both") and wants_push(member, "practice_reminder"):
            key = "push:practice_reminder:%s" % practice["id"]
            if claim_notice(d, member["id"], key):
                if push_member(d, member, "practice_reminder", "Practice today", subject, path):
                    inapp_sent += 1
                else:
                    release_notice(d, member["id"], key)
    d.execute("INSERT OR IGNORE INTO practice_reminder_sent(practice_id, sent_at) VALUES(?,?)",
              (practice["id"], dt.datetime.now().isoformat(timespec="seconds")))
    d.commit()
    after = d.execute("SELECT going, member_id FROM rsvps WHERE practice_id=? ORDER BY member_id", (practice["id"],)).fetchall()
    if [(row["member_id"], row["going"]) for row in before] != [(row["member_id"], row["going"]) for row in after]:
        raise RuntimeError("a practice reminder must not change RSVPs")
    return {"skipped": "", "email": email_sent, "inapp": inapp_sent, "off": skipped_off, "email_failed": email_failed}
def _practices_due(d, now, hours, when=""):
    lo = (now.date() - dt.timedelta(days=1)).isoformat()
    hi = (now.date() + dt.timedelta(days=1)).isoformat()
    due = []
    for practice in d.execute("SELECT * FROM practices WHERE COALESCE(cancelled,0)=0 AND date>=? AND date<=?", (lo, hi)):
        if "date_precision" in practice.keys() and (practice["date_precision"] or "") == "month":
            continue
        try:
            start = dt.datetime.fromisoformat(practice["date"] + "T" + (practice["start"] or "19:00")[:5])
        except ValueError:
            continue
        delta = start - now
        if when == "morning":
            # Morning of: from 8 AM on the practice day until it starts.
            if practice["date"] == now.date().isoformat() and now.hour >= 8 and delta > dt.timedelta(0):
                due.append(practice)
            continue
        if dt.timedelta(0) < delta <= dt.timedelta(hours=hours):
            due.append(practice)
    return due
def run_practice_reminders(d, now=None):
    now = wall_pt(now)
    try:
        import clubadmin
        clubadmin.ensure(d)
        settings = clubadmin.reminder_settings(d)
    except Exception:
        settings = {"enabled": False, "hours": 3}
    if not settings["enabled"]:
        return
    for practice in _practices_due(d, now, settings["hours"], settings.get("when", "")):
        _deliver_practice_reminder(d, practice, settings.get("who", "team"))
def run_notify_jobs():
    d = open_db()
    try:
        if not claim_job(d, "notify_scan", 90): return
        run_practice_reminders(d); run_expiry_notices(d); nudge_stale_requests(d); run_auto_rsvp_asks(d); run_leave_alerts(d); run_scheduled_emails(d)
    except Exception:
        app.logger.exception("notification job failed")
    finally:
        d.close()
@app.before_request
def _save_membership_sex():
    """Sex on the governing-body membership, asked next to the membership number (Nov 13).
    Members set their own; admins can set it for the person they're editing."""
    if request.method != "POST" or not request.form.get("membership_sex"):
        return
    val = flows2.clean_choice(request.form.get("membership_sex"), membership_sexes())
    m = me()
    if not val or not m:
        return
    target = m["id"]
    mid = request.form.get("member_id", type=int) or (request.view_args or {}).get("mid")
    if mid and mid != m["id"]:
        if not is_club_admin(m):
            return
        target = mid
    db().execute("UPDATE members SET legal_gender=? WHERE id=?", (val, target)); db().commit()
def start_scheduler():
    """One background scheduler per process. A DB lock keeps a second worker from sending the same notice."""
    global _scheduler
    if _scheduler is not None or os.environ.get("GRUNIONS_SCHEDULER", "1") != "1": return
    from apscheduler.schedulers.background import BackgroundScheduler
    _scheduler = BackgroundScheduler(daemon=True)
    # First scan a minute after boot, so a deploy never delays a due reminder by 15 minutes. Sends are claimed per
    # person per practice (claim_notice) and the scan itself is claimed (claim_job), so an extra scan never double-sends.
    _scheduler.add_job(run_notify_jobs, "interval", minutes=15, start_date=dt.datetime.now() + dt.timedelta(minutes=1),
                       id="notify", max_instances=1, coalesce=True, misfire_grace_time=120)
    _scheduler.add_job(run_signup_confirm_job, "interval", minutes=1, id="signup_confirm", max_instances=1, coalesce=True, misfire_grace_time=120)
    _scheduler.add_job(run_weather_job, "interval", minutes=30, start_date=dt.datetime.now() + dt.timedelta(minutes=3),
                       id="weather_check", max_instances=1, coalesce=True, misfire_grace_time=600)
    _scheduler.add_job(run_chat_email_job, "interval", minutes=5, start_date=dt.datetime.now() + dt.timedelta(minutes=2),
                       id="chat_email", max_instances=1, coalesce=True, misfire_grace_time=120)
    _scheduler.add_job(run_daily_sheet_sync, "cron", hour=3, minute=15, timezone=PT,
                       id="sheet_daily", max_instances=1, coalesce=True, misfire_grace_time=3600)
    _scheduler.start()

SW_JS = """/* grunions-sw-118 */
var MAPBOX_CACHE = 'grunions-mapbox-v1';
var MAPBOX_URLS = [
  'https://api.mapbox.com/mapbox-gl-js/v3.6.0/mapbox-gl.js',
  'https://api.mapbox.com/mapbox-gl-js/v3.6.0/mapbox-gl.css'
];
self.addEventListener('install', function(event) {
  event.waitUntil(caches.open(MAPBOX_CACHE).then(function(cache) {
    return cache.addAll(MAPBOX_URLS);
  }).then(function() { return self.skipWaiting(); }).catch(function() {}));
});
self.addEventListener('activate', function(event) {
  event.waitUntil(self.clients.claim());
});
self.addEventListener('fetch', function(event) {
  var url = event.request.url.split('?')[0];
  if (MAPBOX_URLS.indexOf(url) === -1) return;
  event.respondWith(caches.open(MAPBOX_CACHE).then(function(cache) {
    return cache.match(url).then(function(hit) {
      var net = fetch(event.request).then(function(res) {
        if (res && res.ok) cache.put(url, res.clone());
        return res;
      }).catch(function() { return hit; });
      return hit || net;
    });
  }));
});
self.addEventListener('push', function(event) {
  var data = {title: 'Regulars', body: '', url: '/'};
  try { if (event.data) data = Object.assign(data, event.data.json()); } catch (e) {}
  var target = data.url || '/';
  // Skip it if that chat (or page) is already open and on screen; otherwise one notification per chat, newest on top.
  var tasks = [clients.matchAll({type: 'window', includeUncontrolled: true}).then(function(list) {
    for (var i = 0; i < list.length; i++) {
      try {
        var u = new URL(list[i].url);
        if (list[i].visibilityState === 'visible' && (u.pathname + u.search) === target) return;
      } catch (e) {}
    }
    return self.registration.showNotification(data.title || 'Regulars', {
      body: data.body || '', icon: '/static/icons/icon-192.png?v=120', badge: '/static/icons/badge-96.png?v=1',
      image: data.image || undefined, tag: target, renotify: true, data: {url: target}
    });
  })];
  if (typeof data.badge === 'number' && navigator.setAppBadge) {
    try {
      var badge = data.badge > 0 ? navigator.setAppBadge(data.badge) : (navigator.clearAppBadge && navigator.clearAppBadge());
      if (badge && badge.then) tasks.push(badge.catch(function(){}));
    } catch (e) {}
  }
  event.waitUntil(Promise.all(tasks));
});
self.addEventListener('notificationclick', function(event) {
  event.notification.close();
  var path = (event.notification.data && event.notification.data.url) || '/';
  var url = new URL(path, self.location.origin).href;
  event.waitUntil(clients.matchAll({type: 'window', includeUncontrolled: true}).then(function(list) {
    for (var i = 0; i < list.length; i++) {
      if (list[i].url.indexOf(self.location.origin) === 0 && 'focus' in list[i]) {
        if (list[i].navigate) return list[i].navigate(url).then(function(win) { return (win || list[i]).focus(); });
        return list[i].focus();
      }
    }
    if (clients.openWindow) return clients.openWindow(url);
  }));
});
"""
@app.route("/design-system")
@admin_required
def design_system_page():
    return page(T["design_system"], tab="admin")
@app.route("/sw.js")
def service_worker():
    resp = Response(SW_JS, mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp
@app.route("/api/push/subscribe", methods=["POST"])
@login_required
def push_subscribe():
    j = request.get_json(silent=True) or {}
    endpoint = (j.get("endpoint") or "").strip()
    keys = j.get("keys") or {}
    p256dh, authk = (keys.get("p256dh") or "").strip(), (keys.get("auth") or "").strip()
    if not endpoint or not p256dh or not authk: return jsonify(error="bad subscription"), 400
    d = db()
    now = dt.datetime.now().isoformat(timespec="seconds")
    d.execute("""INSERT INTO push_subscriptions(member_id, endpoint, p256dh, auth, created) VALUES(?,?,?,?,?)
        ON CONFLICT(endpoint) DO UPDATE SET member_id=excluded.member_id, p256dh=excluded.p256dh, auth=excluded.auth, created=excluded.created""",
        (me()["id"], endpoint, p256dh, authk, now))
    d.commit(); return jsonify(ok=True)
# ---------- Polls (polls.enabled decides which chats have them) ----------
def _poll_name(d):
    cache = {}
    def name(mid):
        if mid not in cache:
            r = d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (mid,)).fetchone()
            cache[mid] = ("%s %s." % (display_first(r), (r["last"] or "")[:1])).strip() if r else "Someone"
        return cache[mid]
    return name
def poll_summary(d, p):
    import polls
    return polls.summary(d, p, me()["id"], wall_pt(), _poll_name(d), can_end=(p["creator_id"] == me()["id"] or is_club_admin()))
def _poll_or_404(pid):
    import polls
    d = db(); polls.ensure(d)
    p = polls.get(d, pid)
    if not p or not polls.enabled(p["channel"]) or not can_read(p["channel"]): abort(404)
    return d, p
def public_base_url():
    return PUBLIC_URL.rstrip("/") if PUBLIC_URL else request.host_url.rstrip("/")
def _poll_emails_later(ch, pid, sender):
    """Poll emails go out after the reply, so posting the poll feels instant (same pattern as chat pushes)."""
    import threading
    base = public_base_url()
    sender = dict(sender)
    def run():
        try:
            with app.app_context():
                import polls
                d2 = open_db()
                try:
                    p = polls.get(d2, pid)
                    if p: send_poll_emails(d2, ch, p, sender, base)
                finally: d2.close()
        except Exception as e:
            app.logger.warning("poll emails failed: %s", e)
    if app.config.get("TESTING") or os.environ.get("GRUNIONS_SYNC_PUSH") or "PYTEST_CURRENT_TEST" in os.environ:
        run()
    else:
        threading.Thread(target=run, daemon=True).start()
def send_poll_emails(d, ch, p, sender, base=None):
    """Email everyone in the chat about a new poll (not the person who made it). Each person can turn these off."""
    import polls
    qs = polls.questions(d, p["id"])
    base = base or public_base_url()
    link = base + "/polls/%d" % p["id"]
    lines = []
    for q in qs:
        lines.append("%s (%s)" % (q["text"], "pick any" if q["multi"] else "pick one"))
        lines += ["  - %s" % o["text"] for o in q["options"]]
    who = "%s %s." % (display_first(sender), (sender["last"] or "")[:1])
    where = _thread_title(d, sender, ch)
    subject = "New poll in %s: %s" % (where, p["title"])
    text = "%s posted a poll in %s.\n\n%s\n\n%s\n\nAnswer the poll: %s\n\nTurn poll emails off: %s/notifications" % (
        who, where, p["title"], "\n".join(lines), link, base)
    rows = [("PICK ANY" if q["multi"] else "PICK ONE", q["text"]) for q in qs]
    if p["ends_at"]:
        if polls.when_label(p["ends_at"]): rows.append(("CLOSES", polls.when_label(p["ends_at"])))
    for m in chat_push_recipients(d, ch, sender["id"]):
        if not m["email"] or ("poll_email" in m.keys() and m["poll_email"] == 0): continue
        try:
            html = mailhtml.poll_html(base, display_first(m), who, _plain_chat_title(where) or "the chat", p["title"], rows, link,
                                      base + "/notifications", org_name())
            send_email(m["email"], subject, text, html=html)
        except Exception as exc:
            app.logger.warning("poll email to member %s failed: %s", m["id"], exc)
@app.route("/polls/new", methods=["GET", "POST"])
@login_required
def poll_new():
    import polls
    d = db(); polls.ensure(d)
    ch = parse_channel(request.values.get("c", ""))
    if not polls.enabled(ch) or not can_read(ch): abort(404)
    if practice_chat_locked(d, ch): abort(403)
    error = ""
    if request.method == "POST":
        try:
            title, anon, ends_at, qs, allow_add, post_results = polls.parse_form(request.form)
            if ends_at and dt.datetime.fromisoformat(ends_at) <= wall_pt():
                raise ValueError("Pick an end time in the future.")
            pid = polls.create(d, ch, me()["id"], title, anon, ends_at, qs, stamp_pt(), allow_add, post_results)
            d.commit()
            # A preview: back to the chat with the poll attached to the message box. It posts when they send.
            return redirect("/chat?c=%s&poll=%d" % (ch, pid))
        except ValueError as exc:
            error = str(exc)
    form = request.form
    keep = []
    src = request.args.get("from", type=int) if request.method == "GET" else None
    if src:
        # Edit before posting: reopen the builder filled in from the preview (only your own, unsent).
        draft = polls.draft_for(d, src, me()["id"], ch)
        if draft:
            form = {"title": draft["title"], "anonymous": "1" if draft["anonymous"] else "", "ends_at": draft["ends_at"] or "",
                    "allow_add": "1" if draft["allow_add"] else "", "post_results": "1" if draft["post_results"] else ""}
            keep = [{"text": q["text"], "multi": q["multi"], "opts": [o["text"] for o in q["options"]]} for q in polls.questions(d, src)]
    for i in range(polls.MAX_QUESTIONS):
        t = request.form.get("q%d_text" % i, "")
        o = request.form.getlist("q%d_opt" % i)
        if t or any(o):
            keep.append({"text": t, "multi": request.form.get("q%d_multi" % i) == "1", "opts": o})
    return page(T["poll_new"], tab="chat", ch=ch, where=_thread_title(d, me(), ch), error=error, form=form, keep=keep,
                admin_back="/chat?c=%s" % ch)
@app.route("/polls/<int:pid>", methods=["GET", "POST"])
@login_required
def poll_page(pid):
    import polls
    d, p = _poll_or_404(pid)
    closed = polls.is_closed(p, wall_pt())
    error = ""
    if request.method == "POST":
        if closed:
            flash("This poll has ended.", "toast"); return redirect(request.path)
        try:
            polls.vote(d, pid, me()["id"], request.form, stamp_pt(), allow_add=bool(p["allow_add"])); d.commit()  # added options: no new notifications
            flash("Vote saved", "toast")
            return redirect("/chat?c=%s" % p["channel"])
        except ValueError as exc:
            error = str(exc)
    s = poll_summary(d, p)
    mine = polls.my_votes(d, pid, me()["id"])
    creator = d.execute("SELECT first, last, preferred_first FROM members WHERE id=?", (p["creator_id"],)).fetchone()
    # Who voted (D-048): the people behind each option, for the sheet a results row opens. Empty when anonymous.
    ids = {i for q in s["questions"] for o in q["options"] for i in o.get("ids", [])}
    people = {r["id"]: member_brief(r) for r in d.execute("SELECT id, first, last, preferred_first, photo FROM members WHERE id IN (%s)" % ",".join("?" * len(ids)), tuple(ids))} if ids else {}
    voters = {o["id"]: [people[i] for i in o.get("ids", []) if i in people] for q in s["questions"] for o in q["options"]}
    return page(T["poll_page"], tab="chat", p=p, s=s, qs=polls.questions(d, pid), mine=mine, closed=closed, error=error, voters=voters,
                by=("%s %s." % (display_first(creator), (creator["last"] or "")[:1])) if creator else "", admin_back="/chat?c=%s" % p["channel"])
@app.route("/polls/<int:pid>/edit", methods=["GET", "POST"])
@login_required
def poll_edit(pid):
    """Creator or admin: rename the title, questions, and options, add options, and turn adding by others on or off.
    Nothing can be removed, so every vote stays. Edits don't send notifications."""
    import polls
    d, p = _poll_or_404(pid)
    if not (p["creator_id"] == me()["id"] or is_club_admin()): abort(403)
    if request.method == "POST":
        polls.edit_texts(d, pid, request.form); d.commit()
        flash("Poll updated", "toast")
        return redirect("/polls/%d" % pid)
    return page(T["poll_edit"], tab="chat", p=p, qs=polls.questions(d, pid), admin_back="/polls/%d" % pid)
@app.route("/polls/<int:pid>/end", methods=["POST"])
@login_required
def poll_end(pid):
    d, p = _poll_or_404(pid)
    if not (p["creator_id"] == me()["id"] or is_club_admin()): abort(403)
    d.execute("UPDATE polls SET closed_at=? WHERE id=? AND closed_at=''", (stamp_pt(), pid)); d.commit()
    flash("Poll ended", "toast")
    return redirect("/polls/%d" % pid)
@app.route("/chat/polls")
@login_required
def chat_polls():
    import polls
    d = db(); polls.ensure(d)
    ch = parse_channel(request.args.get("c", ""))
    if not polls.enabled(ch) or not can_read(ch): abort(404)
    rows = [poll_summary(d, p) for p in polls.for_channel(d, ch)]
    open_ = sorted([s for s in rows if not s["closed"]], key=lambda s: s["voted"])
    done = [s for s in rows if s["closed"]]
    return page(T["chat_polls"], tab="chat", ch=ch, where=_thread_title(d, me(), ch), open_polls=open_, closed_polls=done, admin_back="/chat?c=%s" % ch)
@app.route("/api/polls/<int:pid>/draft")
@login_required
def poll_draft(pid):
    import polls, components
    d = db(); polls.ensure(d)
    ch = parse_channel(request.args.get("c", ""))
    p = polls.draft_for(d, pid, me()["id"], ch)
    if not p or not polls.enabled(ch) or not can_read(ch): return jsonify(error="gone"), 404
    return jsonify(id=p["id"], title=p["title"], html=str(components.poll_card(poll_summary(d, p), compact=True, vote=False)))
@app.route("/api/polls/sticky")
@login_required
def poll_sticky():
    """The bar(s) at the top of a chat: open polls, unanswered first."""
    import polls, components
    d = db(); polls.ensure(d)
    ch = parse_channel(request.args.get("c", ""))
    if not polls.enabled(ch) or not can_read(ch): return jsonify(html="")
    rows = [poll_summary(d, p) for p in polls.for_channel(d, ch)]
    rows = [s for s in rows if not s["closed"]]
    rows.sort(key=lambda s: s["voted"])
    unanswered = [s for s in rows if not s["voted"]]
    show = unanswered[:2] if unanswered else rows[:1]
    return jsonify(html="".join(str(components.poll_bar(s)) for s in show))
# ---------- Membership drawer on Going (soft; never blocks) ----------
MEMBERSHIP_START = dt.date(2026, 12, 1)
def _ensure_membership_ack(d):
    cols = {r[1] for r in d.execute("PRAGMA table_info(members)")}
    if "membership_ack" not in cols:
        d.execute("ALTER TABLE members ADD COLUMN membership_ack TEXT NOT NULL DEFAULT ''")
    if "membership_ack_at" not in cols:
        d.execute("ALTER TABLE members ADD COLUMN membership_ack_at TEXT NOT NULL DEFAULT ''")
def _membership_plan(d, practice):
    """The monthly membership that covers this practice and has a Club Assistant link (drop-ins hidden for now)."""
    import sportspay
    sport = sportspay._sport_for(d, practice["sport"] or "Water Polo")
    slug = sport["slug"] if sport else "water-polo"
    activity = (practice["activity_type"] or "practice").strip().lower() if "activity_type" in practice.keys() else "practice"
    for plan in sportspay.plans(d):
        if plan["active"] and plan["kind"] == "monthly" and (plan["external_url"] or "") and sportspay._covers(plan, slug, activity):
            if "audience" in plan.keys() and plan["audience"] in ("coaches", "specific"):
                continue
            return plan
    return None
def membership_prompt_for(d, m, practice, force=False):
    """What the Going drawer shows, or None. Skips anyone with a membership (or a pass that applies on its own)
    and anyone who already enabled it or said they're registered."""
    import clubadmin
    if not m or not practice or (m["role"] or "") == "system": return None
    _ensure_membership_ack(d)
    row = d.execute("SELECT membership_ack FROM members WHERE id=?", (m["id"],)).fetchone()
    today = today_pt()
    if not force:  # admins can preview the drawer (?try=membership) even with a membership
        if row and (row["membership_ack"] or ""): return None
        try:
            if clubadmin.has_monthly_membership(d, m["id"], today.isoformat()): return None
        except Exception:
            pass
    plan = _membership_plan(d, practice)
    if not plan: return None
    cents = clubadmin.plan_cents(d, plan, max(today, MEMBERSHIP_START)) or 0
    price = ("$%d/mo" % (cents // 100)) if cents and cents % 100 == 0 else (("$%.2f/mo" % (cents / 100)) if cents else "")
    start = "%s %d, %d" % (MEMBERSHIP_START.strftime("%B"), MEMBERSHIP_START.day, MEMBERSHIP_START.year)
    return {"show": True, "plan_id": plan["id"], "url": plan["external_url"], "price": price, "start": start,
            "before_start": today < MEMBERSHIP_START, "due_now": "Membership fees are due now."}
@app.context_processor
def membership_drawer_context():
    """The Going drawer is only on the page for people who may need it (no membership, not yet answered)."""
    try:
        m = me()
        if not m or (m["role"] or "") == "system": return {"membership_maybe": False}
        if g.get("_mem_maybe") is not None: return {"membership_maybe": g._mem_maybe}
        import clubadmin
        d = db(); _ensure_membership_ack(d)
        row = d.execute("SELECT membership_ack FROM members WHERE id=?", (m["id"],)).fetchone()
        maybe = not (row and (row["membership_ack"] or "")) and not clubadmin.has_monthly_membership(d, m["id"], today_pt().isoformat())
        g._mem_maybe = bool(maybe)
        return {"membership_maybe": g._mem_maybe}
    except Exception:
        return {"membership_maybe": False}
_MEMBERSHIP_DRAWER = '<dialog id=goingMemSheet class="botsheet modal"><div class=sheet><div class=grab aria-hidden=true></div>\n<p class="ty-caps rg-memkick">MEMBERSHIP</p>\n<h2 class=rg-memtitle>Membership fees are due <span data-mem-start>December 1, 2026</span>.</h2>\n<p class=rg-memcopy>Please enroll in the <b data-mem-price>$45/mo</b> membership now. <span data-mem-when></span></p>\n<p class=rg-memcopy>Club Assistant is only used for membership fees. You\'ll be marked Going either way.</p>\n<a class="rg-btn primary rg-wide" data-mem-enable href="#" target=_blank rel=noopener><span>Enroll in membership</span></a>\n<button type=button class="rg-btn secondary rg-wide" data-mem-registered>I\'ve already registered</button>\n<button type=button class="rg-btn ghost rg-wide" data-mem-later>Not now</button>\n</div></dialog>'
@app.route("/api/membership/prompt")
@login_required
def membership_prompt():
    d = db()
    pid = request.args.get("pid", type=int)
    practice = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone() if pid else None
    force = request.args.get("try") == "membership" and is_club_admin()
    out = membership_prompt_for(d, me(), practice, force=force)
    if not out: return jsonify({"show": False})
    if force: out["preview"] = True
    out["html"] = _MEMBERSHIP_DRAWER
    return jsonify(out)
@app.route("/membership/ack", methods=["POST"])
@login_required
def membership_ack():
    """Enable the membership (they're sent to Club Assistant) or say they're already registered. Either way they're
    marked Going by the normal Going save, and the drawer doesn't come back. Admins see it in pending payment checks."""
    import sportspay
    d = db(); _ensure_membership_ack(d)
    action = request.form.get("action") or ""
    if action not in ("enabled", "registered"): abort(400)
    pid = request.form.get("pid", type=int)
    practice = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone() if pid else None
    plan = _membership_plan(d, practice) if practice else None
    d.execute("UPDATE members SET membership_ack=?, membership_ack_at=? WHERE id=?", (action, stamp_pt(), me()["id"]))
    if plan:
        try:
            sportspay.record_check(d, me()["id"], pid, plan["id"],
                                   "Enabled monthly on Club Assistant from Going" if action == "enabled" else "Says already registered on Club Assistant")
        except Exception as exc:
            app.logger.warning("membership check not recorded: %s", exc)
    d.commit()
    return jsonify(ok=True)
@app.route("/notifications", methods=["GET", "POST"])
@login_required
def notifications():
    d = db(); m = d.execute("SELECT * FROM members WHERE id=?", (me()["id"],)).fetchone()
    if request.method == "POST":
        chosen = set(request.form.getlist("push"))
        prefs = notify_prefs(m)
        for key, _label in notify_types_for(m): prefs[key] = key in chosen
        choice = (request.form.get("practice_reminder") or "").strip()
        if choice in ("email", "inapp", "both", "off"):
            d.execute("UPDATE members SET notify_prefs=?, email_reminders=?, practice_reminder=? WHERE id=?",
                      (json.dumps(prefs), 1 if request.form.get("email_reminders") else 0, choice, m["id"]))
        else:
            d.execute("UPDATE members SET notify_prefs=?, email_reminders=? WHERE id=?", (json.dumps(prefs), 1 if request.form.get("email_reminders") else 0, m["id"]))
        import polls
        polls.ensure(d)
        d.execute("UPDATE members SET poll_email=? WHERE id=?", (1 if request.form.get("poll_email") else 0, m["id"]))
        d.execute("UPDATE members SET lineup_email=? WHERE id=?", (1 if request.form.get("lineup_email") else 0, m["id"]))
        d.execute("UPDATE members SET chat_email=? WHERE id=?", (1 if request.form.get("chat_email") else 0, m["id"]))
        d.commit(); flash("Notification settings saved."); return redirect("/notifications")
    poll_email = not ("poll_email" in m.keys() and m["poll_email"] == 0)
    lineup_email = not ("lineup_email" in m.keys() and m["lineup_email"] == 0)
    return page(T["notifications"], tab="notifications", types=notify_types_for(m), prefs=notify_prefs(m), email_on=wants_email_reminders(m), practice_reminder=practice_reminder_choice(m), poll_email=poll_email, lineup_email=lineup_email, chat_email=wants_chat_email(m))

# ---------- Regulars 2.0 flows (flows2.py) ----------
def _trial_active(m):
    tw = trial_window(m)
    return bool(tw and tw["active"])
def signup_needs(d, m, practice=None):
    """What the one-sheet sign-up still needs before this person can tap Going this practice."""
    if not m: return []
    if isinstance(practice, int):
        practice = d.execute("SELECT * FROM practices WHERE id=?", (practice,)).fetchone()
    return flows2.gate_needs(d, m, today_pt().isoformat(), _trial_active(m), practice)
def hold_reason(r):
    """Check-in: why a coach should hold someone at the deck. Empty when they're good to go."""
    d = db()
    cl = view_clearance(r)
    if not cl.get("ok"):
        why = (cl.get("reasons") or ["not cleared"])[0]
        if not (r["usawp_number"] or "").strip() and (r["usawp_status"] or "") != "verified": why = "USAWP missing"
        return "Not cleared · %s" % why
    if not flows2.accepted_waiver(d, r["id"]):
        return "Waiver not signed yet"
    return ""
app.jinja_env.globals.update(hold_reason=hold_reason, me_checked_in=me_checked_in)
def checkin_info(r, pid=None):
    """08.70 Check-in row: the status line and what they picked when they tapped Going (drop-in, pass, trial)."""
    hr = hold_reason(r)
    if hr: return {"sub": hr, "hold": hr, "pick": ""}
    d = db(); pick = ""
    if pid:
        row = d.execute("""SELECT pl.name, pl.kind FROM payment_checks c LEFT JOIN payment_plans pl ON pl.id=c.plan_id
            WHERE c.member_id=? AND c.practice_id=? ORDER BY c.id DESC LIMIT 1""", (r["id"], pid)).fetchone()
        if row and row["name"]: pick = row["name"]
    if pick:
        return {"sub": "Picked %s when going · board checks payment" % pick, "hold": "", "pick": pick}
    try:
        import clubadmin
        paying = clubadmin.has_monthly_membership(d, r["id"], today_pt().isoformat())
    except Exception:
        paying = False
    return {"sub": "Cleared · Paying member" if paying else "Cleared", "hold": "", "pick": ""}
app.jinja_env.globals.update(checkin_info=checkin_info)
def _write_going(d, pid, mid):
    prev = d.execute("SELECT going FROM rsvps WHERE practice_id=? AND member_id=?", (pid, mid)).fetchone()
    d.execute("INSERT INTO rsvps(practice_id,member_id,going) VALUES(?,?,1) ON CONFLICT DO UPDATE SET going=1, at=CURRENT_TIMESTAMP", (pid, mid))
    join_practice_chat(d, pid, mid)
    if not (prev and prev["going"] == 1):
        practice = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
        try: send_practice_signup(d, practice, d.execute("SELECT * FROM members WHERE id=?", (mid,)).fetchone())
        except Exception: app.logger.exception("signup confirmation failed")
def practice_flows(d, p):
    m = me()
    mine = d.execute("SELECT going FROM rsvps WHERE practice_id=? AND member_id=?", (p["id"], m["id"])).fetchone()
    going = bool(mine and mine["going"] == 1)
    needs = [] if going else signup_needs(d, m, p)
    hint = ""
    if needs:
        w = flows2.waiver(d)
        parts = (["USA Water Polo"] if "number" in needs else []) + (["club waiver"] if "waiver" in needs else []) + (["club documents"] if "docs" in needs else [])
        hint = "Requires " + " + ".join(parts)
    rides = flows2.rides_for(d, p["id"], m["id"]) if going else None
    wr = flows2.wrap(d, p["id"])
    return {"going": going, "gate_hint": hint, "rides": rides, "last_area": _last_ride_area(d, m), "seats_default": flows2.ride_defaults(m)["seats"],
            "seats_left": flows2.seats_left(d, rides["offer"]) if rides and rides["offer"] else 0,
            "in_window": flows2.ride_window(p, wall_pt()),
            "can_wrap": can_host_practice() and p["date"] <= today_pt().isoformat(), "closed": bool(wr and wr["closed_at"])}

@app.route("/practices/<int:pid>/signup", methods=["GET", "POST"])
@login_required
def practice_signup(pid):
    """05.15: one sheet for the insurance number and the club waiver, then Going."""
    d = db(); m = me()
    p = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
    if not p: abort(404)
    if p["cancelled"]: flash("This practice is cancelled."); return redirect("/practices/%d" % pid)
    needs = signup_needs(d, m, p)
    if request.method == "POST":
        action = request.form.get("action")
        if action == "trial" and "number" in needs:
            d.execute("""UPDATE members SET trial_acknowledged_at=? WHERE id=? AND (trial_acknowledged_at IS NULL OR trial_acknowledged_at='')
                AND (usawp_number IS NULL OR trim(usawp_number)='') AND COALESCE(usawp_status,'')!='verified'""", (dt.datetime.now().isoformat(timespec="seconds"), m["id"]))
            d.commit(); flash("Trial started. %d days to get your USA Water Polo membership." % TRIAL_DAYS, "toast")
            return redirect("/practices/%d/signup" % pid)
        if "number" in needs:
            num = (request.form.get("usawp_number") or "").strip()
            if not re.fullmatch(r"[0-9]{4,10}", num):
                flash("Membership number must be 4-10 digits."); return redirect("/practices/%d/signup" % pid)
            d.execute("UPDATE members SET usawp_number=? WHERE id=?", (num, m["id"]))
            d.execute("INSERT INTO usawp_submits(member_id, at) VALUES(?,?)", (m["id"], dt.datetime.now().isoformat(timespec="seconds")))
            create_verify_request(d, m["id"], update_pending=True)
        pending_docs = clubdocs.pending(d, m["id"]) if "docs" in needs else []
        if "waiver" in needs or pending_docs:
            typed = request.form.get("typed_name") or ""
            unchecked = ("waiver" in needs and not request.form.get("agree")) or any(not request.form.get("agree_doc_" + doc["key"]) for doc in pending_docs)
            if unchecked or not flows2.typed_name_ok(typed, m):
                d.commit()
                flash("Check each box and type your full name, including your last name, to sign."); return redirect("/practices/%d/signup" % pid)
            if "waiver" in needs:
                flows2.accept_waiver(d, m["id"], typed, pid)
            for doc in pending_docs:
                clubdocs.accept(d, doc, m["id"], typed, pid)
        d.commit()
        if signup_needs(d, me(), p):
            return redirect("/practices/%d/signup" % pid)
        if sportspay.require_rsvp(d) and not sportspay.decide(d, me(), p, today_pt().isoformat())["allow"]:
            session["pay_practice"] = pid
            return redirect("/practices/%d/participate" % pid)
        _write_going(d, pid, m["id"]); d.commit(); sync_practice_sheets(d)
        flash("You're going. Saved to your profile, so next time Going is one tap.", "toast")
        return redirect("/practices/%d" % pid)
    if not needs:
        return redirect("/practices/%d" % pid)
    tw = trial_window(m)
    trial_offer = not (m["trial_acknowledged_at"] or "") and not tw
    when = "%s · %s" % (fmt_d(p["date"]), fmt_span(p["start"], p["end"]))
    return page(flows2.SIGNUP, tab="flow", p=p, needs=needs, w=clubdocs.get(d, "waiver"), pending_docs=clubdocs.pending(d, m["id"]) if "docs" in needs else [],
                when=when, org=org_name(), trial_offer=trial_offer)

@app.route("/practices/<int:pid>/rides", methods=["GET", "POST"])
@login_required
def practice_rides(pid):
    """04.18 ride board (GET) and 04.23 / 04.25 actions (POST). Areas only. An exact pickup spot is shared by the driver
    with a matched rider, in the pickup window."""
    d = db(); m = me()
    p = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
    if not p: abort(404)
    if request.method == "GET":
        mine = d.execute("SELECT going FROM rsvps WHERE practice_id=? AND member_id=?", (pid, m["id"])).fetchone()
        going = bool(mine and mine["going"] == 1)
        rides = flows2.rides_for(d, pid, m["id"])
        return page(flows2.RIDE_BOARD, tab="flow", p=p, board=flows2.ride_board(d, pid, m), going=going, rd=rides,
                    seats_left=flows2.seats_left(d, rides["offer"]) if rides["offer"] else 0,
                    defaults=flows2.ride_defaults(m), last_area=_last_ride_area(d, m), when=fmt_d(p["date"]) + " · " + fmt_clock(p["start"]))
    back_to = "/practices/%d/rides" % pid if request.form.get("next") == "board" else ("/practices" if request.form.get("next") == "home" else "/practices/%d" % pid)
    going = d.execute("SELECT 1 FROM rsvps WHERE practice_id=? AND member_id=? AND going=1", (pid, m["id"])).fetchone()
    if not going: flash("Tap Going first to ask for or offer a ride."); return redirect(back_to)
    a = request.form.get("action"); now = dt.datetime.now().isoformat(timespec="seconds")
    if a in ("ask", "offer"):
        area = flows2.clean_area(request.form.get("area"))
        if not area:
            flash("Use a neighborhood or city, not a street address."); return redirect(back_to)
        back = 1 if request.form.get("back") else 0
        if a == "ask":
            d.execute("UPDATE ride_requests SET status='cancelled' WHERE practice_id=? AND rider_id=? AND status='open'", (pid, m["id"]))
            d.execute("INSERT INTO ride_requests(practice_id, rider_id, area, back, created) VALUES(?,?,?,?,?)", (pid, m["id"], area, back, now))
            for o in d.execute("SELECT m.* FROM ride_offers o JOIN members m ON m.id=o.driver_id WHERE o.practice_id=? AND o.status='open' AND o.driver_id!=?", (pid, m["id"])).fetchall():
                if flows2.ride_visible(o, m) and wants_push(o, "ride"): push_member(d, o, "ride", "%s needs a ride" % display_first(m), "%s · %s" % (area, fmt_d(p["date"])), "/practices/%d" % pid)
            flash("Asked. We'll tell you when a driver picks you up.", "toast")
        else:
            seats = max(1, min(6, request.form.get("seats", type=int) or 1))
            d.execute("""INSERT INTO ride_offers(practice_id, driver_id, area, seats, back, created) VALUES(?,?,?,?,?,?)
                ON CONFLICT(practice_id, driver_id) DO UPDATE SET area=excluded.area, seats=excluded.seats, back=excluded.back, status='open'""", (pid, m["id"], area, seats, back, now))
            flash("Thanks. Teammates who need a ride can see you're driving.", "toast")
    elif a == "pick":
        offer = d.execute("SELECT * FROM ride_offers WHERE practice_id=? AND driver_id=? AND status='open'", (pid, m["id"])).fetchone()
        rid = request.form.get("req_id", type=int)
        if not offer or flows2.seats_left(d, offer) < 1: flash("No seats left."); return redirect(back_to)
        asker = d.execute("SELECT m.* FROM ride_requests r JOIN members m ON m.id=r.rider_id WHERE r.id=? AND r.practice_id=?", (rid, pid)).fetchone()
        if not asker or not flows2.ride_visible(m, asker): flash("That request isn't open to you."); return redirect(back_to)
        d.execute("UPDATE ride_requests SET status='matched', driver_id=?, matched_at=? WHERE id=? AND practice_id=? AND status='open'", (m["id"], now, rid, pid))
        if d.execute("SELECT changes()").fetchone()[0]:
            rider = d.execute("SELECT m.* FROM ride_requests r JOIN members m ON m.id=r.rider_id WHERE r.id=?", (rid,)).fetchone()
            if rider and wants_push(rider, "ride"): push_member(d, rider, "ride", "Ride confirmed", "%s is picking you up for %s" % (display_first(m), fmt_d(p["date"])), "/practices/%d" % pid)
            flash("You're picking them up. Add a pickup spot so they know where to wait.", "toast")
        else:
            flash("Someone else already picked them up.")
    elif a == "spot":
        d.execute("UPDATE ride_requests SET pickup_note=? WHERE id=? AND practice_id=? AND driver_id=? AND status='matched'",
                  (" ".join((request.form.get("pickup_note") or "").split())[:120], request.form.get("req_id", type=int), pid, m["id"]))
        flash("Pickup spot saved. Only your rider sees it, starting 3 hours before practice.", "toast")
    elif a == "cancel":
        r = d.execute("SELECT * FROM ride_requests WHERE practice_id=? AND rider_id=? AND status IN ('open','matched') ORDER BY id DESC LIMIT 1", (pid, m["id"])).fetchone()
        if r:
            d.execute("UPDATE ride_requests SET status='cancelled' WHERE id=?", (r["id"],))
            if r["driver_id"]:
                drv = d.execute("SELECT * FROM members WHERE id=?", (r["driver_id"],)).fetchone()
                if drv and wants_push(drv, "ride"): push_member(d, drv, "ride", "Ride cancelled", "%s doesn't need a ride anymore" % display_first(m), "/practices/%d" % pid)
    elif a == "unoffer":
        d.execute("UPDATE ride_offers SET status='cancelled' WHERE practice_id=? AND driver_id=?", (pid, m["id"]))
        for r in d.execute("SELECT r.id, mm.* FROM ride_requests r JOIN members mm ON mm.id=r.rider_id WHERE r.practice_id=? AND r.driver_id=? AND r.status='matched'", (pid, m["id"])).fetchall():
            if wants_push(r, "ride"): push_member(d, r, "ride", "Your driver can't make it", "Your ride request is open again", "/practices/%d" % pid)
        d.execute("UPDATE ride_requests SET status='open', driver_id=NULL, pickup_note=NULL, matched_at=NULL WHERE practice_id=? AND driver_id=? AND status='matched'", (pid, m["id"]))
    d.commit()
    return redirect(back_to)
def _last_ride_area(d, m):
    saved = flows2.ride_defaults(m)["area"]
    if saved: return saved
    last = d.execute("SELECT area FROM ride_requests WHERE rider_id=? UNION ALL SELECT area FROM ride_offers WHERE driver_id=? LIMIT 1", (m["id"], m["id"])).fetchone()
    return last["area"] if last else ""

def _clock_short(t):
    return "%d:%02d" % ((t.hour - 1) % 12 + 1, t.minute)

@app.route("/practices/<int:pid>/leave-by")
@login_required
def leave_by_page(pid):
    """04.10 Leave-by planner. Your location is asked on the device and sent to /api/leave-by, which keeps it as your last location."""
    d = db(); m = me()
    p = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
    if not p or p["cancelled"]: abort(404)
    start, _end = practice_span(p)
    buf = int(m["leave_buffer"]) if "leave_buffer" in m.keys() and m["leave_buffer"] is not None else 5
    return page(flows2.LEAVE_BY, tab="flow", p=p, buffer=buf, arrive_label=_clock_short(start - dt.timedelta(minutes=buf)),
                when=fmt_d(p["date"]) + " · " + fmt_clock(p["start"]), dest=p["address"] or p["location"] or "")

_FORECAST_SEEN = {}  # (member, practice) → (unix time, last departure forecast); lets Home paint the drive card at once
FORECAST_FRESH = 15 * 60
def forecast_seen(member_id, pid):
    hit = _FORECAST_SEEN.get((member_id, pid))
    if not hit or time.time() - hit[0] > FORECAST_FRESH: return None
    return dict(hit[1], age=int(time.time() - hit[0]))
@app.route("/api/leave-by", methods=["POST"])
@login_required
def api_leave_by():
    """Forecast for 04.10. Only within 24h of the start. The origin becomes the member's last location (~100 m) unless turned off."""
    body = request.get_json(silent=True) or {}
    try:
        pid = int(body.get("id")); lat, lng = float(body.get("lat")), float(body.get("lng"))
    except (TypeError, ValueError):
        return jsonify(ok=False, error="input"), 400
    if not (-90 <= lat <= 90 and -180 <= lng <= 180): return jsonify(ok=False, error="input"), 400
    d = db(); m = me()
    save_last_location(d, m, lat, lng)
    p = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
    if not p: return jsonify(ok=False, error="practice"), 404
    p = ensure_map_coords(d, p)
    if p["lat"] is None or p["lng"] is None: return jsonify(ok=False, error="location")
    start, _end = practice_span(p)
    now = now_pt().replace(tzinfo=None)
    if not (now <= start <= now + dt.timedelta(hours=24)): return jsonify(ok=False, error="window")
    buf = int(m["leave_buffer"]) if "leave_buffer" in m.keys() and m["leave_buffer"] is not None else 5
    origin, dest = (lat, lng), (p["lat"], p["lng"])
    with route_purpose("leave_by"):
        plan = flows2.leave_plan(start, buf, lambda deps: drive_service.forecast(origin, dest, deps, now_pt()))
        # The home drive card only needs the drive forecast; skip the bike route there.
        bike = drive_service.once(origin, dest, "cycling", now_pt()) if body.get("bike") is not False else None
    if bike is None: bike_min, bike_est = None, True
    else:
        bike_min = bike.minutes if not bike.estimated else max(1, int(round(routing.haversine_km(origin, dest) * 1.3 / 16 * 60)))
        bike_est = bike.estimated
    pick = next((b for b in plan["bars"] if b["pick"]), None)
    _FORECAST_SEEN[(m["id"], pid)] = (time.time(), {"minutes": plan["minutes"], "leave_by": _clock_short(plan["leave_by"]),
        "leave_epoch": int(plan["leave_by"].replace(tzinfo=PT).timestamp()), "level": (pick or {}).get("level", ""), "estimated": plan["estimated"]})
    resp = jsonify(ok=True, leave_by=_clock_short(plan["leave_by"]), arrive_by=_clock_short(plan["arrive_by"]), buffer=buf,
                   leave_epoch=int(plan["leave_by"].replace(tzinfo=PT).timestamp()), level=(pick or {}).get("level", ""),
                   minutes=plan["minutes"], miles=round(routing.haversine_km(origin, dest) * 1.3 * 0.621, 1), estimated=plan["estimated"],
                   late_delta=plan["late_delta"], late_at=_clock_short(plan["late_at"]), bike_minutes=bike_min, bike_estimated=bike_est,
                   bars=[{"at": _clock_short(b["at"]), "minutes": b["minutes"], "level": b["level"], "pick": b["pick"]} for b in plan["bars"]])
    resp.headers["Cache-Control"] = "no-store"
    return resp

@app.route("/leave-by/settings", methods=["POST"])
@login_required
def leave_by_settings():
    d = db(); d.execute("UPDATE members SET leave_buffer=? WHERE id=?", (5 if request.form.get("buffer") else 0, me()["id"])); d.commit()
    nxt = request.form.get("next") or "/practices"
    return redirect(nxt if safe_return_path(urllib.parse.urlparse(nxt).path) else "/practices")

def _week_bounds(today=None):
    today = today or today_pt()
    start = today - dt.timedelta(days=today.weekday())
    return start, start + dt.timedelta(days=6)

def _avail_blocks(wins, sessions=None, fitmap=None):
    items = [(w["weekday"], flows2._hm(w["start"]), flows2._hm(w["end"]),
              {"cls": "free", "title": "Free %s %s" % (flows2.DAYS[w["weekday"]], flows2.clock_range(w["start"], w["end"]))}) for w in wins]
    for r in sessions or []:
        p = r["p"]; day = dt.date.fromisoformat(str(p["date"])[:10])
        a = flows2._hm(p["start"] or "19:00"); b = flows2._hm(p["end"] or p["start"] or "20:30")
        if a is None or b is None: continue
        items.append((day.weekday(), a, b, {"cls": "session" if r["fits"] else "conflict",
                      "title": "%s %s · %s%s" % (flows2.DAYS[day.weekday()], fmt_clock(p["start"]), practice_title(p), "" if r["fits"] else " · conflict")}))
    return flows2.grid_blocks(items)

@app.route("/availability", methods=["GET", "POST"])
@login_required
def availability():
    """09.06 My week + 09.08 edit a day. Windows per weekday; saving keeps Your week (avail_days) in step."""
    d = db(); m = me()
    if request.method == "POST":
        a = request.form.get("action")
        nxt = request.form.get("next") or "/calendar?when=availability"
        if not safe_return_path(urllib.parse.urlparse(nxt).path): nxt = "/calendar?when=availability"
        if a == "delete":
            d.execute("DELETE FROM avail_windows WHERE id=? AND member_id=?", (request.form.get("id", type=int), m["id"]))
        else:
            w = flows2.clean_window(request.form.get("weekday"), request.form.get("start"), request.form.get("end"))
            if not w:
                flash("Pick a day and an end time after the start."); return redirect(nxt)
            if a == "save" and request.form.get("id"):
                d.execute("UPDATE avail_windows SET weekday=?, start=?, end=? WHERE id=? AND member_id=?", w + (request.form.get("id", type=int), m["id"]))
            else:
                d.execute("INSERT INTO avail_windows(member_id, weekday, start, end) VALUES(?,?,?,?)", (m["id"],) + w)
        flows2.sync_days(d, m["id"]); d.commit(); flash("Saved", "toast")
        return redirect(nxt)
    return redirect("/calendar?when=availability", 301)

@app.route("/availability/fit")
@login_required
def availability_fit():
    """09.07 How your teams fit: this week's team sessions against your windows and away dates."""
    d = db(); m = me()
    a, b = _week_bounds()
    ps = d.execute("SELECT * FROM practices WHERE date BETWEEN ? AND ? ORDER BY date, start", (a.isoformat(), b.isoformat())).fetchall()
    origin = flows2.last_location(m, wall_pt(), max_age_h=None)
    def travel(p):
        if not origin: return None
        p = ensure_map_coords(d, p)
        return routing.estimate_minutes(origin, (p["lat"], p["lng"])) if p["lat"] is not None and p["lng"] is not None else None
    max_travel = int(m["max_travel"] or 0)
    fit = flows2.week_fit(d, m["id"], ps, travel, max_travel)
    for r in fit["rows"]:
        r["wd"] = dt.date.fromisoformat(str(r["p"]["date"])[:10]).weekday()
    wins = flows2.windows(d, m["id"])
    return page(flows2.AVAIL_FIT, tab="availability", fit=fit, blocks=_avail_blocks(wins, fit["rows"]), DAYS=flows2.DAYS, org=org_name(),
                max_travel=max_travel, travel_choices=flows2.TRAVEL_CHOICES, has_loc=bool(origin))

@app.route("/availability/travel", methods=["POST"])
@login_required
def availability_travel():
    n = request.form.get("max_travel", type=int) or 0
    d = db(); d.execute("UPDATE members SET max_travel=? WHERE id=?", (n if n in flows2.TRAVEL_CHOICES else 0, me()["id"])); d.commit()
    return redirect("/availability/fit")

@app.route("/availability/days", methods=["POST"])
@login_required
def availability_days():
    """Your week (A6 · 2): the days you usually come. Windows on days you unpick go too, so Your week stays one truth."""
    d = db(); m = me()
    picked = [x for x in flows2.DAYS if x in request.form.getlist("day")]
    for w in flows2.windows(d, m["id"]):
        if flows2.DAYS[w["weekday"]] not in picked:
            d.execute("DELETE FROM avail_windows WHERE id=? AND member_id=?", (w["id"], m["id"]))
    d.execute("UPDATE members SET avail_days=? WHERE id=?", (",".join(picked), m["id"]))
    d.commit(); flash("Saved", "toast")
    return redirect("/calendar?when=availability")
@app.route("/availability/away", methods=["GET", "POST"])
@login_required
def availability_away():
    """09.09 Away dates: a sheet over Calendar › Availability. GET redirects there with the sheet open."""
    d = db(); m = me()
    if request.method == "GET":
        return redirect("/calendar?when=availability&sheet=away", 301)
    if request.method == "POST":
        if request.form.get("action") == "delete":
            d.execute("DELETE FROM away_dates WHERE id=? AND member_id=?", (request.form.get("id", type=int), m["id"]))
        else:
            s0, e0 = parse_date(request.form.get("start_date")), parse_date(request.form.get("end_date")) or parse_date(request.form.get("start_date"))
            if not s0 or not e0 or e0 < s0:
                flash("Pick a start date, and an end on or after it."); return redirect("/calendar?when=availability&sheet=away")
            eid = request.form.get("id", type=int)
            if eid:  # Away dates (A6 · 3) edits a range in place and keeps its note
                d.execute("UPDATE away_dates SET start_date=?, end_date=? WHERE id=? AND member_id=?", (s0.isoformat(), e0.isoformat(), eid, m["id"]))
            else:
                d.execute("INSERT INTO away_dates(member_id, start_date, end_date, note) VALUES(?,?,?,?)",
                          (m["id"], s0.isoformat(), e0.isoformat(), " ".join((request.form.get("note") or "").split())[:60]))
        d.commit(); flash("Saved", "toast"); return redirect("/calendar?when=availability")

@app.route("/availability/auto", methods=["POST"])
@login_required
def availability_auto():
    d = db(); d.execute("UPDATE members SET auto_rsvp=? WHERE id=?", (1 if request.form.get("auto_rsvp") else 0, me()["id"])); d.commit()
    back = request.form.get("back") or ""
    return redirect(back if back.startswith("/calendar") and safe_return_path(urllib.parse.urlparse(back).path) else "/availability/fit")

def run_leave_alerts(d, now=None, recheck_min=14, nudge_min=5):
    """04.09 + 04.10 nudge. For going members with a recent saved location: when a practice enters its last 3 hours,
    push the leave-by time; re-check traffic about every 15 minutes and push again only if leave-by moves 5+ min.
    One routed call per member per check, inside the daily Mapbox cap; estimates never trigger a push."""
    now = wall_pt(now)
    sent = 0
    for p in d.execute("SELECT * FROM practices WHERE date=? AND COALESCE(cancelled,0)=0", (now.date().isoformat(),)).fetchall():
        start, _end = practice_span(p)
        if not (now < start <= now + dt.timedelta(hours=3)): continue
        p = ensure_map_coords(d, p)
        if p["lat"] is None or p["lng"] is None: continue
        for mem in d.execute("SELECT m.* FROM members m JOIN rsvps r ON r.member_id=m.id WHERE r.practice_id=? AND r.going=1", (p["id"],)).fetchall():
            origin = flows2.last_location(mem, now)
            if not origin or not wants_push(mem, "leave_by"): continue
            row = d.execute("SELECT * FROM leave_alerts WHERE member_id=? AND practice_id=?", (mem["id"], p["id"])).fetchone()
            if row and row["checked"] and now - dt.datetime.fromisoformat(row["checked"]) < dt.timedelta(minutes=recheck_min): continue
            with route_purpose("leave_by"):
                route = drive_service.once(origin, (p["lat"], p["lng"]), "driving-traffic", as_pt(now))
            stamp = now.isoformat(timespec="seconds")
            if route.estimated:
                d.execute("""INSERT INTO leave_alerts(member_id, practice_id, leave_by, checked) VALUES(?,?,?,?)
                    ON CONFLICT(member_id, practice_id) DO UPDATE SET checked=excluded.checked""", (mem["id"], p["id"], row["leave_by"] if row else None, stamp))
                continue
            buf = int(mem["leave_buffer"]) if mem["leave_buffer"] is not None else 5
            leave = start - dt.timedelta(minutes=buf + route.minutes)
            hm = leave.strftime("%H:%M")
            title = None
            if not row or not row["leave_by"]:
                title, body = "Leave by %s" % fmt_t(hm), "%s %s · about %d min with traffic" % (practice_title(p), fmt_clock(p["start"]), route.minutes)
            else:
                old = dt.datetime.combine(start.date(), dt.time(*map(int, row["leave_by"].split(":"))))
                if abs((leave - old).total_seconds()) >= nudge_min * 60:
                    title = "Leave by moved to %s" % fmt_t(hm)
                    body = "Traffic changed: %s now, was %s. %s %s." % ("earlier" if leave < old else "later", fmt_t(row["leave_by"]), practice_title(p), fmt_clock(p["start"]))
                else:
                    hm = row["leave_by"]
            d.execute("""INSERT INTO leave_alerts(member_id, practice_id, leave_by, checked) VALUES(?,?,?,?)
                ON CONFLICT(member_id, practice_id) DO UPDATE SET leave_by=excluded.leave_by, checked=excluded.checked""", (mem["id"], p["id"], hm, stamp))
            d.commit()
            if title:
                push_member(d, mem, "leave_by", title, body, "/practices/%d/leave-by" % p["id"]); sent += 1
    d.commit()
    return sent

def run_auto_rsvp_asks(d, now=None):
    """Auto-RSVP (09.07): from 7 PM the night before, ask members whose windows fit a session to confirm Going.
    Asks once per member per session, never RSVPs for them, skips away dates and anyone who already answered."""
    now = now or wall_pt()
    if now.hour < 19: return 0
    tomorrow = (now.date() + dt.timedelta(days=1)).isoformat()
    sent = 0
    for p in d.execute("SELECT * FROM practices WHERE date=? AND COALESCE(cancelled,0)=0", (tomorrow,)).fetchall():
        for mem in d.execute("""SELECT m.* FROM members m WHERE COALESCE(m.auto_rsvp,0)=1
                AND NOT EXISTS(SELECT 1 FROM rsvps r WHERE r.practice_id=? AND r.member_id=m.id)""", (p["id"],)).fetchall():
            if flows2.is_away(flows2.away(d, mem["id"]), tomorrow) or not flows2.fits(p, flows2.windows(d, mem["id"])): continue
            origin = flows2.last_location(mem, now, max_age_h=None)
            if origin and mem["max_travel"]:
                pp = ensure_map_coords(d, p)
                if pp["lat"] is not None and routing.estimate_minutes(origin, (pp["lat"], pp["lng"])) > int(mem["max_travel"]): continue
            if not claim_notice(d, mem["id"], "autorsvp:%d" % p["id"]): continue
            push_member(d, mem, "practice", "Going tomorrow?", "%s %s fits your week. Tap to confirm." % (practice_title(p), fmt_clock(p["start"])), "/practices/%d" % p["id"])
            sent += 1
    return sent

@app.route("/rides/settings", methods=["GET", "POST"])
@login_required
def ride_settings():
    """04.19 Me · Rides. Real settings only: offer by default, your area, seats. Areas are never street addresses."""
    d = db(); m = me()
    if request.method == "POST":
        area = flows2.clean_area(request.form.get("ride_area"))
        if (request.form.get("ride_area") or "").strip() and not area:
            flash("Use a neighborhood or city, not a street address."); return redirect("/rides/settings")
        seats = max(1, min(6, request.form.get("ride_seats", type=int) or 2))
        offer = 1 if request.form.get("ride_offer") else 0
        if offer and not area:
            flash("Add the area you drive from to offer rides."); return redirect("/rides/settings")
        wnb = 1 if (request.form.get("ride_wnb") and flows2.wnb_eligible(m)) else 0
        d.execute("UPDATE members SET ride_offer=?, ride_area=?, ride_seats=?, ride_wnb=? WHERE id=?", (offer, area, seats, wnb, m["id"]))
        d.commit(); flash("Saved", "toast"); return redirect("/rides/settings")
    return page(flows2.RIDE_SETTINGS, tab="rides", rs=flows2.ride_defaults(m))

def _cancel_rides_when_not_going(d, pid, mid):
    d.execute("UPDATE ride_requests SET status='cancelled' WHERE practice_id=? AND rider_id=? AND status IN ('open','matched')", (pid, mid))
    d.execute("UPDATE ride_requests SET status='open', driver_id=NULL, pickup_note=NULL WHERE practice_id=? AND driver_id=? AND status='matched'", (pid, mid))
    d.execute("UPDATE ride_offers SET status='cancelled' WHERE practice_id=? AND driver_id=?", (pid, mid))

@app.route("/practices/<int:pid>/wrap", methods=["GET", "POST"])
@login_required
def practice_wrap(pid):
    """08.10. Attended / no-show / walk-in, a private note for admins, an optional recap, then Close."""
    if not can_host_practice(): abort(403)
    d = db()
    p = d.execute("SELECT * FROM practices WHERE id=?", (pid,)).fetchone()
    if not p: abort(404)
    if request.method == "POST":
        note = (request.form.get("admin_note") or "").strip()[:2000]
        recap = " ".join((request.form.get("recap") or "").split())[:280]
        close = request.form.get("action") == "close"
        d.execute("INSERT INTO practice_wraps(practice_id, admin_note) VALUES(?,?) ON CONFLICT(practice_id) DO UPDATE SET admin_note=excluded.admin_note", (pid, note))
        if close:
            d.execute("UPDATE practice_wraps SET closed_by=?, closed_at=COALESCE(closed_at, ?) WHERE practice_id=?", (me()["id"], dt.datetime.now().isoformat(timespec="seconds"), pid))
        if recap:
            d.execute("UPDATE practice_wraps SET recap=? WHERE practice_id=?", (recap, pid))
            d.execute("INSERT INTO messages(member_id, body, channel) VALUES(?,?,?)", (me()["id"], recap, "practice:%d" % pid))
        d.commit()
        flash("Practice closed." if close else "Saved.", "toast")
        return redirect("/practices/%d/wrap" % pid)
    c = {"attended": 0, "no_show": 0, "walk_in": 0}
    going = {r[0] for r in d.execute("SELECT member_id FROM rsvps WHERE practice_id=? AND going=1", (pid,))}
    checked = {r[0] for r in d.execute("SELECT member_id FROM checkins WHERE practice_date=?", (p["date"],))}
    c = {"attended": len(checked), "no_show": len(going - checked), "walk_in": len(checked - going)}
    when = "%s · %s" % (fmt_d(p["date"]), fmt_span(p["start"], p["end"]))
    return page(flows2.WRAP, tab="", p=p, c=c, wr=flows2.wrap(d, pid), when=when)

def _save_doc_pdf():
    f = request.files.get("pdf")
    if not f or not f.filename:
        return ""
    data = f.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024: raise ValueError("PDF is larger than 10 MB.")
    if not data.startswith(b"%PDF"): raise ValueError("That file isn't a PDF.")
    os.makedirs(UPLOADS, exist_ok=True)
    name = "doc-%s.pdf" % secrets.token_hex(12)
    with open(os.path.join(UPLOADS, name), "wb") as out:
        out.write(data)
    return name
@app.route("/club-docs/<key>.pdf")
@login_required
def club_doc_pdf(key):
    doc = clubdocs.get(db(), key)
    fn = _stored_file(doc["pdf"]) if doc else None
    if not fn: abort(404)
    resp = send_from_directory(UPLOADS, fn, mimetype="application/pdf", max_age=3600)
    resp.headers["Cache-Control"] = "private, max-age=3600"
    return resp
@app.route("/manage/club/documents", methods=["GET", "POST"])
@admin_required
def club_documents():
    """Figma 62 · D1 Documents ‹ Club."""
    d = db(); clubdocs.ensure(d)
    if request.method == "POST":
        did = clubdocs.create(d, request.form.get("kind") or "custom", _person_name(me()))
        d.commit()
        return redirect("/manage/club/documents/%d?sheet=edit" % did)
    live, rest, missing = clubdocs.overview(d)
    return page(T["documents"], tab="admin", live=live, rest=rest, missing=missing, team=clubdocs.team_size(d))
@app.route("/manage/club/documents/<key>", methods=["GET", "POST"])
@admin_required
def club_document(key):
    """Figma 62 · D2 Document ‹ Documents, D3 edit sheet, D4 publish a new version."""
    d = db(); clubdocs.ensure(d)
    doc = clubdocs.get(d, key)
    if not doc: abort(404)
    if request.method == "POST":
        if request.headers.get("X-Autosave") == "1":
            try:
                clubdocs.set_required(d, key, request.form.get("required") == "1"); d.commit()
            except ValueError as exc:
                return jsonify({"ok": False, "toast": str(exc)})
            on = request.form.get("required") == "1"
            return jsonify({"ok": True, "toast": "Required before Going" if on else "Not required"})
        a = request.form.get("action") or ""
        try:
            if a in ("save", "publish"):
                doc = clubdocs.save(d, key, request.form, _person_name(me()), _save_doc_pdf(), publish=(a == "publish"))
                d.commit()
                flash(("Published · version %d" % doc["version"]) if a == "publish" else "Saved · no one re-signs", "toast")
            elif a == "remove":
                clubdocs.remove(d, key); d.commit(); flash("Removed", "toast")
                return redirect("/manage/club/documents")
            else:
                abort(400)
        except ValueError as exc:
            d.rollback(); flash(str(exc), "toast")
        return redirect("/manage/club/documents/%s" % key)
    team = clubdocs.team_size(d)
    return page(T["document"], tab="admin", doc=doc, team=team, not_signed=max(team - doc["signed"], 0),
                kinds=clubdocs.PRESETS, sources=clubdocs.SOURCES)
@app.route("/manage/club/documents/<key>/people")
@admin_required
def club_document_people(key):
    d = db(); doc = clubdocs.get(d, key)
    if not doc: abort(404)
    signed = request.args.get("f") != "not"
    return page(T["document_people"], tab="admin", doc=doc, signed=signed, people=clubdocs.signers(d, key, signed))
@app.route("/manage/club/waiver", methods=["GET", "POST"])
@admin_required
def manage_waiver():
    d = db()
    if request.method == "GET":
        return redirect("/manage/club/documents/waiver")
    if request.method == "POST":
        flows2.save_waiver(d, request.form.get("enabled"), request.form.get("title"), request.form.get("body"),
                           request.form.get("url"), request.form.get("bump"), _person_name(me()))
        d.commit(); flash("Waiver saved.", "toast"); return redirect("/manage/club/waiver")
    w = flows2.waiver(d)
    signed = d.execute("SELECT COUNT(DISTINCT member_id) FROM waiver_acceptances WHERE version=?", (w["version"],)).fetchone()[0]
    return page(flows2.WAIVER_ADMIN, tab="manage", w=w, signed=signed)

@app.route("/setup/week", methods=["GET", "POST"])
@login_required
def setup_week():
    """10.31. Optional: the days you can usually play. Practices on those days are marked as a fit."""
    d = db(); m = me()
    back = safe_return_path(session.get("setup_next") or "") or "/practices"
    if request.method == "POST":
        d.execute("UPDATE members SET avail_days=? WHERE id=?", (flows2.parse_days(request.form.getlist("day")), m["id"]))
        d.commit(); session.pop("setup_next", None); flash("Saved your week.", "toast")
        return redirect(back)
    picked = (m["avail_days"] or "").split(",")
    today = today_pt().isoformat()
    upcoming = d.execute("SELECT date FROM practices WHERE date>=? AND COALESCE(cancelled,0)=0 ORDER BY date LIMIT 20", (today,)).fetchall()
    fit = "We'll mark practices that fit your week."
    if picked and picked[0] and upcoming:
        n = sum(1 for r in upcoming if flows2.DAYS[dt.date.fromisoformat(r["date"]).weekday()] in picked)
        fit = "%d of the next %d practices fit." % (n, len(upcoming))
    return page(flows2.WEEK, tab="", days=flows2.DAYS, picked=picked, fit=fit, back=back)

@app.route("/setup/dismiss", methods=["POST"])
@login_required
def setup_dismiss():
    d = db(); d.execute("UPDATE members SET setup_dismissed=1 WHERE id=?", (me()["id"],)); d.commit()
    return redirect(request.referrer if safe_return_path(urllib.parse.urlparse(request.referrer or "").path) else "/practices")
def setup_card():
    m = me()
    if not m or ("setup_dismissed" in m.keys() and m["setup_dismissed"]): return None
    # Only for people who joined through the 2.0 sign-up (10.29–10.33), in their first two weeks.
    if not (m["birth_date"] or "") or not m["created"] or str(m["created"])[:10] < (today_pt() - dt.timedelta(days=14)).isoformat(): return None
    has_push = bool(db().execute("SELECT 1 FROM push_subscriptions WHERE member_id=? LIMIT 1", (m["id"],)).fetchone())
    steps = flows2.setup_steps(m, has_push)
    done = sum(1 for s in steps if s[1])
    return {"show": done < len(steps), "steps": steps, "done": done}
app.jinja_env.globals.update(setup_card=setup_card)

ensure_vapid()
start_scheduler()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5055)))
