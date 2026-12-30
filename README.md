# PersonalAssistant

Sends a daily morning briefing (Lewisham weather and a commute route check)
to Telegram, plus a weekday evening commute check. Telegram is also a
two-way channel: sending `/briefing` to the bot triggers an on-demand copy
of the full briefing instead of waiting for the 07:00 run.

## What it sends

**Daily, 07:00 BST/GMT** (`morning_briefing.py`, `MODE=full`):

- Lewisham weather (current temp, today's range, rain warning) - primary
  source is Open-Meteo, with an automatic fallback to MET Norway if
  Open-Meteo is unreachable after retries (see notes below)
- **Only when Bank Buy >= 10.5:** GBP/HKD TT (telegraphic transfer) exchange
  rate from Hang Seng Bank - Bank Buy/Sell rates plus the bank's
  last-updated timestamp (see note below). Below that threshold, this
  section is skipped entirely (a genuine fetch failure still shows a
  "couldn't fetch" fallback, since that's a different situation from the
  rate simply being below the threshold)
- **Monday-Friday only, and only if disrupted:** Office Route Check - checks
  the commute route home -> Bank via DLR -> Old Street via Northern line
  (decoded from the Citymapper link originally supplied), by querying TfL
  status for the `dlr`, `elizabeth`, and `northern` lines - the `elizabeth`
  line query is kept even though the current route doesn't use it (see note
  below). This section is only included in the briefing when the route is
  actually disrupted (or the check itself fails) - a clear route adds
  nothing to the message at all
- **Monday-Friday only, and only if disrupted:** 08:10 Lewisham -> Charing
  Cross train check - a second, independent commute check alongside the
  Office Route Check above, but at a different level of detail: instead of
  querying overall TfL line status, it asks the Realtime Trains Next
  Generation API (data.rtt.io) for the real-time status of this one
  specific Southeastern service (see notes below). Silent when the train is running normally;
  when disrupted, shows its status, delay, and (for cancellations) the
  reason
- **Every day (not just weekdays), and only if one is found:** Strike Alert
  - checks whether a tube/DLR/Overground/Elizabeth line/Tram strike is
    scheduled for *tomorrow* (see notes below for how, and an honest
    limitation on how far ahead this can actually warn)
- **Wednesdays only:** Bin Collection - the Lewisham council's food
  waste/recycling/refuse collection schedule for this address (collections
  are on Thursdays, so Wednesday is the day before) - see notes below for
  how this works without a browser session, and how it avoids leaking the
  configured address into this (public) repo's logs

**Monday-Friday, 17:30 BST/GMT** (`morning_briefing.py`, `MODE=evening`):

- Office -> Home Route Check (Old Street [Northern line] -> Bank ->
  Lewisham [DLR], the reverse of the morning Office Route Check) - **only
  if disrupted**.
- **Every day, and only if one is found:** the same Strike Alert as the
  morning briefing - sent independently of the route check above, i.e. a
  strike tomorrow is reported even on an evening where the commute itself
  is perfectly clear.
- If neither the route check nor the strike check has anything to report,
  no message is sent at all that run.

**On demand, any time** (`morning_briefing.py`, `MODE=poll_commands`,
polled every 1-2 minutes by an external scheduler - see notes below):

- Sending `/briefing` (or `briefing`, case-insensitive) from the configured
  Telegram chat triggers the exact same full briefing as the 07:00 run -
  the usual day-of-week sections (Office Route Check and 08:10 train check
  Mon-Fri, Strike Alert every day, Bin Collection on Wednesdays) react to
  whatever day it actually is when you send the command.
- Messages from any chat other than the configured one, or text that
  doesn't match a recognized command, are silently ignored.

**Every ~14 days** (`morning_briefing.py`, `MODE=rtt_token_reminder`):

- A reminder to regenerate the `RTT_API_TOKEN` secret - the Realtime Trains
  refresh token it's based on expires after about 14 days with no way to
  auto-renew (see notes below), so this is a fixed-schedule nag rather than
  a "something's wrong" alert like everything else in this list.

## Required repository secrets

Set under **Settings -> Secrets and variables -> Actions**:

| Secret | Purpose |
|---|---|
| `TG_BOT_TOKEN` | Telegram bot token (from @BotFather) |
| `TG_CHAT_ID` | Telegram chat ID to send messages to |
| `BIN_POSTCODE` | Postcode to search for the Bin Collection check (e.g. `AB1 2CD`) |
| `BIN_ADDRESS_MATCH` | House number + street name to pick out of the postcode's address list (e.g. `12 Example Road`) - matched against the format Lewisham's address API returns (see notes below). These live in secrets rather than the source code because this repo is public |
| `RTT_API_TOKEN` | Realtime Trains Next Generation API access token, from api-portal.rtt.io (see notes below) |

## Scheduling architecture - why there's no `schedule:` in the workflow files

GitHub Actions' native `schedule` (cron) trigger is **best-effort with no
delivery-time guarantee**. In practice this repo's daily briefing was observed
firing 1-3 hours late, and the delay was worsening over several days of
testing - not just occasional jitter.

By contrast, every `workflow_dispatch` run fired in testing started within
5-20 seconds, regardless of how it was triggered (manually, or via the GitHub
REST API). So instead of relying on GitHub's internal cron, **timing is owned
by an external scheduler (cron-job.org, free tier)** that calls the GitHub
REST API to fire `workflow_dispatch` at the exact intended time. Both
workflow files intentionally have no `schedule:` block - if GitHub's cron were
also left in as a "backup," a late GitHub-cron firing could show up as a
confusing duplicate message hours after the real one.

### cron-job.org jobs required

All four jobs call the GitHub Actions "create a workflow dispatch event" API:
`POST https://api.github.com/repos/deltadesignttwd-lgtm/PersonalAssistant/actions/workflows/{workflow_file}/dispatches`

Common settings for all four jobs:
- **Method:** POST
- **Headers:**
  - `Authorization: Bearer <PAT>` (see below)
  - `Accept: application/vnd.github+json`
  - `X-GitHub-Api-Version: 2022-11-28`
  - `Content-Type: application/json`
- **Body:** `{"ref":"main"}`
- **Timezone:** `Europe/London` (so BST/GMT is handled automatically - no
  twice-yearly manual offset adjustment needed, unlike GitHub's UTC-only cron)
  - except the Telegram command poll, which can just run every N minutes
    around the clock in UTC - there's no day/time gating to get right since
    it only ever *acts* when a `/briefing` message is actually waiting

| Job | Workflow file | Schedule (Europe/London time) |
|---|---|---|
| Daily briefing | `morning-briefing.yml` | Every day, 07:00 |
| Evening commute check | `evening-briefing.yml` | Weekdays (Mon-Fri), 17:30 |
| Telegram command poll | `telegram-poll.yml` | Every day, every 1-2 minutes, all day |
| RTT token renewal reminder | `rtt-token-reminder.yml` | Every 14 days (any time of day - it's just a Telegram nag, not day/time-sensitive) |

**If you still have the two "Weekend ping" cron-job.org jobs** (5 min and 3
min, calling `saturday-route-pings.yml`) **from before the Sat/Sun gym route
check was removed, delete them** - that workflow file no longer exists in
this repo, so those jobs would now just get 404s from the GitHub API on
every run.

### GitHub token for cron-job.org

A fine-grained Personal Access Token, scoped to **only** this repository,
with **Actions: Read and write** permission and nothing else. Fine-grained
PATs expire after at most 1 year - **set a renewal reminder**, since expiry
will silently break delivery (cron-job.org will start getting 401s) unless
you've also enabled cron-job.org's failure-notification emails.

## Manual testing

All workflows accept manual `workflow_dispatch` runs from the Actions
tab (or via the API). `morning-briefing.yml` additionally takes two inputs
for testing outside their normal day-of-week:

- `force_office_check` (boolean) - include the office route check, and also
  the 08:10 Lewisham -> Charing Cross train check (both keyed off this same
  flag), even on a non-weekday. Unlike the old National Rail API, the
  Realtime Trains API the train check now uses has no issue with a past
  departure time (it's a timetable/history lookup, not a live-journey
  planner), so this works fine even when run well after 08:10 has passed -
  pair with `simulated_now` if you want to test a specific day instead
- `simulated_now` (string, ISO datetime e.g. `2026-09-28T07:00:00`) -
  simulate "now" as this date/time instead of the real current time, so the
  weekday-only sections react as if it were actually that day - unlike
  `force_office_check` above (which only adds a section on top of whatever
  the real day already shows), this lets you see, for example, exactly what
  a genuine Monday 07:00 run would send, with no weekend-only content mixed
  in just because today happens to be a Saturday. Leave blank to use the
  real current time. This also shifts what counts as "tomorrow" for the
  Strike Alert check.

`evening-briefing.yml` takes one input, `simulated_now` (same format as
`morning-briefing.yml`'s) - the route check itself has no day-of-week
gating in the script (that's left entirely to when cron-job.org triggers
it), but the Strike Alert's "is there a strike tomorrow" calculation needs
a "now" to compute tomorrow's date from, so this is how to test it against
a specific date rather than always using the real current time. If neither
check has anything to report, nothing is sent to Telegram, but the Actions
job log always prints both results (`check_home_from_office_route_disruption()`'s
and `check_tube_strikes()`'s debug prints), so a test run's outcome is
visible either way.

`telegram-poll.yml` takes no inputs - a manual run just polls Telegram right
now with whatever `telegram_offset.json` currently holds. Send `/briefing`
to the bot first, then manually dispatch the workflow, to see it trigger a
briefing without waiting for the real cron-job.org poll interval.

## Notes on the weather check and its fallback source

- `get_weather_forecast()` tries Open-Meteo first
  (`_get_weather_forecast_open_meteo()`, 3 attempts with backoff, same
  pattern as every other external call in this script). Open-Meteo timed
  out on **all 3** attempts twice within 3 days (2026-11-15 and
  2026-11-17), each time for roughly 40 seconds straight - a real
  outage/slowdown on their end during that window, not a single transient
  blip that a bigger retry budget would have fixed. Resolving that
  permanently needed an independent second source rather than just more
  retries.
- On total Open-Meteo failure, it falls back to MET Norway's
  Locationforecast API (`_get_weather_forecast_metno()`,
  `api.met.no/weatherapi/locationforecast/2.0/compact`) - also free, no
  API key, covers Lewisham fine, but their terms require a descriptive
  `User-Agent` identifying the calling app (not a bot-check, just their
  usage policy).
- MET Norway's compact endpoint doesn't reliably expose a rain
  *probability* percentage the way Open-Meteo's `precipitation_probability`
  does (`probability_of_precipitation` was absent entirely in a live test
  response), so the fallback's rain line is built from
  `next_1_hours.details.precipitation_amount` (mm) instead - the largest
  single-hour amount forecast in the next 24h, against a fixed mm
  threshold. Its wording is explicitly labelled "備援資料來源" (backup data
  source) so a fallback-sourced forecast never looks identical to a normal
  Open-Meteo one.
- Both sources failing still returns the original `"N/A"`/`"擷取失敗"`
  fallback rather than raising - the weather section degrades, it never
  breaks the rest of the briefing.

## Notes on the strike check

- The obvious source for this was the official page,
  `tfl.gov.uk/status-updates/strikes`, which lists the actual strike dates.
  It can't be used at all: a plain `requests.get()` gets an immediate `403`,
  and - unlike the JS-rendered SPAs this project has scraped before (where
  a headless browser just needed to let the page's own JS run) - driving a
  real headless Chromium at the page lands on an interactive Cloudflare
  Turnstile "Verification required" challenge and just sits there timing
  out, since nothing can click through the human-facing CAPTCHA. There is
  no way through this one with the tools available here.
- `check_tube_strikes()` instead queries `api.tfl.gov.uk` directly -
  `/Line/Mode/{modes}/Status?detail=true` for
  `tube,dlr,overground,elizabeth-line,tram` (`TFL_STRIKE_CHECK_MODES`).
  This is a different subdomain from the strikes page and isn't behind the
  same WAF - it's the same API this project already uses for the Office
  Route Check and used to use for the (now-removed) gym route check, just
  queried by mode instead of by specific line id, since a strike can hit
  any line, not just the two or three the commute checks care about.
  `_get_strike_disruptions()` scans each line's `lineStatuses[].reason` and
  `.disruption.description`/`.additionalInfo` for the words "strike" or
  "industrial action" (case-insensitive, word-boundary matched via the same
  `_text_mentions_any()` used elsewhere).
- When a match includes `disruption.validityPeriods` (TfL's structured
  `fromDate`/`toDate` range for the disruption), `_strike_covers_date()`
  only treats it as relevant if tomorrow's date falls inside that range -
  this is what makes the alert a "day before" reminder rather than firing
  every single day a strike is mentioned anywhere in the feed. If a match
  has *no* validity periods at all, it's surfaced anyway rather than
  dropped - unlike the "silent unless genuinely relevant" default used by
  the office/home route checks, a missed real strike warning is worse than
  an occasional extra heads-up for a safety-relevant alert like this one.
- **Known limitation (honestly unresolved, same situation as the earlier -
  now removed - Planned Events check had):** there was no real strike
  scheduled while building this, so there was nothing to test the actual
  lead time against. It's unconfirmed whether TfL's API populates a
  strike's `reason`/`validityPeriods` days in advance, or only once the
  strike is essentially already starting (the latter would make this at
  best a same-day alert rather than a genuine day-before warning,
  mirroring what happened with the Road Disruption API for demonstrations).
  This can only be confirmed for real the next time a strike is actually
  announced.
- A query failure (`_get_strike_disruptions()` raising after its 3 retries)
  makes `check_tube_strikes()` return `None` rather than a "couldn't check"
  fallback message - this is deliberately different from every other check
  in this script. A failed strike check just means "try again next
  scheduled run" (07:00 or 17:30 the same or next day), and isn't worth a
  dedicated error message of its own on top of the two other checks that
  already have one.
- Unlike the office/home route checks (which only ever appear in the
  briefing when something's actually disrupted), the Strike Alert runs
  every single day regardless of weekday, since strikes aren't limited to
  weekdays, and in `send_evening_update()` it's reported independently of
  the route check - a clear commute and a strike tomorrow aren't mutually
  exclusive, so both can and do show up (or not) on their own terms.

## Notes on the bin collection check

- Lewisham council's own "find your collection day" result page
  (`/myservices/recycling-and-rubbish/your-bins/collection/find-your-collection-day-result`)
  isn't a bookmarkable URL with a query string - it depends on server-side
  session state set by an earlier multi-step form (enter postcode -> pick
  your address from a dropdown -> submit). Fetching that URL fresh, with no
  prior session, just returns the generic page shell with no collection
  data in it.
- Replaying the full multi-step form was tried and abandoned: it requires
  an ASP.NET anti-forgery token plus a `multipart/form-data` POST with the
  exact hidden field set from the page, and even after getting that part
  right, the submission consistently came back `400 Bad Request` from
  whatever's in front of the site (most likely a WAF, since the response
  body is a bare, content-free "Bad Request").
- The actual fix: the page's own JS bundle calls two separate, stateless
  JSON APIs that don't need any of that -
  - `POST /api/AddressFinder?postcodeOrStreet=<postcode>&national=False`
    returns every address under that postcode/street as
    `[{"Uprn": "...", "Title": "12, Example Road, AB1 2CD, London"}, ...]`.
    Note the comma straight after the house number - matching on
    `"12 Example Road"` (space, no comma) finds nothing; the code matches
    by checking the title starts with `"<house number>,"` and contains the
    street name.
  - `POST /api/roundsinformation?item=<data-item>&uprn=<uprn>` returns a
    JSON string containing exactly the HTML snippet the page would've shown
    ("Food waste is collected WEEKLY on Thursday...", "Your next collection
    date is DD/MM/YYYY."). No browser session or form submission needed at
    all.
  - `<data-item>` is a fixed Sitecore content-item GUID
    (`{23423835-d2a6-41b1-9637-29e5e8cc2df7}`) read off a
    `<div class="js-find-collection-result" data-item={...}>` element on the
    result page - note the attribute isn't quoted (literal `{...}` braces,
    no `"`), which is easy to miss with a naive `data-item="..."` regex.
    This GUID is just page structure, not personal data, so it's hardcoded
    rather than put in a secret.
- `BIN_POSTCODE`/`BIN_ADDRESS_MATCH` hold the actual postcode and address,
  since this repo is public - unlike everything else this script checks,
  these two values identify where the user lives, so they're never
  hardcoded in source and the code is deliberately careful about what it
  prints to GitHub Actions' (public) logs:
  - `_get_lewisham_uprn()` only ever prints match *counts*, never the
    actual address list or which title matched.
  - Request failures never print `str(e)` at all. An earlier version tried
    to regex-redact the postcode out of exception text before printing it,
    but `requests`' own error messages (both `HTTPError` and connection
    errors) echo back the full request URL with the postcode URL-encoded
    (` ` as `+` or `%20`), and that one real run showed the regex doesn't
    reliably catch every encoding - it leaked the real postcode into a
    (public) Actions log once, which had to be deleted via the API
    afterwards. `_safe_bin_error_summary()` replaces that entirely: it
    prints only the exception's type name and, if present, the HTTP status
    code - never anything derived from the request itself, so there's
    nothing left for an encoding quirk to smuggle through.
  - The `roundsinformation` response itself is safe to print in full - it's
    purely collection-day/frequency text with no address in it - so
    `check_bin_collection()`'s result is logged normally like every other
    check.
- If the secrets aren't set, or either API call fails after retries, the
  check falls back to a "check manually" message with a link to the result
  page, rather than silently skipping the section - unlike the strike
  check, there's no "try again at the next scheduled run" safety net here
  since this only runs once a week.
- Only checked on Wednesdays (`now_local.weekday() == 2`), since collection
  day is Thursday and the point is a heads-up the day before.

## Notes on the Telegram on-demand briefing command

- `poll_telegram_commands()` calls Telegram's `getUpdates` API with
  `offset = last_update_id + 1`. Telegram's own semantics mean passing that
  offset also *confirms* every update below it - there's no separate
  "mark as read" call needed. The one piece of state that has to survive
  between runs is `last_update_id` itself, and since every GitHub Actions
  run starts from a brand new container, it's persisted the simplest way
  available without adding new infrastructure: committed to
  `telegram_offset.json` in this repo. The workflow only runs `git commit`
  when that file actually changed (i.e. only when a new Telegram message
  was actually waiting) - the overwhelming majority of polls see zero new
  messages and touch git not at all.
- Only messages whose `chat.id` matches the `TG_CHAT_ID` secret can trigger
  anything - every other sender's message is read (so its `update_id` still
  advances the offset, meaning it won't be looked at again) but otherwise
  completely ignored. This matters because the bot token technically lets
  *anyone* who discovers the bot's username message it; without this check
  a stranger could spam `/briefing` and burn Actions minutes/API calls on
  the account owner's behalf.
- Recognized command text is `/briefing`/`briefing` (case-insensitive,
  whitespace-trimmed) - anything else from the right chat is logged and
  ignored, not treated as an error.
- On first-ever activation, `telegram_offset.json` starts at
  `{"last_update_id": 0}`, which makes the very first poll fetch *any*
  already-pending update Telegram is holding for this bot. Since this bot
  has only ever sent messages (never received any), that backlog should be
  empty in practice - but if you'd previously sent anything to it before
  this feature existed, the first real poll after deploying would process
  that backlog once.
- Short polling (`timeout=0` in the `getUpdates` call) is used instead of
  Telegram's long-polling option, which would hold the HTTP connection open
  waiting for a new message to arrive - the opposite of what a
  run-once-and-exit GitHub Actions job wants.

## Notes on the route checks

- `check_office_route_disruption()` queries the TfL Line Status API directly
  by line id (`https://api.tfl.gov.uk/Line/{ids}/Status`) rather than by
  "mode," since mode-based queries for some lines (e.g. `elizabeth-line` as
  a mode name) have been unreliable on TfL's API historically.
- The office commute used to have two route options: home -> Canary Wharf
  (DLR) -> Liverpool Street (Elizabeth line), or home -> Bank (DLR) -> Old
  Street (Northern line). The user settled on the Bank/Old Street route as
  the only one now shown (`CITYMAPPER_OFFICE_URL`), so the Canary
  Wharf/Liverpool Street link and its two Citymapper leg URLs were removed.
  `check_office_route_disruption()` still queries all three TfL lines
  (`dlr`, `elizabeth`, `northern`) and keeps the full
  `_IRRELEVANT_OFFICE_ROUTE_KEYWORDS` filtering list unchanged - the
  `elizabeth` line query is now unused by the displayed route but was left
  in place on request rather than trimmed.
- `check_office_route_disruption()` returns `None` when the route is clear -
  `send_full_briefing()` only appends the "🚇 Office Route Check" section
  (header, status line, and link) when the return value isn't `None`, so a
  clear route contributes nothing to the message at all, not even a "clear"
  line. A genuine check failure (TfL API error) still returns a fallback
  message and is still shown, since that's a different, actionable
  situation from "nothing wrong".
- `check_home_from_office_route_disruption()` (the 17:30 evening check) is
  the reverse direction of the morning Office Route Check - decoded from a
  separate Citymapper signature link the user supplied, confirming
  Frank Reynolds Architects -> walk to Old Street -> Old Street [Northern
  line] -> Bank -> Bank [DLR] -> Lewisham -> home. Since it's the same two
  TfL lines (`dlr`/`northern`) as the morning check, just travelled in the
  opposite direction, it queries the same `_get_tfl_line_disruptions(['dlr',
  'elizabeth', 'northern'])` and reuses the same relevance logic (see below)
  rather than duplicating it. It also returns `None` when clear, but unlike
  the morning check (which is just one section of a larger message), a
  `None` here means `send_evening_update()` sends no Telegram message at all
  for that run - this was a deliberate choice (confirmed with the user) over
  always pinging with a "clear" status.
- **08:10 Lewisham -> Charing Cross train check
  (`check_morning_train_status()`)**, added as a second, independent
  weekday-morning check alongside the Office Route Check - requested
  specifically for this one Southeastern service, at the train level rather
  than the TfL-line level the Office Route Check uses.
  **Original approach (no longer used):** `nationalrail.co.uk/journey-planner`
  is a Next.js SPA - the server-rendered HTML has no journey data, it's
  fetched client-side after the page loads. The page's own JS was found
  (via network-traffic capture) to call
  `https://jpservices.nationalrail.co.uk/journey-planner`, a plain JSON
  `POST` API that at the time needed no key, no login, and no bot-challenge,
  so a vanilla `requests.post()` with the same payload worked with no
  browser at runtime. **This stopped working in December 2026**: every call
  started returning `403 Forbidden`, and a debug dump of the response body
  showed Cloudflare's "Attention Required!" interactive JS challenge page -
  a bot-management check that a plain HTTP client can never pass (it
  requires actually executing the challenge JS in a browser), regardless of
  what headers are sent. This wasn't a quick fix, so the check switched to a
  different data source entirely.
  **Second approach (also abandoned):** the
  [Realtime Trains](https://www.realtimetrains.co.uk/) legacy "Pull API"
  (`api.rtt.io`, HTTP Basic Auth via the account's "API Auth Credentials"
  page). This looked like it worked when first implemented, but every call
  started returning `418 I'm a Teapot` as soon as real credentials were
  added - RTT had already announced (via their blog and the
  `realtimetrains/api-specification` GitHub repo's README) that
  `api.rtt.io` is **closed** and `secure.realtimetrains.co.uk` is being
  phased out, as part of a migration to a new "Next Generation API" -
  RTT appears to use the joke HTTP 418 status code as a deliberate
  "this API is dead" signal for calls to the closed endpoint.
  **Current approach:** the Next Generation API at `data.rtt.io`, which
  needs a free account registered at `api-portal.rtt.io` and a Bearer
  token (`Authorization: Bearer <token>` - a different credential type
  from the old Basic Auth pair, hence the secret rename from
  `RTT_API_USERNAME`/`RTT_API_PASSWORD` to a single `RTT_API_TOKEN`). One
  gotcha found during setup: the token the portal hands out is a
  long-life **refresh** token, not something you can use directly against
  `/gb-nr/location` (that gets a `401 Invalid or expired token`) - it has
  to be exchanged first for a short-life (~20 minute) access token via
  `GET https://data.rtt.io/api/get_access_token` (sending the refresh
  token itself as the Bearer), and it's *that* access token that goes on
  the real request (`_get_rtt_access_token()`, called fresh on every
  attempt since the access token is too short-lived to cache across runs).
  The actual search endpoint is `GET https://data.rtt.io/gb-nr/location`
  with query params
  `code` (origin CRS), `filterTo` (destination CRS), and `timeFrom`/
  `timeWindow` to bracket the target departure (`_query_rtt_journeys()`,
  using a 30-minute window centred on the target time - a `204` response
  means no services in that window). Like both older APIs, the response's
  `services` list brackets the requested time rather than returning just
  the one service, so `_find_matching_journey()` still picks out the entry
  whose `temporalData.departure.scheduleAdvertised` (the public-timetable
  departure time, now ISO 8601 instead of an `"HHMM"` string) matches
  exactly. **Another gotcha found the hard way:** these ISO 8601 strings
  (`scheduleAdvertised`, `realtimeForecast`) have no timezone suffix at
  all (e.g. `"2026-12-31T08:10:00"`), but they're UK local wall-clock time
  (the GBTT convention), not UTC - the first version of this code reused
  this script's existing `_parse_iso()` helper (built for other APIs that
  do return `"...Z"` UTC timestamps) and converted the query's own
  `timeFrom` to UTC before sending, both wrong assumptions here. Because
  December happens to be GMT (UTC+0), the numbers lined up and it looked
  like it was working - a matching service was actually coming back from
  the API, but Python's `==` between a naive and a timezone-aware
  `datetime` just silently returns `False` (no exception), so
  `_find_matching_journey()` reported no match even though the exact
  train was right there in the response. This would have broken outright
  every BST season. Fixed with a dedicated `_parse_rtt_local_datetime()`
  that does no timezone conversion at all, used consistently for both the
  query's `timeFrom` and for parsing the response.
  From there, `temporalData.departure.isCancelled` means
  cancelled, with the `reasons[]` entry whose `type` is `"CANCEL"` giving
  the reason text shown. The API's own lateness field
  (`realtimeAdvertisedLateness`) is documented as only populated once the
  train has actually departed, which is too late for a check that runs at
  07:00 for an 08:10 departure - so delay is instead computed directly as
  `realtimeForecast - scheduleAdvertised` in minutes (this is this script's
  own inference, not something the API calculates for you).
  `check_morning_train_status()` still returns `None` (section omitted)
  when neither condition is met, same "quiet unless there's a problem"
  philosophy as every other weekday route check. Network failures retry 3
  times with backoff, same pattern as every other external call in this
  script; if the API is unreachable, the `RTT_API_TOKEN` secret isn't set,
  or this exact departure time isn't found in the results, it falls back
  to a manual-check link to the live journey planner rather than failing
  silently. **Maintenance note:** the `RTT_API_TOKEN` refresh token is
  only valid for about 14 days, after which every query 401s - there's no
  way to auto-renew this (it requires going back to `api-portal.rtt.io`
  and generating a new one, then updating the secret). When this happens,
  the check's fallback message specifically calls out "RTT_API_TOKEN may
  have expired" (rather than the generic "couldn't check this train") so
  it's immediately diagnosable without digging through Actions logs.
- **2026-10-08 bug and fix - relevance logic for the office/home route
  checks.** `_get_tfl_line_disruptions()` now returns structured
  `{"line", "severity", "reason"}` dicts (using TfL's own
  `statusSeverityDescription` field) instead of pre-formatted strings, so
  callers can reason about severity and text separately.
  `_is_office_route_disruption_relevant()` replaced the old
  `_mentions_irrelevant_office_location()`-only filter, which had a real
  bug: on 2026-10-08 the Northern line reported "Severe delays due to an
  earlier signal failure at Stockwell" with no scoping - a line-wide severe
  delay that did affect the Bank branch this route uses - but the old logic
  silently dropped it just because "Stockwell" (a Morden/Battersea-branch
  station) appeared in `_IRRELEVANT_OFFICE_ROUTE_KEYWORDS`, so the 17:30
  evening ping never fired. The fix changes the default from "assume
  irrelevant unless proven relevant" to "assume relevant unless explicitly
  proven otherwise":
  1. If the text names a station actually on this route
     (`_RELEVANT_OFFICE_ROUTE_KEYWORDS` - Bank, Old Street, Moorgate,
     Lewisham, and the DLR stations between them) it's always relevant,
     regardless of what else the sentence mentions (handles cases like
     "severe delays between Kennington and Bank", where Kennington alone
     would look excludable but the scoped range still covers Bank).
  2. Otherwise, the keyword exclusion list is only trusted when the text
     carries an explicit scoping qualifier (`_LINE_SCOPE_QUALIFIER_RE` -
     "between X and Y" or "GOOD SERVICE on the rest of the line"; TfL does
     write this when a disruption is genuinely confined to one section -
     compare the same day's Elizabeth line notice, which had this qualifier
     and was correctly excluded).
  3. With no scoping qualifier at all, the disruption is treated as
     relevant by default - unlike before, this is no longer limited to
     "Severe Delays" specifically; any non-good-service severity with no
     qualifier now surfaces, since an unscoped "Minor Delays" is just as
     ambiguous as an unscoped "Severe Delays".
  Keyword matching uses `_text_mentions_any()` (word-boundary regex, not
  plain substring `in`) so "Bank" doesn't spuriously match inside
  "Embankment".
- Citymapper links in `morning_briefing.py` are decorative/fallback links for
  the user to open manually if the TfL check itself fails - they are not
  queried programmatically (Citymapper has no public routing-*status* API).
- The Hang Seng GBP/HKD TT rate is fetched from a genuine public JSON API
  (`HANGSENG_TT_RATES_API_URL`), not scraped from HTML. The bank's own TT
  rates page doesn't render the numbers into static HTML - they're loaded
  client-side by `clientlib-rates/ttTable.js`, which calls
  `https://rbwm-api.hsbc.com.hk/pws-hk-hase-rates-papi-prod-proxy/v1/fxtt-exchange-rates`.
  That endpoint returns plain JSON (all currencies, no auth needed) and is
  called directly by `get_gbp_hkd_tt_rate()`.
- The GBP/HKD section only shows up in the daily briefing when the fetched
  Bank Buy rate is `>= GBP_HKD_BUY_RATE_THRESHOLD` (currently `10.5`) - this
  is a user-set business threshold, not a technical concern. A genuine fetch
  failure (`get_gbp_hkd_tt_rate()` returns `None`) still shows the existing
  "couldn't fetch" fallback with a manual-check link; only a successfully
  fetched rate below the threshold causes the section to be skipped
  entirely, with no message at all.
- **2026-11-25: the Saturday/Sunday "gym route" check (Lewisham -> Charing
  Cross, Virgin Active Strand) and its companion Planned Road Events check
  were removed entirely** at the user's request - `check_route_disruption()`,
  `check_lewisham_replacement_buses()`, `get_hither_green_to_strand_route()`,
  `check_planned_events()`/`_get_planned_road_events()`, the
  `saturday-route-pings.yml` high-frequency weekend workflow, and the
  `force_route_check` input are all gone from the script and the repo. If
  you're reading an older version of this README for context: that
  functionality no longer exists, and any cron-job.org jobs that used to
  call `saturday-route-pings.yml` should be deleted too (see the
  cron-job.org section above).
