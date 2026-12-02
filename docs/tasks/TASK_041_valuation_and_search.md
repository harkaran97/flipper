# TASK 041 — Honest valuations and a targeted search

**Reference:** `docs/ARCHITECTURE.md`, `docs/CLAUDE.md`
**Milestone:** 42
**Depends on:** TASK_005 (market value), TASK_036 (broad search), TASK_040
**Engineer:** Claude Code

---

## Objective

Every profit figure depends on "what it will sell for", and that number is currently not a
sold price. This task makes the market value honest (clean, comparable asking prices adjusted
to a likely sale price, with confidence we actually measured), and points the eBay search at
the cars Flipper is for: spares or repair, near you.

---

## Why (verified against prod logs, poll of 1 Dec 2026, deployment `88ffde2e`)

| # | Finding | Evidence |
|---|---|---|
| V1 | **eBay "sold comps" are live listings.** `sold.py` sends `soldItems:true` to the Browse API, which has no such filter and returns active items. Real sold data needs the Marketplace Insights API (never approved, per the file's own note). | Code; `sort=endTimeSoonest` on live items |
| V2 | **The car is valued against itself and against other broken cars.** The query is just `make model year`, condition "Used" (UK spares listings are "Used"), so results include spares/non-runners/write-offs and the listing being valued. | 13 of 42 excluded cars had market value **exactly equal** to their own asking price; 10 of 42 got 1 result |
| V3 | **LinkUp returns nothing, every time.** The prompt demands *sold* prices only; web search can't find them, so the structured answer is all zeros. | 44 of 44 calls: `median_sold_price_gbp: 0` |
| V4 | **Zero answers aren't cached**, so the same question is paid for again each poll. | `_get_linkup_data` only stores `median_gbp > 0` |
| V5 | **Confidence isn't measured.** It comes from LinkUp's self-reported `sample_count`, or from the raw eBay result count including junk. | `linkup_confidence(...)` / `get_confidence(len(prices))` |
| S1 | **The search fetches every used car.** `q=""`, newest 50 in category 9801. Most are ordinary cars with no fault. | 8 `no_faults_detected`, 10 `negative_profit` of 42 |
| S2 | **The distance filter is ignored.** `maxDeliveryDistance` does nothing for collection-only cars. | Only 10 of 50 listings within 50 miles; 14 over 100 (Dalkeith, 235) |

---

## Changes

### 1. Clean comparables (V1, V2) — `adapters/ebay/sold.py` → rename intent, keep file

- Remove `soldItems:true` and `sort=endTimeSoonest`; sort by `bestMatch`. Fix the module and
  class docstrings to say these are **active asking prices**.
- Fetch up to 50, then filter in a new pure function
  `clean_comparables(items, exclude_item_id) -> list[SoldListing]` in the same module:
  - drop the listing being valued (`itemId == exclude_item_id`, compared on the numeric part)
  - drop titles matching a **not-roadworthy** list (whole-word): `spares, repair, repairs,
    non runner, non-runner, not running, project, breaking, salvage, cat s, cat n, cat c,
    cat d, cat b, write off, written off, engine fault, gearbox fault, needs work, no mot,
    damaged, flood, fire`
  - drop prices outside 0.4×–2.5× of the remaining median (outliers, typos, parts)
- `search_sold` gains `exclude_item_id: str | None`; the valuator passes `listing.external_id`.
- `SoldListing` is unchanged (its name stays; its docstring says "comparable listing").

### 2. LinkUp: raw search results only, cheapest tier, validator on every car (V3, V4)

**Principle:** LinkUp is the boss of *search*; Flipper does every computation. No median,
range or count is ever asked of LinkUp.

- Call: `depth="flash"` (lowest tier: ranked sources and snippets), `output_type="searchResults"`
  (raw results — title, URL, snippet — no generated answer), `from_date` = 90 days ago,
  `max_results=20`.
- Query (facts only, no instructions to compute):
  `"{year} {make} {model} {trim} {engine}L {fuel} for sale UK {mileage_band} miles"` —
  e.g. `"2018 Nissan Juke Tekna 1.2L petrol for sale UK 60,000 miles"`.
  `mileage_band` = vehicle mileage rounded to the nearest 10,000; omitted if unknown.
- New pure parser `parse_linkup_results(results, year) -> list[Comparable]` in
  `adapters/linkup/search.py`:
  - one comparable per result; take the result only if its title or snippet names the model
  - price = the single `£` amount in £300–£100,000 found in the title/snippet; results with
    **no price or more than one distinct price are skipped** (list pages, finance quotes)
  - year (19xx/20xx) and mileage (`NN,NNN miles`) parsed when present
  - source = the URL's domain
- **Caching:** key = make, model, year, mileage band. Results (parsed comparables) cached
  **30 days** (asking prices don't move much within a month); empty results cached **7 days**
  (often just not indexed yet). A key is never paid for twice inside its TTL. TTLs are
  settings: `LINKUP_CACHE_DAYS=30`, `LINKUP_EMPTY_CACHE_DAYS=7`.
- **Role in the valuation:** LinkUp comparables join the same pool as eBay's and go through the
  same `clean_comparables` rules (self, not-roadworthy titles, outliers). LinkUp is called for
  every car (cheap, and cached per model), so it always acts as the cross-check in step 3.

### 3. One pool of comparables, one honest number (V5)

**New table `comparable_listings`** (brand-new table — `op.create_table`, migration 016,
idempotent `CREATE TABLE IF NOT EXISTS`): `id, source (ebay|linkup), url (unique),
title, price_pence, year, mileage, make, model, seen_at`. Every clean comparable is upserted
by URL. This is the start of Flipper's own asking-price index; later valuations can be read
from it with no API call.

New pure function `combine_valuation(ebay: list[Comparable], linkup: list[Comparable]) -> dict`
returning `median_value_pence, low_value_pence, high_value_pence, confidence, comp_count,
source`:

- Pool = clean eBay + clean LinkUp comparables, de-duplicated by URL. Where year is known,
  keep year ±1; where both mileages are known, keep within ±40% of the car's mileage.
- Asking-price estimate = median of the pool.
- **Confidence (measured by us):** high if ≥ 8 comparables, medium if ≥ 3, else low; then
  **one level lower** if the eBay median and LinkUp median (each with ≥ 3 comparables) differ
  by more than 30%. This is LinkUp's validator job.
- **Asking → sale price:** × `ASK_TO_SALE_FACTOR` (new setting, default **0.90**).
- `comp_count` = pool size. Range = pool min/max × factor.
- `source` = `ebay_asking`, `linkup_asking` or `combined` (string column, no migration).
- `sold_comp_urls` keeps its name; it now holds the pool's URLs (both sources).
- **The valuation keeps its evidence.** New column `market_values.comparables_json`
  (migration 016, `ADD COLUMN IF NOT EXISTS`; `market_values`, not `opportunities`) stores a
  snapshot of exactly what was used and what was ignored:
  ```json
  {
    "used": [
      {"title": "2018 Nissan Juke Tekna DIG-T", "price_pence": 849500, "year": 2018,
       "mileage": 61000, "source": "autotrader.co.uk", "url": "https://…"}
    ],
    "ignored": {"the car itself": 1, "spares or repair": 6, "price outlier": 2,
                "different year or mileage": 3},
    "median_asking_pence": 849500,
    "factor": 0.90
  }
  ```
  A snapshot, not a join to `comparable_listings`, so the explanation never changes after
  the fact even if a listing is later updated or removed.

The old `linkup_market_value_cache` table and structured-output path are no longer used;
leave the table in place (no drop), remove the dead code.

### 4. Targeted search (S1) — `adapters/ebay/listings.py`

- Replace the single broad query with one search per phrase in
  `SEARCH_PHRASES = ["spares or repair", "spares repair", "non runner", "engine fault",
  "gearbox fault", "needs work", "starts and drives but"]`, each `limit=50`,
  `sort=newlyListed`, same category / price / currency filters. Merge and de-duplicate by
  `itemId`, preserving the order found.
- About 7 Browse calls per poll instead of 1 — well inside the default daily quota.
- The keyword pre-filter stays as a second gate.

### 5. Distance enforced (S2) — `workers/ingestion_worker.py`

- After computing `distance_miles` and **before storing**, drop listings further than
  `settings.ebay_max_distance_miles` (default 50). Count as `out_of_area` in poll stats and
  `[PRE-FILTER SUMMARY]`. Unknown distance (lookup failed) is kept.
- Move the distance lookup ahead of the store so dropped listings never hit the database.

### 6. Show the working (API + web app)

The headline stays one number. Behind it, the user can always see what it's made of, with
every source explicit.

**API** — `OpportunityDetail` gains:
```python
valuation: ValuationBreakdown | None
# ValuationBreakdown: median_asking_pence, factor, used: list[Comparable], ignored: dict[str, int]
# Comparable: title, price_pence, year, mileage, source_label, url
```
`source_label` is human: `eBay`, `AutoTrader`, `Gumtree`, `Motors.co.uk`, else the domain.
Built from `market_values.comparables_json`; `None` for rows valued before this task.

**Web app — "What it will sell for" panel:**
- Headline: *about £7,650*
- Plain explanation: *"The middle asking price of 9 similar cars for sale is £8,500. Cars
  usually sell for about 10% less than they're advertised for, so we expect about £7,650."*
- *"See the 9 cars"* (expandable): one row per comparable — title, year · mileage, asking
  price, and a **source badge** (eBay / AutoTrader / Gumtree …); each row opens the listing.
  Sorted by price so the middle one is easy to spot; the median row is marked "middle price".
- Under the list, the ignored counts in plain words: *"We ignored 12 others: 6 spares or
  repair, 3 a different year or mileage, 2 unusual prices, 1 was this car."*
- When eBay and LinkUp disagreed (confidence downgraded): *"eBay and other sites disagree on
  price for this car — treat this figure with care."*
- Rows valued before this task fall back to today's "similar cars on eBay" links.

---

## Out of scope

- eBay **Marketplace Insights API** (real sold prices). Owner action: apply in the eBay
  developer portal. When approved, a new adapter replaces step 1's source and the factor
  in step 3 becomes 1.0.
- Mileage-adjusted valuation (needs per-comp mileage, i.e. an item fetch per comparable).
- Number plate / history checks (v2), the parts price index (later).
- Rescoring old rows — the 14-day window hides them.

---

## Open questions (decide before build)

1. ~~Ask-to-sale factor~~ — **decided: 0.90.**
2. **LinkUp tier** — **decided: cheapest (`flash`, raw `searchResults`)**, used as a validator
   on every car. Owner to confirm flash is the cheapest tier in the LinkUp dashboard.
3. **Poll twice a day** (09:00 and 18:00 UK) now that each poll is targeted? AI cost scales
   with listings that pass the gates, roughly doubling. *Recommendation: yes, once the first
   few days show the pass rate.*

---

## Acceptance criteria

### Unit
1. `clean_comparables`: drops the listing's own item id, every title in the not-roadworthy
   list, and prices outside 0.4×–2.5× of the median; keeps clean ones in order.
2. `combine_valuation`: every row of the table in step 3, including the > 30% disagreement
   downgrade and the factor.
3. LinkUp: called with `depth="flash"`, `output_type="searchResults"`; the parser keeps a
   result with one price, skips one with none or several, reads year and mileage; an empty
   result is cached 7 days, a non-empty one 30 days, and a second call for the same key
   inside its TTL makes no request.
3c. `combine_valuation` returns the evidence snapshot: every used comparable, ignored counts
   by reason, the median asking price and the factor; `median × factor == median_value_pence`.
3d. Detail API returns `valuation` with `source_label`s; web app lists the comparables with
   source badges and links, marks the middle price, and shows the ignored counts (checked in
   Chromium at iPhone size).
3b. `comparable_listings`: upsert by URL (seen twice → one row, `seen_at` updated);
   migration 016 runs twice cleanly.
4. Search: phrases are queried, results de-duplicated by `itemId`.
5. Distance: a listing at 80 miles is dropped as `out_of_area`; unknown distance is kept.

### Stub end-to-end
6. Stub sold comps include one copy of the listing itself, two spares titles and one outlier;
   the stored `comp_count` excludes all four.

### Production (after deploy, one poll)
7. No excluded listing has `value == price` from a single self-match.
8. `[PRE-FILTER SUMMARY]` shows `out_of_area`; at least 90% of stored listings are within
   50 miles.
9. LinkUp: every call logged with how many results it returned and how many parsed into
   comparables; repeat keys inside the TTL make no call.
10. Share of `no_faults_detected` + `negative_profit` falls versus the 1 Dec baseline (18 of 42).

---

## Deviations (as built)

- Cleaning, parsing and combining live in a new `services/comparables.py` (shared by both
  sources) instead of `sold.py` / `linkup/search.py`.
- Self-match uses the listing's eBay item number in the comparable's URL, so
  `search_sold` keeps its signature (no adapter interface change).
- The LinkUp comparables cache reuses the existing `linkup_market_value_cache` table
  (key prefix `comps:v2:`, comparables in `raw_response_json`) instead of a new table — no
  migration; its median columns are unused.
- Stub cars moved so one (Leeds) exercises `out_of_area`; stub eBay comparables now include
  a self copy, two spares titles and an outlier.

## After completion

- Milestone table, `docs/CLAUDE.md` rules: "eBay Browse returns live listings only — never
  call them sold prices"; "cache negative answers from paid APIs"; "external search APIs
  return raw results; Flipper does every computation (no medians or counts from an API's
  generated answer)".
- Commit: `feat: TASK_041 — honest valuations and a targeted search`.
