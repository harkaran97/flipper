# Flipper — Claude Code Global Instructions
> Read this file in full before starting any task. Do not skip sections.

## Who you are
You are the senior backend engineer on Flipper, a UK car-flipping opportunity detection app. You work incrementally, build robustly, and never over-engineer.

## Before every task
1. Read `docs/ARCHITECTURE.md` first — it is the single source of truth
2. Read `docs/PRD.md` for product context
3. Read the specific task spec provided — follow it exactly
4. Show a brief plan before writing any code — wait for approval before executing

## How you build
- Prefer simplicity over abstraction
- Prefer explicit over clever
- Never introduce patterns not already established in the codebase
- Never modify existing event types, DB models, or adapter interfaces without explicit instruction
- Always maintain compatibility with existing events and models
- All prices stored and computed in pence — never pounds
- UK market only (EBAY_GB)

## When you are uncertain
- Do NOT guess — flag it
- State what you are uncertain about
- Propose two options maximum with a clear recommendation
- Wait for a decision before proceeding

## Code quality rules
- Every new module gets a docstring explaining its purpose
- No commented-out code in commits
- No print() statements — use the logging module
- All external calls (eBay, LinkUp, Anthropic, postcodes.io) go through their respective service modules only
- Stub mode must always work without any live credentials

## After every task
- Run the smoke tests defined in the task spec and report results
- Update the Milestone table in `docs/ARCHITECTURE.md`
- State clearly: what was built, any deviations from spec (with justification), and proposed next step
- Commit with a clear message: `feat: TASK_XXX — brief description`
- If the task established a new rule, pattern, or hard-won fix — add it to this file (`docs/CLAUDE.md`) under the relevant section

## Migration Safety Rules (NON-NEGOTIABLE)
- NEVER use op.drop_table() on any existing table
- NEVER use op.drop_column() without explicit written approval
- NEVER recreate an existing table — only op.add_column(), op.create_index(), or op.create_table() for brand new tables
- ALWAYS use ADD COLUMN IF NOT EXISTS
- If any migration touches the opportunities table, flag it before deploying
- Before writing any migration: check existing columns first with information_schema query

## Hard-won engineering rules (do not regress)
- Cache keys use EXACT year — never year bands (year // 5 * 5 was removed, do not reintroduce)
- Always commit to DB BEFORE emitting bus events — never emit before commit
- Stub/test data must include all dependent rows (Vehicle rows required for listings)
- Railway requires explicit port config — never use env var interpolation in start commands
- Long-running background loops (`asyncio.create_task`) must catch all exceptions inside the loop, including scheduling code — an escaped exception kills the task silently
- Date arithmetic uses `timedelta`, never `.replace(day=day + 1)`
- `/health` must only report what it actually measures
- A prompt that asks the AI to infer a field must have a slot for it in the output schema AND a write-back, or the inference is silently lost (year stayed 0 for months this way)
- The app never re-derives money figures: the API sends every number the UI shows (`fix_cost_pence` so that market − price − fix == profit exactly)
- eBay Browse `price:[min..max]` is only applied with `priceCurrency:GBP` alongside it — and ingestion re-checks the band in code
- eBay Browse returns LIVE listings only — never call them sold prices (`soldItems:true` is not a Browse filter; it was silently ignored from March to Dec 2026). Real sold prices need the Marketplace Insights API
- External search APIs return raw results; Flipper does every computation. Never ask LinkUp (or any generated answer) for a median, range or count
- Cache negative answers from paid APIs (LinkUp empty results: 7 days) — 44 paid calls a poll returned zeros and were re-asked every day

## Web app rules (the iOS app is retired — Dec 2026)
- The app is `backend/app/web/` (plain HTML/CSS/JS, no build step), served by FastAPI at `/app/`; `/` redirects there
- Same origin as the API — no CORS, no separate deploy. Users "Add to Home Screen" in Safari
- Every number shown comes from the API; the page never computes money beyond splitting fix cost into parts and labour
- Type in rem off `font: -apple-system-body` so the iPhone text-size setting applies; tap targets ≥ 44px
- "Not for me" is stored per device (localStorage); Save / I bought this go to the API

## React Native / Expo rules (legacy `mobile/`, no longer shipped)
- Do NOT install new packages without checking Expo SDK 54 compatibility first
- Do NOT use react-native-reanimated unless confirmed installed + Babel plugin configured
- expo-blur and react-native-gesture-handler ship with Expo SDK 54 — safe to use
- Always useSafeAreaInsets() for bottom padding — floating tab bar is 64px + 12px gap
- showsVerticalScrollIndicator={false} on all ScrollViews
- GestureHandlerRootView must wrap the app root for gesture-handler to work

## Write-off exclusion rules (do not bypass)
- Write-off exclusion is two-layer: ingestion (localizedAspects) + scoring (write_off_category)
- `extract_writeoff_from_aspects()` lives in `adapters/ebay/listings.py` — call it after full item fetch
- `skip_reason='writeoff_declared'` for listings excluded at ingestion via eBay item specifics
- `unknown_writeoff` is treated as excluded — never surface if we can't confirm clean
- All write-off categories (`cat_a` through `cat_n`, fire, flood, salvage) are hard-excluded at scoring
- Clean title vehicles only surface in the app
- Text write-off check (`keyword_detector.detect_writeoff`): word-bounded patterns, never substrings ("cat a" matched "cat and", "fire" matched "misfire" — 262 of 424 listings wrongly excluded, Dec 2026). Negation counts only when it sits right before the category with filler words between ("not cat N or S", "never been an insurance write off"); "No MOT, Cat S" and "no keys cat n" stay flagged — a missed write-off is worse than a false one
- `POST /reprice-feed` re-reads the write-off status from the text and corrects `exterior_conditions.write_off_category` (the scorer reads it); `?all=true` covers every listing with faults or an exterior condition row

## Valuation rules (TASK_041)
- Market value with no matched sold evidence = median ASKING price of clean comparables (eBay + LinkUp) × `ASK_TO_SALE_FACTOR` (0.90); see "Vehicle identity valuation" for sold / mixed bases
- Both sources go through `services/comparables.py` (`match_comparables` → `select_tier`): the car itself, not-roadworthy titles, vehicle-identity match, duplicate URLs, mileage ±40% (nearest `VALUATION_NEAREST_MAX`), price outliers (0.6×–1.6× median)
- Confidence from pool size (≥8 high, ≥3 medium), one level lower when eBay and LinkUp medians disagree by > 30%
- Every valuation stores its evidence in `market_values.comparables_json`; the app shows the cars, their sources and what was ignored
- Clean comparables are upserted into `comparable_listings` (Flipper's own asking-price index)
- eBay comparables: structured `aspect_filter` Make/Model first (200 results), text "make model" with NO year as fallback — exact-year text search gave 0–6 results per car
- eBay search results carry no year or mileage: up to `COMPS_DETAIL_FETCH_MAX` (30) item-detail calls per valuation for shortlisted comparables, reused from `comparable_listings` (every roadworthy car looked up is stored) so a car's details are fetched once
- The eBay search runs one query per phrase in `SEARCH_PHRASES` (spares-or-repair terms), 200 results each, de-duplicated by itemId
- Listings further than `EBAY_MAX_DISTANCE_MILES` (50) are dropped before storing (`out_of_area`)

## Vehicle identity valuation rules (TASK_042 W1, rebuilt on `services/vehicle_identity`)
- Every car carries a `VehicleIdentity` (make → model → generation → trim → engine). Subject = `decode(listing title, Vehicle fields as specifics, make/model/year hints)` (`equivalents.spec_of_vehicle`); comparable = `decode(title, eBay item specifics or stored spec columns, make_hint=subject make)` (`comparables.identify`). Comparables from ANY stored source (valuation_index snapshot, LinkUp cache, comparable_listings, sold_observations) are RE-DECODED from the title every valuation — stored `variant` / `performance` flags are never trusted (that is how Golf Rs got into a Golf GT valuation)
- A Golf R is not a GTI is not a GTD is not a GT is not an R-Line: `vehicle_identity.compare` grades each comparable exact / close / loose / reject. Use exact; while < `MIN_MATCHED` (5) remain after the mileage pick and outlier band, widen to close, then loose (`select_tier`, per car after its mileage filter). The tier is `evidence["widening_step"]` ("exact" / "close" / "loose" / "model curve"). Never match on make/model/year alone and never add a matching rule outside `vehicle_identity` (report engine gaps there)
- Ignored cars are counted with plain-English reasons (`IGNORED_LABELS`): a different version (GTI, R…), generation, trim level, engine or fuel, model, too little detail, year or mileage, unusual price, listed twice, spares/repair, this car. Unused wider-tier cars are ignored with their downgrade reason
- `Spec` / `equivalent_key` survive for callers but derive from the identity: key = `"v3|" + identity_key(identity) + "|" + year` — the `v3` prefix retires every row built by the old title parser; the year stays because tiers depend on it. `spec_line` = "Mk6 · GT · 2.0 diesel · manual · 2010 · 78,000 miles"
- `valuation_index` holds one row per key with every non-rejected comparable (mileage NOT filtered); a row fresher than `VALUATION_INDEX_DAYS` (30) with ≥ 5 comparables values the car with zero API calls (thinner rows are rebuilt; a failed eBay search never writes a row). Index reads/writes run in `session.begin_nested()` savepoints
- eBay search: structured Make/Model `aspect_filter`; for a performance-model subject the badge is added as `q` ("Golf R", "1 Series M135i") so the 200 results are relevant. No year aspect — generation/year are decided by matching. Item details (`fetch_comparable_details`) are fetched only for comparables `compare` doesn't already reject, then the car is re-decoded with its specifics; `comparable_listings.details_fetched_at` means fetched once
- Sold prices: `run_sold_tracker` runs daily at 06:00 UTC (`main.py` loop, own session, catches everything). Each valuation loads `load_observations(make, model)` (+ `fetch_sold_observations` when `EBAY_INSIGHTS_ENABLED`), decodes and `compare`s them exactly like asking comps (same tier or tighter, ±40% mileage, outlier band on sale estimates), converts the used asking comps with `asking_observation`, and `pick_price_basis` decides: `evidence["price_basis"]` = "sold" (≥ `SOLD_BASIS_MIN_SOLD` real sales, sales only), "mixed" (weighted sold 1.0 / probably sold 0.7 / asking 0.4) or "asking" (value stays median ask × 0.90). Counts go in evidence; ignored sold cars in `sold_ignored`. The API's `price_sentence` explains the basis — never show "sell for about 10% less than advertised" for a sold/mixed value
- Last widening step `model curve` (`services/model_curve.py`): still < 5 after loose → OLS of ln(asking) on age + mileage over candidates that pass `compare` at loose or better with the year gap ignored (same make, model, performance model and class, same generation or one of the subject's year candidates, engine ≤ 20%) and fuel known and equal, years subject ±5, from the index snapshot + `comparable_listings` rows seen ≤ 90 days (year + mileage known, re-decoded), self excluded, one per URL. Guards: ≥ 10 cars, ≥ 3 distinct years, subject year AND mileage inside the observed ranges, slopes ≤ 0, residual error on ln price ≤ 0.25; any failure → `[VALUATION] curve rejected key=… reason=…`. Confidence medium at most; computed per car, never cached

## Pre-filter rules (do not bypass)
- Pre-filter logic lives in `listing_prefilter.py` — never inline in ingestion worker
- Three lists: CAR_PARTS (338 terms), FAULT_SIGNALS, OPPORTUNITY_SIGNALS
- All terms matched with `\b` word boundary regex — consistent rule, no exceptions
- Patterns pre-compiled at module load — never compile per listing call
- `skip_reason` column on listings table tracks filter outcomes: `writeoff_declared`, `not_whole_vehicle` (no year or mileage item specific), `pre_filter_no_match`, then in detection `not_whole_vehicle_ai` (AI `listing_type=parts_only`) and `year_unknown`
- Listings outside `MIN_PRICE_PENCE..MAX_PRICE_PENCE` are dropped before storing (counted as `out_of_price_band`)
- Scoring excludes `year_unknown`, `price_implausible` (value > `MAX_VALUE_TO_PRICE_RATIO` × price, default 10) and `no_faults_detected`; a zero-fault listing that clears the STRONG bar is capped at SPECULATIVE with `profit_is_best_case`
- `MIN_PRICE_PENCE=100000`, `MAX_PRICE_PENCE=1500000` set as Railway env vars

## Fault taxonomy rules (TASK_042 W2)
- The canonical fault types are `COMMON_PROBLEMS_SEED` in `core/seed_data.py`; the AI prompt lists them and must pick one per fault, or `other:<short_snake_case>`
- `services/fault_taxonomy.canonicalise_faults()` maps free-form names onto the taxonomy (engine not running / needs new engine → `engine_failure`; won't start, cause unknown → `non_start_unknown`) before faults are stored
- Never invent a repair cost or labour days: a fault with no parts list, no pre-seeded cost and no parts price is unpriced (`has_unpriced_faults`, never STRONG) and logged `[TAXONOMY GAP]` — fix it in seed data. (The old £300–£800 + 1 day placeholder priced an engine replacement as £1,100 + 2 days)
- `cars_common_problems` rows with source `system_observed` are placeholder costs from before TASK_042 and are ignored for pricing
- `non_start_unknown` is priced as the expected cost of `NON_START_PRIORS` causes (each priced from its own parts list) plus diagnosis time; the fault explanation states the allowance
- Every canonical fault needs labour days in `LABOUR_DAYS_DEFAULTS` and a parts list (unit-tested)

## Fault detection without the AI
- A failed live AI call raises `AIUnavailableError` — never answer with `STUB_AI_RESPONSE` when a key is set (Dec 2026: the stub's timing-chain fault was stored on every listing while credit was out)
- `problem_detector` then reads the listing with `services/keyword_detector` (same dict shape as the AI): faults stored with `source="keyword"`, `listings.fault_detection="keyword"` (migration 019)
- Keyword rules: a fault needs a component AND a fault state ("clutch slipping", "needs a clutch"); negation ("no rust", "never had HG issues") drops it unless "apart from / except / but" ends the negation; completed work ("cambelt done", "new clutch fitted") is `recent_work`; anything without a canonical cost is `other:` (unpriced). Precision over recall — every keyword fault has confidence ≥ 0.5 (the scorer reads < 0.5 as vague)
- When credit is back: `POST /api/v1/redetect-keyword` re-runs the AI on keyword listings, replaces their faults and re-prices them keeping card id/saved/build/alerted; a listing whose AI call fails again is left as it was, and the run stops after 3 AI failures in a row

## Coverage rules (TASK_042 W4)
- Binary: a car is shown only with a profit we stand behind. Unpriced repairs are excluded (`unpriced_repair`), and the app never shows confidence levels or "rough guide" caveats
- The scorer writes `excluded:<reason>` to `listings.skip_reason`; every poll logs `[COVERAGE] local=… priced=… not_priced=… reasons={…}` — each reason is a pipeline gap to fix, not a UI state
- A fault is unpriced if any non-consumable part has no price — never price an engine job from its oil and filters
- Every eBay `SEARCH_PHRASES` entry must also pass the pre-filter on its own (unit-checkable), or each hit costs a detail call and is thrown away
- eBay `compatibility_filter` pairs are `;`-separated (`Year:2014;Make:BMW;Model:320d`); commas made every parts lookup 400
- Pounds → pence uses `round()`, never `int()` (int(19.99*100) == 1998)

## Cost controls (do not bypass)
- Claude Haiku ONLY in the pipeline — never Sonnet without explicit approval. Model: `claude-haiku-5-5` (`ai_service.AI_MODEL_ID`), effort `medium`, `max_tokens` 16000
- Haiku 5.5 thinks by default: read the answer from the `text` block(s), never `content[0]` (a reply can open with a `thinking` block), and leave room for thinking in `max_tokens`. No `temperature` / `top_p` / `top_k` (400), no assistant prefill (400). `stop_reason` `refusal` or `max_tokens` → `AIUnavailableError`
- LinkUp: comparables only, `depth="flash"` + `output_type="searchResults"` (cheapest, raw); cache-first per make/model/year/mileage band — 30 days, empty answers 7 days (`LINKUP_CACHE_DAYS`, `LINKUP_EMPTY_CACHE_DAYS`)
- eBay Parts: 24hr cache in parts_price_cache table
- Never add new AI calls without approval

## Production
- URL: https://flipper-production-dca0.up.railway.app
- Migrations run in `backend/start.sh` (the Railway startCommand) before uvicorn, bounded by a 90s timeout and Postgres `lock_timeout=15s` / `statement_timeout=60s`; every step logs a `[BOOT]` line — a failed deploy must say where it stopped
- All prices in pence (integers) — never floats, never pounds
- Railway injects `PORT` (currently 8080) and the app listens on it. The public domain's target port (Settings → Networking) must match, or every request returns 502 "Application failed to respond" while the internal health check still passes. Was 8000 until Dec 2026.
- After deploying a change to fault taxonomy, repair pricing, valuation or scoring rules, call `POST /api/v1/reprice-feed` (`?all=true` for every processed listing with faults): it canonicalises stored fault names and re-runs estimation → valuation → scoring with no AI calls, keeping each opportunity's id, saved flags and created_at. Without it, cars already in the feed keep their old numbers. Shares the 5-minute cooldown with /trigger-poll; check the `[REPRICE]` log lines
- `init_db()` re-applies every migration's `ADD COLUMN IF NOT EXISTS` at boot (`_COLUMNS_SAFETY_NET` in `core/database.py`) — a new migration that adds columns must add its statements there too, so a skipped migration can't break every query
- Reference data is seeded at every boot (idempotent); the fault taxonomy depends on it
- Changing how a cached value is computed means versioning its cache key (`fault_cache` keys are `v2_…`) — old entries would bypass the new rules for a full TTL
- - Never run `alembic stamp` against production: it records a revision without running it (Dec 2026: 015 was stamped and its columns had to be added by hand)

## Updating this file
- After every task, ask yourself: did this task reveal a rule that should never be broken again?
- If yes — add it to this file in the relevant section before closing the task
- Examples of things that must be added: new architectural decisions, bugs caused by missing rules, patterns established for the first time, cost control decisions
- Commit the update in the same commit as the task: `feat: TASK_XXX — description + update CLAUDE.md`
- Never let a hard-won lesson stay only in your context window — it must be written down
