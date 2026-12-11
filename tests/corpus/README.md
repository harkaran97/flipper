# Vehicle identity gold corpus

`titles.jsonl` is a hand-checked set of 1,670 UK eBay-Motors / classifieds-style listing
titles with gold labels. It measures `app.services.vehicle_identity.decoder.decode`. The
labels come from UK market knowledge. They were **not** taken from the catalogue modules,
so a score on this corpus means something. Only the slug rules in
`backend/app/services/vehicle_identity/schema.py` were followed.

## Row format

One JSON object per line:

```json
{"title": "BMW 320DMSPORT 2012 F30",
 "specifics": {"Manufacturer": "BMW", "Model": "3 Series", "Year": "2012"},
 "make_hint": "BMW",
 "gold": {"make": "bmw", "model": "3-series", "generation": "f30", "trim": "m-sport",
          "perf_badge": null, "performance": "std", "fuel": "diesel", "engine_cc": null,
          "transmission": null, "year": 2012, "variant": "320d"},
 "tags": ["adversarial", "badge-borrow", "glued"]}
```

- `specifics` (about 22% of rows) and `make_hint` (about 6%) are optional. As on real eBay,
  specifics can be partial, or can conflict with the title (for example Model "Golf" for a
  Golf R, or Model "Golf R" for an R-Line). The title wins: tag `specifics-conflict`.
- A **null gold field means "not determinable from the text"**, and the eval skips it.
  `perf_badge` is the one exception. A null `perf_badge` is a real label: it means "not a
  performance model". Replicas ("GTI replica", "M3 rep", "R32 conversion", "not a real
  VRS") are labelled as the base car with `perf_badge` null.
- `generation` is only set when a careful reader could fix it from the text: a
  generation or chassis alias, a year that falls in only one generation's UK
  first-registration range, or a trim that only existed in one generation. Overlap years
  give null and the tag `ambiguous-year`. Examples are a 2009 or 2013 Golf, and a 2012 3
  Series.
- `fuel`, `engine_cc` and `transmission` are only set when the text shows them. For
  fuel, that means an engine code such as TDI, 320d or EcoBoost, the word "Diesel", a trim
  that comes with only one fuel (GTD, Golf R), or the item specifics. A bare "1.6" gives
  no fuel. Engine size is compared at 0.1 L resolution, so 1968 cc, 1984 cc and "2.0" all
  match.
- `performance` is the class of the trim shown (std / warm / hot / super, as in
  `schema.py`). It is "std" for a bare BMW/Mercedes model code such as 320d or C220d, and
  null when no trim is shown.
- `variant` is the model code for BMW, Mercedes, Volvo and Lexus (`320d`, `c220d`,
  `a180d`, `d4`, `is250`). The eval only checks it if the decoder reports one.
- `<field>_alt` lists give other acceptable slugs for the same thing:
  - chassis sub-codes (`e90` with `e92`, `f30` with `f80`);
  - generation aliases (`mk7` with `mk7-5`, `5g`, `golf-7`);
  - trim spellings (`st` with `st-3`, `renaultsport` with `rs-200`, `c63-amg` with `c63`).
  - For engine-defined warm trims (Golf V6 4Motion, Scirocco GTS, Panda 100HP, Boxster
    S), and for the trims of all-performance models (Lancer Evo, GR Yaris, M2, Abarth),
    `perf_badge_alt` also accepts the trim's own slug as a badge.

## Conventions used

These follow the coordinator's brief.

- Performance derivatives are trims of their parent model. Examples: Golf R is
  golf/r, M3 is 3-series/m3, RS3 is a3/rs3, C63 AMG is c-class/c63-amg, Clio RS is
  clio/renaultsport, and Leon Cupra (SEAT, before 2020) is leon/cupra.
- The Mini hatch is model `hatch`, with trims `one`, `cooper`, `cooper-d`, `cooper-s`,
  `cooper-sd` and `john-cooper-works`.
- VW-group generations (except Audi), and most mainstream makes, use `mkN`. Audi uses
  `8p`, `8v`, `b8`. BMW uses `e46`, `f30`, with M-car codes as alternatives. Mercedes uses
  `w204` and similar. Vauxhall uses the chassis letter (`d`, `h`, `j`, with `corsa-d`
  and `astra-h` as alternatives). Honda Civic uses `mk7`–`mk11` (`ep3`, `fn2`, `fk2`,
  `fk8` and `fl5` are alternatives). Land Rover and Jaguar use their L/X codes.
- Golf GT and Fiesta Zetec S are warm with no perf_badge. GTD and GTE are warm with a
  perf_badge. Cooper SD is warm with no badge (it must never decode as Cooper S).

## Tags

`adversarial` covers 866 rows. The other tags mark what makes a row hard:

- `badge-borrow`: R-Line, S line, M Sport, ST-Line, AMG Line, GT Line, N Line, FR,
  Type S, SRi, Cooper SD and so on.
- `glued`: run-together text such as GTIMK6, 2.0TDI, 320DMSPORT or A45AMG.
- `chassis-code`, `model-implied`: chassis codes, or "320d" / "E46 M3" with no model
  name.
- `no-make`, `replica`, `negation` ("not ST", "non AMG").
- `ambiguous-year`, `plate` ("59 reg"), `short-year` ("09").
- `sibling` (Golf Plus/SV, 3 Series GT, C-Max, Astra GTC, Evoque vs RR Sport), `typo`,
  `noise-first`, `specifics`, `perf`.
- `handwritten`: the 220 rows labelled one by one. These cover the Golf GT/GTI/GTD/GTE/R/
  R32/R-Line families, BMW M cars against M Sport, AMG against AMG Line, and so on.

## Running

```
python3 tests/corpus/eval_identity.py                  # full report
python3 tests/corpus/eval_identity.py --tag replica    # one tag
python3 tests/corpus/eval_identity.py --make bmw --limit 100
python3 tests/corpus/eval_identity.py --field generation
python3 tests/corpus/eval_identity.py --json --min 0.9 # exits 1 below 0.9 critical
python3 -m pytest tests/unit/test_identity_corpus.py -q -s
```

- **Critical accuracy** is the share of rows where make, model, perf_badge and (when the
  gold is not null) generation are all right. These fields decide which comparables
  are valid.
- A **dangerous** error is a perf_badge mismatch where the gold car or the decoded car is
  hot/super. An example is a Golf R decoded as an R-Line, or the reverse. The pytest
  requires zero dangerous errors.
