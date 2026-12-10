# UK data sources for Flipper (research, 10 Dec 2026)

Checked from web search results and official page snippets; gov.uk API docs could not be fetched directly from the build sandbox. **[U]** = not confirmed from a primary source — check at sign-up.

## Top 5, by impact

| # | Source | Gap it closes | Cost | Owner action |
|---|---|---|---|---|
| 1 | **DVSA MOT History API** (by reg) | Mileage history, past fails/advisories, exact model/engine/fuel, first-use date | Free | Apply for a key |
| 2 | **DVSA anonymised MOT bulk data** | Fault-likelihood priors by make/model/age/mileage | Free (OGL) | None — download |
| 3 | **Reg plate capture** (eBay VRM field if exposed, else vision on photos) | Unlocks #1, #4, #5 | ~£0 | None (v2 per product decision) |
| 4 | **DVLA Vehicle Enquiry Service** | Tax/MOT status, marked for export, V5C date, cc, colour | Free [U] | Apply for a key |
| 5 | **Paid reg valuation + write-off/finance check on shortlisted cars only** (MarketCheck UK, UK Vehicle Data, Total Car Check, MotorCheck) | Trade/sold values; Cat S/N status | ~£0.10–£2/lookup | Quotes |

## Listings beyond eBay
- **eBay stays the only automated source.** No other site with spares/repair stock offers a read API.
- Copart UK, Gumtree and Facebook Marketplace **prohibit scraping** in their terms. Do not use Apify-style scrapers.
- Legitimate route: an **alerts inbox** — saved-search emails from Gumtree/Copart/Facebook to a dedicated mailbox that Flipper parses.
- Copart UK membership (~£100 + £75/yr) is the biggest extra stock source for damaged cars; bidding stays manual.
- Synetiq/IAA, BCA, Manheim, SMA are trade-only.
- MarketCheck UK has a self-serve API (free starter tier) — useful for **comparables**, not spares stock.

## Valuations (sold/trade)
- **eBay Marketplace Insights API** (real sold prices): restricted release, approval unlikely — one cheap application is worth it.
- **eBay Product Research** (Seller Hub): 3 years of sold prices, UI only. Use it by hand to calibrate `ASK_TO_SALE_FACTOR` on 30–50 cars.
- **MarketCheck UK** price prediction: VRM + mileage + postcode, per-call after free tier [U rate].
- CAP HPI / Glass's / Auto Trader valuations: enterprise or retailer-only.
- Recommendation: asking-price comparables (eBay + LinkUp, later MarketCheck) remain the core; calibrate the discount by hand.

## Vehicle data by reg
- **MOT History API**: new OAuth2 client-credentials + API key (old v6 key API retired 1 Sep 2025). 500k req/day, 15 rps. Fields: make, model, fuel, colour, engine size, first-use date; per test: date, result, odometer, defects (ADVISORY/MINOR/MAJOR/DANGEROUS) with text. Register: https://documentation.history.mot.api.gov.uk/mot-history-api/register
- **DVLA VES**: `x-api-key`; no model field [U]. https://developer-portal.driver-vehicle-licensing.api.gov.uk/
- Paid write-off/finance/stolen checks: UK Vehicle Data (VDI), Total Car Check, MotorCheck (£50/mo minimum), Experian/cap hpi (enterprise). ~£1–£4 per full check [U].

## Fault likelihood
- **DVSA anonymised MOT tests** (2005→, OGL, annual CSVs, multi-GB): group 2019+ data by make/model/fuel/engine/age/mileage band → failure share per component group. Build offline (DuckDB), ship a small lookup table.
- **Caveat:** MOT data does not cover engine/gearbox failure. For non-runners combine a curated prior by fuel type (diesel: DPF/EGR/injectors/DMF/turbo; petrol: coils/timing chain/fuel pump; all: battery/starter/alternator), model-specific known faults, and the car's own last MOT (emissions fail / engine light advisory).
- https://www.data.gov.uk/dataset/e3939ef8-30c7-4ca8-9c7c-ad9475cc9b2f/anonymised-mot-tests-and-results

## Parts and labour
- Parts: affiliate **product feeds** via Awin (Euro Car Parts 3997, Autodoc 12639; GSF/CarParts4Less [U]) are the ToS-compliant replacement for the stubbed scrapers. Fitment by reg is usually not in feeds. Keep the eBay Browse parts search.
- Labour times: Autodata / HaynesPro licences don't allow export. Use a month of Autodata or Haynes by hand to refine the seeded table for the 30–50 common jobs.

## Reg plate capture (deferred to v2)
- eBay sellers supply the VRM (`Item.VRM`, Trading API); check whether Browse `getItem` exposes it [U]. Vision fallback, regex-validate, confirm make via VES/MOT.
- VRMs can be personal data (ICO/DVLA): store only with the listing, delete for cars not bought.

## Legal cautions
- No scraping of Gumtree, Facebook, Copart, AutoTrader, PistonHeads, parts retailers.
- eBay API licence restricts long-term storage/republishing of eBay content and "restricted" pricing data — keep comparables cached, don't republish.
- Paid data providers forbid resale: Flipper stays a private tool.

## Roadmap
**Now (free):** apply for MOT History + DVLA VES keys; build MOT-bulk priors offline; calibrate the ask-to-sale factor by hand with eBay Product Research.
**Next (low cost):** MarketCheck UK free tier for comparables; one paid history check provider for shortlisted cars (~£10–£30/mo); Awin publisher for parts feeds; alerts-inbox ingester.
**Later:** Copart UK membership; a month of Autodata; one Marketplace Insights application.
