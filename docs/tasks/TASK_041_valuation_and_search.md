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

### 2. LinkUp asks for asking prices, and zeros are cached (V3, V4) — `adapters/linkup/search.py`

- Prompt: *"What are current UK asking prices for a {vehicle} in good, roadworthy condition?
  Use AutoTrader UK, eBay Motors UK, Gumtree and dealer listings from the last 3 months.
  Ignore spares/repair, damaged and write-off listings. Return the median asking price,
  the lowest and highest asking price, and how many listings you based it on."*
- Schema fields become `median_asking_price_gbp`, `price_range_low_gbp`,
  `price_range_high_gbp`, `listing_count`. Map them in `_get_linkup_data`; the
  `linkup_market_value_cache` columns are reused as-is (median stored in
  `median_sold_price_gbp`, a naming wart noted in a comment — no migration).
- Cache **empty** answers too, with `ttl_days = 3` (normal answers keep 30). A zero result
  must never trigger a second paid call for the same key within 3 days.

### 3. One honest number (V5) — `services/market_valuator.py`

New pure function `combine_valuation(ebay_asks: list[int], linkup: dict | None) -> dict`
returning `median_value_pence, low_value_pence, high_value_pence, confidence, comp_count,
source`:

| Inputs | Asking-price estimate | Confidence |
|---|---|---|
| ≥ 3 clean eBay asks and a LinkUp median | mean of the eBay median and LinkUp median | high if ≥ 8 eBay asks, else medium; **one level lower** if the two differ by > 30% |
| ≥ 3 clean eBay asks only | eBay median | high if ≥ 8, else medium |
| < 3 eBay asks, LinkUp median with `listing_count` ≥ 5 | LinkUp median | medium |
| < 3 eBay asks, LinkUp otherwise | LinkUp median | low |
| nothing usable | 0 | low |

- **Asking → sale price:** multiply the estimate by `ASK_TO_SALE_FACTOR` (new setting,
  default `0.92`). Cars sell below their asking price; this is the assumption, stated.
- `comp_count` = clean eBay asks + 1 if LinkUp contributed.
- Range = min/max of clean eBay asks and LinkUp low/high, each × factor.
- `source` = `ebay_asking`, `linkup_asking`, or `combined` (string column, no migration).
- `sold_comp_urls` keeps its name; it now holds the **clean** comparables' URLs.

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

### 6. Web app wording

- "Sells for (similar cars)" stays. "See the cars it's compared with" becomes
  **"See similar cars for sale"**. The confidence sentence says "similar cars for sale",
  not "sold".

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

1. **Ask-to-sale factor 0.92** (cars sell for ~8% under asking). Fine, or lower for a more
   cautious profit figure, e.g. 0.88? *Recommendation: 0.90 — profit is better under- than
   over-stated for your dad.*
2. **Poll twice a day** (09:00 and 18:00 UK) now that each poll is targeted? AI cost scales
   with listings that pass the gates, roughly doubling. *Recommendation: yes, once the first
   few days show the pass rate.*

---

## Acceptance criteria

### Unit
1. `clean_comparables`: drops the listing's own item id, every title in the not-roadworthy
   list, and prices outside 0.4×–2.5× of the median; keeps clean ones in order.
2. `combine_valuation`: every row of the table in step 3, including the > 30% disagreement
   downgrade and the factor.
3. LinkUp: a zero answer is cached with `ttl_days=3`; a second call for the same key inside
   3 days makes no request.
4. Search: phrases are queried, results de-duplicated by `itemId`.
5. Distance: a listing at 80 miles is dropped as `out_of_area`; unknown distance is kept.

### Stub end-to-end
6. Stub sold comps include one copy of the listing itself, two spares titles and one outlier;
   the stored `comp_count` excludes all four.

### Production (after deploy, one poll)
7. No excluded listing has `value == price` from a single self-match.
8. `[PRE-FILTER SUMMARY]` shows `out_of_area`; at least 90% of stored listings are within
   50 miles.
9. LinkUp: non-zero answers for at least half of calls, or cached zeros (no repeat cost).
10. Share of `no_faults_detected` + `negative_profit` falls versus the 1 Dec baseline (18 of 42).

---

## After completion

- Milestone table, `docs/CLAUDE.md` rules: "eBay Browse returns live listings only — never
  call them sold prices"; "cache negative answers from paid APIs".
- Commit: `feat: TASK_041 — honest valuations and a targeted search`.
