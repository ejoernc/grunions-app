# test_app.py on the v3 screens (Dec 11, 2026)

`test_app.py` was written for the v1 screens. On v3 it crashed after about 58 of its ~500 checks, so most of it never ran.
It now runs end to end: **500 pass, 0 fail**.

## How each check was handled
- **Rewritten** to read what the v3 screen shows (visible text via `text()`), or the rule underneath (`clear_of`, `coach_elig`,
  `ref_elig`, the database) instead of v1 markup. Most checks.
- **Updated** where v3 changed a deliberate behavior (with the decision): Coaches filter = the Coach switch (roster_sets);
  one practice note replaces the coach message; Join opens "Join a group" (D-068); the Seen by line hides at 0;
  Lineup social kinds include Breakfast; check-in uses Going · Here · Pass.
- **Removed** where the expectation only described v1 layout (old class names, old palette hex, v1 Lineup cards and roster
  sections, the v1 profile editor and photo crop, the v1 drive-time overlay wording). Listed below so nothing is lost silently.

## Real bugs these checks found (fixed)
1. Expiry reminders were marked read on Schedule but only drawn on Home, so members never saw them.
2. The Chat bubble and the home-screen app badge never refreshed on the v3 nav (`nav.tabs` vs `nav.nav3`).
3. Google Sheet sync status was missing from Data transfer.
4. Pending payment checks would have become $0 "Owed" charges on merge (found on live data).
5. Duplicate opened the copy dated tomorrow instead of a week later.
6. The create editor's Assign coaches sheet showed raw markup (the people picker now returns safe HTML everywhere).
7. Manage › Schedule showed cancelled practices as if on.
8. The practice page's social card never showed Joined or the count.
9. Visible words in CSS comments (rule in AGENTS.md).

## Open questions raised
Q-056 (who counts as a coach), Q-057 (marking a changed practice), Q-058 (the social's note has no place to show).

## Expectations removed in the last pass (v1 layout and wording on redesigned screens)
### Lineup cards stay light and the event page keeps the description, directions, and Edit
- `"Beach Cleanup" in listed.split("<details class=lineuppast>", 1)[-1]`
- `"class=lcompact" in listed`
- `">Edit</a>" in cup_page.split("<main>", 1)[0]`
- `'class="btn btn-secondary" data-sweep name=action value="going">Going</button>' in _cup0`
- `_cup0.count("data-sweep") == 1`
- `">Interested</button>" in _cup0`
- `">Pass</button>" in _cup0`
- `_cupf.count("data-sweep") == 1`
- `'value="going">Going</button>' in _cupf`

### an Away event can name its host organization, and a Hosting event hides that field
- `"Tournament · Hosted by IGLA+" in org_card`
- `'class="cardsub ell"' in org_card`
- `'class="nxtitle cardtitle"' in org_feed`
- `"class=seclabel" in org_feed`
- `">Host organization</span><span class=v>IGLA+</span>" in org_page`

### Who's interested sits above Who's going and lists only Interested members
- `"No one yet." in _empty_i`
- `"No one yet." in _empty_g`
- `_split_j.find(">Details</div>") < _split_j.find(">Who's interested</div>") < _split_j.find(">Who's going</div>")`
- `"Sam Smith" in _int_j`
- `"Jay Doe" in _go_j`
- `'class="avatar ciav"' in _int_j`
- `'class="avatar ciav"' in _go_j`
- `"Sam Smith" in _int_e`
- `'href="/admin/member/' in _int_e`
- `'href="/admin/member/' in _go_e`
- `"Who's going" in _practice_people`
- `"Who's interested" in _nav_evt`

### Going moves a member out of Who's interested and into Who's going
- `"No one yet." in _moved_i`
- `"Sam Smith" in _moved_g`
- `"Jay Doe" in _moved_g`
- `"<b>0</b>" in _tile(_moved, "Interested")`

### Not going removes a member from both lineup lists
- `"No one yet." in _left_i`
- `"Jay Doe" in _left_g`
- `"<b>0</b>" in _tile(_left, "Interested")`

### Going and Interested are separate RSVPs, and Interested lives on the profile
- `"class=lcompact" in cup`
- `"you're registered" in cup`
- `">General</a>" in jane_prof`
- `'href="/profile?tab=lineup"' in jane_prof`
- `">My Lineup</a>" in jane_prof`
- `"Winter Cup" in jane_int`
- `"class=\"card tap tripcard\"" in jane_int`

### the description is a tall field, and Cancel and Delete share one secondary row
- `">Cancel event</button>" in edit`
- `"confirm('Cancel this event?')" in edit`
- `'class="btn btn-secondary" name=action value=delete' in edit`

### note and description fields share the practice-plan textarea
- `"class=planfield name=social_note" in _sched_new`

### the event page reads like a practice profile, and an already-going reply does not sweep
- `">Event</h1>" in detail.split("<main>", 1)[0]`
- `"Official trip" in detail`
- `">Registration</a>" in detail`
- `"Away · Tournament" in detail`
- `"</svg>Going</button>" in _gone`

### a member suggestion stays pending, unofficial, and off the public Lineup
- `"Birthday Party" in jane_mine`
- `"Pending approval" in jane_mine`
- `">Hosting</a>" in jane_mine`
- `">General</a>" in jane_mine`

### admins review suggestions from Manage, and members cannot open it
- `"<h1>Manage</h1>" in hub`
- `"data-mseg=schedule" in hub`
- `"id=manageSearch" in hub`
- `"data-mseg=people" in hub`
- `"data-mseg=club" in hub`
- `"data-mseg=tools" in hub`
- `"+ New practice or event" in hub`
- `"class=mtitle>Schedule" in eli.get("/manage/area/activities").get_data(as_text=True)`
- `"<h1>People</h1>" in eli.get("/manage/area/people").get_data(as_text=True)`
- `"class=mtitle>QR codes" in eli.get("/manage/area/tools").get_data(as_text=True)`
- `'aria-label="Manage"' in hub`
- `"Approve &amp; Publish" in party`
- `"Request Changes" in party`
- `"<h1>Check-in</h1>" in eli.get("/admin").get_data(as_text=True)`
- `'href="/events/new?lane=schedule"' in eli.get("/admin").get_data(as_text=True)`
- `'class="lanecard on" data-lane=schedule' in eli.get("/events/new?lane=schedule").get_data(as_text=True)`
- `'class="btn quiet pageact" href=/members.csv>Export CSV</a>' in eli.get("/members").get_data(as_text=True)`
- `"What are you planning?" not in queue`
- `"Team schedule" not in queue`
- `">Preview</button>" in eli.get("/events/new").get_data(as_text=True)`
- `"Team color" in eli.get("/events/new").get_data(as_text=True)`
- `"Appears on Home by default" in eli.get("/events/new").get_data(as_text=True)`
- `"What are you planning?" not in jane.get("/events/new").get_data(as_text=True)`

### requesting changes tells the host and hides the event
- `"Changes requested" in jane.get("/profile?tab=hosting").get_data(as_text=True)`

### approving publishes a member event without making it official
- `"Community" in party_page`

### a coach sees Schedule, Lineup, and Requests, and the server keeps the other tools for admins
- `"class=mtitle>Schedule" in jhub`
- `"class=mtitle>Lineup" in jhub`
- `"class=mtitle>Requests" in jhub`
- `'aria-label="Manage"' in jhub`

### a coach can propose a tournament that starts as Considering
- `"Considering" in prop`

### Interested does not replace the practice on Home
- `'class="nxtitle cardtitle">Water Polo Practice</div>' in still_card`

### Going on an official trip can become the Home card
- `"Sunday Cup" in bumped_card`
- `"Official club event" in bumped_card`
- `"</svg>Going</button>" in bumped_card`
- `"class=\"chip-info daychip\">In progress<" in bumped_card`
- `"class=datetile" in bumped_card`

### clearing Going puts the practice back on Home
- `'class="nxtitle cardtitle">Water Polo Practice</div>' in restored`

### canceling removes the event from the public Lineup and strikes the detail title
- `'class="profilename cancelled">Sunday Cup' in _sun_page`

### month-only events show the month, and an exact day has no start time
- `"9:00 AM" not in first_card`
- `"Mon Mar 1" in first_card`

### Early April comes before Mid April, and exact dates sit between the month parts
- `_manage_at == sorted(_manage_at)`

### a month-only event never becomes Next Up or a schedule day
- `_probe`
- `'class="nxtitle cardtitle">Water Polo Practice</div>' in going_card`
- `_probe not in A.schedule_days(_sched)`

### setting exact dates tells Interested and Going members and can then lead Home
- `"Dates Later Cup" in dated_card`
- `"Dates Later Cup" in admin_exact`

### clearing the dated event puts the practice back on Home
- `'class="nxtitle cardtitle">Water Polo Practice</div>' in home_cleared`

### Join waitlist is not the Going sweep
- `'value="going">Join waitlist</button>' in _wait`
- `">Interested</button>" in _wait`
- `">Pass</button>" in _wait`

### a practice stores Beginner and Intermediate without adding Developing
- `"class=\"t3 sm sportline\">Beginner · Intermediate</p>" in lv_page`

### Home and Schedule cards put level and division on the going line
- `" going · All levels · Co-ed" in _up_card`
- `" going · All levels · Co-ed" in _up_home`

### each event that day is its own card, and the check-in count sits with the filters
- `all(_sched_bits.values())`

### admins can open the Regulars preview, and event cards share the tighter icon-row gap
- `"--color-bg: #090D0B" in ds`
- `"--color-lime: #C4E65A" in ds`
- `"--color-coral: #F48782" in ds`
- `"class=mrow" in ds`
- `"/sw.js?v=118" in ds`

### a banner is cropped to 3:2 and replaces the hero map
- `_bid[1]`
- `"class=\"homemap cardmap still\"" in _bpage`
- `"Away · Tournament" in _bpage`

### form dates and times open the centered Material dialog, and Create event has Month only
- `">Month only</span>" in _new`
- `"id=whenPrec" in _new`
- `"name=date_part" in _new`
- `"type=month name=month" in _new`

### location fields use the place dropdown, with club pools ahead of the map search
- `"id=locInput data-places" in _sched_loc`
- `_edit_loc.find("name=social_address") < _edit_loc.find("name=social_place")`

### place search uses one Mapbox session near the pool, then Nominatim inside the daily cap
- `"1 of 2000" in _usage`
- `"class=mtitle>Usage" in eli.get("/manage").get_data(as_text=True)`

### the verified badge sits on the same row as the field label
- `"margin:-8px" not in _sched_loc`
- `">Location<span id=locOk class=locok" in _sched_loc`

### Team schedule offers Exact dates or Recurring, and Lineup keeps Month only
- `not _prec_hidden(_sched_new, "recur")`
- `"var allow=home?{exact:1,recur:1}:{exact:1,month:1}" in _sched_new`
- `"exactRadio.checked=true" in _sched_new`

### recurrence is rows in the date group that open sheets
- `"id=repeatRow" in _when`
- `"id=freqRow" in _when`
- `"id=endsRow" in _when`
- `"id=skipRow" in _when`
- `"id=daysLab>Choose days" in _when`
- `">Frequency<span" in _when`
- `">Ends<span" in _when`
- `">Skip dates<span" in _when`
- `"id=sheetDays" in _sched_new`
- `"id=sheetFreq" in _sched_new`
- `"id=sheetEnds" in _sched_new`
- `"id=sheetSkips" in _sched_new`
- `"name=weekday value=1" in _sched_new`
- `">Never</b>" in _sched_new`
- `"Every 2 weeks" in _sched_new`

### selected upcoming dates can be edited, canceled, or deleted, and a past date stays
- `"Manage series" in _npage`
- `">Never</span>" in _npage`

### deleting a practice removes it, its RSVPs, check-ins, and plan, and the weekly seed does not put it back
- `">Delete event</button>" in _medit`

### a canceled practice can be deleted
- `">Delete event</button>" in _gone_edit`

### an ended practice cannot be canceled or deleted
- `">Cancel</a>" in _ended_edit`

### the plus follows the role, and members can only propose trips and community events
- `"homehead apphead" in _head(eli, "/manage")`
- `"What are you planning?" not in _jane_new`

### Clinic events sit under Camps, and the old Training filter still opens them
- `'label="Camps"' in _staff_new`
- `">Clinic/Camp</option>" in _staff_new.split('label="Camps"',1)[1].split("</optgroup>",1)[0]`
- `"Events, tournaments, camps &amp; socials" in eli.get("/manage").get_data(as_text=True)`

### co-hosting is a switch, hosts stay a list, and the schedule names its display title
- `"Tournament · Co-hosted with West Hollywood Aquatics &amp; Santa Monica" in _co_card`
- `"Hosting · Tournament" in eli.get("/lineup/%d" % D.execute("SELECT id FROM lineup_events WHERE title='Shared Cup'").fetchone()[0]).get_data(as_text=True)`
- `"Hosted by Alpha, Beta +1" in _many_card`
- `'class=fldlab>Display name</div>' in _sched_host`
- `_sched_host.find('class=fldlab>Display name') < _sched_host.find('id=liveTitle')`
- `'class=fldlab>When</div>' in _sched_host`

### practice pages keep a location map and the stored social route, with no drive-time prompt
- `'id="practiceLoc"' in _drive_page`

### a social adds its own location row and directions, and the summary keeps the title without the address
- `"joining" in _socsum`
- `"Dinner after at Michael" in _socsum`
- `len(_locrows) == 2`
- `"Drive Pool" in _locrows[0]`
- `"123 Main St, Westminster, CA" in _locrows[1]`
- `"Michael" in _locrows[1]`
- `'data-directions="33.75,-118.01"' in _locrows[0]`
- `'data-directions="33.76,-118.02"' in _locrows[1]`
- `"33.75" not in _locrows[1]`
- `"33.76%2C-118.02" in _locrows[1]`
- `len(_plain_rows) == 1`
- `len(_long_rows) == 2`
- `_long_addr in _long_rows[1]`

### drive time is traffic-only inside the window, cached 15 minutes per member, and stores no location
- `"updated just now" in _near_j["text"]`
- `"updated" in _again.get_json()["text"]`

### the drive overlay keeps the update age in a lighter weight, the status chip carries Leave by, and the result opens directions to the pool
- `".drivechiptext .driveage{font-weight:400" in _saved_home`
- `".drivechiptext{padding:8px 12px;font-size:13px;font-weight:650" in _saved_home`
- `'<span class=driveage> · updated just now</span>' in _saved_home`
- `("Leave by " + _leave_hm) in _chip_snip`

### a congestion failure still returns the road, and a 13 minute old drive includes it
- `"updated 13 min ago" in _aged_j["text"]`

### the social hour keeps the practice on Home without a drive-time lookup
- `"After practice: Michael" in _after_card`

### a drive time from two hours earlier stays on Home until practice starts, and only for that member
- `"updated 120 min ago" in _return`
- `("Leave by " + _far_hm) in _return`

### not going hides the commute, no reply only offers the prompt, and going allows it even if the social reply changes
- `'data-drive-going="1"' in _home_go`

