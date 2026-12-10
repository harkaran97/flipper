# TASK 042 — Core engine: equivalents, valuation index, fault taxonomy, coverage

**Reference:** `docs/ARCHITECTURE.md`, `docs/CLAUDE.md` (read both first)
**Milestone:** 43
**Depends on:** TASK_040, TASK_041, PR #86
**Engineer:** Claude Code (overnight, multi-agent)

---

## Objective

Every local spares-or-repair car Flipper finds should end up with a profit figure we stand
behind. When one doesn't, that is a pipeline gap to fix, not a state to design UI for.
This task removes the known gaps found in production (Dec 2026):

| Gap | Evidence |
|---|---|
| G1 Comparables matched on make/model/year/mileage only | A 1M (performance) used as a comparable for a 120d |
| G2 AI invents fault names ("engine_not_running", "unknown_engine_fault") | Engine replacement priced as two £300–£800 jobs + 1 day each |
| G3 Hardcoded £300–£800 + 1-day placeholder for any unknown fault | `problem_detector.enrich_novel_fault`, `repair_estimator.get_labour_days` default |
| G4 eBay parts search fails | `400 Bad Request` on `compatibility_filter` every poll |
| G5 No coverage measurement | We can't see how many local cars end up priced, or why not |
| G6 Narrow search vocabulary | Only "spares or repair" style phrases; 77 cars UK-wide |

---

## Workstreams

### W1 — Equivalents + monthly valuation index (G1)

- **Equivalent** = the spec that sets a car's price:
  `make · model · variant · engine_cc(rounded to 0.1L) · fuel · transmission · year`.
  Built from eBay item specifics (Make, Model, Engine Size, Fuel Type, Transmission, Year,
  plus "Model" text / title for the variant) and the AI-filled vehicle fields.
  A pure function `equivalent_key(vehicle) -> str` and `spec_of(item_specifics, title) -> Spec`.
- **Variant**: model codes such as `120d`, `320d`, `1.6 TDI`, `EcoBoost`, `GTI`; performance
  markers (BMW M / M135i / M140i / 1M / M3…, Audi S/RS, Mercedes AMG, Ford ST/RS, VW GTI/R,
  Honda Type R, Vauxhall VXR, Seat Cupra, Renault RS, Peugeot GTi, Mini JCW/Cooper S) are a
  separate flag.
- **Matching rules for a comparable:** same fuel; engine within ±10%; performance flag must
  match the subject; variant code must match when both sides have one; year ±1 then widening;
  mileage handled at read time (nearest-mileage comparables).
- **Widening order** when fewer than 5 matched comparables: exact → year ±2 → neighbouring engine
  size (±20%) → model-level age/mileage curve (`model curve`, services/model_curve.py). Record which step was used.
- **Valuation index table** (`valuation_index`, new, migration 017, idempotent): one row per
  equivalent key: comparables snapshot (with spec + mileage + source + url), median asking,
  refreshed_at, widening step, comparable count. **Refreshed at most monthly** (30 days):
  a car whose equivalent has a fresh row reuses it with **no API calls**.
- eBay comparable detail fetch (already done for year/mileage) also returns engine, fuel,
  transmission and model/variant text. LinkUp results get spec parsed from snippet text.
- The app's comparables list shows each comparable's spec line, e.g.
  `120d · 2.0 diesel · manual · 2012 · 78,000 miles`.

### W2 — Fault taxonomy, no invented costs (G2, G3)

- The AI prompt lists the canonical fault types (from `common_problems`) and must pick one per
  fault; genuinely new faults use the form `other:<short_snake_case>` and are logged.
- Extend the canonical taxonomy (seed data) to cover the common UK spares-or-repair faults,
  each with a parts list (`fault_parts`) and labour days: e.g. engine_failure (recon engine),
  non_start_unknown, head_gasket, timing_chain/belt, clutch + DMF, gearbox (manual/auto/DSG
  mechatronic), turbo, DPF, EGR, injectors, fuel pump, alternator, starter motor, battery,
  coolant leak / water pump / radiator, ABS/sensor, suspension (springs, shocks, arms),
  brakes, exhaust, electrical/ECU, AC, airbag/SRS, MOT-failure set (tyres, brakes, lights),
  bodywork panels, rust/sills.
- **Delete the £300–£800 placeholder and the 1-day default.** A fault with no parts list and no
  seeded cost is unpriced and logged with its name — it is a taxonomy gap to fix.
- **Unknown-cause non-runners** ("non runner", "won't start", "engine not running", cause
  unknown): price the *expected* repair from a priors table of likely causes and their
  probabilities (battery, starter, fuel pump, injectors, timing, engine failure…), and state the
  basis in the fault explanation. Pure function, unit-tested.

### W3 — eBay parts search fix (G4)

- Reproduce the 400 from the request shape in `adapters/parts/ebay.py` against eBay Browse docs
  syntax for `compatibility_filter`; fix it, and fall back to a keyword query without the
  compatibility filter when eBay rejects it. Unit-test the request built.

### W4 — Coverage, search vocabulary, feed (G5, G6)

- Per poll, log `[COVERAGE] local=12 priced=11 not_priced=1 reasons={...}` and store the reason
  on the listing (`skip_reason` values such as `unpriced_repair:<fault>`, `no_valuation:<step>`).
- A car without a profit we stand behind is not shown (no extra UI).
- Add search phrases: "non starter", "mot failure", "failed mot", "no mot", "needs clutch",
  "needs gearbox", "head gasket", "drives but", "minor fault", "warning light", "project",
  "needs tlc", "repairable". Keep de-dup by itemId.

---

## Rules (from docs/CLAUDE.md — do not break)

- Prices in pence; stub mode must work without credentials; external calls only via their
  service modules; commit to DB before emitting events; migrations idempotent
  (`IF NOT EXISTS`), never touch `opportunities` without flagging; no new AI calls
  (extending the existing Haiku prompt is fine); every new module has a docstring.

## Acceptance

- Unit tests for every pure function (spec parsing, equivalent key, matching, widening,
  fault mapping, non-runner expected cost, parts request shape, coverage reasons).
- Stub end-to-end on local Postgres: poll → priced cars with equivalent rows; second car of the
  same equivalent makes zero valuation API calls; 1M-style performance comparable excluded for
  a 120d; no £300–£800 placeholder anywhere.
- All existing tests pass.
