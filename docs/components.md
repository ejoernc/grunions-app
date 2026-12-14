# Regulars 2.0 components

Source: Figma `X1hA7Tpq3qoRN9fKMPEw3R`, page 02 · Components. Code: `components.py` (Jinja `rg_*`), styles in `regulars/foundation.css` ("Regulars 2.0 components").

| Component | Function / Jinja | Figma | Used on |
|---|---|---|---|
| Event card | `event_card` / `rg_event_card` | 2.0 / Event card (350:696) | Schedule home week list, Schedule list (featured) — via `r2_event_card` |
| Event row | `event_row` / `rg_event_row` | 2.0 / Event row (350:741) | Schedule list rows, cancelled practices — via `r2_event_row` |
| Event line | `event_line` / `rg_event_line` | Me · Calendar rows (09.03) | Calendar, Manage › This week (with Edit pill) |
| List row | `row` / `rg_row` (settings · person · chat) | 2.0 / List row (350:849) | Chat lists, practice people, profile Account + clearances, club settings rows |
| Chip | `chip` / `rg_chip` | 2.0 / Chip (349:566) | Status everywhere |
| Callout | `callout` / `rg_callout` | flow cards ("Need a ride? Ask →") | Practice: sign-up gate, rides, wrap up; Calendar availability |
| Metric | `metric` / `rg_metric` | 2.0 / Metric | Practice page, wrap-up — via `r2_metric` |
| Info block | `info` / `rg_info` | 2.0 / Info block | Practice details — via `r2_info` |
| Section header | `section` / `rg_section` | 2.0 / Section header | Practice page — via `r2_section` |
| Caps label | `label` / `rg_label` | CLEARANCE / TUE 17 | Profile, Calendar |
| Segmented control | `seg` / `rg_seg` | 2.0 / Segmented control (349:602) | Calendar, Schedule list |
| Filters | `filters` / `rg_filters` | type filters | Calendar |
| Empty state | `empty` / `rg_empty` | 2.0 / Empty state (353:749) | Calendar |
| Checklist | `checklist` / `rg_checklist` | 10.33 Finish setup | Schedule home (new members only) |
| Manage tile | `manage_tile` / `rg_manage_tile` | 08 Manage rows | Manage — via `manage_row` |
| Icon | `icon` / `rg_icon` | 02 G Icons (20×20) | sizes sm 16 · md 20 · lg 24 |

Event colors: `event_tone(kind)` — practice sun, scrimmage sky, game tangerine, Lineup lavender, trip/clinic aqua, volunteer bubblegum, social mango, cancelled graphite, coaching sky.

Not migrated yet (still screen-specific markup): Lineup cards (`lineup_card`), Home "next practice" hero and week drawer chrome, practice hero (`p5hero`), check-in rows, chat thread bubbles and composer, Manage People rows, member detail panel, event create/edit forms, sheets. Move each onto a component (add one if needed) rather than restyling in place.

## Dec 13 · Club settings (D-116 to D-118)
- `components.pick_row(title, sub, name, value, selected)` — List row with Slot/Check (library 13:600): one choice in a pick list; the row submits `name=value`, the chosen one shows the lime check. Used by a sport's Insurance and Venues and by the People over time sheets.
- `components.chart_card(view)` / `chart_cards(views)` — Chart card (Figma 288:28576, D-120): caps label, Display/S value, Small caption, bars 96 high and 8 apart on one baseline with caps x labels, segments stacked with a 2px gap and rounded tops, legend with counts for 2+ series (0s left out). Tones: lime · smoke · cobalt · mango · aqua · bubblegum. Tap a bar for its numbers; a hidden table carries them for screen readers. Not in the library yet.
- `components.insights(header, chips, views)` — Manage › Insights (D-120): Section header with Filter, active filter chips, chart cards.
- `components.stat_tile(..., tone="neutral")` — Stat tile Size=Square, Tone=Neutral (Check-in per sport). Every Stat tile label wraps to 2 lines, then ends in "…" (library Label: max 2 lines).
- `components.group_card(..., banner_src="")` — Group card set (library 420:1509): Banner=Tone as before; with `banner_src`, Banner=Image (420:1498): the banner covers the card, crest / Private pill / name panel on glass.

- `components.group_card(..., logo_src="")` — the crest shows the group's logo when there is one (D-128).
- `components.place_field(name, label, value, placeholder, helper, search_url, hidden)` / `place_row(title, sub, attrs)` — a search Input whose results are List rows that fill the field (Group profile › City, D-128).
- `components.sheet(..., upload=True)` — the sheet's form sends files.
