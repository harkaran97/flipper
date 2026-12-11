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

## Naming reconciliation (round 2)

The catalogue (`backend/app/services/vehicle_identity/catalogue/*.py`) is the authority
on naming. Wherever a gold label meant the **same real thing** as a catalogue entry under
a different name, the catalogue slug became the primary label. The old slug was kept in
the matching `_alt` list, so both are still accepted.

How each kind was matched:
- **Generations** were matched by UK year range, against my own generation boundaries
  (overlap of at least 60%).
- **Trims** were switched only when one of the row's existing `_alt` slugs was a
  catalogue trim.

No label was moved to agree with a decoder output that is actually wrong. A wrong
generation, a wrong perf badge, or a replica read as the real car all stay as failures.

Effect, measured with the same decoder snapshot (the decoder was being edited while this
ran, so absolute numbers move; the before/after pair is like for like):

| | before | after |
|---|---|---|
| critical accuracy | 0.872 | 0.917 |
| generation accuracy | 0.837 | 0.899 |
| model accuracy | 0.983 | 0.984 |
| trim accuracy | 0.932 | 0.933 |
| perf_badge accuracy | 0.989 | 0.991 |
| dangerous errors | 16 | 13 |

The dangerous count fell for two reasons:
- The GR Yaris is now filed as trim `gr-yaris`, as the catalogue does.
- The Evo is now filed as `lancer` with an Evo trim, as the catalogue does.

The 13 that remain are decoder misses or misreads, for example:
- "16v" read as a trim;
- 130i, glued badges and bare "Clio RS" not recognised;
- "XC 60 T5 R-Design" decoded as an 850 T5-R.

### Changes (field: old → new, rows, reason)

- `alfa-romeo/giulietta` trim: `cloverleaf` → `quadrifoglio-verde` (3 rows): catalogue slug for the same trim.
- `alfa-romeo/mito` trim: `cloverleaf` → `quadrifoglio-verde` (1 row): catalogue slug for the same trim.
- `audi/q3` trim: `rs-q3` → `rsq3` (2 rows): catalogue slug for the same trim.
- `bmw/2-series` generation: `f87` → `f22` (1 row): M2 F87 belongs to 2 Series F22 family in catalogue.
- `bmw/2-series` model: `m2` → `2-series` (1 row): catalogue files the M2 as a perf trim of the 2 Series.
- `bmw/2-series` trim: `competition` → `m2-competition` (1 row): M2 Competition is trim m2-competition in the catalogue.
- `citroen/ds3` trim: `dsport-plus` → `dsport` (4 rows): catalogue slug for the same trim.
- `fiat/500` trim: `by-gucci` → `gucci` (1 row): catalogue slug for the same trim.
- `ford/mondeo` trim: `st` → `st220` (3 rows): catalogue slug for the same trim.
- `honda/cr-v` generation: `mk2` → `rd5` (1 row): same generation: my 2002-2006 = catalogue 2002-2006.
- `honda/cr-v` generation: `mk3` → `re` (1 row): same generation: my 2007-2012 = catalogue 2007-2012.
- `honda/cr-v` generation: `mk4` → `rm` (1 row): same generation: my 2012-2018 = catalogue 2012-2018.
- `honda/cr-v` generation: `mk5` → `rw` (2 rows): same generation: my 2018-2025 = catalogue 2018-2023.
- `honda/jazz` generation: `mk1` → `gd` (3 rows): same generation: my 2002-2008 = catalogue 2002-2008.
- `honda/jazz` generation: `mk2` → `ge` (1 row): same generation: my 2008-2015 = catalogue 2008-2015.
- `honda/jazz` generation: `mk3` → `gk` (1 row): same generation: my 2015-2020 = catalogue 2015-2020.
- `honda/jazz` generation: `mk4` → `gr` (2 rows): same generation: my 2020-2025 = catalogue 2020-2026.
- `hyundai/i20` generation: `mk1` → `pb` (3 rows): same generation: my 2009-2014 = catalogue 2009-2014.
- `hyundai/i20` generation: `mk2` → `gb` (1 row): same generation: my 2015-2020 = catalogue 2015-2020.
- `hyundai/i20` generation: `mk3` → `bc3` (1 row): same generation: my 2020-2025 = catalogue 2020-2026.
- `hyundai/i30` generation: `mk1` → `fd` (5 rows): catalogue slug for the same generation.
- `hyundai/i30` generation: `mk2` → `gd` (2 rows): catalogue slug for the same generation.
- `hyundai/i30` generation: `mk3` → `pd` (8 rows): catalogue slug for the same generation.
- `hyundai/tucson` generation: `mk3` → `tl` (3 rows): same generation: my 2015-2020 = catalogue 2015-2020.
- `hyundai/tucson` generation: `mk4` → `nx4` (5 rows): same generation: my 2020-2025 = catalogue 2021-2026.
- `kia/ceed` trim: `1` → `grade-1` (1 row): catalogue slug for the same trim.
- `kia/ceed` trim: `2` → `grade-2` (1 row): catalogue slug for the same trim.
- `kia/ceed` trim: `3` → `grade-3` (3 rows): catalogue slug for the same trim.
- `kia/ceed` trim: `4` → `grade-4` (2 rows): catalogue slug for the same trim.
- `kia/picanto` generation: `mk1` → `sa` (1 row): same generation: my 2004-2011 = catalogue 2004-2011.
- `kia/picanto` generation: `mk2` → `ta` (3 rows): same generation: my 2011-2017 = catalogue 2011-2017.
- `kia/picanto` generation: `mk3` → `ja` (3 rows): same generation: my 2017-2025 = catalogue 2017-2026.
- `kia/picanto` trim: `1` → `grade-1` (3 rows): catalogue slug for the same trim.
- `kia/picanto` trim: `2` → `grade-2` (2 rows): catalogue slug for the same trim.
- `kia/picanto` trim: `3` → `grade-3` (2 rows): catalogue slug for the same trim.
- `kia/sportage` generation: `mk3` → `sl` (4 rows): same generation: my 2010-2016 = catalogue 2010-2016.
- `kia/sportage` generation: `mk4` → `ql` (4 rows): same generation: my 2016-2021 = catalogue 2016-2021.
- `kia/sportage` generation: `mk5` → `nq5` (4 rows): same generation: my 2022-2025 = catalogue 2021-2026.
- `kia/sportage` trim: `4` → `grade-4` (1 row): catalogue slug for the same trim.
- `land-rover/freelander` generation: `mk1` → `l314` (3 rows): same generation: my 1997-2006 = catalogue 1997-2006.
- `land-rover/freelander` generation: `mk2` → `l359` (1 row): catalogue slug for the same generation.
- `lexus/is` generation: `mk2` → `xe20` (2 rows): catalogue slug for the same generation.
- `mazda/mazda3` generation: `mk1` → `bk` (1 row): catalogue slug for the same generation.
- `mazda/mazda3` generation: `mk4` → `bp` (2 rows): catalogue slug for the same generation.
- `mercedes-benz/sprinter` generation: `w901` → `t1n` (6 rows): catalogue slug for the same generation.
- `mercedes-benz/sprinter` generation: `w906` → `ncv3` (4 rows): catalogue slug for the same generation.
- `mini/countryman` trim: `cooper-s-e` → `cooper-se` (1 row): catalogue slug for the same trim.
- `mini/hatch` generation: `r53` → `r50` (11 rows): catalogue slug for the same generation.
- `mitsubishi/l200` generation: `mk5` → `kl` (1 row): same generation: my 2015-2019 = catalogue 2015-2024.
- `mitsubishi/lancer` generation: `evo-ix` → `ct` (1 row): Lancer chassis code for that Evo.
- `mitsubishi/lancer` generation: `evo-vi` → `cn-cp` (1 row): Lancer chassis code for that Evo.
- `mitsubishi/lancer` generation: `evo-x` → `cz` (1 row): Lancer chassis code for that Evo.
- `mitsubishi/lancer` model: `lancer-evolution` → `lancer` (3 rows): catalogue files the Evo as perf trims of the Lancer.
- `mitsubishi/lancer` trim: `None` → `evo-vi` (1 row): Evo generation shown = catalogue Evo trim.
- `mitsubishi/outlander` generation: `mk2` → `cw` (1 row): same generation: my 2007-2012 = catalogue 2007-2012.
- `porsche/911` perf_badge_alt: `None` → `carrera` (1 row): base Carrera accepted as its own badge, like Carrera S.
- `porsche/cayenne` generation: `958` → `92a` (2 rows): catalogue slug for the same generation.
- `renault/clio` generation: `mk2` → `clio-2` (5 rows): catalogue slug for the same generation.
- `renault/clio` generation: `mk3` → `clio-3` (9 rows): catalogue slug for the same generation.
- `renault/clio` generation: `mk4` → `clio-4` (5 rows): catalogue slug for the same generation.
- `renault/clio` generation: `mk5` → `clio-5` (6 rows): catalogue slug for the same generation.
- `renault/clio` trim: `renaultsport` → `rs-200` (2 rows): catalogue slug for the same trim.
- `renault/clio` trim: `renaultsport` → `rs-182` (1 row): catalogue slug for the same trim.
- `renault/megane` generation: `mk2` → `megane-2` (3 rows): catalogue slug for the same generation.
- `renault/megane` generation: `mk3` → `megane-3` (5 rows): catalogue slug for the same generation.
- `renault/megane` generation: `mk4` → `megane-4` (2 rows): catalogue slug for the same generation.
- `renault/megane` trim: `renaultsport` → `rs-225` (1 row): catalogue slug for the same trim.
- `renault/megane` trim: `renaultsport` → `rs-265` (1 row): catalogue slug for the same trim.
- `seat/ibiza` generation: `mk3` → `6l` (4 rows): catalogue slug for the same generation.
- `seat/ibiza` generation: `mk4` → `6j` (3 rows): catalogue slug for the same generation.
- `seat/ibiza` generation: `mk5` → `kj` (2 rows): catalogue slug for the same generation.
- `seat/leon` generation: `mk1` → `1m` (2 rows): catalogue slug for the same generation.
- `seat/leon` generation: `mk2` → `1p` (3 rows): catalogue slug for the same generation.
- `seat/leon` generation: `mk3` → `5f` (4 rows): catalogue slug for the same generation.
- `seat/leon` generation: `mk4` → `kl` (4 rows): catalogue slug for the same generation.
- `skoda/fabia` generation: `mk2` → `5j` (1 row): catalogue slug for the same generation.
- `skoda/fabia` generation: `mk3` → `nj` (3 rows): catalogue slug for the same generation.
- `skoda/fabia` generation: `mk4` → `pj` (2 rows): catalogue slug for the same generation.
- `skoda/octavia` generation: `mk1` → `1u` (4 rows): catalogue slug for the same generation.
- `skoda/octavia` generation: `mk2` → `1z` (4 rows): catalogue slug for the same generation.
- `skoda/octavia` generation: `mk3` → `5e` (4 rows): catalogue slug for the same generation.
- `skoda/octavia` generation: `mk4` → `nx` (4 rows): catalogue slug for the same generation.
- `skoda/superb` generation: `mk2` → `3t` (1 row): same generation: my 2008-2015 = catalogue 2008-2015.
- `skoda/superb` generation: `mk3` → `3v` (3 rows): same generation: my 2015-2023 = catalogue 2015-2023.
- `smart/fortwo` generation: `450` → `w450` (3 rows): catalogue slug for the same generation.
- `smart/fortwo` generation: `451` → `w451` (3 rows): catalogue slug for the same generation.
- `subaru/forester` generation: `mk2` → `sg` (2 rows): catalogue slug for the same generation.
- `subaru/forester` generation: `mk3` → `sh` (2 rows): catalogue slug for the same generation.
- `subaru/forester` generation: `mk5` → `sk` (2 rows): catalogue slug for the same generation.
- `subaru/impreza` generation: `mk1` → `classic` (1 row): same generation: my 1993-2000 = catalogue 1993-2000.
- `subaru/impreza` generation: `mk2` → `blobeye` (5 rows): catalogue splits Impreza GD by facelift; picked from title/year.
- `subaru/impreza` generation: `mk2` → `hawkeye` (1 row): catalogue splits Impreza GD by facelift; picked from title/year.
- `subaru/impreza` generation: `mk3` → `gr-gv` (1 row): same generation: my 2007-2014 = catalogue 2007-2014.
- `suzuki/jimny` generation: `mk3` → `sn` (2 rows): same generation: my 1998-2018 = catalogue 1998-2018.
- `suzuki/jimny` generation: `mk4` → `jb74` (1 row): same generation: my 2018-2025 = catalogue 2018-2026.
- `toyota/auris` generation: `mk2` → `e180` (1 row): same generation: my 2012-2019 = catalogue 2013-2019.
- `toyota/aygo` generation: `mk1` → `ab10` (3 rows): same generation: my 2005-2014 = catalogue 2005-2014.
- `toyota/aygo` generation: `mk2` → `ab40` (5 rows): same generation: my 2014-2022 = catalogue 2014-2022.
- `toyota/hilux` generation: `mk7` → `an10` (1 row): same generation: my 2005-2016 = catalogue 2005-2016.
- `toyota/prius` generation: `mk2` → `nhw20` (1 row): same generation: my 2004-2009 = catalogue 2004-2009.
- `toyota/prius` generation: `mk4` → `xw50` (2 rows): same generation: my 2016-2022 = catalogue 2016-2022.
- `toyota/rav4` generation: `mk2` → `xa20` (1 row): same generation: my 2000-2005 = catalogue 2000-2005.
- `toyota/rav4` generation: `mk3` → `xa30` (3 rows): same generation: my 2006-2012 = catalogue 2006-2012.
- `toyota/rav4` generation: `mk4` → `xa40` (2 rows): same generation: my 2013-2018 = catalogue 2013-2018.
- `toyota/rav4` generation: `mk5` → `xa50` (2 rows): same generation: my 2019-2025 = catalogue 2019-2026.
- `toyota/yaris` generation: `None` → `xp210` (3 rows): GR Yaris only exists on XP210.
- `toyota/yaris` generation: `mk1` → `xp10` (1 row): same generation: my 1999-2005 = catalogue 1999-2005.
- `toyota/yaris` generation: `mk2` → `xp90` (2 rows): same generation: my 2005-2011 = catalogue 2006-2011.
- `toyota/yaris` generation: `mk3` → `xp130` (3 rows): same generation: my 2011-2020 = catalogue 2011-2020.
- `toyota/yaris` generation: `mk4` → `xp210` (5 rows): same generation: my 2020-2025 = catalogue 2020-2026.
- `toyota/yaris` model: `gr-yaris` → `yaris` (3 rows): catalogue files the GR Yaris as trim gr-yaris of the Yaris.
- `toyota/yaris` trim: `circuit-pack` → `gr-yaris` (2 rows): GR Yaris = catalogue perf trim gr-yaris (pack name kept as alt).
- `toyota/yaris` trim: `convenience-pack` → `gr-yaris` (1 row): GR Yaris = catalogue perf trim gr-yaris (pack name kept as alt).
- `vauxhall/corsa` trim: `vxr-nurburgring` → `nurburgring` (1 row): catalogue slug for the same trim.
- `volkswagen/golf` trim: `edition-30` → `gti-edition-30` (4 rows): catalogue slug for the same trim.
- `volkswagen/golf` trim: `edition-35` → `gti-edition-35` (2 rows): catalogue slug for the same trim.
- `volkswagen/golf` trim: `v6` → `v6-4motion` (2 rows): catalogue slug for the same trim.

Manual follow-ups:
- `subaru/impreza` blobeye/hawkeye rows: where the facelift was clear from the title or
  year, the other facelift slugs were removed from `generation_alt`.
- `ford/mondeo` bare "MONDEO ST" row: `st-tdci` was added to `trim_alt` and
  `perf_badge_alt`. A bare "ST" on a Mk3 Mondeo can be the ST220 or the ST TDCi.

### Left unchanged (catalogue gaps, not naming)

These gold trims have no catalogue counterpart, so they still score as misses:
- `bmw/1-series` 130i;
- `hyundai/i20` sport; `hyundai/i30` go and s;
- `volkswagen/golf-plus` sel;
- `nissan/navara` n-guard; `nissan/qashqai` se;
- `toyota/aygo` plus and x;
- `porsche/911`, `cayenne` and `boxster` badge-class differences (accepted through
  `perf_badge_alt` rather than relabelled);
- `renault/clio` and `megane` titles that say only "RS" or "Renaultsport" with no
  number. The catalogue only has numbered `rs-NNN` trims, and the number cannot be
  read from such a title.

## Label corrections (coordinator review of decoder disputes)

- Abarth 695 rows (3): model `695`, not `595` — the 695 is its own, higher-spec line (595/500 kept as alternates).
- "Golf Mk7 facelift 1.5 TSI Evo Match": generation `mk7-5` — the facelift is the Mk7.5 (mk7 kept as alternate; the 1.5 TSI Evo only came with the facelift).
- "2005 Toyota Yaris 1.0 VVTi Zinc": generation `xp10` — the XP90 arrived in 2006 and Zinc was a first-generation trim.

Other disputes raised by the decoder (Golf Mk7/Mk7.5 for 2018–2019 cars with no "facelift" word, changeover-year picks, L200 Titan) are left as they are: they can't be told from the text, so they stay counted as misses.
