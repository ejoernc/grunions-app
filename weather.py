"""Severe weather near a practice, from the US National Weather Service (api.weather.gov).

Free, no key; NWS asks for a User-Agent that names the app and a contact. Two sources:
  - official alerts in effect at the practice's pin (warnings, watches, advisories), and
  - the hourly forecast for that spot during the practice window (thunderstorms, heat, wind).
Every network call is wrapped: a failed lookup means "nothing found", never an error the club sees.
"""
import datetime as dt
import json
import re
import time
import urllib.request

API = "https://api.weather.gov"
USER_AGENT = "Regulars club app (weather tracking; contact: support@regulars.app)"

# Alert kinds worth a coach's attention for a practice in or near water.
ALERT_WORDS = ("thunderstorm", "tornado", "lightning", "heat", "wind", "air quality", "smoke", "dust",
               "hurricane", "tropical", "flood", "storm surge", "rip current", "high surf")
HEAT_F = 95          # forecast temperature at or above this during practice
WIND_MPH = 25        # forecast sustained wind at or above this during practice

try:
    from zoneinfo import ZoneInfo
    LOCAL = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover
    LOCAL = dt.timezone(dt.timedelta(hours=-8))
_MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                       "september", "october", "november", "december"), 1)}

_cache = {}          # url -> (fetched_at, data); points metadata barely changes, forecasts hourly


def _get(url, max_age=1800, timeout=10):
    hit = _cache.get(url)
    if hit and time.time() - hit[0] < max_age:
        return hit[1]
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/geo+json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    _cache[url] = (time.time(), data)
    return data


def _parse(ts):
    try:
        return dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def active_alerts(lat, lng):
    data = _get("%s/alerts/active?point=%.4f,%.4f" % (API, lat, lng), max_age=600)
    out = []
    for f in data.get("features") or []:
        p = f.get("properties") or {}
        out.append({"id": p.get("id") or f.get("id") or "", "event": p.get("event") or "Weather alert",
                    "headline": p.get("headline") or "", "severity": p.get("severity") or "",
                    "starts": _parse(p.get("onset") or p.get("effective")), "ends": _parse(p.get("ends") or p.get("expires"))})
    return out


def hourly_periods(lat, lng):
    point = _get("%s/points/%.4f,%.4f" % (API, lat, lng), max_age=7 * 86400)
    url = ((point.get("properties") or {}).get("forecastHourly")) or ""
    if not url:
        return []
    data = _get(url, max_age=1800)
    out = []
    for p in ((data.get("properties") or {}).get("periods")) or []:
        wind = [int(n) for n in re.findall(r"\d+", str(p.get("windSpeed") or ""))]
        out.append({"start": _parse(p.get("startTime")), "end": _parse(p.get("endTime")),
                    "text": p.get("shortForecast") or "", "temp_f": p.get("temperature") if (p.get("temperatureUnit") or "F") == "F" else None,
                    "wind_mph": max(wind) if wind else 0})
    return out


def _clock(hour, minute, ampm):
    return "%d%s %s" % (hour, "" if minute == 0 else ":%02d" % minute, ampm.upper())


def until_text(ends):
    """'until Dec 1, 10 PM' for an aware datetime, in club time."""
    if not ends:
        return ""
    t = ends.astimezone(LOCAL)
    return "until %s %d, %s" % (t.strftime("%b"), t.day, _clock(int(t.strftime("%I")), t.minute, t.strftime("%p")))


def short_detail(label, detail):
    """Make an alert's detail short. NWS headlines repeat the alert name and the office
    ('Flood Watch issued November 30 at 8:55PM PST until December 1 at 10:00PM PST by NWS San Diego CA'),
    so keep just 'until Dec 1, 10 PM'. Forecast details read as a phrase ('showers and thunderstorms during practice')."""
    detail = (detail or "").strip()
    if not detail:
        return ""
    if label and detail.lower().startswith(label.lower()):
        m = re.search(r"until (\w+) (\d+) at (\d+):(\d+)\s*(AM|PM)", detail, re.I)
        if not m or m.group(1).lower() not in _MONTHS:
            return ""
        return "until %s %d, %s" % (m.group(1)[:3].title(), int(m.group(2)), _clock(int(m.group(3)), int(m.group(4)), m.group(5)))
    return re.sub(r"\b[A-Z][a-z]+\b", lambda m: m.group(0).lower(), detail)


def hazards(lat, lng, start, end, alerts=None, periods=None):
    """What's coming during [start, end] (aware datetimes) at this spot. Each hazard is
    (key, label, detail); the key is stable so the same hazard isn't raised twice."""
    found, seen = [], set()

    def add(key, label, detail):
        if key not in seen:
            seen.add(key)
            found.append((key, label, detail))

    try:
        alerts = active_alerts(lat, lng) if alerts is None else alerts
    except Exception:
        alerts = []
    for a in alerts:
        name = a["event"].lower()
        if not any(w in name for w in ALERT_WORDS):
            continue
        if a["ends"] and a["ends"] < start:
            continue
        if a["starts"] and a["starts"] > end:
            continue
        add("alert:" + a["event"], a["event"], until_text(a["ends"]) or short_detail(a["event"], a["headline"]))
    try:
        periods = hourly_periods(lat, lng) if periods is None else periods
    except Exception:
        periods = []
    for p in periods:
        if not p["start"] or not p["end"] or p["end"] <= start or p["start"] >= end:
            continue
        text = p["text"].lower()
        if "thunder" in text:
            add("storms", "Thunderstorms in the forecast", "%s during practice" % p["text"])
        if p["temp_f"] is not None and p["temp_f"] >= HEAT_F:
            add("heat", "Extreme heat in the forecast", "%d°F during practice" % p["temp_f"])
        if p["wind_mph"] >= WIND_MPH:
            add("wind", "High wind in the forecast", "Wind up to %d mph during practice" % p["wind_mph"])
    return found
