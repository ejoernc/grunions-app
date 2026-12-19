"""Regulars 2.0 components — the single source for every repeated piece of UI.

Built from Figma file X1hA7Tpq3qoRN9fKMPEw3R, page 02 · Components. Each function names its Figma component.
Templates call these as Jinja globals (rg_*), and Python that builds HTML calls them directly, so changing a
component here changes it on every screen. Styles live in regulars/foundation.css under "Regulars 2.0 components".

Rules
- Colors only from the Figma palette (foundation.css). Pick a tone by name, never a hex.
- Icons come from ui.nav_icon at three sizes: sm 16 · md 20 · lg 24.
- A screen that needs something not listed here gets a new component here first, not one-off markup.
"""
from markupsafe import Markup, escape

TONES = ("sun", "sky", "tangerine", "lime", "aqua", "cobalt", "bubblegum", "grape", "cherry", "mango",
         "lavender", "sage", "blush", "stone", "graphite", "carbon")
CHIP_STATUS = ("going", "paid", "expiring", "notcleared", "cleared", "interested", "sport", "neutral")

# What color an event is (Figma 01 Foundations: sun = team, sky = swim/coach, lavender = Lineup,
# aqua = rides/trips, bubblegum = volunteer, mango = community, tangerine = admin / not cleared).
EVENT_TONE = {"practice": "sun", "scrimmage": "aqua", "game": "tangerine", "lineup": "lavender", "tournament": "lavender",
              "competition": "lavender", "trip": "aqua", "clinic": "aqua", "volunteer": "bubblegum",
              "fundraiser": "bubblegum", "social": "mango", "community": "mango", "cancelled": "graphite", "coaching": "sky"}


def _tone(t, default="graphite"):
    t = (t or "").lower()
    return t if t in TONES else default


EVENT_COLORS = (("sun", "Sun"), ("sky", "Sky"), ("tangerine", "Tangerine"), ("lime", "Lime"), ("aqua", "Aqua"),
                ("cobalt", "Blue"), ("bubblegum", "Bubblegum"), ("cherry", "Coral"), ("lavender", "Lavender"))


def event_tone(kind, cancelled=False, color=None):
    """An event's color: the one picked for it (Event color), else its type's color. Cancelled is graphite."""
    if cancelled:
        return "graphite"
    if color and color in dict(EVENT_COLORS):
        return color
    return EVENT_TONE.get((kind or "practice").lower(), "sun")


def row_color(row):
    try:
        return (row["color"] or "") if row is not None and "color" in row.keys() else ""
    except (KeyError, IndexError, AttributeError, TypeError):
        return (row or {}).get("color", "") if isinstance(row, dict) else ""


def _e(v):
    return escape(v if v is not None else "")


def _tag(href, klass, inner, extra=""):
    if href:
        return Markup('<a class="%s" href="%s"%s>%s</a>' % (klass, _e(href), extra, inner))
    return Markup('<div class="%s"%s>%s</div>' % (klass, extra, inner))


def icon(name, size="md"):
    """Icon / * (02 G). 20×20 stroke glyphs, rendered at sm 16, md 20 or lg 24."""
    import ui
    svg = ui.nav_icon(name).replace('class="nav3-glyph"', 'class="rg-glyph"')
    return Markup('<span class="rg-ic rg-ic-%s" aria-hidden=true>%s</span>' % (size if size in ("sm", "md", "lg") else "md", svg))


def chip(label, status="neutral"):
    """2.0 / Chip. going · paid · expiring · notcleared · cleared · interested · sport · neutral."""
    st = (status or "neutral").replace(" ", "").lower()
    st = st if st in CHIP_STATUS else "neutral"
    return Markup('<span class="rg-chip st-%s"><i></i>%s</span>' % (st, _e(label)))


def head(title, who="", sub=""):
    """Page header (Nav / Phone / Me · *): who + display title (no full stop, D-042)."""
    t = str(title or "")
    w = ('<div class=rg-who><b>%s</b>%s</div>' % (_e(who), ('<small>%s</small>' % _e(sub)) if sub else "")) if who else ""
    return Markup('<header class=rg-head>%s<h1 class=rg-title>%s</h1></header>' % (w, _e(t)))


def section(title, action_label="", action_href=""):
    """Section header (library 30:742): Heading/S title (one line) + optional action."""
    act = ('<a class=rg-secact href="%s">%s</a>' % (_e(action_href), _e(action_label))) if action_label else ""
    return Markup('<div class=rg-sec><h2>%s</h2>%s</div>' % (_e(title), act))


def section_count(title, count=None, action_label="", action_href="", action_attrs="", chevron=False):
    """2.0 / Section header, Figma 62 style (the small count is no longer shown). Action is an Edit / + Add link or button."""
    sup = ""  # The (04)-style count after section titles is off everywhere (Nov 16): titles stand alone.
    act = ""
    if action_label:
        lab = _e(action_label) + (Markup(icon("chevron_right", "sm")) if chevron else "")
        act = ('<a class=rg-secact href="%s"%s>%s</a>' % (_e(action_href), (" " + action_attrs) if action_attrs else "", lab)) if action_href \
            else '<button type=button class=rg-secact%s>%s</button>' % ((" " + action_attrs) if action_attrs else "", lab)
    return Markup('<div class=rg-sec><h2>%s%s</h2>%s</div>' % (_e(title), sup, act))


def seg(items, current):
    """Segmented control (library 30:1081). items = [(key, label, href)]. 40 high, segments share the width, selected is lime.
    The lime is one pill (rg-seg-slide) that slides to the tapped segment, like the main nav (D-101)."""
    return Markup('<nav class=rg-seg data-seg aria-label=View><span class=rg-seg-slide aria-hidden=true></span>%s</nav>' % "".join(
        '<a href="%s"%s>%s</a>' % (_e(h), ' class=on aria-current=page' if k == current else "", _e(l)) for k, l, h in items))


def seg_choice(name, items, value, autosubmit=False, label=""):
    """2.0 / Segmented control as a form field. items = [(value, label)]. Radios, so it works without JS
    and is keyboard-accessible; autosubmit saves on change (settings rows). label names the group for screen readers."""
    opts = "".join('<label><input type=radio name="%s" value="%s"%s%s><span>%s</span></label>' % (
        _e(name), _e(v), " checked" if v == value else "", " onchange=this.form.requestSubmit()" if autosubmit else "", _e(l))
        for v, l in items)
    return Markup('<div class="rg-seg rg-segform" role=radiogroup%s>%s</div>' % ((' aria-label="%s"' % _e(label)) if label else "", opts))


def apply_to(name, value, values=("this", "following", "all")):
    """Apply to (library Body / Form When & where and Body / Message · Show apply to): label over the 3-option
    Segmented control This event · Following · All. Shown only on a repeating event. values are the form's own
    three values in that order (when & where posts this/following/all; cancel and delete post once/following/all)."""
    items = list(zip(values, ("This event", "Following", "All")))
    return Markup('<div class=rg-input><span>Apply to</span>%s</div>' % seg_choice(name, items, value))


def map_unavailable(line="We can't show the map right now.", sub="Your week is below. Open a practice for directions.",
                    href="/practices?view=list", link="See the schedule"):
    """Map unavailable (library): pin bubble, one line, sub line, link; on the page background (D-032)."""
    return Markup('<section class=rg-mapmiss data-r2="map-unavailable" role=status>'
                  '<span class=rg-mapmiss-icon>%s</span>'
                  '<b>%s</b><small>%s</small>%s</section>' % (
                      icon("pin", "lg"), _e(line), _e(sub), ('<a href="%s">%s</a>' % (_e(href), _e(link))) if href else ""))


def month_divider(label, suffix=""):
    """Month divider (library): caps "DEC 2026" + hairline. Starts each month in a date-ordered list (D-032).
    label is "December 2026"; the screen shows "DEC 2026" and screen readers hear the full name."""
    parts = str(label or "").split()
    short = (parts[0][:3] + " " + " ".join(parts[1:])).strip().upper() if parts else ""
    full = (str(label) + (" · " + suffix if suffix else "")).strip()
    shown = short + (" · " + suffix.upper() if suffix else "")
    return Markup('<div class=rg-month role=separator aria-label="%s"><span aria-hidden=true>%s</span></div>' % (_e(full), _e(shown)))


def filter_chip(dialog_id, picked="", clear_href="", label="Filter"):
    """Chip that opens a filter sheet (library Chip 14:265). Nothing picked: the label. Picked: selected chip with
    check + the picked value + Remove (×), which clears it. Sits at the end of a chip row (filters(extra=...))."""
    if not picked:
        return Markup('<span class=rg-chipf><button type=button data-open-dialog="%s" aria-haspopup=dialog>%s</button></span>' % (_e(dialog_id), _e(label)))
    return Markup('<span class="rg-chipf on"><button type=button data-open-dialog="%s" aria-haspopup=dialog aria-label="%s: %s, change">%s%s</button>'
                  '<a href="%s" aria-label="Remove filter %s">%s</a></span>' % (
                      _e(dialog_id), _e(label), _e(picked), icon("check", "sm"), _e(picked), _e(clear_href), _e(picked), icon("close", "sm")))


def filters(items, current, label="Filter", extra=""):
    """Chip row (library Chip 14:265): items = [(key, label, href)]; href "dialog:<id>" makes a chip that opens that
    sheet; "picker:<input id>" opens the date picker on that input. 32 high (44 hit area), surface/raised;
    selected = brand fill + check, so selection never relies on color alone."""
    def one(k, l, h):
        if h.startswith("dialog:"):  # a chip that opens a sheet
            return '<button type=button data-open-dialog="%s">%s</button>' % (_e(h[7:]), _e(l))
        if h.startswith("picker:"):  # a chip that opens the date picker on that input straight away (Pick a date, D-129)
            return '<button type=button data-matfor="%s" aria-haspopup=dialog>%s</button>' % (_e(h[7:]), _e(l))
        return '<a href="%s"%s>%s%s</a>' % (_e(h), ' class=on aria-current=true' if k == current else "", icon("check", "sm") if k == current else "", _e(l))
    return Markup('<nav class=rg-filters data-seg aria-label="%s">%s</nav>' % (_e(label), "".join(one(k, l, h) for k, l, h in items) + str(extra)))


def day(label):
    """Day label above event rows (TUE 17)."""
    return Markup('<h3 class=rg-day>%s</h3>' % _e(label))


def label(text):
    """Caps section label (CLEARANCE, ACCOUNT, TUE 17)."""
    return Markup('<h3 class=rg-day>%s</h3>' % _e(text))


def event_line(href, title, sub="", tone="sun", badge="", cta=""):
    """Compact event line (Me · Calendar 09.03, Manage › Schedule 08.01). Team-colored, title + one line,
    ink pill on the right: an arrow, or a short action like Edit / Check in / Post."""
    b = ('<span class=rg-badge>%s</span>' % _e(badge)) if badge else ""
    pill = '<span class="rg-go%s"%s>%s</span>' % (" txt" if cta else "", "" if cta else " aria-hidden=true", _e(cta) if cta else "→")
    inner = '<span class=rg-txt><b>%s</b>%s</span>%s%s' % (_e(title), ('<small>%s</small>' % _e(sub)) if sub else "", b, pill)
    return _tag(href, "rg-event tone-%s" % _tone(tone, "sun"), inner)


def event_row(href, sport, title, meta="", count=None, count_label="GOING", tone="sun", chip_label=""):
    """Event row (library 30:58). One session in a day group or list: sport caps, one-line Heading/S title, meta,
    the count (Going upcoming / Went past) and a chevron. The count hides when nobody has answered.
    Cancelled is tone graphite with secondary text."""
    n = str(count).strip() if count is not None else ""
    cnt = ('<span class=rg-ercount><b>%s</b><small>%s</small></span>' % (_e(n), _e(count_label))) if n not in ("", "0") else ""
    top = '<span class=rg-ek>%s</span>%s' % (_e(sport), str(chip(chip_label, "neutral")) if chip_label else "")
    inner = '<span class=rg-erinfo><span class=rg-ertop>%s</span><b class=rg-ertitle>%s</b>%s</span>%s%s' % (
        top, _e(title), ('<small>%s</small>' % _e(meta)) if meta else "", cnt, icon("chevron_right") if href else "")
    return _tag(href, "rg-erow tone-%s" % _tone(tone, "sun"), inner)


def week_strip(days, prev_href="", next_href="", label="Week"):
    """Week strip (library 57:152) of seven Day (57:151): 44 wide pills spaced to fill. Day = (weekday caps, date,
    href, dot tone or "", state: "" / "today" / "selected"). Today is an outline, Selected a lime fill with ink type;
    the dot marks a day with events (a hint, the list below has the detail); days without one keep its space, so every
    date sits on the same line. Swipe left/right follows the finger and slides to the next/prev week (see app.py)."""
    def cell(wd, n, href, dot, state):
        # A day with nothing to open (Event page · Chat: a day without a practice) is not a link.
        tag = ('a', ' href="%s"' % _e(href)) if href else ('span', '')
        return '<%s class="rg-wday%s"%s%s><small>%s</small><b>%s</b>%s</%s>' % (
            tag[0], (" " + state) if state else "", tag[1], ' aria-current=date' if state == "selected" else "", _e(wd), _e(n),
            ('<i class="tone-%s" aria-hidden=true></i>' % _tone(dot, "sun")) if dot else '<i class=nodot aria-hidden=true></i>', tag[0])
    cells = "".join(cell(*d) for d in days)
    return Markup('<nav class=rg-weekstrip aria-label="%s" data-prev="%s" data-next="%s">%s</nav>' % (
        _e(label), _e(prev_href), _e(next_href), cells))


def month_bar(label, prev_href, next_href, month_value="", pick_href=""):
    """Month (Event page · Chat › Practice dates, A1 365:16239): Heading/S month + Chevron Down 16 that opens the month
    picker, then ‹ › ghost Icon buttons (44) that move a week. pick_href + YYYY-MM-01 is where a picked month goes."""
    pick = ('<input type=month value="%s" aria-label="Pick a month" data-monthgo="%s">' % (_e(month_value), _e(pick_href))) if pick_href else ""
    return Markup('<div class=rg-monthbar><label class=rg-monthpick><b>%s</b>%s%s</label>'
                  '<a class="rg-ibtn ghost" href="%s" aria-label="Previous week">%s</a><a class="rg-ibtn ghost" href="%s" aria-label="Next week">%s</a></div>' % (
                      _e(label), icon("chevron_down", "sm"), pick, _e(prev_href), icon("chevron_left"), _e(next_href), icon("chevron_right")))


def calendar_range(start_name, end_name, start="", end="", today="", note_id=""):
    """Body / Calendar · View=Range (library): Month ▾ and Year ▾ pills (open the month and year views) with ‹ ›,
    then a month grid of Calendar day (40 in a 44 hit area; today = outline, the picked ends = lime, the days
    between on a surface/raised band). Tap the first day, then the last. Two hidden inputs carry the dates; the
    script fills the grid and, with note_id, writes "N days away." into that element."""
    return Markup('<div class=rg-calpick data-start="%s" data-end="%s" data-today="%s" data-note="%s">'
                  '<input type=hidden name="%s" value="%s"><input type=hidden name="%s" value="%s">'
                  '<div class=rg-calnav><button type=button class=rg-calpill data-cal-view=month><b></b>%s</button>'
                  '<button type=button class=rg-calpill data-cal-view=year><b></b>%s</button><span class=rg-calspace></span>'
                  '<button type=button class=rg-calstep data-cal-step=-1 aria-label="Previous month">%s</button>'
                  '<button type=button class=rg-calstep data-cal-step=1 aria-label="Next month">%s</button></div>'
                  '<div class=rg-calgrid role=grid></div></div>' % (
                      _e(start), _e(end), _e(today), _e(note_id), _e(start_name), _e(start), _e(end_name), _e(end),
                      icon("chevron_down", "sm"), icon("chevron_down", "sm"), icon("chevron_left"), icon("chevron_right")))


def calendar_multi(name, dates=(), today="", note_id="", count_id=""):
    """Body / Calendar · View=Multi (Recipe / Skip dates): the same Month ▾ · Year ▾ · ‹ › and grid as
    calendar_range, but each tap toggles one day (lime). One hidden input carries the dates, comma separated; the
    script writes "Tap each date to skip. N selected." into note_id and N into count_id."""
    val = ",".join(dates)
    return Markup('<div class=rg-calpick data-multi=1 data-today="%s" data-note="%s" data-count="%s">'
                  '<input type=hidden name="%s" value="%s">'
                  '<div class=rg-calnav><button type=button class=rg-calpill data-cal-view=month><b></b>%s</button>'
                  '<button type=button class=rg-calpill data-cal-view=year><b></b>%s</button><span class=rg-calspace></span>'
                  '<button type=button class=rg-calstep data-cal-step=-1 aria-label="Previous month">%s</button>'
                  '<button type=button class=rg-calstep data-cal-step=1 aria-label="Next month">%s</button></div>'
                  '<div class=rg-calgrid role=grid></div></div>' % (
                      _e(today), _e(note_id), _e(count_id), _e(name), _e(val),
                      icon("chevron_down", "sm"), icon("chevron_down", "sm"), icon("chevron_left"), icon("chevron_right")))


CALENDAR_JS = """<script>(function(){if(window.grunionsCal){window.grunionsCal();return}
var MONTHS=["January","February","March","April","May","June","July","August","September","October","November","December"];
function iso(d){return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0")}
function parse(s){if(!s)return null;var p=s.split("-");return new Date(+p[0],+p[1]-1,+p[2])}
function multi(box){var inp=box.querySelector("input[type=hidden]"),today=box.dataset.today||iso(new Date()),view="days",
 picked=inp.value?inp.value.split(","):[],first=picked.slice().sort()[0],shown=parse(first||today);shown=new Date(shown.getFullYear(),shown.getMonth(),1);
 var page0=Math.floor(shown.getFullYear()/12)*12,grid=box.querySelector(".rg-calgrid"),pills=box.querySelectorAll(".rg-calpill b");
 function note(){inp.value=picked.slice().sort().join(",");var n=box.dataset.note&&document.getElementById(box.dataset.note);
  if(n)n.textContent="Tap each date to skip. "+picked.length+" selected.";var c=box.dataset.count&&document.querySelectorAll("[data-count-of='"+box.dataset.count+"']");
  if(c)c.forEach(function(x){x.textContent=picked.length+(picked.length===1?" date":" dates")});box.dispatchEvent(new CustomEvent("calchange",{bubbles:true}));}
 function draw(){pills[0].textContent=MONTHS[shown.getMonth()];pills[1].textContent=shown.getFullYear();grid.innerHTML="";grid.className="rg-calgrid "+view;
  if(view==="month"){MONTHS.forEach(function(m,i){var t=document.createElement("button");t.type="button";t.textContent=m.slice(0,3);if(i===shown.getMonth())t.className="on";
    t.onclick=function(){shown=new Date(shown.getFullYear(),i,1);view="days";draw()};grid.appendChild(t)});return}
  if(view==="year"){for(var y=page0;y<page0+12;y++){(function(y){var t=document.createElement("button");t.type="button";t.textContent=y;if(y===shown.getFullYear())t.className="on";
    t.onclick=function(){shown=new Date(y,shown.getMonth(),1);view="days";draw()};grid.appendChild(t)})(y)}return}
  var lead=(shown.getDay()+6)%7,n=new Date(shown.getFullYear(),shown.getMonth()+1,0).getDate();
  for(var i=0;i<lead;i++){var x=document.createElement("span");x.className="rg-calempty";grid.appendChild(x)}
  for(var dnum=1;dnum<=n;dnum++){var d=iso(new Date(shown.getFullYear(),shown.getMonth(),dnum)),c=document.createElement("button");c.type="button";c.textContent=dnum;c.dataset.day=d;
   var cls=["rg-cday"];if(d===today)cls.push("today");if(picked.indexOf(d)>=0){cls.push("selected");c.setAttribute("aria-pressed","true")}if(d<today)c.disabled=true;c.className=cls.join(" ");grid.appendChild(c)}}
 grid.addEventListener("click",function(ev){var c=ev.target.closest(".rg-cday");if(!c||c.disabled)return;var d=c.dataset.day,k=picked.indexOf(d);if(k>=0)picked.splice(k,1);else picked.push(d);draw();note()});
 box.addEventListener("click",function(ev){var st=ev.target.closest("[data-cal-step]"),vw=ev.target.closest("[data-cal-view]");
  if(st){var k=+st.dataset.calStep;if(view==="year")page0+=12*k;else if(view==="month")shown=new Date(shown.getFullYear()+k,shown.getMonth(),1);else shown=new Date(shown.getFullYear(),shown.getMonth()+k,1);draw()}
  if(vw){view=view===vw.dataset.calView?"days":vw.dataset.calView;page0=Math.floor(shown.getFullYear()/12)*12;draw()}});
 draw();note()}
function init(box){if(box.dataset.multi)return multi(box);var ins=box.querySelectorAll("input[type=hidden]"),a=ins[0],b=ins[1],today=box.dataset.today||iso(new Date()),
 view="days",shown=parse(a.value)||parse(today);shown=new Date(shown.getFullYear(),shown.getMonth(),1);var page0=Math.floor(shown.getFullYear()/12)*12;
 var grid=box.querySelector(".rg-calgrid"),pills=box.querySelectorAll(".rg-calpill b");
 function note(){var n=box.dataset.note&&document.getElementById(box.dataset.note);if(!n)return;
  if(a.value&&b.value){var k=Math.round((parse(b.value)-parse(a.value))/864e5)+1;n.textContent="Tap the first day, then the last. "+k+(k===1?" day":" days")+" away.";}
  else n.textContent="Tap the first day, then the last.";box.dispatchEvent(new CustomEvent("calchange",{bubbles:true}));}
 function draw(){pills[0].textContent=MONTHS[shown.getMonth()];pills[1].textContent=shown.getFullYear();grid.innerHTML="";grid.className="rg-calgrid "+view;
  if(view==="month"){MONTHS.forEach(function(m,i){var t=document.createElement("button");t.type="button";t.textContent=m.slice(0,3);
    if(i===shown.getMonth())t.className="on";t.onclick=function(){shown=new Date(shown.getFullYear(),i,1);view="days";draw()};grid.appendChild(t)});return}
  if(view==="year"){for(var y=page0;y<page0+12;y++){(function(y){var t=document.createElement("button");t.type="button";t.textContent=y;
    if(y===shown.getFullYear())t.className="on";t.onclick=function(){shown=new Date(y,shown.getMonth(),1);view="days";draw()};grid.appendChild(t)})(y)}return}
  var lead=(shown.getDay()+6)%7,n=new Date(shown.getFullYear(),shown.getMonth()+1,0).getDate(),s=a.value,e=b.value;
  for(var i=0;i<lead;i++){var x=document.createElement("span");x.className="rg-calempty";grid.appendChild(x)}
  for(var dnum=1;dnum<=n;dnum++){var d=iso(new Date(shown.getFullYear(),shown.getMonth(),dnum)),c=document.createElement("button");c.type="button";c.textContent=dnum;c.dataset.day=d;
   var cls=["rg-cday"];if(d===today)cls.push("today");if(d===s||d===e)cls.push("selected");if(s&&e&&d>s&&d<e)cls.push("inrange");
   if(s&&e&&s!==e&&d===s)cls.push("from");if(s&&e&&s!==e&&d===e)cls.push("to");c.className=cls.join(" ");
   if(d===s||d===e)c.setAttribute("aria-pressed","true");grid.appendChild(c)}}
 grid.addEventListener("click",function(ev){var c=ev.target.closest(".rg-cday");if(!c)return;var d=c.dataset.day;
  if(!a.value||b.value){a.value=d;b.value=""}else if(d<a.value){b.value=a.value;a.value=d}else b.value=d;draw();note()});
 box.addEventListener("click",function(ev){var st=ev.target.closest("[data-cal-step]"),vw=ev.target.closest("[data-cal-view]");
  if(st){var k=+st.dataset.calStep;if(view==="year")page0+=12*k;else if(view==="month")shown=new Date(shown.getFullYear()+k,shown.getMonth(),1);else shown=new Date(shown.getFullYear(),shown.getMonth()+k,1);draw()}
  if(vw){view=view===vw.dataset.calView?"days":vw.dataset.calView;page0=Math.floor(shown.getFullYear()/12)*12;draw()}});
 draw();note()}
function all(){document.querySelectorAll(".rg-calpick:not([data-ready])").forEach(function(b){b.dataset.ready=1;init(b)})}
window.grunionsCal=all;if(document.readyState!=="loading")all();else document.addEventListener("DOMContentLoaded",all);})();</script>"""


def group(label, inner, list_class="chatlist"):
    """A labelled group (Figma A5 Chat list): caps label (text/secondary) then its rows, gap 8. inner is safe HTML."""
    body = ('<div class=%s>%s</div>' % (list_class, inner)) if list_class else str(inner)
    return Markup('<section class=chatsec><p class=rg-day>%s</p>%s</section>' % (_e(label), body))


def event_tile(href, coin, title, clock, meridiem="", place="", people=(), going_n=0, tone="sun"):
    """Event tile · Wide (library Event tile): coin · name · ↗ / time (Display/M) / where ↔ who's going. No RSVP
    where the tile isn't for answering (the practice-chat card in Chat). Wide hugs its content (no 168 minimum, which
    is for Square tiles in a row). The whole tile is the link."""
    t = _tone(tone, "sun")
    who = str(attendance(people, going_n, t)) if going_n else ""
    return Markup('<a class="rg-etile tone-%s" href="%s"><span class=rg-ethead><span class=rg-etcoin>%s</span><b>%s</b>'
                  '<span class=rg-ecact aria-hidden=true>%s</span></span><span class=rg-etbody><span class=rg-ecwhen><b>%s</b>%s</span>'
                  '<span class=rg-etctx><small>%s</small>%s</span></span></a>' % (
                      t, _e(href), _e(coin), _e(title), icon("arrow_up_right", "sm"), _e(clock),
                      ('<span>%s</span>' % _e(meridiem)) if meridiem else "", _e(place), who))


def date_tile(weekday, day, tone="sun"):
    """Date tile (library 30:561). 48 square, radius md, the event type's tone with ink text (graphite when
    cancelled). Weekday caps over the day numeral; never wraps."""
    return Markup('<span class="rg-datetile tone-%s"><b>%s</b><span>%s</span></span>' % (_tone(tone, "sun"), _e(weekday), _e(day)))


_CHECK = '<svg width="14" height="14" viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M4.5 10.5L8.25 14.25L15.5 6.5" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>'


def _with_you(faces, n, you):
    """D-109: your face first and "You + 2" ("You’re" when it's only you). you = your initials, or True if unknown."""
    mine = [you] if isinstance(you, str) else []
    others = list(faces)
    if mine and you in others: others.remove(you)
    rest = max(int(n or 0), 1) - 1
    return mine + others[:3 - len(mine)], ("You + %d" % rest) if rest else "You’re"


def attendance(people=(), going_n=0, tone="sun", label="going", interested=(), interested_n=0, you="", you_in="going"):
    """Attendance (library 28:250): up to 3 faces (24, coin ring in the card's tone), then the number + label.
    Lineup events add an Interested group: dashed faces (Avatar XS Ring=Interested).
    you = your initials when you've answered (D-109); you_in = the group you're in (going | interested). That group
    reads "You + 2 going" / "You + 3 interested" with your face first ("You’re going" alone), which replaces the
    separate ✓ You're going line on cards."""
    def group(faces, n, lbl, cls):
        f = "".join('<i>%s</i>' % _e(p) for p in list(faces)[:3])
        return '<span class=rg-attgroup>%s<span class=rg-attn><b>%s</b> %s</span></span>' % (
            ('<span class="rg-faces3%s" aria-hidden=true>%s</span>' % (cls, f)) if f else "", _e(n), _e(lbl))
    if you and you_in == "interested":
        interested, interested_n = _with_you(interested, interested_n, you)
    elif you:
        people, going_n = _with_you(people, going_n, you)
    out = group(people, going_n, label, "") if (going_n or not interested_n) else ""
    if interested_n:
        out += group(interested, interested_n, "interested", " dashed")
    return Markup('<span class="rg-attend tone-%s">%s</span>' % (_tone(tone, "sun"), out))


def rsvp_bar_lineup(eid, mine, csrf_html, base_html="", back="/lineup", page=False, full=False, interest=False):
    """RSVP bar · Lineup (library 68:450): Interested (hand, dashed until chosen) · Going · Pass (D-037). Interested
    and Pass stay highlighted and tapping one again clears it; Going replaces the bar with "You're going". On the event page
    (page=True) Going stays a pill too, highlighted, so tapping it again deselects it. Going reads "Waitlist"
    when the event is full (or you're on it).
    interest=True: the event is at an open interest check (D-110), so the same pills answer it (/lineup/<id>/interest,
    choice=interested|going|pass). An interest answer can be changed but not cleared, so the picked pill stays put."""
    if interest:
        ans = {"going": "going", "waitlist": "going", "interested": "interested", "notgoing": "pass"}.get(mine or "", "")
        def opt(val, label, ic, cls="", extra=""):
            on = ans == val
            return '<button class="rg-rsvpopt%s%s" name=choice value="%s" aria-pressed="%s"%s>%s<span>%s</span></button>' % (
                cls, " on" if on else "", val, "true" if on else "false", extra, icon(ic, "sm"), label)
        # base_html carries the dates you already picked (hidden pick inputs) so answering here keeps them
        return Markup('<form method=post action="/lineup/%d/interest" class="rg-rsvp lineup">%s<input type=hidden name=action value=answer>%s%s%s%s</form>' % (
            int(eid), csrf_html, base_html, opt("interested", "Interested", "hand", " dashed"),
            opt("going", "Waitlist" if full and ans != "going" else "Going", "check"),
            opt("pass", "Pass", "close", " pass", ' aria-label="Pass, not going"')))
    if mine in ("going", "waitlist") and not page:
        return Markup('<span class=rg-rsvpdone>%s<span>%s</span></span>' % (icon("check", "sm"), "You’re going" if mine == "going" else "You’re on the waitlist"))
    picked = mine == "interested"
    passed = mine == "notgoing"
    gon = mine in ("going", "waitlist")
    glabel = "Waitlist" if (mine == "waitlist" or (full and not gon)) else "Going"
    return Markup('<form method=post action="%s" class="rg-rsvp lineup">%s%s<input type=hidden name=event_id value="%d"><input type=hidden name=back value="%s">'
                  '<button class="rg-rsvpopt dashed%s" name=action value="%s" aria-pressed="%s">%s<span>Interested</span></button>'
                  '<button class="rg-rsvpopt%s" name=action value="%s" aria-pressed="%s">%s<span>%s</span></button>'
                  '<button class="rg-rsvpopt pass%s" name=action value="%s" aria-pressed="%s" aria-label="Pass, not going">%s<span>Pass</span></button></form>' % (
                      ("/lineup/%d" % int(eid)) if page else "/lineup", csrf_html, base_html, int(eid), _e(back), " on" if picked else "", "clear" if picked else "interested",
                      "true" if picked else "false", icon("hand", "sm"), " on" if gon else "", "clear" if gon else "going",
                      "true" if gon else "false", icon("check", "sm"), glabel,
                      " on" if passed else "", "clear" if passed else "notgoing", "true" if passed else "false", icon("close", "sm")))


def rsvp_bar(pid, mine, csrf_html, base_html="", back="home"):
    """RSVP bar · Scheduled (library 28:610, D-019): Going · Pass from the card. Pass stays highlighted and
    tapping it again clears it. Going replaces the bar with “You're going” (undo on the event page)."""
    if mine == 1:
        return Markup('<span class=rg-rsvpdone>%s<span>You’re going</span></span>' % icon("check", "sm"))
    passed = mine == 0
    return Markup('<form method=post action="/practices/%d" class=rg-rsvp>%s%s<input type=hidden name=pid value="%d"><input type=hidden name=back value="%s">'
                  '<button class=rg-rsvpopt name=action value=going>%s<span>Going</span></button>'
                  '<button class="rg-rsvpopt%s" name=action value="%s" aria-label="Pass, not going" aria-pressed="%s">%s<span>Pass</span></button></form>' % (
                      int(pid), csrf_html, base_html, int(pid), _e(back), icon("check", "sm"),
                      " on" if passed else "", "clear" if passed else "notgoing", "true" if passed else "false", icon("close", "sm")))


def event_card(href, sport, title, clock, meridiem="", duration="", venue="", people=(), going_n=0, going=False,
               tone="sun", chip_label="", went=False, rsvp="", interested=(), interested_n=0, who_dialog="", image="", me="", mine=""):
    """Event card · Scheduled, Banner=Tone (library 28:623). Sport chip + ↗, Title, Display/S time, venue,
    attendance, then the RSVP bar (rsvp markup) or the answer: You went / chip_label (e.g. Event passed).
    Going (not yet past) has no answer line: attendance reads "You + 2 going" with your face first (D-109; me =
    your initials). mine = going | interested puts you in that group even where the pills stay (the Lineup event
    page): "You + 3 interested". href makes the whole card open the event; no href = on the event page (no ↗).
    duration is kept for callers; the card does not show it."""
    t = _tone(tone, "sun")
    title_html = ('<a class=rg-eclink href="%s">%s</a>' % (_e(href), _e(title))) if href else _e(title)
    act = ('<span class=rg-ecact aria-hidden=true>%s</span>' % icon("arrow_up_right", "sm")) if href else ""
    if going and went:
        answer = '<span class=rg-rsvpdone>%s<span>You went</span></span>' % icon("check", "sm")
    elif going:
        answer = ""  # D-109: "You + N going" in the attendance says it
    elif chip_label:
        answer = '<span class=rg-rsvpdone><span>%s</span></span>' % _e(chip_label)
    else:
        answer = str(rsvp or "")
    you_in = "going" if (going and not went) else (mine if mine in ("going", "interested") and not went else "")
    you = (me or True) if you_in else ""
    who = str(attendance(people, going_n, t, "went" if went else "going", interested, interested_n, you, you_in or "going")) if (going_n or interested_n or you) else ""
    if who and who_dialog:  # Attendance tap → Who's going sheet (library Attendance)
        who = '<button type=button class=rg-attbtn data-open-dialog="%s" aria-label="Who’s going">%s</button>' % (_e(who_dialog), who)
    resp = ('<span class=rg-ecresp>%s%s</span>' % (who, answer)) if (who or answer) else ""
    # Body = Info + Response. Banner=Image: the uploaded banner fills the card and the body is a glass panel inset 8.
    inner = ('<span class=rg-ectop><span class=rg-ecsport>%s</span>%s</span>'
             '<span class=rg-ecbody><span class=rg-ecinfo><b class=rg-ectitle>%s</b><span class=rg-ecwhen><b>%s</b>%s</span>%s</span>%s</span>') % (
        _e(sport), act, title_html, _e(clock), ('<span>%s</span>' % _e(meridiem)) if meridiem else "",
        ('<small class=rg-ecvenue>%s</small>' % _e(venue)) if venue else "", resp)
    style = (' style="background-image:url(&quot;%s&quot;)"' % _e(image)) if image else ""
    return Markup('<div class="rg-ecard tone-%s%s%s"%s>%s</div>' % (t, " going" if going else "", " img" if image else "", style, inner))


def row(title, sub="", href="", lead="", lead_tone="", trail="", chip_label="", chip_status="neutral",
        chevron=True, kind="settings", badge="", muted=False, extra="", live="", photo="", flat=False, chevron_icon="chevron_right", coins=()):
    """2.0 / List row (02 D). kind = settings (label/value/chevron) · person (52 avatar) · chat (avatar + time/badge).
    photo: an Avatar S photo (lead_tone avatar). flat: the row without its surface or side padding, a label with its
    value as meta (Event page · Practice details, A1 365:15451). chevron_icon: Slot/Chevron's icon (chevron_down on
    the Your answer row, which opens a sheet in place). coins: the Trailing Credential, a Sport dot per sport in its
    clearance color ([(label, status)], A1 365:15507), in the chevron's place."""
    lead_html = ""
    if lead or photo:
        if lead_tone in ("avatar", "icon"):  # Avatar S (32, initials) · Slot/Icon (48 circle, 20 icon) on surface/raised
            face = ('<img src="%s" alt="" loading=lazy decoding=async>' % _e(photo)) if photo else (lead if isinstance(lead, Markup) else _e(lead))
            lead_html = '<span class="rg-lead %s%s">%s</span>' % (lead_tone, " hasphoto" if photo else "", face)
        else:
            lt = _tone(lead_tone, "") if lead_tone else ""
            lead_html = '<span class="rg-lead%s">%s</span>' % (" tone-%s" % lt if lt else "", lead if isinstance(lead, Markup) else _e(lead))
    side = ""
    if chip_label:
        side += str(chip(chip_label, chip_status))
    if coins:
        side += '<span class=rg-coins>%s</span>' % "".join(str(sport_dot(lbl, st)) for lbl, st in coins)
        chevron = False
    if trail or badge:
        side += '<span class=rg-side>%s%s</span>' % (('<span class=rg-trail%s>%s</span>' % ((' data-live="%s"' % _e(live)) if live else "", _e(trail))) if trail else "",
                                                    ('<span class=rg-count>%s</span>' % _e(badge)) if badge else "")
    opens = (not href) and ("data-open-dialog" in (extra or "") or "data-open-request" in (extra or ""))  # opens a sheet: a button
    if (href or opens) and chevron and (kind == "settings" or (kind == "chat" and chevron == "always")):
        side += '<span class=rg-chev aria-hidden=true>%s</span>' % icon(chevron_icon)
    inner = '%s<span class=rg-txt><b>%s</b>%s</span>%s' % (lead_html, _e(title), ('<small>%s</small>' % _e(sub)) if sub else "", side)
    klass = "rg-row rg-%s%s%s" % (kind, " muted" if muted else "", " flat" if flat else "")
    if opens:
        return Markup('<button type=button class="%s"%s>%s</button>' % (klass, extra, inner))
    return _tag(href, klass, inner, extra)


def pick_row(title, sub="", name="", value="", selected=False):
    """List row · Trailing Slot/Check (library 13:600): one choice in a pick list (Insurance › Governing body, a sport's
    Venues). The whole row submits name=value in its form; the chosen one shows the lime check; no chevron."""
    side = '<span class=rg-side><span class=rg-pick aria-hidden=true>%s</span></span>' % icon("check") if selected else ""
    return Markup('<button type=submit class="rg-row rg-settings" name="%s" value="%s" aria-pressed="%s"><span class=rg-txt><b>%s</b>%s</span>%s</button>' % (
        _e(name), _e(value), "true" if selected else "false", _e(title), ('<small>%s</small>' % _e(sub)) if sub else "", side))


def submit_row(title, sub="", name="", value="", plus=False):
    """List row as a submit button (Make your own › What members fill in, 245:577): the row saves the form it sits in
    and opens what it names, so nothing typed above it is lost. plus = the Add row (Slot/Icon plus, no chevron)."""
    lead = '<span class="rg-lead icon">%s</span>' % icon("plus") if plus else ""
    side = "" if plus else '<span class=rg-chev aria-hidden=true>%s</span>' % icon("chevron_right")
    return Markup('<button type=submit class="rg-row rg-settings" name="%s" value="%s" formnovalidate>%s<span class=rg-txt><b>%s</b>%s</span>%s</button>' % (
        _e(name), _e(value), lead, _e(title), ('<small>%s</small>' % _e(sub)) if sub else "", side))


def place_field(name, label, value="", placeholder="", helper="", search_url="", hidden=()):
    """Input with the search icon that looks places up as you type (Group profile › City, D-128): the results show
    below as place_row()s; picking one fills the field and the hidden fields (region, country)."""
    hid = "".join('<input type=hidden name="%s" value="%s">' % (_e(k), _e(v)) for k, v in hidden)
    return Markup('%s%s<div class=rg-gcity data-city-results></div>' % (
        text_field(name, label, value, placeholder, "text", helper, 'maxlength=60 autocomplete=off data-city-search="%s"' % _e(search_url), lead_icon="search"), hid))


def auto_push(href):
    """Opens this data-push view in its sheet as the page loads (People › ?person=<id> after an edit saves)."""
    return Markup('<a href="%s" data-push data-autopush hidden aria-hidden=true tabindex=-1></a>' % _e(href))


def place_row(title, sub="", attrs=""):
    """List row as a button with no trailing slot: one result in a search list that fills a field (Group profile ›
    City, D-128). attrs carry the data the script copies into the form."""
    return Markup('<button type=button class="rg-row rg-settings" %s><span class=rg-txt><b>%s</b>%s</span></button>' % (
        attrs, _e(title), ('<small>%s</small>' % _e(sub)) if sub else ""))


CHEVRON = '<svg width="18" height="18" viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M8 5L13 10L8 15" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/></svg>'


def manage_tile(href, title, desc="", icon_html="", count=0, tone="info", tile="carbon", num=False):
    """Manage tile row (08 · Manage): colored icon tile, title, one line, count or chevron."""
    n = int(count or 0)
    right = ""
    if num or n:
        right += '<b class=tnum>%02d</b>' % (n if n < 100 else 99)
    if n:
        right += '<span class="mbadge %s">%s</span>' % (_e(tone), n if n < 100 else "99+")
    if not num and not n:
        right += '<span class=mchev aria-hidden=true>%s</span>' % CHEVRON
    return Markup('<a class="mrow mtile %s" href="%s"><span class=mico aria-hidden=true>%s</span><span class=grow><span class=mtitle>%s</span>%s</span>%s</a>' % (
        _e(tile or "carbon"), _e(href), Markup(icon_html or ""), _e(title), ('<span class=mdesc>%s</span>' % _e(desc)) if desc else "", right))


def _social_icon(title):
    t = (title or "").lower()
    if "coffee" in t:
        return "☕"
    if any(k in t for k in ("dinner", "drink", "beer", "bar")):
        return "🍻"
    if any(k in t for k in ("dessert", "ice cream")):
        return "🍦"
    if "potluck" in t or "food" in t:
        return "🍲"
    return "🎉"


def _social_title(title):
    t = str(title or "").strip().rstrip(".")
    for tail in (" before", " after"):
        if t.lower().endswith(tail):
            t = t[: -len(tail)]
    return t


def social_card(card, csrf_html, back="home", clock_label="", expanded=False):
    """Social card (library 30:261). Tone mango (event_tone("social")). Condensed until you join (one row: icon · when · place · going · Join);
    joining expands it (who's there, Joined, Directions). Condensed cards attach right above/below their practice."""
    when = "BEFORE PRACTICE" if card.get("when") == "before" else "AFTER PRACTICE"
    title = _social_title(card.get("title"))
    place = card.get("place") or ""
    pid = int(card.get("practice_id") or 0)
    form = ('<form method=post action="/practices/%d">%s<input type=hidden name=pid value="%d"><input type=hidden name=back value="%s"><input type=hidden name=slot value="%d">'
            % (pid, csrf_html, pid, _e(back), int(card.get("slot") or 1)))
    if not card.get("joined") and not expanded:
        n = len(card.get("people") or [])
        kicker = when + ((" · " + clock_label.upper()) if clock_label else "")
        # Condensed (library 30:261): one row — icon · when / title / N going · Join. Kicker and title truncate.
        return Markup('<div class="rg-social cond" data-social="%d-%d" data-when="%s"><span class=rg-socicon aria-hidden=true>%s</span>'
                      '<span class=rg-txt><span class=rg-sk>%s</span><b>%s</b><small>%d going</small></span>'
                      '%s<button class=rg-outline name=action value=social_join>Join</button></form></div>'
                      % (pid, int(card.get("slot") or 1), _e(card.get("when")), _social_icon(title), _e(kicker), _e(title + (" · " + place if place else "")), n, form))
    live = card.get("live")
    kicker = when + (" · HAPPENING NOW" if live else ((" · " + clock_label.upper()) if clock_label else ""))
    till = ('<span class=rg-live><i></i>Till %s</span>' % _e(clock_label)) if (live and clock_label) else ""
    people = card.get("people") or []
    addr = card.get("address") or ""
    q = __import__("urllib.parse").parse.quote(addr or place)
    join = ('<button class=rg-tonebtn name=action value=social_leave>%s<span>Joined</span></button>' % icon("check")
            if card.get("joined") else '<button class=rg-tonebtn name=action value=social_join><span>I\'m coming</span></button>')
    # Joined (library 30:263): when · Heading/M title · where · attendance · Joined + Directions (Button/Compact, on tone).
    return Markup('<div class="rg-social open" data-social="%d-%d" data-when="%s"><div class=rg-sotop><span class=rg-sk>%s</span>%s</div>'
                  '<b class=rg-sotitle>%s</b><div class=rg-sowhere><b>%s</b><small>%s %s</small></div>%s'
                  '<div class=rg-soacts>%s%s</form>'
                  '<a class=rg-tonebtn href="https://www.google.com/maps/search/?api=1&amp;query=%s" target=_blank rel=noopener>%s<span>Directions</span></a></div></div>'
                  % (pid, int(card.get("slot") or 1), _e(card.get("when")), _e(kicker), till, _e(title), _e(place + (" · " + addr if addr else "")),
                     "Then" if card.get("when") == "before" else "After", _e(card.get("practice") or "practice"),
                     str(attendance([x.get("initials") for x in people], len(people), "mango")) if people else "",
                     form, join, q, icon("arrow_up_right")))


def avatar(initials, size="xs", photo=""):
    """Avatar (library 28:236): XS 24 with the coin ring. Initials on surface/raised; photo when set. Never recolored."""
    face = ('<img src="%s" alt="" loading=lazy decoding=async>' % _e(photo)) if photo else _e(initials)
    return Markup('<span class="rg-avxs" aria-hidden=true>%s</span>' % face)


_CLOSE_SHEET = "var d=this.closest('dialog'); if(window.grunionsCloseSheet) grunionsCloseSheet(d); else d.close()"


def sheet(dialog_id, title, body, footer="", eyebrow="", form_action="", hidden="", method="post", sub="", form_id="", views="", upload=False):
    """Sheet (library 13:284): the shell for sheets — _Handle · _Header (caps eyebrow, Heading/M title that wraps,
    Close) · Body · _Footer. Compact = bottom sheet (top radius xl). body/footer/hidden are safe HTML.
    With form_action the whole shell is one form, so the footer's Primary submits it. views: sheet_view()s that push
    over the first view inside the same form (the form gets class pushed while one shows), so their fields submit too.
    upload: the form sends files (Group profile › Logo and Banner)."""
    head = ('<div class=rg-shhandle aria-hidden=true></div><div class=rg-shhead><div class=rg-shtitles>%s<h2>%s</h2>%s</div>'
            '<button type=button class=rg-shclose aria-label="Close" onclick="%s">%s</button></div>') % (
        ('<p>%s</p>' % _e(eyebrow)) if eyebrow else "", _e(title), ('<small>%s</small>' % _e(sub)) if sub else "", _CLOSE_SHEET, icon("close"))
    inner = '%s<div class=rg-shbody>%s</div>%s%s' % (head, body, ('<div class=rg-shfoot>%s</div>' % footer) if footer else "", views)
    # Focus goes to a field that asks for it (Body / Field); otherwise to the sheet itself, never to Close.
    focus = "" if "autofocus" in str(body) else " tabindex=-1 autofocus"
    if form_action:
        inner = '<form method=%s action="%s" class=sheet%s%s%s>%s%s</form>' % ("get" if method == "get" else "post", _e(form_action),
                                                                         " enctype=multipart/form-data" if upload else "",
                                                                         (' id="%s"' % _e(form_id)) if form_id else "", focus, hidden, inner)
    else:
        inner = '<div class=sheet%s>%s</div>' % (focus, inner)
    return Markup('<dialog class="botsheet modal rg-shell" id="%s">%s</dialog>' % (_e(dialog_id), inner))


def _ps_rows(rows, keep_sub=False):
    """Raised _Rows inside a person sheet group: (title, sub) or (title, sub, trail_html, href, meta, push)."""
    out = []
    for r in rows:
        t, sub = r[0], r[1]
        trail = r[2] if len(r) > 2 else ""
        href = r[3] if len(r) > 3 else ""
        meta = r[4] if len(r) > 4 else ""
        push = bool(r[5]) if len(r) > 5 else False  # open href inside the sheet (data-push) instead of leaving it
        inner = '<span class=rg-pstxt><b>%s</b>%s</span>%s%s' % (_e(t), ('<small>%s</small>' % _e(sub)) if (sub or keep_sub) else "",
                                                               ('<span class=rg-psmeta>%s</span>' % _e(meta)) if meta else "", trail or "")
        if href:
            inner += '<span class=rg-chev aria-hidden=true>%s</span>' % icon("chevron_right")
            out.append('<a class=rg-psrow href="%s"%s>%s</a>' % (_e(href), " data-push" if push else "", inner))
        else:
            out.append('<div class=rg-psrow>%s</div>' % inner)
    return "".join(out)


def people_list(rows):
    """Body / People · Mode=Seen (Recipe / Seen by): raised rows 8 apart, Avatar S · name · line. rows from row(..., lead_tone="avatar")."""
    return Markup('<div class="rg-list seenlist">%s</div>' % "".join(str(r) for r in rows))


def person_rows(rows):
    """Raised _Rows as in a person sheet group (also the check-in sheet's flag rows)."""
    return Markup(_ps_rows(rows, keep_sub=True))


def _ps_groups(groups):
    return "".join(str(person_group(label, Markup(_ps_rows(rows)))) for label, rows in groups if rows)


def person_sheet(role, name, initials_, photo="", lines=(), actions="", metrics=(), groups=(), action=None, manage=()):
    """Recipe / Person (library 161:7468 Teammate, 161:9875 Admin): what opens when you tap a person. Pushed into the
    sheet you tapped from (Back returns) or opened on its own. _Header: Back · caps role over Heading/M "Profile" ·
    optional text action (label, href) (admins' Edit) · Close. Body (gap 24): Identity (Avatar L 64 · Title name · Small lines) ·
    actions · then, for coaches and admins (manage given), About · Manage tabs with Manage selected (Body / Person
    161:7462). About = metrics and groups; Manage = manage groups. lines are plain text; actions and action are safe
    HTML; metrics = (value, label); groups = (label, rows), rows as in _ps_rows."""
    face = ('<img src="%s" alt="">' % _e(photo)) if photo else _e(initials_)
    head = ('<div class=rg-shhandle aria-hidden=true></div><div class=rg-shhead>'
            '<button type=button class=rg-shback data-sheet-back aria-label="Back">%s</button>'
            '<div class=rg-shtitles><p>%s</p><h2>Profile</h2></div>%s'
            '<button type=button class=rg-shclose aria-label="Close" onclick="%s">%s</button></div>') % (
        icon("chevron_left"), _e(role), ('<a class="rg-btn ghost rg-shaction" href="%s">%s</a>' % (_e(action[1]), _e(action[0]))) if action else "",
        _CLOSE_SHEET, icon("close"))
    who = '<div class=rg-pswho><span class=rg-psav>%s</span><div><h3>%s</h3>%s</div></div>' % (
        face, _e(name), "".join('<p>%s</p>' % _e(x) for x in lines if x))
    acts = ('<div class=rg-psacts>%s</div>' % actions) if actions else ""
    mets = ('<div class=rg-psmetrics>%s</div>' % "".join(str(metric(v, l, tone="surface")) for v, l in metrics)) if metrics else ""
    about = mets + _ps_groups(groups)
    if manage:
        tabs = ('<div class=rg-seg role=tablist data-pstabs><button type=button role=tab data-pstab=about aria-selected=false>About</button>'
                '<button type=button role=tab data-pstab=manage aria-selected=true class=on>Manage</button></div>')
        body = '%s<div class=rg-pspane data-pspane=about hidden>%s</div><div class=rg-pspane data-pspane=manage>%s</div>' % (
            tabs, about, _ps_groups(manage))
    else:
        body = about
    return Markup('%s<div class="rg-shbody rg-person-sheet">%s%s%s</div>' % (head, who, acts, body))


def more_button(dialog_id, label="More"):
    """The ⋯ disc in a compact Top bar; opens a Menu · Sheet (menu())."""
    return Markup('<button type=button class=rg-tbdisc data-open-dialog="%s" aria-label="%s">%s</button>' % (_e(dialog_id), _e(label), icon("more")))


def menu_item(label, icon_name, href="", attrs="", destructive=False, label_id=""):
    """Menu item (library 108:1050): 20 icon + verb label (Body), 44 tall. href = a link; otherwise a button with attrs
    (data-open-dialog=…, data-copy=…). Destructive (Cancel, Delete) uses the not-cleared text color and goes last."""
    inner = '%s<span class=rg-mlabel%s>%s</span>' % (icon(icon_name), (' id=%s' % _e(label_id)) if label_id else "", _e(label))
    cls = "rg-mitem destructive" if destructive else "rg-mitem"
    if href:
        return Markup('<a class="%s" href="%s" %s>%s</a>' % (cls, _e(href), attrs, inner))
    kind = "" if "type=submit" in attrs else "type=button "
    return Markup('<button %sclass="%s" %s>%s</button>' % (kind, cls, attrs, inner))


def menu(dialog_id, items, destructive="", main_id="", divider_id="", views=""):
    """Menu · Sheet (library 108:1141): the ⋯ menu on phones. Grabber, full-width items, no title; the destructive
    item goes last after a divider. items and destructive are menu_item() HTML. Max 7 items.
    main_id wraps the menu so pushed views (views, from sheet_view) can replace it inside the same sheet."""
    tail = ('<span class=rg-mdivider role=separator%s></span>%s' % ((' id=%s' % _e(divider_id)) if divider_id else "", destructive)) if destructive else ""
    body = '<div class=rg-shhandle aria-hidden=true></div>%s%s' % ("".join(str(i) for i in items), tail)
    if main_id:
        return Markup('<dialog class="botsheet modal rg-shell rg-menu" id="%s"><div class=sheet tabindex=-1><div id=%s role=menu>%s</div>%s</div></dialog>'
                      % (_e(dialog_id), _e(main_id), body, views))
    return Markup('<dialog class="botsheet modal rg-shell rg-menu" id="%s"><div class=sheet tabindex=-1 autofocus role=menu>%s</div></dialog>' % (_e(dialog_id), body))


def sheet_view(view_id, title, body, footer="", back_id="", form_action="", hidden="", title_id="", eyebrow=""):
    """A view pushed into an open Sheet (push, don't stack): _Handle · _Header (Back · caps eyebrow over title · Close)
    · Body · _Footer. Hidden until shown; with form_action the view is the form. body, footer and hidden are safe HTML."""
    head = ('<div class=rg-shhandle aria-hidden=true></div><div class=rg-shhead>'
            '<button type=button class=rg-shback%s aria-label="Back">%s</button><div class=rg-shtitles>%s<h2%s>%s</h2></div>'
            '<button type=button class=rg-shclose aria-label="Close" onclick="%s">%s</button></div>') % (
        (' id=%s' % _e(back_id)) if back_id else "", icon("chevron_left"), ('<p>%s</p>' % _e(eyebrow)) if eyebrow else "",
        (' id=%s' % _e(title_id)) if title_id else "", _e(title), _CLOSE_SHEET, icon("close"))
    inner = '%s<div class=rg-shbody>%s</div>%s' % (head, body, ('<div class=rg-shfoot>%s</div>' % footer) if footer else "")
    if form_action:
        return Markup('<form method=post action="%s" id=%s class=rg-view hidden>%s%s</form>' % (_e(form_action), _e(view_id), hidden, inner))
    return Markup('<div id=%s class=rg-view hidden>%s</div>' % (_e(view_id), inner))


def pushed_view(title, body, footer="", eyebrow="", form_action="", hidden=""):
    """A view a data-push link loads into the sheet it sits in (push, don't stack): _Handle · _Header (Back that pops
    the view · caps eyebrow over title · Close) · Body · _Footer. With form_action the view is one form."""
    head = ('<div class=rg-shhandle aria-hidden=true></div><div class=rg-shhead>'
            '<button type=button class=rg-shback data-sheet-back aria-label="Back">%s</button><div class=rg-shtitles>%s<h2>%s</h2></div>'
            '<button type=button class=rg-shclose aria-label="Close" onclick="%s">%s</button></div>') % (
        icon("chevron_left"), ('<p>%s</p>' % _e(eyebrow)) if eyebrow else "", _e(title), _CLOSE_SHEET, icon("close"))
    inner = '%s<div class=rg-shbody>%s</div>%s' % (head, body, ('<div class=rg-shfoot>%s</div>' % footer) if footer else "")
    if form_action:
        return Markup('<form method=post action="%s" class=rg-pushform>%s%s</form>' % (_e(form_action), hidden, inner))
    return Markup(inner)


def person_group(label, body):
    """A person sheet group (library 161:7462): caps label over raised rows. body is safe HTML (person_rows, choice)."""
    return Markup('<section class=rg-psgroup>%s%s</section>' % (('<p class=rg-day>%s</p>' % _e(label)) if label else "", body))


def sheet_footer(primary, value="", name="action", cancel="Cancel", tone="primary", pushed=False, swap="", back=False, note=""):
    """_Footer (library 13:651): Secondary (Cancel on the first view, Back on a pushed one) hugs its label;
    Primary fills the rest and carries the result. tone=danger for Delete/Remove.
    note: the _Footer Helper, a centered Small line over the buttons (Check insurance: "Saving marks it checked by you today").
    pushed=True: a view pushed inside a form sheet — Back (data-view-back) returns, Primary (data-view-done) keeps the pick.
    back=True: a data-push view that is its own form — Back pops the view (data-sheet-back), Primary submits."""
    if pushed:
        return Markup('<div class=rg-shacts><button type=button class="rg-btn secondary" data-view-back>Back</button>'
                      '<button type=button class="rg-btn primary" data-view-done>%s</button></div>' % _e(primary))
    sec = ('<button type=button class="rg-btn secondary" onclick="%s">%s</button>' % (_CLOSE_SHEET, _e(cancel))) if cancel else ""
    if back: sec = '<button type=button class="rg-btn secondary" data-sheet-back>Back</button>'
    sec = str(swap) + sec  # swap: a hidden secondary (e.g. Remove when editing) the page shows in Cancel's place
    return Markup('%s<div class=rg-shacts>%s<button class="rg-btn %s" name="%s" value="%s">%s</button></div>' % (
        sheet_note(note) if note else "", sec, "danger" if tone == "danger" else "primary", _e(name), _e(value), _e(primary)))


def sheet_note(text, note_id=""):
    """_Footer Helper: a centered Small line over a sheet's buttons. note_id lets a script show or hide it."""
    return Markup('<p class=rg-shnote%s>%s</p>' % ((' id="%s"' % _e(note_id)) if note_id else "", _e(text)))


def segment_meter(done, total, label=""):
    """Segment meter (library 156:134): progress in 3 to 5 steps, 8 tall segments 4 apart, the done ones in lime.
    First Going shows one segment per step. label names the progress for screen readers ("Step 1 of 3")."""
    total = max(1, min(5, int(total)))
    segs = "".join('<i%s></i>' % (" class=on" if n < done else "") for n in range(total))
    return Markup('<div class=rg-meter role=img aria-label="%s">%s</div>' % (_e(label or "%d of %d" % (done, total)), segs))


def sheet_intro(text, intro_id=""):
    """Body / Intro: the line that opens a sheet's body (First Going · 1 Insurance, Add your number): Body, text/secondary.
    intro_id lets a script fill it (the check-in sheet)."""
    return Markup('<p class=rg-shintro%s>%s</p>' % ((' id="%s"' % _e(intro_id)) if intro_id else "", _e(text)))


def field_status(label, status, text):
    """An Input's Result line (Check insurance › valid until): Status pill, then a Small line in text/secondary, 8 apart."""
    return Markup('<div class=rg-fieldstatus>%s<small>%s</small></div>' % (status_pill(label, status), _e(text)))


def record_check_fields(fields, values, sexes=(), name="", status=None):
    """Recipe / Association · Check (Person · Check insurance, 315:38692) and Add your number (315:39270): an
    association's typed fields as Inputs. fields from records.fields(); values {key: value}. Field names are f_<key>.
    text/number: Input (the number field says where to look it up); choice: Segmented control up to 3 options, a
    select past that; multi: chips; date: date Input, and the valid-until field shows status = (label, status, text).
    A sex field with no choices of its own takes sexes (the sport's options). Returns one Markup per field."""
    out = []
    for f in fields:
        key, label, kind, role = f["key"], f["label"], f["kind"], f.get("role", "")
        v = str(values.get(key) or "")
        n = "f_%s" % key
        choices = list(f.get("choices") or ())
        if role == "sex":
            opts = [(a, b) for a, b in sexes] if not choices else [(c, c) for c in choices]
            out.append(select_field(n, label, [("", "Choose")] + opts, v,
                                    helper="As %s’s records show it. Each governing body has its own options." % name if name else ""))
        elif kind == "date":
            box = text_field(n, label, v[:10], type="date", trail_icon="calendar")
            if role == "expires" and status:
                box = Markup('<div class=rg-fieldgroup>%s%s</div>' % (box, field_status(*status)))
            out.append(box)
        elif kind == "choice" and choices and len(choices) <= 3:
            out.append(seg_choice(n, [(c, c) for c in choices], v, label=label))
        elif kind == "choice":
            out.append(select_field(n, label, [("", "Choose")] + [(c, c) for c in choices], v))
        elif kind == "multi":
            out.append(question(label, chip_picks(n, [(c, c) for c in choices], [x for x in v.split("\n") if x])))
        else:
            helper = ("Look it up on %s’s site, then fix anything that differs" % name) if role == "number" and name else ""
            out.append(text_field(n, label, v, attrs="autocomplete=off maxlength=40" + (" inputmode=numeric" if kind == "number" else ""), helper=helper))
    return out


def text_area(name, label, value="", helper="", placeholder="", maxlength=4000, autofocus=True):
    """Input · Lines=Multi (library 13:38): persistent label, min 112 field that grows, Body value, helper below.
    In a sheet the field auto-focuses (Body / Field)."""
    return Markup('<label class=rg-input><span>%s</span><textarea name="%s" rows=4 maxlength=%d placeholder="%s"%s>%s</textarea>%s</label>' % (
        _e(label), _e(name), int(maxlength), _e(placeholder), " autofocus" if autofocus else "", _e(value), ('<small>%s</small>' % _e(helper)) if helper else ""))


def text_field(name, label, value="", placeholder="", type="text", helper="", attrs="", error=False, trail_icon="", lead_icon=""):
    """Input · Lines=Single (library 42:204): persistent label (Small/Strong), 48 field on surface/raised with a
    border/control line, Body value, helper below. attrs: required, inputmode=numeric, maxlength=…
    error: State=Error (2px status border, helper in the status color). trail_icon: e.g. chevron_down on a date.
    lead_icon: the leading icon of a search field (search), 20 at 16 in, value 8 after it."""
    if type in ("date", "month") and not trail_icon:  # Input trailing icon (library 13:38): a date shows the chevron
        trail_icon = "chevron_down"
    field = '<input type="%s" name="%s" value="%s" placeholder="%s" %s>' % (_e(type), _e(name), _e(value), _e(placeholder), attrs)
    if type == "search":  # every search field gets a clear (×) at the right once something is typed (D-108)
        field = '<span class="rg-field%s">%s%s<button type=button class=rg-fieldclear aria-label="Clear search"%s>%s</button></span>' % (
            " lead" if lead_icon else "", icon(lead_icon) if lead_icon else "", field, "" if value else " hidden", icon("close"))
    elif lead_icon:
        field = '<span class="rg-field lead">%s%s</span>' % (icon(lead_icon), field)
    elif trail_icon:
        field = '<span class=rg-field>%s%s</span>' % (field, icon(trail_icon))
    return Markup('<label class="rg-input%s"><span>%s</span>%s%s</label>' % (
        " error" if error else "", _e(label), field, ('<small>%s</small>' % _e(helper)) if helper else ""))


def confirm(dialog_id, question, body, primary, form_action="", hidden="", cancel="Keep it", name="action", value="", tone="danger",
            cancel_value=""):
    """Confirm dialog (Sheet presentation=Dialog + Body / Message, library 109:2198): 360 centered, the title is the
    question, one or two sentences on what happens, then Secondary (Keep it / Cancel) and the verb. body is safe HTML
    (message + optional field). Opening one closes the sheet it came from (push, don't stack)."""
    # cancel_value: the secondary answers too (e.g. Decline a request) instead of only closing
    second = ('<button class="rg-btn secondary" name="%s" value="%s">%s</button>' % (_e(name), _e(cancel_value), _e(cancel))) if cancel_value else \
        ('<button type=button class="rg-btn secondary" onclick="%s">%s</button>' % (_CLOSE_SHEET, _e(cancel)))
    foot = ('<div class=rg-shfoot><div class=rg-shacts>%s'
            '<button class="rg-btn %s" name="%s" value="%s">%s</button></div></div>') % (
        second, "danger" if tone == "danger" else "primary", _e(name), _e(value), _e(primary))
    inner = '<div class=rg-shhead><div class=rg-shtitles><h2>%s</h2></div></div><div class=rg-shbody>%s</div>%s' % (_e(question), body, foot)
    focus = "" if "autofocus" in str(body) else " tabindex=-1 autofocus"
    return Markup('<dialog class="modal rg-shell rg-confirm" id="%s"><form method=post action="%s" class=sheet%s>%s%s</form></dialog>' % (
        _e(dialog_id), _e(form_action), focus, hidden, inner))


def announcement(author, message, ago="", initials=""):
    """Announcement (library 31:216): a coach or admin post on the schedule. Avatar XS · author · time, then the message."""
    return Markup('<div class=rg-ann><div class=rg-anntop>%s<b>%s</b>%s</div><p>%s</p></div>' % (
        avatar(initials), _e(author), ('<small>%s</small>' % _e(ago)) if ago else "", _e(message)))


def practice_actions(href, label="Practice Chat", count=0, more_href=""):
    """2.0 / Practice actions (02 H, 2143:155580): full-width Practice Chat button under Going / Not going.
    The split menu (the down-arrow half) is parked until it has real options; more_href is kept for callers."""
    badge = ('<span class=rg-pabadge>%s</span>' % _e(count)) if count else ""
    return Markup('<div class=rg-pactions><a class=rg-pamain href="%s">%s<span>%s</span>%s</a></div>' % (
        _e(href), icon("chat"), _e(label), badge))


def live_results_open():
    """D-108: start of the block a live search bar (form data-live) swaps as you type. Lays out as if absent
    (display:contents), so the page's own gaps still apply. Close with live_results_close()."""
    return Markup('<div data-live-results aria-live=polite>')


def live_results_close():
    return Markup('</div>')


def search_field(input_id, placeholder, action_href="", action_icon="settings", clear_id="", value="", name="", attrs=""):
    """2.0 / Search field (02 C, 349:617): graphite pill, search icon, input, lime round action.
    D-108: always has the clear (×) once something is typed; clear_id only names it for older scripts."""
    clear = '<button type=button class="rg-sclear rg-fieldclear"%s%s aria-label="Clear search">%s</button>' % (
        (' id="%s"' % _e(clear_id)) if clear_id else "", "" if value else " hidden", icon("close"))
    act = ('<a class=rg-sact href="%s" aria-label="Settings">%s</a>' % (_e(action_href), icon(action_icon, "sm"))) if action_href else ""
    return Markup('<label class=rg-search>%s<input%s%s type=search enterkeyhint=search placeholder="%s" value="%s" autocomplete=off autocapitalize=off%s>%s%s</label>'
                  % (icon("search"), (' id="%s"' % _e(input_id)) if input_id else "", (' name="%s"' % _e(name)) if name else "",
                     _e(placeholder), _e(value), (" " + attrs) if attrs else "", clear, act))


def stat_card(label, value, delta="", bars=()):
    """2.0 / Stat card (02 D, 350:825): label + delta, 128px value, 7 day bars (highest is lime)."""
    bars = list(bars)
    top = max([b[1] for b in bars] or [0])
    cols = "".join('<span class=rg-bar><i style="height:%dpx"%s></i><small>%s</small></span>' % (
        (max(8, int(120 * (v / top))) if v else 4) if top else 4, ' class=hi' if top and v == top else "", _e(lab)) for lab, v in bars)
    return Markup('<div class=rg-stat><div class=rg-stattop><span>%s</span>%s</div><b class=rg-statval>%s</b>%s</div>' % (
        _e(label), ('<em>%s</em>' % _e(delta)) if delta else "", _e(value), ('<div class=rg-bars>%s</div>' % cols) if bars else ""))


def _nice_ticks(vmax, n=3):
    """0..top in n steps of a 1/2/5 step, top >= vmax. Integer counts only."""
    vmax = max(1, int(vmax or 0))
    step = 1
    for base in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000):
        if base * n >= vmax:
            step = base; break
    else:
        step = -(-vmax // n)
    return [step * i for i in range(max(2, -(-vmax // step)) + 1)]


def chart_switch(views, card_id="mgrChart"):
    """2.0 / Chart card (02 Components · Membership): one card, dots top-right switch views.
    Each view: {key, kicker, value, title, sub, bars:[{label, segs:[n,...], tip}], series:[(name, count)], empty}.
    Bars stand on a 0 baseline with 3 gridlines labelled on the right; series colors come from --cc-1/--cc-2."""
    dots = "".join('<button type=button role=tab class=rg-ccdot aria-selected="%s" aria-controls="%s-%s" aria-label="%s" data-cc="%s"></button>' % (
        "true" if i == 0 else "false", _e(card_id), _e(v["key"]), _e(v["title"]), _e(v["key"])) for i, v in enumerate(views))
    panes = []
    for i, v in enumerate(views):
        bars = v.get("bars") or []
        totals = [sum(b["segs"]) for b in bars]
        ticks = _nice_ticks(max(totals or [0])) if any(totals) else [0]
        top = ticks[-1] or 1
        grid = "".join('<i style="bottom:%.2f%%"><small>%d</small></i>' % (100.0 * t / top, t) for t in ticks)
        cols = []
        for b, tot in zip(bars, totals):
            segs = "".join('<span class="rg-ccseg s%d" style="height:%.2f%%"></span>' % (k + 1, 100.0 * n / tot) for k, n in enumerate(b["segs"]) if n) if tot else ""
            cols.append('<button type=button class=rg-cccol data-tip="%s" aria-label="%s"><span class="rg-ccstack%s" style="height:%.2f%%">%s</span></button>' % (
                _e(b["tip"]), _e(b["tip"]), "" if tot else " zero", (100.0 * tot / top) if tot else 0, segs))
        xs = "".join("<span>%s</span>" % _e(b["label"]) for b in bars)
        series = v.get("series") or []
        legend = ('<ul class=rg-cclegend>%s</ul>' % "".join('<li><i class=s%d></i><span>%s</span><b>%s</b></li>' % (k + 1, _e(name), _e(n)) for k, (name, n) in enumerate(series))) if len(series) > 1 else ""
        rows = "".join("<tr><th scope=row>%s</th>%s</tr>" % (_e(b["label"]), "".join("<td>%d</td>" % n for n in b["segs"])) for b in bars)
        head = "".join("<th scope=col>%s</th>" % _e(name) for name, _n in series) or "<th scope=col>%s</th>" % _e(v["title"])
        table = '<table class=rg-srtable><caption>%s</caption><thead><tr><th></th>%s</tr></thead><tbody>%s</tbody></table>' % (_e(v["title"]), head, rows)
        plot = ('<div class=rg-ccplot><div class=rg-ccgrid aria-hidden=true>%s</div><div class=rg-cccols style="--n:%d">%s</div></div><div class=rg-ccx aria-hidden=true style="--n:%d">%s</div>' % (
            grid, max(1, len(bars)), "".join(cols), max(1, len(bars)), xs)) if bars else '<p class=ty-muted>%s</p>' % _e(v.get("empty") or "Nothing yet.")
        panes.append('<div class=rg-ccview id="%s-%s" role=tabpanel data-cc="%s"%s><p class=ty-caps>%s</p>'
                     '<div class=rg-cchero><b>%s</b><span><b>%s</b><small>%s</small></span></div>%s%s'
                     '<p class=rg-cctip aria-live=polite>%s</p>%s</div>' % (
            _e(card_id), _e(v["key"]), _e(v["key"]), "" if i == 0 else " hidden", _e(v["kicker"]), _e(v["value"]), _e(v["title"]), _e(v["sub"]),
            plot, legend, "Tap a bar for its numbers" if bars else "", table))
    dotbar = ('<div class=rg-ccdots role=tablist aria-label="Charts">%s</div>' % dots) if len(views) > 1 else ""
    return Markup('<section class=rg-chartcard id="%s" data-chartcard>%s%s</section>' % (_e(card_id), dotbar, "".join(panes)))


CHART_TONES = ("lime", "smoke", "cobalt", "mango", "aqua", "bubblegum")


def chart_card(view):
    """Chart card (Manage › Insights, Figma 288:28576, D-120): caps label, Display/S value, one Small caption, then
    the bars (96 high, 8 apart, one baseline, caps x labels) and a legend with counts when there are 2+ series.
    view = {key, label, value, caption, bars:[{label, segs:[n, ...], tip}], series:[(name, count, tone)], empty}.
    Segments stack bottom-up in series order with a 2px surface gap; the stack's top corners are rounded.
    Legend items with a count of 0 are left out; colors still follow the series. Tones: lime (done) · smoke (not yet) · cobalt · mango · aqua · bubblegum (sports, club order). Tap a bar for
    its numbers; a table carries the same numbers for screen readers."""
    bars = view.get("bars") or []
    series = view.get("series") or []
    tones = [t if t in CHART_TONES else "lime" for _n, _c, t in series] or ["lime"]
    totals = [sum(b["segs"]) for b in bars]
    top = max(totals or [0]) or 1
    cols = []
    for b, tot in zip(bars, totals):
        segs = "".join('<i class="c-%s" style="flex-grow:%d"></i>' % (tones[min(k, len(tones) - 1)], n) for k, n in enumerate(b["segs"]) if n)
        stack = ('<span class=rg-chartstack style="height:%.2f%%">%s</span>' % (100.0 * tot / top, segs)) if tot else '<span class="rg-chartstack zero"></span>'
        cols.append('<button type=button class=rg-chartcol data-tip="%s" aria-label="%s"><span class=rg-chartbar>%s</span><span class=rg-chartx>%s</span></button>' % (
            _e(b["tip"]), _e(b["tip"]), stack, _e(b["label"])))
    plot = ('<div class=rg-chartplot>%s</div>' % "".join(cols)) if bars else '<p class=rg-chartempty>%s</p>' % _e(view.get("empty") or "Nothing yet.")
    legend = ('<ul class=rg-chartlegend>%s</ul>' % "".join('<li><i class="c-%s"></i>%s · %s</li>' % (t, _e(name), _e(n)) for (name, n, _t), t in zip(series, tones) if n != 0)) if len(series) > 1 and bars else ""
    head = "".join("<th scope=col>%s</th>" % _e(name) for name, _n, _t in series) or "<th scope=col>%s</th>" % _e(view["label"])
    rows = "".join("<tr><th scope=row>%s</th>%s</tr>" % (_e(b["label"]), "".join("<td>%d</td>" % n for n in b["segs"])) for b in bars)
    table = ('<table class=rg-srtable><caption>%s</caption><thead><tr><th></th>%s</tr></thead><tbody>%s</tbody></table>' % (_e(view["label"]), head, rows)) if bars else ""
    return Markup('<section class=rg-chart data-chart="%s"><div class=rg-charthead><p>%s</p><b>%s</b><small>%s</small></div>%s%s'
                  '<p class=rg-charttip aria-live=polite></p>%s</section>' % (
                      _e(view.get("key") or ""), _e(view["label"]), _e(view["value"]), _e(view.get("caption") or ""), plot, legend, table))


def insights(header, chips, views):
    """Manage › Insights (D-120): Section header (with Filter when the club has 2+ sports), the active filter chips,
    then the chart cards, 12 apart. id=insights so the filter and old Attendance links land here."""
    return Markup('<section class=rg-insights id=insights>%s%s%s</section>' % (header, chips or "", chart_cards(views)))


def chart_cards(views):
    """Chart cards stacked 12 apart (Manage › Insights)."""
    return Markup('<div class=rg-charts>%s</div>' % "".join(str(chart_card(v)) for v in views))


def hub_tile(href, count, title, desc, tone="sun"):
    """Manage hub tile (08.13): colored 200px tile, big count + arrow, title, one line."""
    return Markup('<a class="rg-hub tone-%s" href="%s"><span class=rg-hubtop><b>%02d</b><i aria-hidden=true>→</i></span>'
                  '<span class=rg-hubtxt><b>%s</b><small>%s</small></span></a>' % (_tone(tone, "sun"), _e(href), int(count or 0), _e(title), _e(desc)))


def stack_tile(href, title, sub, count, tone="sun"):
    """2.0 / People / List stack tile (08 · 2015:10275): colored tile, display title, one line, big two-digit count.
    Tiles in an .rg-tilestack overlap like a deck."""
    right = ('<b class=rg-tilen>%02d</b>' % int(count)) if count is not None else '<b class="rg-tilen arrow" aria-hidden=true>→</b>'
    return Markup('<a class="rg-tile tone-%s" href="%s"><span class=rg-txt><b>%s</b><small>%s</small></span>%s</a>'
                  % (_tone(tone, "sun"), _e(href), _e(title), _e(sub), right))


DECK_TONES = ("sun", "sky", "tangerine", "lavender", "lime", "aqua", "mango", "bubblegum", "cobalt", "grape")


def count_chips(items):
    """Count chips row (2.0 / Participants: TOTAL · VERIFIED · PENDING · EXPIRED · UNKNOWN). items = [(n, label, tone)]."""
    return Markup('<div class=rg-counts>%s</div>' % "".join(
        '<span class="rg-cnt tone-%s"><b>%02d</b><small>%s</small></span>' % (_tone(t, "graphite"), int(n or 0), _e(l)) for n, l, t in items))


def callout(title, sub="", cta="", href="", tone="graphite", onclick=""):
    """Tinted one-line action card ("Need a ride?  Ask →", "Requires USA Water Polo + club waiver  Once")."""
    inner = '<span class=rg-txt><b>%s</b>%s</span>%s' % (_e(title), ('<small>%s</small>' % _e(sub)) if sub else "",
                                                        ('<span class=rg-pill>%s</span>' % _e(cta)) if cta else "")
    klass = "rg-callout tone-%s" % _tone(tone)
    if href:
        return Markup('<a class="%s" href="%s">%s</a>' % (klass, _e(href), inner))
    return Markup('<button type=button class="%s"%s>%s</button>' % (klass, (' onclick="%s"' % _e(onclick)) if onclick else "", inner))


def callout_card(title, body="", cta="", cta_id="", link="", link_href="", tone="lavender", card_id="", extra="", hidden=False):
    """2.0 / Callout (Audit PROPOSED 2376:91): tinted block with a title, body, one ink CTA and an optional link.
    Tone lavender for an ask, graphite for a blocked / informational state. `extra` is trusted Markup (hints the JS toggles)."""
    return Markup('<section class="rg-calloutcard tone-%s"%s%s><b>%s</b>%s%s%s%s</section>' % (
        _tone(tone, "lavender"), (' id="%s"' % _e(card_id)) if card_id else "", " hidden" if hidden else "", _e(title),
        ('<p>%s</p>' % _e(body)) if body else "", extra or "",
        ('<button type=button class=rg-cta%s>%s</button>' % ((' id="%s"' % _e(cta_id)) if cta_id else "", _e(cta))) if cta else "",
        ('<a class=rg-calink href="%s">%s</a>' % (_e(link_href), _e(link))) if link else ""))


def usawp_card(csrf_html, show_trial=True, trial_url="", action="/home"):
    """/home USAWP card (Audit 03, AFTER): title, number field, Save, and the 2-week trial with its confirm sheet.
    Posts to /home exactly like the v1 card (usawp_number, action=trial)."""
    trial = ""
    if show_trial:
        trial = ('<button type=button class="rg-btn secondary" data-open-dialog=trialDialog>2-week USAWP trial</button>'
                 '<dialog id=trialDialog class=modal><div class=sheet>'
                 '<p>I will complete the USA Water Polo 2-week trial membership before I get in the pool. I understand I need to '
                 'get a full USAWP membership soon, otherwise I will not be able to practice.</p>'
                 '<form method=post action="%s">%s<input type=hidden name=action value=trial>'
                 '<button class="rg-btn primary">I confirm</button></form>'
                 '<a class="rg-btn secondary" href="%s" target=_blank rel=noopener>Get USAWP trial membership</a>'
                 '</div></dialog>') % (_e(action), csrf_html, _e(trial_url))
    return Markup('<section class="rg-usawp numcard"><b>Enter your USAWP membership number</b>'
                  '<form method=post action="%s">%s<label class=rg-field><span>USAWP Membership #</span>'
                  '<input name=usawp_number inputmode=numeric autocomplete=off pattern="[0-9]{4,10}" required></label>%s'
                  '<button class="rg-btn primary">Save</button></form>%s</section>' % (_e(action), csrf_html, membership_sex(), trial))


def ride_row(name, sub, initials, tone="sky", right=""):
    """04.18 ride board row: avatar, name, area line, and a right slot (seats count or an Offer / Pick up button).
    `right` is trusted Markup built by the caller."""
    return Markup('<div class="rg-row rg-person rg-ride tone-%s"><span class="rg-lead tone-%s">%s</span>'
                  '<span class=rg-txt><b>%s</b><small>%s</small></span>%s</div>' % (
                      _tone(tone, "sky"), _tone(tone, "sky"), _e(initials), _e(name), _e(sub), right or ""))


def ride_pick(pid, req_id, csrf_html, label="Pick up"):
    """Ride board: the driver's one-tap Pick up for an open request (posts action=pick, returns to the board)."""
    return Markup('<form method=post action="/practices/%d/rides">%s<input type=hidden name=next value=board>'
                  '<input type=hidden name=req_id value="%d"><button class="rg-btn ink" name=action value=pick>%s</button></form>'
                  % (int(pid), csrf_html, int(req_id), _e(label)))


def week_grid(blocks, label="Your week"):
    """09.06 / 09.07 week grid: Mon–Sun columns, 6a–11p rows. blocks = [{col, top, h, cls, title}] (percent geometry).
    Each block keeps a text title for screen readers and hover; the list beside the grid is the table view."""
    hours = "".join('<span style="top:%.2f%%">%s</span>' % ((h - 6) / 17 * 100, lab)
                    for h, lab in ((6, "6a"), (9, "9a"), (12, "12p"), (15, "3p"), (18, "6p"), (21, "9p")))
    cols = "".join('<b>%s</b>' % x for x in ("M", "T", "W", "T", "F", "S", "S"))
    marks = "".join('<i class="%s" style="--c:%d;top:%.2f%%;height:%.2f%%" title="%s"></i>' % (
        _e(b.get("cls", "free")), int(b["col"]), b["top"], b["h"], _e(b.get("title", ""))) for b in blocks)
    return Markup('<figure class=rg-week role=img aria-label="%s"><div class=rg-weekhead>%s</div>'
                  '<div class=rg-weekbody><div class=rg-weekhours>%s</div><div class=rg-weekcols>%s</div></div></figure>'
                  % (_e(label), cols, hours, marks))


def metric(value, label, tone="carbon", href="", on=False, unit=""):
    """2.0 / Metric. With href it's a filter tile (Figma 62 S1 2×2): the picked one gets a ring.
    tone="surface" is the library Metric (13:388): surface tile, caps label over the reading."""
    if tone == "surface":  # unit: small reading on the baseline ("/ 24")
        return Markup('<div class="rg-metric tone-surface"><b>%s%s</b><span>%s</span></div>' % (_e(value), ('<small>%s</small>' % _e(unit)) if unit else "", _e(label)))
    inner = '<b>%s</b><span>%s</span>' % (_e(value), _e(label))
    if href:
        return Markup('<a class="rg-metric tone-%s%s" href="%s"%s>%s</a>' % (_tone(tone, "carbon"), " on" if on else "", _e(href), ' aria-current=true' if on else "", inner))
    return Markup('<div class="rg-metric tone-%s">%s</div>' % (_tone(tone, "carbon"), inner))


def metric_row(*metrics):
    """A row of Metrics (library 13:388, Fill): they share the width, gap 12. Pass metric(..., tone="surface") results."""
    return Markup('<div class=rg-metrics>%s</div>' % "".join(str(m) for m in metrics))


def info(kicker, body, href="", attrs=""):
    """2.0 / Info block. With href the whole block is the link (e.g. tap a location to open Maps)."""
    if href:
        return Markup('<a class="rg-info link" href="%s"%s><span>%s</span><b>%s</b>%s</a>' % (
            _e(href), (" " + attrs) if attrs else "", _e(kicker), _e(body), icon("chevron_right", "sm")))
    return Markup('<div class=rg-info><span>%s</span><b>%s</b></div>' % (_e(kicker), _e(body)))


def empty(title, body="", cta="", href="", icon_name="calendar"):
    """Empty state (library 30:1106). Icon bubble, Heading/S title, Small body, centered; the next step is a
    Button/Compact below. Says what is missing and what to do next. Never blames the user."""
    btn = ('<a class="rg-btn primary compact" href="%s"><span>%s</span></a>' % (_e(href), _e(cta))) if cta else ""
    return Markup('<div %s>%s%s%s%s</div>' % (
        "class=rg-empty" if (title or icon_name) else 'class="rg-empty textonly"', ('<span class=rg-emptyicon>%s</span>' % icon(icon_name, "lg")) if icon_name else "",
        ('<h2>%s</h2>' % _e(title)) if title else "", ('<p>%s</p>' % _e(body)) if body else "", btn))


def checklist(title, steps, done_label=""):
    """Finish-setup style checklist card: [(label, done, href)]."""
    done = sum(1 for s in steps if s[1])
    rows = "".join('<a class="rg-step%s" href="%s"><span class=rg-tick>%s</span><b>%s</b>%s</a>' % (
        " ok" if ok else "", _e(href or "#"), _CHECK if ok else "", _e(label), "" if ok else '<span class=rg-chev aria-hidden=true>%s</span>' % icon("chevron_right"))
        for label, ok, href in steps)
    return Markup('<div class=rg-check><div class=rg-checkhead><b>%s</b>%s</div>%s</div>' % (
        _e(title), chip("%d of %d" % (done, len(steps)), "neutral"), rows))


def checkin_row(name, sub, open_href, meta, fields="", attrs="", checked=False, initials="", photo="", pill=None, open_attrs="", action=""):
    """A7 Check-in row (library List row 13:21): surface/default, radius lg, 12/16, Body/Strong name over Small
    secondary line, Small secondary meta, chevron. checked = surface/raised with a border/control edge. The row opens
    the person sheet (open_href, pushed with data-push); the meta is the action: "Check in" and "Undo" post the
    form (fields = its hidden inputs; Undo posts action=undo), "Fix" opens the person sheet too. attrs go on the
    Check in button (data-ckflag opens the check-in sheet first; with it, Fix opens the sheet too). action = where the
    form posts (the check-in route); without it the form posts to the page it's on.
    With initials it is the two-section row (Regulars · Main 339:2113): Avatar M (48, initials on surface/raised) and
    one trailing slot: a Button/Compact Secondary "Check in" that posts (meta "Check in" with fields), a Status pill
    (pill = (label, status)) or the chevron. open_attrs make the row itself a button (data-ckflag opens the
    check-in slide-up); with neither open_href nor open_attrs the row only shows who it is (no trailing)."""
    act_at = (' action="%s"' % _e(action)) if action else ""
    if initials or photo:
        face = ('<img src="%s" alt="" loading=lazy decoding=async>' % _e(photo)) if photo else _e(initials)
        if open_attrs:
            opener = '<button type=button class=rg-ckopen aria-label="%s" %s></button>' % (_e(name), open_attrs)
        elif open_href:
            opener = '<a class=rg-ckopen href="%s" data-push aria-label="%s"></a>' % (_e(open_href), _e(name))
        else:
            opener = ""
        if pill:
            trail = str(status_pill(*pill))
        elif meta == "Check in" and fields:
            trail = ('<form method=post%s class=rg-ckform>%s<button class="rg-btn secondary compact"%s aria-label="Check in %s"><span>Check in</span></button></form>'
                     % (act_at, fields, (" " + attrs) if attrs else "", _e(name)))
        elif opener:
            trail = '<span class=rg-chev aria-hidden=true>%s</span>' % icon("chevron_right")
        else:
            trail = ""
        return Markup('<div class="rg-row rg-settings rg-ckrow rg-ckperson">%s<span class="rg-ckav%s" aria-hidden=true>%s</span>'
                      '<span class=rg-txt><b>%s</b><small>%s</small></span>%s</div>' % (
                          opener, " hasphoto" if photo else "", face, _e(name), _e(sub), ('<span class=rg-side>%s</span>' % trail) if trail else ""))
    if not fields or (meta == "Fix" and not attrs):
        act = '<span class=rg-trail>%s</span>' % _e(meta)
    else:
        nv = ' name=action value=undo' if meta == "Undo" else ""
        act = ('<form method=post%s class=rg-ckform>%s<button class=rg-ckact%s%s aria-label="%s %s">%s</button></form>'
               % (act_at, fields, nv, (" " + attrs) if attrs else "", _e(meta), _e(name), _e(meta)))
    opener = ('<button type=button class=rg-ckopen aria-label="%s" %s></button>' % (_e(name), open_attrs)) if open_attrs else \
        '<a class=rg-ckopen href="%s" data-push aria-label="%s"></a>' % (_e(open_href), _e(name))
    return Markup('<div class="rg-row rg-settings rg-ckrow%s">%s'
                  '<span class=rg-txt><b>%s</b><small>%s</small></span><span class=rg-side>%s</span>'
                  '<span class=rg-chev aria-hidden=true>%s</span></div>' % (
                      " in" if checked else "", opener, _e(name), _e(sub), act, icon("chevron_right")))


def checkin_group(label, rows):
    """A group inside a check-in section (339:2164): Caps label (text/secondary) over its rows, 8 apart. No label: the
    rows alone (the member view on practice details, 353:14988)."""
    head = ('<h3 class=rg-day>%s</h3>' % _e(label)) if label else ""
    return Markup('<div class=rg-ckgroup>%s%s</div>' % (head, "".join(str(r) for r in rows)))


def checkin_section(title, body):
    """A check-in section (339:2161): Section header (Heading/S) over its groups, 16 apart."""
    return Markup('<section class=rg-cksec>%s%s</section>' % (section(title), body))


def row_stack(rows, empty_text="", stack_id=""):
    """A stack of List rows 8 apart (check-in, expiring). rows are safe HTML; empty_text shows when there are none.
    stack_id lets a script fill it (A8 assigned coaches)."""
    inner = "".join(str(r) for r in rows) or (('<p class=rg-note>%s</p>' % _e(empty_text)) if empty_text else "")
    return Markup('<div class=rg-cklist%s>%s</div>' % ((' id="%s"' % _e(stack_id)) if stack_id else "", inner))


def button_row(*buttons):
    """Two buttons side by side, 8 apart, each half the width (Edit dates · Cancel dates, Preview · Send…)."""
    return Markup('<div class=rg-btnrow>%s</div>' % "".join(str(b) for b in buttons))


def note(text, note_id=""):
    """Small secondary helper line (rg-note). With note_id a script can fill it."""
    return Markup('<p class=rg-note%s>%s</p>' % ((' id="%s"' % _e(note_id)) if note_id else "", _e(text)))


def row_form(action, fields, button_html):
    """A form that sits in a _Row's trailing slot (e.g. Check in / Undo in the person sheet)."""
    return Markup('<form method=post action="%s" class=rg-psform>%s%s</form>' % (_e(action), fields, button_html))


def reveal(name, values, inner):
    """Progressive disclosure inside a form: shown while the radio/checkbox `name` holds one of `values`
    (REVEAL_JS). Hidden fields are disabled so they don't submit."""
    return Markup('<div class=rg-reveal data-when="%s" data-in="%s">%s</div>' % (_e(name), _e(",".join(values)), inner))


REVEAL_JS = """<script>
(function(){
 function sync(form){form.querySelectorAll('.rg-reveal').forEach(function(box){
  var name=box.getAttribute('data-when'),vals=box.getAttribute('data-in').split(',');
  var on=[].some.call(form.querySelectorAll('[name="'+name+'"]'),function(i){return (i.type==='radio'||i.type==='checkbox')?(i.checked&&vals.indexOf(i.value)>-1):vals.indexOf(i.value)>-1});
  box.hidden=!on;box.querySelectorAll('input,select,textarea').forEach(function(f){if(!f.closest('.rg-reveal[hidden]')||f.closest('.rg-reveal')===box)f.disabled=!on});
 })}
 document.querySelectorAll('form').forEach(function(f){if(f.querySelector('.rg-reveal')){sync(f);f.addEventListener('change',function(){sync(f)})}});
})();
</script>"""


def stat_tile(href, label, value, caption="", tone="sun", unit="", wide=False):
    """Stat tile (library 56:4419): one number per tile. Square 168 in a tone (sun · sky · tangerine · lavender) with
    fixed-ink text or Neutral on surface/default (Check-in per sport, D-120), or Wide on surface/default. The caps
    label wraps to 2 lines, then ends in "…". Caps label + round ↗ (32, opens the next layer), Display/S numeral
    (Display/M on Wide) + unit on the baseline, one Small caption line. The whole tile is the link."""
    tone = "neutral" if wide else (tone if tone in ("sun", "sky", "tangerine", "lavender", "neutral") else "sun")
    return Markup('<a class="rg-stattile %s%s" href="%s"><span class=rg-sttop><b>%s</b><i aria-hidden=true>%s</i></span>'
                  '<span class=rg-stbot><span class=rg-streading><b>%s</b>%s</span>%s</span></a>' % (
                      tone, " wide" if wide else "", _e(href), _e(label), icon("arrow_up_right", "sm"), _e(value),
                      ('<em>%s</em>' % _e(unit)) if unit else "", ('<small>%s</small>' % _e(caption)) if caption else ""))


def stat_tiles(tiles):
    """Stat tiles two to a row, 12 apart; a Wide tile takes the whole row."""
    return Markup('<div class=rg-stattiles>%s</div>' % "".join(str(t) for t in tiles))


def sheet_actions(*buttons):
    """_Footer button row (Cancel · Save, Back · Save plan…): the buttons share the row."""
    return Markup('<div class=rg-shacts>%s</div>' % "".join(str(b) for b in buttons if b))


def status_pill(label, status="unknown"):
    """Status pill (library 13:424): surface/raised pill, 8 dot in the status fill, Caption/Strong label in the
    status text color. status = cleared · attention · not-cleared · unknown. The label carries the meaning."""
    st = status if status in ("cleared", "attention", "not-cleared", "unknown") else "unknown"
    return Markup('<span class="rg-stpill %s"><i></i>%s</span>' % (st, _e(label)))


_BACK = '<svg width="24" height="24" viewBox="0 0 256 256" fill="currentColor" aria-hidden="true"><path d="M224,128a8,8,0,0,1-8,8H59.31l58.35,58.34a8,8,0,0,1-11.32,11.32l-72-72a8,8,0,0,1,0-11.32l72-72a8,8,0,0,1,11.32,11.32L59.31,120H216A8,8,0,0,1,224,128Z"/></svg>'


def back_button(href, label="Back"):
    """Back circle (graphite 44px, arrow) that sits above a sub-page title."""
    return Markup('<a class=rg-back href="%s" aria-label="%s">%s</a>' % (_e(href), _e(label), _BACK))


def event_hero(kind, title, line="", tone="lavender", status=""):
    """2.0 / Lineup event hero (07.18, 07.07): tone card, ink type chip, display title, when · where."""
    t = str(title or "").strip()
    return Markup('<div class="rg-evhero tone-%s"><div class=rg-evtop><span class=rg-evkind>%s</span>%s</div><h1 class=rg-evtitle>%s</h1>%s</div>' % (
        _tone(tone, "lavender"), _e(kind or "Event"), ('<span class=rg-evstatus>%s</span>' % _e(status)) if status else "", _e(t),
        ('<p class=rg-evline>%s</p>' % _e(line)) if line else ""))


def plus_button(href, label="Add", dialog=""):
    """Header plus (06 Chat list): lime 52px circle, top right of a display title. Chat, Schedule, Lineup.
    dialog opens a slide-up instead (href stays as the no-JS fallback)."""
    extra = (' data-open-dialog="%s"' % _e(dialog)) if dialog else ""
    return Markup('<a class="chatplus rg-plus" href="%s"%s aria-label="%s" title="%s"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 5v14M5 12h14" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg></a>' % (_e(href), extra, _e(label), _e(label)))


def top_bar(type="compact", title="", eyebrow="", back_href="", back_label="", action_href="", action_icon="plus",
            action_label="", avatar_html="", action_html="", back_button=False, own_title=False):
    """2.0 / Top bar (02, 353:648). Props mirror Figma: Type (large | compact), Title, Eyebrow, Show back, Show action,
    Show avatar. Back is always a link to the canonical parent (nav.parent_url), never history.
    Compact: ‹ disc + the parent's title (the page's own large heading follows in the body).
    Large: actions row, then eyebrow + 56px title. Only roots show the avatar."""
    if back_button:
        back_href = ""
    back = ('<button type=button class=rg-tbdisc data-sheetdone aria-label="Back to %s">%s</button>' % (_e(back_label or title), icon("chevron_left"))) if back_button else ('<a class=rg-tbdisc href="%s" aria-label="Back to %s">%s</a>' % (_e(back_href), _e(back_label or title), icon("chevron_left"))) if back_href else ""
    act = action_html or (('<a class=rg-tbdisc href="%s" aria-label="%s">%s</a>' % (_e(action_href), _e(action_label or "Add"), icon(action_icon))) if action_href else "")
    avatar = ('<span class=rg-tbavatar>%s</span>' % avatar_html) if avatar_html else ""
    if type == "large":
        # Library Top bar · Type=Large (30:982): caps eyebrow over a Display/M title (one line, …), bottom-aligned with the
        # optional primary + (44, lime). Padding 12/16/8, gap 12. action_href/action_html give the +.
        plus = action_html or (('<a class=rg-tbplus href="%s" aria-label="%s">%s</a>' % (_e(action_href), _e(action_label or "Add"), icon(action_icon))) if action_href else "")
        return Markup('<header class="rg-topbar large rg-tblg"><div class=rg-tbtitles>%s<h1 class=rg-tbtitle>%s</h1></div>%s</header>' % (
            ('<p class=rg-tbeyebrow>%s</p>' % _e(eyebrow)) if eyebrow else "", _e(title), plus))
    if type == "task":
        # Library Top bar · Type=Task: ✕ (back_href closes the task) · task name · Save (action_html, a primary button).
        close = '<a class=rg-tbdisc href="%s" aria-label="Close">%s</a>' % (_e(back_href), icon("close"))
        return Markup('<header class="rg-topbar compact rg-tbtask"><div class=rg-tbrow>%s<span class=rg-tbtitle>%s</span>%s</div></header>' % (
            close, _e(title), action_html))
    # own_title: Regulars · App screens name the page itself in the compact bar (‹ Staff), with no large heading below.
    label = ('<h1 class=rg-tbtitle>%s</h1>' % _e(title)) if own_title else \
        ('<a class=rg-tbtitle href="%s">%s</a>' % (_e(back_href), _e(title)) if back_href else '<span class=rg-tbtitle>%s</span>' % _e(title))
    return Markup('<header class="rg-topbar compact"><div class=rg-tbrow>%s%s<span class=rg-tbspace></span>%s%s</div></header>' % (back, label, act, avatar))


def chip_picks(name, items, selected=(), multi=True, attrs=""):
    """Chip (library 14:265) as a form control: 32 high, surface/raised, Small/Strong; picked = brand fill + check,
    so selection never relies on color alone. items = [(value, label)]. attrs go on every input (e.g. autosubmit)."""
    sel = set(selected if isinstance(selected, (list, tuple, set)) else [selected])
    kind = "checkbox" if multi else "radio"
    return Markup('<div class="rg-filters rg-chippick" role=%s>%s</div>' % ("group" if multi else "radiogroup", "".join(
        '<label><input type=%s name="%s" value="%s"%s%s><span>%s%s</span></label>' % (
            kind, _e(name), _e(v), " checked" if v in sel else "", (" " + attrs) if attrs else "", icon("check", "sm"), _e(l))
        for v, l in items)))


def select_field(name, label, options, value="", helper="", error=False, attrs=""):
    """Input (library 13:38) as a select: persistent label, 48 field, Body value, trailing chevron down.
    options = [(value, label)]. error = 2px status border + the helper in the status color."""
    opts = "".join('<option value="%s"%s>%s</option>' % (_e(v), " selected" if str(v) == str(value) else "", _e(l)) for v, l in options)
    return Markup('<label class="rg-input rg-select%s"><span>%s</span><span class=rg-field><select name="%s"%s>%s</select>%s</span>%s</label>' % (
        " error" if error else "", _e(label), _e(name), (" " + attrs) if attrs else "", opts, icon("chevron_down"),
        ('<small>%s</small>' % _e(helper)) if helper else ""))


def sheet_head(title, close_href):
    """Task header (Figma 60 rule 7): ✕ close (a link to the page the task sits on) + the task title. No back."""
    return Markup('<header class="rg-topbar compact rg-sheethead"><div class=rg-tbrow><a class=rg-tbdisc href="%s" aria-label="Close">%s</a>'
                  '<span class=rg-tbtitle>%s</span></div></header>' % (_e(close_href), icon("close"), _e(title)))


def button(label, type="primary", href="", name="", value="", icon_name="", disabled=False, submit=True, attrs=""):
    """2.0 / Button (02, 349:500). Types: primary (lime) | ink | secondary (graphite) | ghost | danger | sun."""
    ic = icon(icon_name) if icon_name else ""
    cls = "rg-btn %s" % type
    if href and not disabled:
        return Markup('<a class="%s" href="%s"%s>%s<span>%s</span></a>' % (cls, _e(href), (" " + attrs) if attrs else "", ic, _e(label)))
    nv = (' name="%s" value="%s"' % (_e(name), _e(value))) if name else ""
    return Markup('<button class="%s" type=%s%s%s%s>%s<span>%s</span></button>' % (
        cls, "submit" if submit else "button", nv, " disabled" if disabled else "", (" " + attrs) if attrs else "", ic, _e(label)))


def settings_row(label, value="", href="", attrs="", live=""):
    """2.0 / List row · Type=Settings (02, 350:849): carbon pill, bold label, smoke value, chevron.
    live names the value so an autosave can update it in place."""
    inner = '<span class=rg-srlabel>%s</span>%s%s' % (_e(label), ('<span class=rg-srvalue%s>%s</span>' % ((' data-live="%s"' % _e(live)) if live else "", _e(value))) if value else "",
                                                     icon("chevron_right", "sm") if href else "")
    return Markup(_tag(href, "rg-srow", inner, (" " + attrs) if attrs else "") if href else '<div class=rg-srow%s>%s</div>' % ((" " + attrs) if attrs else "", inner))


def page_title(title, sub="", actions=""):
    """The large heading under a compact Top bar (Figma 60: the large heading names the current page). No full stop."""
    t = _e(title)  # no full stop on titles (D-042)
    return Markup('<div class=rg-pagetitle><h1 class=rg-pt>%s</h1>%s%s</div>' % (
        t, ('<p class=rg-ptsub>%s</p>' % _e(sub)) if sub else "", ('<div class=rg-ptacts>%s</div>' % actions) if actions else ""))


def qr_card(title, sub, img_src="", url="", filename="qr.svg", note=""):
    """Tools › QR codes (Figma 61 · M4.2): one code per card, Download + Share. note replaces the code when it isn't ready."""
    if not img_src:
        return Markup('<section class=rg-qrcard><b class=rg-qrtitle>%s</b><p class=ty-muted>%s</p><p class="ty-muted ty-sm">%s</p></section>' % (_e(title), _e(sub), note))
    return Markup('<section class=rg-qrcard><div class=rg-qrimg><img src="%s" alt="%s QR code" width=200 height=200></div>'
                  '<b class=rg-qrtitle>%s</b><p class=ty-muted>%s</p><p class="ty-muted ty-sm rg-qrurl">%s</p>'
                  '<div class=rg-qracts><a class="rg-btn secondary" href="%s" download="%s">Download</a>'
                  '<button type=button class="rg-btn secondary" data-share-text="%s">Share</button></div>'
                  '<small class=ty-muted data-share-note hidden></small></section>' % (
                      _e(img_src), _e(title), _e(title), _e(sub), _e(url), _e(img_src), _e(filename), _e(url)))


def toggle(name, label, sub="", checked=False, value="1", attrs="", plain=False):
    """2.0 / Toggle row (02): carbon row, bold label, caption, lime switch. plain = no row fill (Figma 63 sheets)."""
    return Markup(('<label class="rg-toggle plain">' if plain else '<label class=rg-toggle>') + '<span><b>%s</b>%s</span><input type=checkbox name="%s" value="%s"%s%s><i aria-hidden=true></i></label>' % (
        _e(label), ('<small>%s</small>' % _e(sub)) if sub else "", _e(name), _e(value), " checked" if checked else "", (" " + attrs) if attrs else ""))


def color_dots(name, selected="", label="Event color"):
    """Event color picker (Figma 01 team palette): one radio per color, ring when chosen; none chosen = the type's color."""
    dots = "".join('<label class=rg-cdot style="--c:var(--%s)" title="%s"><input type=radio name="%s" value="%s"%s aria-label="%s"><i aria-hidden=true></i></label>'
                   % ("lime" if key == "lime" else "team-" + key, _e(lbl), _e(name), key, " checked" if key == selected else "", _e(lbl))
                   for key, lbl in EVENT_COLORS)
    return Markup('<div class=rg-day>%s</div><div class=rg-colordots role=radiogroup aria-label="%s">%s</div>' % (_e(label), _e(label), dots))


def choice(name, value, title, sub="", checked=False, type="radio", attrs="", lead="", label_attrs=""):
    """Option row (library 19:457, preset of _Row): title + caption, lime ring when chosen. lead fills the leading
    slot with an Avatar S (initials, or a photo URL starting with /). label_attrs go on the row itself."""
    lead_html = ""
    if lead:
        face = ('<img src="%s" alt="">' % _e(lead)) if lead.startswith("/") else _e(lead)
        lead_html = '<span class="rg-lead avatar">%s</span>' % face
    return Markup('<label class="rg-choice %s"%s><input type=%s name="%s" value="%s"%s%s>%s<span class=rg-txt><b>%s</b>%s</span><i aria-hidden=true></i></label>' % (
        _e(type), (" " + label_attrs) if label_attrs else "", "checkbox" if type == "checkbox" else "radio", _e(name), _e(value),
        " checked" if checked else "", (" " + attrs) if attrs else "", lead_html, _e(title), ('<small>%s</small>' % _e(sub)) if sub else ""))


def choices(rows, attrs=""):
    """Option rows stacked 8 apart (a sheet's one-of list: Drop-in or Guest)."""
    return Markup('<div class=rg-choices%s>%s</div>' % ((" " + attrs) if attrs else "", "".join(str(r) for r in rows)))


def info_block(label, value, icon_name="pin", href=""):
    """Info block (library 50:1551): 20 icon · caps label (one line) over a Body/Strong value (2 lines, then …).
    href makes the whole block a link (e.g. Where → directions)."""
    inner = '%s<span class=rg-ibtxt><span>%s</span><b>%s</b></span>' % (icon(icon_name), _e(label), _e(value))
    if href:
        return Markup('<a class=rg-infoblock href="%s" target=_blank rel="noopener noreferrer">%s</a>' % (_e(href), inner))
    return Markup('<div class=rg-infoblock>%s</div>' % inner)


def status_toggle(name, live, title, sub="", live_label="Live", off_label="Off", attrs=""):
    """2.0 / Status (Figma 62 W1): Live/Off chip over a bold line and caption, with the lime switch."""
    return Markup('<label class="rg-toggle rg-status"><span>%s<b>%s</b>%s</span><input type=checkbox name="%s" value=1%s%s><i aria-hidden=true></i></label>' % (
        str(chip(live_label if live else off_label, "going" if live else "neutral")), _e(title), ('<small>%s</small>' % _e(sub)) if sub else "",
        _e(name), " checked" if live else "", (" " + attrs) if attrs else ""))


def choice_chips(name, items, selected=(), multi=False, attrs=""):
    """Chip set as form inputs (Figma 62: platform, tabs, audience, timing). Lime when picked. items = [(value, label)]."""
    sel = set(selected if isinstance(selected, (list, tuple, set)) else [selected])
    kind = "checkbox" if multi else "radio"
    return Markup('<div class=rg-chipset role=%s%s>%s</div>' % ("group" if multi else "radiogroup", (" " + attrs) if attrs else "", "".join(
        '<label><input type=%s name="%s" value="%s"%s><span>%s</span></label>' % (kind, _e(name), _e(v), " checked" if v in sel else "", _e(l))
        for v, l in items)))


def code_block(text, block_id=""):
    """Short code preview (Figma 62 W2): ink box, lime mono text, a few lines."""
    return Markup('<pre class=rg-code%s><code>%s</code></pre>' % ((' id="%s"' % _e(block_id)) if block_id else "", _e(text)))


def steps(items):
    """Numbered steps (Figma 62 W2)."""
    return Markup('<ol class=rg-steps>%s</ol>' % "".join('<li>%s</li>' % _e(t) for t in items))


def block_row(title, sub="", action="Edit", attrs="", handle=True):
    """Builder block row (Figma 62 E3): grip, title + one line, lime action on the right. A button so the whole row opens the sheet."""
    return Markup('<button type=button class=rg-block%s>%s<span class=rg-txt><b>%s</b>%s</span><span class=rg-blockact>%s</span></button>' % (
        (" " + attrs) if attrs else "", '<span class=rg-grip aria-hidden=true>⠿</span>' if handle else "", _e(title),
        ('<small>%s</small>' % _e(sub)) if sub else "", _e(action)))


def brand_mark(label="regulars"):
    """Brand/Lockup (library): 28 mark (brand/mark) + wordmark in Space Grotesk Bold 28, gap 6."""
    return Markup('<span class=rg-brand><i class=rg-brandmark aria-hidden=true></i><b>%s</b></span>' % _e(label))


def icon_button(icon_name, label, type="primary", name="", value="", disabled=False, attrs=""):
    """Icon button (library): round 44, one 20 icon, an accessible label. Primary is the one main action next to a
    field (Join › Group code →, D-076)."""
    nv = (' name="%s" value="%s"' % (_e(name), _e(value))) if name else ""
    return Markup('<button class="rg-ibtn %s" aria-label="%s"%s%s%s>%s</button>' % (
        _e(type), _e(label), nv, " disabled" if disabled else "", (" " + attrs) if attrs else "", icon(icon_name)))


def group_card(name, detail, initials_, tone="sun", private=False, banner_src="", logo_src=""):
    """Group card (library set 420:1509). Banner=Tone (393:1531): the group's tone, ink type. Banner=Image (420:1498,
    D-117): the group's banner covers the card; crest, Private pill and the name/detail panel sit on glass in
    text/primary, like Event card Banner=Image. Detail (Small): the sports that are on · city. The crest shows the
    group's logo when it has one (D-128), else its initials."""
    pill = '<span class=rg-gcpriv>Private</span>' if private else ""
    img = (' img" style="background-image:url(%s)' % _e(banner_src)) if banner_src else ""
    return Markup('<div class="rg-gcard tone-%s%s"><div class=rg-gctop><span class="rg-gccrest%s" aria-hidden=true>%s</span>%s</div>'
                  '<span class=rg-gcinfo><b class=rg-gcname>%s</b><small>%s</small></span></div>' % (
                      _tone(tone, "sun"), img, " logo" if logo_src else "",
                      ('<img src="%s" alt="">' % _e(logo_src)) if logo_src else _e(initials_), pill, _e(name), _e(detail)))


def question(label, choices_html, error=""):
    """A question answered by Option rows (Join › Intake questions 191:5700): the Input label, then the rows 8 apart."""
    return Markup('<fieldset class="rg-question%s"><legend>%s</legend>%s%s</fieldset>' % (
        " error" if error else "", _e(label), choices_html, ('<small>%s</small>' % _e(error)) if error else ""))


def lead(text):
    """Intro line under a signed-out title (Join a group 191:5655): Body, text/secondary."""
    return Markup('<p class=rg-authlead>%s</p>' % _e(text))


def field_with_button(field, button, hidden=False, attrs=""):
    """An Input with a round Icon button beside it, centered on the field (Join › Group code, 203:6411)."""
    return Markup('<div class=rg-coderow%s%s>%s%s</div>' % (" hidden" if hidden else "", (" " + attrs) if attrs else "", field, button))


def field_group(label, rows, attrs=""):
    """A labelled group of Option rows (Roles · role › Access): the Input label style above rows 8 apart."""
    return Markup('<fieldset class=rg-fgroup %s><legend>%s</legend>%s</fieldset>' % (attrs, _e(label), "".join(str(r) for r in rows)))


def choice_list(rows, none_text=""):
    """Option rows 8 apart, with an empty line search can reveal (Join › Groups)."""
    return Markup('<div class=rg-joinlist>%s%s</div>' % ("".join(str(r) for r in rows),
                  ('<p class=rg-joinnone hidden>%s</p>' % _e(none_text)) if none_text else ""))


def group_body(card, description="", sports=()):
    """Body / Group (library 393:1569): Group card, a short description, then the group's sports as rows."""
    return Markup('%s%s%s' % (card, ('<p class=rg-gcdesc>%s</p>' % _e(description)) if description else "",
                  ('<section class=rg-gcsports><p class=rg-day>Sports</p>%s</section>' % "".join(str(x) for x in sports)) if sports else ""))


def crest(initials, tone="sun", label=""):
    """Crest (library 121:17941) · Place=Team: 48 round, the team's tone, initials in Body/Strong text/on-color.
    Crests are always round (lessons, Dec 6)."""
    return Markup('<span class="rg-crest tone-%s"%s>%s</span>' % (_tone(tone, "sun"), (' aria-label="%s"' % _e(label)) if label else " aria-hidden=true", _e(initials)))


def auth_head(title, eyebrow="", crest_initials="", crest_tone="sun"):
    """Signed-out head (A10 Sign in 58:2 / Join 58:568): Brand/Lockup (or the team Crest on Join) 32 from the top,
    then Top bar · Large (caps eyebrow + Display/M title, no full stop, D-042). Root screens have no back.
    crest_initials may be a list of (initials, tone): Join 2 groups (191:5685) shows each group's crest, 8 apart."""
    if isinstance(crest_initials, (list, tuple)):
        top = "".join(str(crest(i, t)) for i, t in crest_initials) or brand_mark()
    else:
        top = crest(crest_initials, crest_tone) if crest_initials else brand_mark()
    return Markup('<div class=rg-authhead>%s</div>%s' % (top, top_bar("large", title, eyebrow=eyebrow)))


def notice(title, body="", tone="lime", icon_name="check", dismiss=True, href=""):
    """Callout (library 13:2): inline prompt or notice. Tone lime = Brand (solid lime block, the one prompt that
    matters most on a screen); any other tone = Neutral (surface/raised). Icon 20, Body/Strong title, Small body,
    optional ↗ (href) or ✕ (dismiss). body may hold safe HTML."""
    brand = (tone or "lime") in ("lime", "brand")
    act = ('<a class=rg-noticego href="%s" aria-label="Open">%s</a>' % (_e(href), icon("arrow_up_right", "sm"))) if href else (
        '<button type=button class=rg-noticex aria-label="Dismiss" onclick="this.parentNode.remove()">%s</button>' % icon("close", "sm") if dismiss else "")
    return Markup('<div class="rg-notice%s" role=status>%s<span class=rg-txt>%s%s</span>%s</div>' % (
        " brand" if brand else "", icon(icon_name), ('<b>%s</b>' % _e(title)) if title else "", ('<small>%s</small>' % body) if body else "", act))


def divider(label="or"):
    return Markup('<div class=rg-divider><span>%s</span></div>' % _e(label))


def dob_field(name="birth_date", value="", club="", min_age=18):
    """2.0 / Field / Date of birth (02 H, 2328:139058): three typed boxes, no calendar. Age line when valid,
    cherry error under the age floor. A hidden input carries YYYY-MM-DD for the form."""
    y, m, d = (str(value or "")[:10].split("-") + ["", "", ""])[:3] if value else ("", "", "")
    box = lambda key, label, ph, val, n: ('<label class=rg-dobbox><span>%s</span><input data-dob=%s inputmode=numeric pattern="[0-9]*" maxlength=%d placeholder="%s" value="%s" autocomplete=%s></label>'
                                       % (label, key, n, ph, _e(val), {"m": "bday-month", "d": "bday-day", "y": "bday-year"}[key]))
    return Markup('<div class=rg-dob data-min-age="%d" data-club="%s"><div class=rg-dobrow>%s%s%s</div>'
                  '<input type=hidden name="%s" value="%s"><p class=rg-dobhelp>Type it — 2-digit month and day, 4-digit year.</p></div>' % (
                      int(min_age), _e(club), box("m", "MONTH", "MM", m, 2), box("d", "DAY", "DD", d, 2), box("y", "YEAR", "YYYY", y, 4),
                      _e(name), _e(value or "")))


def membership_sex(current="", body="USA Water Polo", name="membership_sex", options=None):
    """Asked next to the membership number: the sex on their governing-body membership (insurance rosters, admins only).
    The choices come from the sport (Club › Sports › Sex on a membership)."""
    opts = options or (("male", "Man"), ("female", "Woman"), ("prefer_not_to_say", "Prefer not to say"))
    short = {"USA Water Polo": "USAWP"}.get(body, body)
    return Markup('<div class="rg-field rg-sexq"><span>You\'re registered as the following with %s</span>%s<small class=rg-fieldnote>Only admins see this. It matches the insurance roster.</small></div>' % (
        _e(short), choice_chips(name, opts, current or "")))



_COIN_STATUS = {"cleared": "cleared", "attention": "attention", "not cleared": "not-cleared", "not-cleared": "not-cleared"}


def sport_dot(label, status="cleared"):
    """Sport dot (library Sport dot / Credential coin): 24 circle, the sport's initials, colored by that sport's
    clearance (cleared lime · attention sun · not cleared tangerine · anything else unknown gray, D-028)."""
    st = _COIN_STATUS.get(str(status or "").lower(), "unknown")
    return Markup('<span class="rg-coin %s" title="%s">%s</span>' % (st, _e(status or ""), _e(label)))


def clearance_line(code, text, status_text="", status="none"):
    """Clearance line (library 329:1311): Sport dot · "Sport · governing body" · the clearance in its status color.
    status: cleared · attention · not cleared · none (D-028: gray coin and text, no label)."""
    st = _COIN_STATUS.get(str(status or "").lower(), "unknown")
    return Markup('<div class="rg-clrline %s">%s<b>%s</b>%s</div>' % (
        st, sport_dot(code, status), _e(text), ('<small>%s</small>' % _e(status_text)) if status_text and st != "unknown" else ""))


def credential(name, role, initials, photo="", lines=(), member=False):
    """Credential · Density=Expanded (library 54:147): avatar in a ring, name over "Role · Club", the Member badge
    when they hold the club membership (D-055), then one Clearance line per sport (status per line, never one
    for the whole card, D-028). lines = [(code, text, status_text, status)]."""
    face = ('<img src="%s" alt="">' % _e(photo)) if photo else _e(initials)
    badge = ('<span class=rg-membadge><span class=rg-memcoin role=img aria-label="Paid member"><i class=rg-brandmark></i></span>Member</span>') if member else ""
    return Markup('<section class=rg-cred><div class=rg-credhead><span class="rg-credav%s">%s</span><span class=rg-txt><b>%s</b><small>%s</small></span>%s</div>'
                  '%s</section>' % (" hasphoto" if photo else "", face, _e(name), _e(role), badge,
                                    ('<div class=rg-credlines>%s</div>' % "".join(str(clearance_line(*line)) for line in lines)) if lines else ""))


def person_row(name, sub="", initials="", chip_label="", chip_status="neutral", href="", attrs="", tone="sun", photo="", coins=()):
    """Person row (library _Row preset): Avatar S (32, initials on surface/raised, photo when set) in a 4 ring,
    Body/Strong name, Small line, then a chip or the sport stack (coins = [(label, status)]).
    href makes it a link; attrs (e.g. data-open-dialog) on a row without href makes it a button.
    tone is kept for callers; avatars are never recolored (library Avatar)."""
    ini = initials or ("".join(p[:1] for p in str(name).split()[:2]) or "?").upper()
    face = ('<img src="%s" alt="" loading=lazy decoding=async>' % _e(photo)) if photo else _e(ini)
    trail = str(chip(chip_label, chip_status)) if chip_label else ""
    if coins:
        trail += '<span class=rg-coins>%s</span>' % "".join(str(sport_dot(lbl, st)) for lbl, st in coins)
    inner = '<span class="rg-pav%s" aria-hidden=true>%s</span><span class=rg-txt><b>%s</b>%s</span>%s' % (
        " hasphoto" if photo else "", face, _e(name), ('<small>%s</small>' % _e(sub)) if sub else "", trail)
    extra = (" " + attrs) if attrs else ""
    if href:
        return Markup('<a class=rg-person href="%s"%s>%s</a>' % (_e(href), extra, inner))
    if attrs:
        return Markup('<button type=button class=rg-person%s>%s</button>' % (extra, inner))
    return Markup('<div class=rg-person>%s</div>' % inner)


def leaders_card(title, sub="", chips=(), href=""):
    """2.0 / Group card (Figma 62 L1, classic Staff page; renamed so the Regulars · App Group card keeps the name): title + one line, chevron, then on/off chips. chips = [(label, on)]."""
    row = "".join(str(chip(label, "going" if on else "neutral")) for label, on in chips)
    inner = '<span class=rg-gchead><span class=rg-txt><b>%s</b>%s</span>%s</span>%s' % (
        _e(title), ('<small>%s</small>' % _e(sub)) if sub else "", icon("chevron_right", "sm") if href else "",
        ('<span class=rg-gcchips>%s</span>' % row) if row else "")
    return Markup(_tag(href, "rg-gcard", inner) if href else '<div class=rg-gcard>%s</div>' % inner)


def detail_group(label, count=None, action="", action_href="", action_attrs="", body=""):
    """2.0 / Detail group (Figma 62 Q1): caps label (+count), lime Edit / + Add on the right, content below, on carbon."""
    act = ""
    if action:
        act = ('<a class=rg-dgact href="%s">%s</a>' % (_e(action_href), _e(action))) if action_href else \
              '<button type=button class=rg-dgact%s>%s</button>' % ((" " + action_attrs) if action_attrs else "", _e(action))
    return Markup('<section class=rg-dgroup><div class=rg-dghead><span>%s%s</span>%s</div>%s</section>' % (
        _e(label), (" %s" % _e(count)) if count is not None else "", act, body))


def doc_card(chips, title, excerpt="", button="", button_attrs=""):
    """2.0 / Document preview (Figma 62 D2): chips, bold title, three-line excerpt, a full-width secondary button."""
    btn = ('<button type=button class="rg-btn secondary"%s>%s</button>' % ((" " + button_attrs) if button_attrs else "", _e(button))) if button else ""
    return Markup('<section class=rg-doccard><span class=rg-gcchips>%s</span><b>%s</b>%s%s</section>' % (
        "".join(str(chip(c, "neutral")) for c in chips if c), _e(title), ('<p>%s</p>' % _e(excerpt)) if excerpt else "", btn))


def notif_preview(app, title, line):
    """2.0 / Notification preview (Figma 62 R1): what the reminder looks like on a phone."""
    return Markup('<div class=rg-notif>%s<b>%s</b><small>%s</small></div>' % (str(chip(app, "neutral")), _e(title), _e(line)))


def person_status(name, sub="", chips=(), note="", initials="", href="", attrs="", tone="sun", photo=""):
    """2.0 / People row with status (Figma 62 S1): avatar, name, role line, status chips, one 'missing' line.
    chips = [(label, status)]. No action buttons on the row; tap opens the status drawer or the profile."""
    ini = initials or ("".join(p[:1] for p in str(name).split()[:2]) or "?").upper()
    row = "".join(str(chip(l, st)) for l, st in chips if l)
    face = ('<img src="%s" alt="" loading=lazy decoding=async>' % _e(photo)) if photo else _e(ini)
    inner = '<span class="rg-pav tone-%s%s" aria-hidden=true>%s</span><span class=rg-txt><b>%s</b>%s%s%s</span>' % (
        _tone(tone, "sun"), " hasphoto" if photo else "", face, _e(name), ('<small>%s</small>' % _e(sub)) if sub else "",
        ('<span class=rg-gcchips>%s</span>' % row) if row else "", ('<small class=rg-pnote>%s</small>' % _e(note)) if note else "")
    extra = (" " + attrs) if attrs else ""
    if href:
        return Markup('<a class="rg-person rg-pstat" href="%s"%s>%s</a>' % (_e(href), extra, inner))
    return Markup('<button type=button class="rg-person rg-pstat"%s>%s</button>' % (extra, inner))


def status_list(rows):
    """2.0 / Status list (Figma 62 S3): grouped rows, title + one line, a chip or a lime action on the right.
    rows = [dict(title, sub, chip=(label, status) | None, action=label, href='', attrs='')]."""
    out = []
    for r in rows:
        side = ""
        if r.get("chip"):
            side = str(chip(*r["chip"]))
        elif r.get("action"):
            side = ('<a class=rg-dgact href="%s">%s</a>' % (_e(r["href"]), _e(r["action"]))) if r.get("href") else \
                   '<button type=button class=rg-dgact%s>%s</button>' % ((" " + r["attrs"]) if r.get("attrs") else "", _e(r["action"]))
        out.append('<div class=rg-slrow><span class=rg-txt><b>%s</b>%s</span>%s</div>%s' % (
            _e(r["title"]), ('<small>%s</small>' % _e(r["sub"])) if r.get("sub") else "", side, r.get("extra", "")))
    return Markup('<div class=rg-slist>%s</div>' % "".join(out))


def pass_card(name, on, price, per="", covers="", line="", href="", hero=False, button="", button_href=""):
    """2.0 / Pass card (Figma 62 P1/H2): name + On/Off chip, big price, what it covers, renewal line.
    hero = the lime top card on the pass page, with the member-facing button."""
    btn = ('<a class=rg-passbtn href="%s" target=_blank rel=noopener>%s</a>' % (_e(button_href), _e(button))) if button and button_href else ""
    inner = ('<span class=rg-passtop><b>%s</b>%s</span><span class=rg-passprice><b>%s</b><small>%s</small></span>%s%s%s') % (
        _e(name), str(chip("On" if on else "Off", "going" if on else "neutral")), _e(price), _e(per),
        ('<span class=rg-passcov>%s</span>' % _e(covers)) if covers else "", ('<small class=rg-passline>%s</small>' % _e(line)) if line else "", btn)
    klass = "rg-pass" + (" hero" if hero else "")
    return Markup(_tag(href, klass, inner) if href else '<div class="%s">%s</div>' % (klass, inner))


def kv_rows(rows):
    """2.0 / Key–value rows inside a detail group (Figma 62 H2): smoke label, paper value."""
    return Markup('<dl class=rg-kv>%s</dl>' % "".join('<dt>%s</dt><dd>%s</dd>' % (_e(k), _e(v)) for k, v in rows))


def progress_card(title, done, total, sub=""):
    """2.0 / Progress card (Figma 62 I2): '9 in · 12 needed', a lime bar, one line under it."""
    pct = 0 if not total else max(0, min(100, int(100 * done / total)))
    return Markup('<div class=rg-progress><b>%s</b><span class=rg-pbar><i style="width:%d%%"></i></span>%s</div>' % (
        _e(title), pct, ('<small>%s</small>' % _e(sub)) if sub else ""))


def drive_card(minutes, note="", leave="", kicker="ESTIMATED DRIVE TO PRACTICE", href=""):
    """2.0 / Drive card (Figma 359:1134): lime, r40. Caps kicker + ink 'Leave by' pill, 80px minutes, MIN + note, 60px ink disc."""
    pill = ('<span class=rg-drvleave>%s</span>' % _e(leave)) if leave else ""
    inner = ('<span class=rg-drvtop><span class=rg-drvk>%s</span>%s</span><span class=rg-drvmid><span class=rg-drvnum><b>%s</b>'
             '<span><i>MIN</i><small>%s</small></span></span><span class=rg-drvdisc aria-hidden=true>%s</span></span>') % (
        _e(kicker), pill, _e(minutes), _e(note), icon("chevron_right"))
    return Markup(_tag(href, "rg-drive", inner, ' aria-label="Plan when to leave"' if href else ""))

def jinja_globals():
    return dict(rg_icon=icon, rg_chip=chip, rg_head=head, rg_section=section, rg_seg=seg, rg_seg_choice=seg_choice, rg_apply_to=apply_to, rg_map_unavailable=map_unavailable, rg_month=month_divider, rg_callout_card=callout_card, rg_usawp_card=usawp_card, rg_ride_row=ride_row, rg_ride_pick=ride_pick, rg_week_grid=week_grid, rg_filters=filters, rg_filter_chip=filter_chip, rg_day=day, rg_label=label,
                rg_event=event_line, rg_event_line=event_line, rg_event_row=event_row, rg_date_tile=date_tile, rg_event_tile=event_tile, rg_attendance=attendance, rg_sport_dot=sport_dot, rg_announcement=announcement, rg_sheet=sheet, rg_sheet_footer=sheet_footer, rg_menu=menu, rg_sheet_view=sheet_view, rg_menu_item=menu_item, rg_person_sheet=person_sheet, rg_text_field=text_field, rg_confirm=confirm, rg_text_area=text_area, rg_avatar=avatar, rg_rsvp_bar=rsvp_bar, rg_rsvp_bar_lineup=rsvp_bar_lineup, rg_event_card=event_card, rg_row=row, rg_callout=callout, rg_metric=metric, rg_metric_row=metric_row, rg_field_group=field_group,
                rg_info=info, rg_empty=empty, rg_manage_tile=manage_tile, rg_social_card=social_card, rg_practice_actions=practice_actions, rg_search=search_field, rg_stat=stat_card, rg_chart_switch=chart_switch, rg_chart_card=chart_card, rg_chart_cards=chart_cards, rg_top_bar=top_bar, rg_chip_picks=chip_picks, rg_select_field=select_field, rg_qr_card=qr_card, rg_sheet_head=sheet_head, rg_page_title=page_title, rg_button=button, rg_settings_row=settings_row, rg_hub=hub_tile, rg_stack_tile=stack_tile, rg_counts=count_chips, rg_checklist=checklist, rg_checkin_row=checkin_row, rg_status_pill=status_pill, rg_row_stack=row_stack, rg_note=note, rg_reveal=reveal, rg_stat_tile=stat_tile, rg_sheet_actions=sheet_actions, rg_plus=plus_button, rg_event_hero=event_hero, rg_back=back_button, rg_toggle=toggle, rg_choice=choice, rg_section_count=section_count, rg_status_toggle=status_toggle, rg_choice_chips=choice_chips, rg_code=code_block, rg_steps=steps, rg_block_row=block_row, rg_auth_head=auth_head, rg_crest=crest, rg_brand=brand_mark, rg_notice=notice, rg_divider=divider, rg_dob=dob_field, rg_membership_sex=membership_sex, rg_info_block=info_block, rg_person=person_row, rg_leaders_card=leaders_card, rg_group_card=group_card, rg_detail_group=detail_group, rg_doc_card=doc_card, rg_notif=notif_preview, rg_person_status=person_status, rg_person_group=person_group, rg_status_list=status_list, rg_pass=pass_card, rg_kv=kv_rows, rg_progress=progress_card, rg_drive=drive_card, rg_color_dots=color_dots, rg_team_color=team_color, rg_coach_row=coach_row, rg_poll=poll_card, rg_poll_kicker=poll_kicker, rg_poll_bar=poll_bar, rg_week_strip=week_strip, rg_month_bar=month_bar, rg_credential=credential, rg_clearance_line=clearance_line, rg_calendar_range=calendar_range, CALENDAR_JS=CALENDAR_JS, event_tone=event_tone, row_color=row_color, EVENT_COLORS=EVENT_COLORS)


def poll_kicker(s):
    """Caps kicker shared by the Poll card and the poll page head: POLL · 7 VOTED · ENDS FRI (· CLOSED · ANONYMOUS)."""
    bits = ["%d voted" % s["voters"]]
    if s["closed"]: bits.append("Closed")
    elif s["ends"]: bits.append(s.get("ends_short") or s["ends"])
    if s["anonymous"]: bits.append("Anonymous")
    return "POLL · " + " · ".join(b.upper() for b in bits)


def poll_card(s, compact=False, vote=True, kicker=""):
    """Poll results as a sideways chart, same look as the Manage chart card (2.0 / Chart card):
    graphite card, caps kicker, lime bars from a hairline track, counts at the end of each bar.
    s is polls.summary(). compact: the chat card (no voter names). vote: show the Vote / Change vote button."""
    e = escape
    kicker = kicker or poll_kicker(s)
    link = compact and vote  # in the chat and the polls list the whole card opens the poll; no button
    out = [('<a class="rg-chartcard rg-poll compact rg-polllink" href="%s" aria-label="%s">' % (e(s["href"]), e("Open poll: " + s["title"])))
           if link else '<div class="rg-chartcard rg-poll%s">' % (" compact" if compact else ""),
           '<p class="ty-caps rg-pollkick">%s</p>' % e(kicker),
           '<h3 class=rg-polltitle>%s</h3>' % e(s["title"])]
    for q in s["questions"]:
        top = max([o["n"] for o in q["options"]] or [0])
        out.append('<div class=rg-pollq>')
        if len(s["questions"]) > 1 or q["text"] != s["title"]:
            out.append('<p class=rg-pollqt>%s<small>%s</small></p>' % (e(q["text"]), "Pick any" if q["multi"] else "Pick one"))
        for o in q["options"]:
            w = (100 * o["n"] / top) if top else 0
            # Progress (library 19:434): label (Small/Strong, one line) and count (Small) over an 8px track. On the poll
            # page a row with voters opens Who voted (D-048); names never sit under the bars.
            tap = bool(o.get("ids")) and not compact
            out.append('<%s class="rg-pollrow%s%s"%s><span class=rg-polllabels><span class=rg-polllabel>%s%s</span><b class=rg-polln>%d</b></span>'
                       '<span class=rg-polltrack><i class="rg-pollbar%s" style="width:%.1f%%"></i></span></%s>' % (
                           "button type=button" if tap else "div", " top" if o["top"] else "", " mine" if o["mine"] else "",
                           (' data-voters=%d aria-label="Who voted %s"' % (o["id"], e(o["text"]))) if tap else "",
                           e(o["text"]), "", o["n"],
                           " zero" if not o["n"] else "", w, "button" if tap else "div"))
        out.append('</div>')
    if vote and not link:
        out.append('<a class="rg-btn %s rg-wide" href="%s">%s</a>' % ("secondary" if s["voted"] or s["closed"] else "primary", e(s["href"]),
                                                                      "See results" if s["closed"] else ("Change vote" if s["voted"] else "Vote")))
    out.append('</a>' if link else '</div>')
    return Markup("".join(out))


def poll_bar(s):
    """Sticky bar at the top of a chat: unanswered polls ask for a vote; answered ones collapse to a line."""
    e = escape
    if s["voted"]:
        # Answered and still live: a small sideways tracker of the leading answer (first question).
        q = s["questions"][0] if s["questions"] else {"options": []}
        lead = next((o for o in q["options"] if o["top"]), None)
        pct = lead["pct"] if lead else 0
        name = lead["text"] if lead else "No votes yet"
        return Markup('<a class="rg-pollsticky done" href="%s"><span class=rg-pollstx><b>%s</b>'
                      '<span class=rg-polltrk><span class=rg-polltrkbar><i style="width:%d%%"></i></span><small>%s · %d%%</small></span>'
                      '<small>%d voted%s</small></span><span class=rg-pollgo>Results</span></a>'
                      % (e(s["href"]), e(s["title"]), pct, e(name), pct, s["voters"], (" · " + e(s["ends"])) if s["ends"] else ""))
    return Markup('<a class="rg-pollsticky" href="%s"><span class=rg-pollstx><small>NEW POLL%s</small><b>%s</b></span><span class="rg-btn primary rg-pollgo">Vote</span></a>'
                  % (e(s["href"]), (" · " + e(s.get("ends_short") or s["ends"]).upper()) if s["ends"] else "", e(s["title"])))


def screen(name, inner):
    """Screen body wrapper for Me pages: `rg-screen` plus the page's own class (e.g. "rg-meset").
    Plain str, not Markup: page() concatenates onto it, and Markup would escape what is added."""
    return '<div class="rg-screen %s">%s</div>' % (name, inner)


def thread_view(items, reply_action="", csrf="", placeholder="Reply", resolve_action=""):
    """A request thread drawn on the server (library Chat divider + Chat message, Figma A5 · 26 Request thread): the
    same marks as Chat, for threads outside a club's chat (visitor messages, D-093). items = dicts with kind 'ev'
    (a divider line) or 'msg' (mine, who, initials, time, body). Then Mark resolved and the Reply composer."""
    out = []
    for it in items:
        if it.get("kind") == "ev":
            out.append('<div class="m ev"><div class=evline>%s</div></div>' % _e(it.get("body")))
            continue
        mine = bool(it.get("mine"))
        who = ('<div class=who>%s<span>%s</span></div>' % ("" if mine else '<b>%s</b>' % _e(it.get("who")), _e(it.get("time"))))
        av = "" if mine else '<span class=mav aria-hidden=true>%s</span>' % _e(it.get("initials"))
        out.append('<div class="m%s">%s<div class=mstack>%s<div class=txt>%s</div></div></div>' % (
            " mine" if mine else "", av, who, _e(it.get("body"))))
    resolve = ('<div class="resolvebar rg-resolve"><form method=post action="%s">%s%s</form></div>' % (
        _e(resolve_action), csrf, button("Mark resolved", "secondary"))) if resolve_action else ""
    composer = ('<div class="composer noprint"><form id=f method=post action="%s">%s<textarea id=body name=body rows=1 maxlength=2000 '
                'placeholder="%s" aria-label="%s" required></textarea><button class="iconbtn sendbtn" id=sendBtn aria-label="Send">%s</button>'
                '</form></div>') % (_e(reply_action), csrf, _e(placeholder), _e(placeholder), icon("arrow_right")) if reply_action else ""
    return Markup('<div class=chat id=chat><div class=chatin>%s</div></div><div class=chatpad></div>%s%s' % ("".join(out), resolve, composer))


def chat_bar(back_href, title, sub="", mark="#"):
    """Top bar · Type=Chat (library 19:8) for threads drawn on the server: ‹ back · mark · name over its detail line."""
    return Markup('<div class=chead><a class=cheadback href="%s" aria-label="Back">%s</a><span class=cheadmark>%s</span>'
                  '<span class=cheadname><b>%s</b><small>%s</small></span></div>' % (_e(back_href), icon("chevron_left"), _e(mark), _e(title), _e(sub)))


_TCOLOR_JS = ("<script>if(!window.rgTColor){window.rgTColor=1;document.addEventListener('change',function(e){var i=e.target,f=i&&i.closest&&i.closest('[data-tcolor]');"
              "if(!f||i.type!=='radio')return;var t=f.querySelector('.rg-ttag');if(t)t.style.setProperty('--c','var(--team-'+i.value+')')})}</script>")
# Body / Team color (library 405:82, D-017/D-023): the tone palette only, so ink text keeps AA; no lime or graphite.
TEAM_TONES = ("sun", "sky", "tangerine", "lavender", "sage", "stone", "blush", "aqua", "cobalt", "bubblegum", "grape", "cherry", "mango")


def team_color(name, selected="", label="Color", preview="Practice"):
    """Body / Team color: 44 swatches (36 color, 32 + a 2px ring when picked), wrapping 12 apart, then Preview and the
    tag on the picked tone. Radios, so it works without JS; the preview follows the pick."""
    pick = selected if selected in TEAM_TONES else TEAM_TONES[0]
    dots = "".join('<label class=rg-tswatch title="%s"><input type=radio name="%s" value="%s"%s aria-label="%s"><i style="--c:var(--team-%s)"></i></label>' % (
        t.capitalize(), _e(name), t, " checked" if t == pick else "", t.capitalize(), t) for t in TEAM_TONES)
    return Markup('<fieldset class=rg-tcolor data-tcolor><legend>%s</legend><div class=rg-tswatches>%s</div><p class=rg-tprevlabel>Preview</p>'
                  '<span class=rg-ttag style="--c:var(--team-%s)">%s</span></fieldset>%s' % (_e(label), dots, pick, _e(preview), _TCOLOR_JS))


def coach_row(mid, initials, name, sub, checked=False, head=False):
    """Assign coaches row (A1 · Coach · assign coaches 80:12412): Avatar S · name over role, a Head / Make head pill
    while picked, then the check. The pill is its own radio (name=lead), so it never sits inside the row's label."""
    return Markup('<div class="rg-coachrow" data-coachrow data-name="%s"><label class="rg-choice checkbox"><input type=checkbox name=coach value="%d"%s>'
                  '<span class="rg-lead avatar">%s</span><span class=rg-txt><b>%s</b><small>%s</small></span><i aria-hidden=true></i></label>'
                  '<label class=rg-headpill><input type=radio name=lead value="%d"%s><span class=on>Head</span><span class=off>Make head</span></label></div>' % (
                      _e(name.lower()), mid, " checked" if checked else "", _e(initials), _e(name), _e(sub), mid, " checked" if head else ""))
