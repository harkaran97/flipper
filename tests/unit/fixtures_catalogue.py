"""
fixtures_catalogue.py

A small, self-contained vehicle catalogue (VW, BMW, Audi, Mercedes-Benz, Ford, Mini,
Honda) following schema.py, used by the decoder and matcher unit tests so they do not
depend on the real catalogue modules. It deliberately includes the hard cases: Golf R
vs R-Line vs R32 vs GTI vs GTD vs GT, M Sport vs M3, S line vs S3 vs RS3, ST-Line vs ST,
AMG Line vs C63 AMG, Cooper S vs Cooper SD, Type R vs Type S, overlapping generation
years and generation-specific performance engines.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.services.vehicle_identity.schema import Engine, Generation, Make, Model, Trim  # noqa: E402

E = Engine

# ── Volkswagen ────────────────────────────────────────────────────────────────

GOLF_STD_ENGINES = (
    E("1.4 TSI", 1390, "petrol", 122, years=(2007, 2017)),
    E("1.6 TDI", 1598, "diesel", 105, years=(2009, 2020)),
    E("1.9 TDI", 1896, "diesel", 105, years=(1998, 2009)),
    E("2.0 TDI", 1968, "diesel", 140, years=(2004, 2026)),
    E("1.6 FSI", 1598, "petrol", 115, years=(2003, 2008)),
    E("1.0 TSI", 999, "petrol", 110, years=(2017, 2026)),
    E("1.5 TSI", 1498, "petrol", 150, years=(2017, 2026)),
)

GOLF = Model(
    name="Golf", slug="golf", aliases=("golf",), segment="small-family",
    body_types=("hatchback", "estate", "convertible"),
    excludes=("golf plus", "golf sv"),
    generations=(
        Generation("mk4", "Mk4", (1998, 2004), aliases=("mk4", "1j")),
        Generation("mk5", "Mk5", (2004, 2009), aliases=("mk5", "1k")),
        Generation("mk6", "Mk6", (2008, 2013), aliases=("mk6", "5k")),
        Generation("mk7", "Mk7", (2013, 2017), aliases=("mk7", "5g")),
        Generation("mk7-5", "Mk7.5", (2017, 2020), aliases=("mk7.5", "mk7 facelift")),
        Generation("mk8", "Mk8", (2020, 2026), aliases=("mk8", "cd1"), facelift_year=2024),
    ),
    trims=(
        Trim("S", "s", ("s",), tier=1, engines=GOLF_STD_ENGINES),
        Trim("E", "e", ("e",), tier=1, generations=("mk4",)),
        Trim("SE", "se", ("se",), tier=2, engines=GOLF_STD_ENGINES),
        Trim("Match", "match", ("match", "match edition"), tier=2, engines=GOLF_STD_ENGINES),
        Trim("Life", "life", ("life",), tier=1, generations=("mk8",)),
        Trim("GT", "gt", ("gt",), tier=3, performance="warm", engines=(
            E("2.0 TDI 140", 1968, "diesel", 140, years=(2005, 2013)),
            E("1.4 TSI 170", 1390, "petrol", 170, years=(2006, 2009)),
            E("2.0 TDI 150", 1968, "diesel", 150, years=(2013, 2020)),
            E("1.4 TSI 150", 1395, "petrol", 150, years=(2013, 2017)),
        )),
        Trim("Highline", "highline", ("highline",), tier=3),
        Trim("R-Line", "r-line", ("r line", "rline"), tier=4, generations=("mk6", "mk7", "mk7-5", "mk8"),
             engines=GOLF_STD_ENGINES),
        Trim("V5", "v5", ("v5",), tier=3, generations=("mk4",),
             engines=(E("2.3 V5", 2324, "petrol", 150),)),
        Trim("GTD", "gtd", ("gtd",), tier=3, performance="warm", generations=("mk5", "mk6", "mk7", "mk7-5", "mk8"),
             engines=(
                 E("2.0 TDI 170", 1968, "diesel", 170, years=(2006, 2013)),
                 E("2.0 TDI 184", 1968, "diesel", 184, years=(2013, 2020)),
                 E("2.0 TDI 200", 1968, "diesel", 200, years=(2020, 2026)),
             )),
        Trim("GTI", "gti", ("gti",), tier=5, performance="hot", perf_badge=True,
             generations=("mk4", "mk5", "mk6", "mk7", "mk7-5", "mk8"), engines=(
                 E("1.8T 150", 1781, "petrol", 150, ("1.8t", "1.8 t"), years=(1998, 2004)),
                 E("2.0 TFSI 200", 1984, "petrol", 200, ("2.0 tfsi",), years=(2004, 2009)),
                 E("2.0 TSI 210", 1984, "petrol", 210, years=(2009, 2013)),
                 E("2.0 TSI 220", 1984, "petrol", 220, years=(2013, 2017)),
                 E("2.0 TSI 245", 1984, "petrol", 245, years=(2017, 2026)),
             )),
        Trim("GTI Performance", "gti-performance", ("gti performance", "performance pack", "gti pp"),
             tier=5, performance="hot", perf_badge=True, generations=("mk7", "mk7-5"),
             engines=(E("2.0 TSI 230", 1984, "petrol", 230, ("tsi 230",), years=(2013, 2020)),)),
        Trim("GTI Clubsport", "gti-clubsport", ("clubsport", "club sport", "gti clubsport"),
             tier=5, performance="hot", perf_badge=True, generations=("mk7", "mk8"),
             engines=(E("2.0 TSI 265", 1984, "petrol", 265, years=(2016, 2017)),
                      E("2.0 TSI 300 Clubsport", 1984, "petrol", 300, years=(2021, 2026)))),
        Trim("R32", "r32", ("r32", "r 32"), tier=5, performance="super", perf_badge=True,
             generations=("mk4", "mk5"),
             engines=(E("3.2 V6", 3189, "petrol", 241, ("3.2 v6", "vr6 3.2"), years=(2002, 2004)),
                      E("3.2 V6 250", 3189, "petrol", 250, ("3.2 v6",), years=(2005, 2009)))),
        Trim("R", "r", ("r",), tier=5, performance="super", perf_badge=True,
             generations=("mk6", "mk7", "mk7-5", "mk8"), engines=(
                 E("2.0 TSI 270", 1984, "petrol", 270, ("tsi 270",), years=(2010, 2013)),
                 E("2.0 TSI 300", 1984, "petrol", 300, ("tsi 300",), years=(2014, 2017)),
                 E("2.0 TSI 310", 1984, "petrol", 310, ("tsi 310",), years=(2017, 2020)),
                 E("2.0 TSI 320", 1984, "petrol", 320, ("tsi 320",), years=(2021, 2026)),
             )),
    ),
)

GOLF_PLUS = Model("Golf Plus", "golf-plus", ("golf plus",), body_types=("mpv",), segment="mpv",
                  generations=(Generation("mk1", "Mk1", (2005, 2014)),),
                  trims=(Trim("SE", "se", ("se",)), Trim("Match", "match", ("match",))))

POLO = Model(
    name="Polo", slug="polo", aliases=("polo",), segment="supermini", body_types=("hatchback",),
    generations=(
        Generation("9n", "9N", (2002, 2009), aliases=("9n", "9n3", "mk4")),
        Generation("6r", "6R", (2009, 2017), aliases=("6r", "6c", "mk5")),
        Generation("aw", "AW", (2017, 2026), aliases=("aw", "mk6")),
    ),
    trims=(
        Trim("S", "s", ("s",), tier=1),
        Trim("SE", "se", ("se",), tier=2),
        Trim("Match", "match", ("match",), tier=2),
        Trim("R-Line", "r-line", ("r line",), tier=4),
        Trim("GTI", "gti", ("gti",), tier=5, performance="hot", perf_badge=True, engines=(
            E("1.8T 150", 1781, "petrol", 150, years=(2005, 2009)),
            E("1.4 TSI 180", 1390, "petrol", 180, years=(2010, 2014)),
            E("1.8 TSI 192", 1798, "petrol", 192, years=(2015, 2017)),
            E("2.0 TSI 200", 1984, "petrol", 200, years=(2018, 2026)),
        )),
    ),
)

UP = Model(
    name="up!", slug="up", aliases=("up",), segment="city", body_types=("hatchback",),
    generations=(Generation("mk1", "Mk1", (2012, 2023)),),
    trims=(
        Trim("Take Up", "take-up", ("take up",), tier=1),
        Trim("Move Up", "move-up", ("move up",), tier=2),
        Trim("High Up", "high-up", ("high up",), tier=3),
        Trim("up! GTI", "gti", ("gti",), tier=5, performance="hot", perf_badge=True,
             engines=(E("1.0 TSI 115", 999, "petrol", 115),)),
    ),
)

VOLKSWAGEN = Make("Volkswagen", "volkswagen", ("vw", "volkswagen", "volkswagon", "v dub"),
                  (GOLF, GOLF_PLUS, POLO, UP))

# ── BMW ───────────────────────────────────────────────────────────────────────

BMW3_ENGINES = (
    E("318d", 1995, "diesel", 143, ("318d",)),
    E("320d", 1995, "diesel", 177, ("320d",)),
    E("325d", 2993, "diesel", 197, ("325d",), years=(2005, 2012)),
    E("330d", 2993, "diesel", 245, ("330d",)),
    E("318i", 1995, "petrol", 143, ("318i",)),
    E("320i", 1995, "petrol", 170, ("320i",)),
    E("330i", 1998, "petrol", 252, ("330i",), years=(2016, 2026)),
    E("330e", 1998, "plugin-hybrid", 252, ("330e",), years=(2016, 2026)),
    E("335i", 2979, "petrol", 306, ("335i",), years=(2006, 2019)),
)

THREE_SERIES = Model(
    name="3 Series", slug="3-series", aliases=("3 series", "3er", "3series"), segment="exec",
    body_types=("saloon", "estate", "coupe", "convertible"),
    generations=(
        Generation("e46", "E46", (1998, 2006), aliases=("e46",)),
        Generation("e90", "E90", (2005, 2012), aliases=("e90", "e91", "e92", "e93")),
        Generation("f30", "F30", (2012, 2019), aliases=("f30", "f31", "f34"), facelift_year=2015),
        Generation("g20", "G20", (2019, 2026), aliases=("g20", "g21")),
    ),
    trims=(
        Trim("ES", "es", ("es",), tier=1, engines=BMW3_ENGINES),
        Trim("SE", "se", ("se",), tier=2, engines=BMW3_ENGINES),
        Trim("Sport", "sport", ("sport",), tier=2, engines=BMW3_ENGINES),
        Trim("Luxury", "luxury", ("luxury",), tier=3, engines=BMW3_ENGINES),
        Trim("M Sport", "m-sport", ("m sport", "msport"), tier=4, engines=BMW3_ENGINES),
        Trim("M340i", "m340i", ("m340i",), tier=5, performance="hot", perf_badge=True,
             generations=("g20",), engines=(E("M340i 3.0", 2998, "petrol", 374),)),
        Trim("M3", "m3", ("m3",), tier=5, performance="super", perf_badge=True,
             engines=(E("M3 3.2 S54", 3246, "petrol", 343, ("s54",), years=(2000, 2006)),
                      E("M3 4.0 V8", 3999, "petrol", 420, ("v8", "s65"), years=(2007, 2013)),
                      E("M3 3.0 S55", 2979, "petrol", 431, ("s55",), years=(2014, 2019)),
                      E("M3 3.0 S58", 2993, "petrol", 480, ("s58",), years=(2021, 2026)))),
    ),
)

BMW1_ENGINES = (
    E("116d", 1598, "diesel", 116, ("116d",)),
    E("118d", 1995, "diesel", 143, ("118d",)),
    E("120d", 1995, "diesel", 177, ("120d",)),
    E("116i", 1598, "petrol", 136, ("116i",)),
    E("118i", 1499, "petrol", 136, ("118i",)),
)

ONE_SERIES = Model(
    name="1 Series", slug="1-series", aliases=("1 series", "1er"), segment="small-family",
    body_types=("hatchback", "coupe", "convertible"),
    generations=(
        Generation("e87", "E87", (2004, 2011), aliases=("e87", "e81", "e82", "e88")),
        Generation("f20", "F20", (2011, 2019), aliases=("f20", "f21")),
        Generation("f40", "F40", (2019, 2026), aliases=("f40",)),
    ),
    trims=(
        Trim("SE", "se", ("se",), tier=2, engines=BMW1_ENGINES),
        Trim("Sport", "sport", ("sport",), tier=2, engines=BMW1_ENGINES),
        Trim("M Sport", "m-sport", ("m sport",), tier=4, engines=BMW1_ENGINES),
        Trim("130i", "130i", ("130i",), tier=3, performance="warm", generations=("e87",),
             engines=(E("130i 3.0", 2996, "petrol", 265),)),
        Trim("M135i", "m135i", ("m135i",), tier=5, performance="hot", perf_badge=True,
             generations=("f20", "f40"),
             engines=(E("M135i 3.0", 2979, "petrol", 320, years=(2012, 2016)),
                      E("M135i 2.0", 1998, "petrol", 306, years=(2019, 2026)))),
        Trim("M140i", "m140i", ("m140i",), tier=5, performance="hot", perf_badge=True,
             generations=("f20",), engines=(E("M140i 3.0", 2998, "petrol", 340, years=(2016, 2019)),)),
    ),
)

M2 = Model("M2", "m2", ("m2",), segment="sports", body_types=("coupe",),
           generations=(Generation("f87", "F87", (2016, 2021), aliases=("f87",)),
                        Generation("g87", "G87", (2023, 2026), aliases=("g87",))),
           trims=(Trim("M2", "m2", (), tier=5, performance="super", perf_badge=True,
                       engines=(E("M2 3.0", 2979, "petrol", 370),)),
                  Trim("Competition", "competition", ("competition",), tier=5, performance="super",
                       perf_badge=True, engines=(E("M2 Competition 3.0", 2979, "petrol", 410),))))

BMW = Make("BMW", "bmw", ("bmw", "beemer"), (THREE_SERIES, ONE_SERIES, M2))

# ── Audi ──────────────────────────────────────────────────────────────────────

A3_ENGINES = (
    E("1.6 TDI", 1598, "diesel", 105), E("2.0 TDI", 1968, "diesel", 140),
    E("1.4 TFSI", 1395, "petrol", 125), E("1.5 TFSI", 1498, "petrol", 150, years=(2017, 2026)),
    E("1.8 TFSI", 1798, "petrol", 160),
)

A3 = Model(
    name="A3", slug="a3", aliases=("a3",), segment="small-family",
    body_types=("hatchback", "saloon", "convertible"),
    generations=(
        Generation("8l", "8L", (1996, 2003), aliases=("8l",)),
        Generation("8p", "8P", (2003, 2013), aliases=("8p", "8pa")),
        Generation("8v", "8V", (2012, 2020), aliases=("8v", "8va")),
        Generation("8y", "8Y", (2020, 2026), aliases=("8y",)),
    ),
    trims=(
        Trim("SE", "se", ("se", "se technik"), tier=2, engines=A3_ENGINES),
        Trim("Sport", "sport", ("sport",), tier=2, engines=A3_ENGINES),
        Trim("S line", "s-line", ("s line", "sline"), tier=4, engines=A3_ENGINES),
        Trim("Black Edition", "black-edition", ("black edition",), tier=4, engines=A3_ENGINES),
        Trim("S3", "s3", ("s3",), tier=5, performance="hot", perf_badge=True, engines=(
            E("S3 1.8T", 1781, "petrol", 210, years=(1999, 2003)),
            E("S3 2.0 TFSI 265", 1984, "petrol", 265, years=(2006, 2012)),
            E("S3 2.0 TFSI 300", 1984, "petrol", 300, years=(2013, 2020)),
            E("S3 2.0 TFSI 310", 1984, "petrol", 310, years=(2020, 2026)),
        )),
        Trim("RS3", "rs3", ("rs3", "rs 3"), tier=5, performance="super", perf_badge=True,
             generations=("8p", "8v", "8y"),
             engines=(E("RS3 2.5 TFSI", 2480, "petrol", 340, years=(2011, 2012)),
                      E("RS3 2.5 TFSI 400", 2480, "petrol", 400, years=(2015, 2026)))),
    ),
)

A4 = Model(
    name="A4", slug="a4", aliases=("a4",), segment="exec", body_types=("saloon", "estate", "convertible"),
    generations=(
        Generation("b7", "B7", (2004, 2008), aliases=("b7",)),
        Generation("b8", "B8", (2008, 2015), aliases=("b8", "b8.5")),
        Generation("b9", "B9", (2015, 2026), aliases=("b9",)),
    ),
    trims=(
        Trim("SE", "se", ("se",), tier=2),
        Trim("S line", "s-line", ("s line",), tier=4),
        Trim("S4", "s4", ("s4",), tier=5, performance="hot", perf_badge=True,
             engines=(E("S4 3.0 TFSI", 2995, "petrol", 333),)),
        Trim("RS4", "rs4", ("rs4", "rs 4"), tier=5, performance="super", perf_badge=True,
             engines=(E("RS4 4.2 V8", 4163, "petrol", 420),)),
    ),
)

AUDI = Make("Audi", "audi", ("audi",), (A3, A4))

# ── Mercedes-Benz ─────────────────────────────────────────────────────────────

C_ENGINES = (
    E("C200", 1991, "petrol", 184, ("c200",)),
    E("C180", 1595, "petrol", 156, ("c180",)),
    E("C220d", 2143, "diesel", 170, ("c220", "c220d", "c220 cdi", "c220 bluetec")),
    E("C250d", 2143, "diesel", 204, ("c250", "c250d", "c250 cdi")),
    E("C300h", 2143, "hybrid", 231, ("c300h",), years=(2014, 2018)),
)

C_CLASS = Model(
    name="C-Class", slug="c-class", aliases=("c class", "cclass"), segment="exec",
    body_types=("saloon", "estate", "coupe", "convertible"),
    generations=(
        Generation("w203", "W203", (2000, 2007), aliases=("w203", "s203")),
        Generation("w204", "W204", (2007, 2014), aliases=("w204", "s204", "c204")),
        Generation("w205", "W205", (2014, 2021), aliases=("w205", "s205", "c205")),
        Generation("w206", "W206", (2021, 2026), aliases=("w206",)),
    ),
    trims=(
        Trim("SE", "se", ("se",), tier=2, engines=C_ENGINES),
        Trim("Sport", "sport", ("sport",), tier=2, engines=C_ENGINES),
        Trim("Elegance", "elegance", ("elegance",), tier=3, engines=C_ENGINES),
        Trim("AMG Sport", "amg-sport", ("amg sport",), tier=4, engines=C_ENGINES),
        Trim("AMG Line", "amg-line", ("amg line",), tier=4, engines=C_ENGINES),
        Trim("C43 AMG", "c43-amg", ("c43", "c43 amg"), tier=5, performance="hot", perf_badge=True,
             generations=("w205", "w206"), engines=(E("C43 3.0 V6", 2996, "petrol", 367),)),
        Trim("C63 AMG", "c63-amg", ("c63", "c63 amg", "c63 s"), tier=5, performance="super", perf_badge=True,
             generations=("w204", "w205", "w206"),
             engines=(E("C63 6.2 V8", 6208, "petrol", 457, years=(2008, 2014)),
                      E("C63 4.0 V8", 3982, "petrol", 476, years=(2015, 2021)))),
    ),
)

A_CLASS = Model(
    name="A-Class", slug="a-class", aliases=("a class",), segment="small-family", body_types=("hatchback", "saloon"),
    generations=(
        Generation("w176", "W176", (2012, 2018), aliases=("w176",)),
        Generation("w177", "W177", (2018, 2026), aliases=("w177",)),
    ),
    trims=(
        Trim("SE", "se", ("se",), tier=2, engines=(E("A180d", 1461, "diesel", 109, ("a180d", "a180 cdi", "a180")),)),
        Trim("Sport", "sport", ("sport",), tier=2),
        Trim("AMG Line", "amg-line", ("amg line",), tier=4),
        Trim("A35 AMG", "a35-amg", ("a35",), tier=5, performance="hot", perf_badge=True,
             generations=("w177",), engines=(E("A35 2.0", 1991, "petrol", 306),)),
        Trim("A45 AMG", "a45-amg", ("a45", "a45 amg", "a45 s"), tier=5, performance="super", perf_badge=True,
             engines=(E("A45 2.0 360", 1991, "petrol", 360, years=(2013, 2018)),
                      E("A45 S 2.0", 1991, "petrol", 421, years=(2019, 2026)))),
    ),
)

MERCEDES = Make("Mercedes-Benz", "mercedes-benz", ("mercedes benz", "mercedes", "merc", "mb"), (C_CLASS, A_CLASS))

# ── Ford ──────────────────────────────────────────────────────────────────────

FIESTA_ENGINES = (
    E("1.0 EcoBoost", 999, "petrol", 100, ("1.0 ecoboost",), years=(2012, 2023)),
    E("1.25", 1242, "petrol", 82, years=(2002, 2017)),
    E("1.4", 1388, "petrol", 96, years=(2002, 2012)),
    E("1.6 TDCi", 1560, "diesel", 95, years=(2008, 2017)),
    E("1.5 TDCi", 1499, "diesel", 85, years=(2017, 2023)),
)

FIESTA = Model(
    name="Fiesta", slug="fiesta", aliases=("fiesta",), segment="supermini", body_types=("hatchback",),
    generations=(
        Generation("mk6", "Mk6", (2002, 2008), aliases=("mk6",)),
        Generation("mk7", "Mk7", (2008, 2017), aliases=("mk7", "mk7.5"), facelift_year=2013),
        Generation("mk8", "Mk8", (2017, 2023), aliases=("mk8",)),
    ),
    trims=(
        Trim("Style", "style", ("style",), tier=1, engines=FIESTA_ENGINES),
        Trim("Edge", "edge", ("edge",), tier=1, engines=FIESTA_ENGINES),
        Trim("Zetec", "zetec", ("zetec",), tier=2, engines=FIESTA_ENGINES),
        Trim("Titanium", "titanium", ("titanium",), tier=3, engines=FIESTA_ENGINES),
        Trim("Zetec S", "zetec-s", ("zetec s",), tier=3, performance="warm", engines=FIESTA_ENGINES),
        Trim("ST-Line", "st-line", ("st line",), tier=4, generations=("mk7", "mk8"), engines=FIESTA_ENGINES),
        Trim("Vignale", "vignale", ("vignale",), tier=3, generations=("mk7", "mk8")),
        Trim("ST", "st", ("st", "st 1", "st 2", "st 3", "st180", "st200"), tier=5, performance="hot",
             perf_badge=True, engines=(
                 E("2.0 Duratec ST", 1999, "petrol", 150, years=(2005, 2008)),
                 E("1.6 EcoBoost 182", 1596, "petrol", 182, ("1.6 ecoboost",), years=(2013, 2017)),
                 E("1.5 EcoBoost 200", 1497, "petrol", 200, ("1.5 ecoboost",), years=(2018, 2023)),
             )),
    ),
)

FOCUS = Model(
    name="Focus", slug="focus", aliases=("focus",), segment="small-family", body_types=("hatchback", "estate"),
    generations=(
        Generation("mk1", "Mk1", (1998, 2005), aliases=("mk1",)),
        Generation("mk2", "Mk2", (2004, 2011), aliases=("mk2", "mk2.5")),
        Generation("mk3", "Mk3", (2011, 2018), aliases=("mk3", "mk3.5")),
        Generation("mk4", "Mk4", (2018, 2026), aliases=("mk4",)),
    ),
    trims=(
        Trim("Zetec", "zetec", ("zetec",), tier=2),
        Trim("Titanium", "titanium", ("titanium",), tier=3),
        Trim("Zetec S", "zetec-s", ("zetec s",), tier=3, performance="warm"),
        Trim("ST-Line", "st-line", ("st line",), tier=4, generations=("mk3", "mk4")),
        Trim("ST", "st", ("st", "st 2", "st 3", "st225"), tier=5, performance="hot", perf_badge=True,
             generations=("mk2", "mk3", "mk4"), engines=(
                 E("2.5 T 225", 2522, "petrol", 225, ("2.5 t",), years=(2005, 2010)),
                 E("2.0 EcoBoost 250", 1999, "petrol", 250, years=(2012, 2018)),
                 E("2.0 TDCi ST", 1997, "diesel", 185, ("st tdci",), years=(2015, 2018)),
                 E("2.3 EcoBoost 280", 2261, "petrol", 280, years=(2019, 2026)),
             )),
        Trim("RS", "rs", ("rs",), tier=5, performance="super", perf_badge=True,
             generations=("mk1", "mk2", "mk3"), engines=(
                 E("2.0 RS", 1988, "petrol", 215, years=(2002, 2003)),
                 E("2.5 RS 305", 2522, "petrol", 305, years=(2009, 2010)),
                 E("2.3 RS 350", 2261, "petrol", 350, years=(2016, 2018)),
             ), excludes=("rs line",)),
        Trim("RS500", "rs500", ("rs500", "rs 500"), tier=5, performance="super", perf_badge=True,
             generations=("mk2",), engines=(E("2.5 RS500", 2522, "petrol", 350),)),
    ),
)

FORD = Make("Ford", "ford", ("ford",), (FIESTA, FOCUS))

# ── Mini ──────────────────────────────────────────────────────────────────────

MINI_HATCH = Model(
    name="Hatch", slug="hatch", aliases=("hatch", "cooper", "one", "hatchback"), segment="supermini",
    body_types=("hatchback",),
    generations=(
        Generation("r50", "R50/R53", (2001, 2006), aliases=("r50", "r53")),
        Generation("r56", "R56", (2006, 2014), aliases=("r56",)),
        Generation("f56", "F56", (2014, 2024), aliases=("f56", "f55")),
    ),
    trims=(
        Trim("One", "one", ("one",), tier=1),
        Trim("Cooper", "cooper", ("cooper",), tier=2,
             engines=(E("1.6 Cooper", 1598, "petrol", 120, years=(2001, 2014)),
                      E("1.5 Cooper", 1499, "petrol", 136, years=(2014, 2024)))),
        Trim("Cooper D", "cooper-d", ("cooper d",), tier=2,
             engines=(E("1.6 Cooper D", 1560, "diesel", 112, years=(2007, 2014)),
                      E("1.5 Cooper D", 1496, "diesel", 116, years=(2014, 2024)))),
        Trim("Cooper SD", "cooper-sd", ("cooper sd",), tier=3, performance="warm",
             engines=(E("2.0 Cooper SD", 1995, "diesel", 143),)),
        Trim("Cooper S", "cooper-s", ("cooper s",), tier=5, performance="hot", perf_badge=True,
             engines=(E("1.6 Cooper S supercharged", 1598, "petrol", 163, years=(2002, 2006)),
                      E("1.6 Cooper S turbo", 1598, "petrol", 175, years=(2006, 2014)),
                      E("2.0 Cooper S", 1998, "petrol", 192, years=(2014, 2024)))),
        Trim("John Cooper Works", "jcw", ("jcw", "john cooper works"), tier=5, performance="hot",
             perf_badge=True, engines=(E("1.6 JCW", 1598, "petrol", 211, years=(2008, 2014)),
                                       E("2.0 JCW", 1998, "petrol", 231, years=(2015, 2024)))),
    ),
)

MINI = Make("MINI", "mini", ("mini", "bmw mini"), (MINI_HATCH,))

# ── Honda ─────────────────────────────────────────────────────────────────────

CIVIC = Model(
    name="Civic", slug="civic", aliases=("civic",), segment="small-family", body_types=("hatchback", "saloon"),
    generations=(
        Generation("mk7", "Mk7", (2001, 2005), aliases=("ep3", "mk7")),
        Generation("mk8", "Mk8", (2006, 2011), aliases=("fn2", "fk", "mk8")),
        Generation("mk9", "Mk9", (2012, 2017), aliases=("fk2", "mk9")),
        Generation("mk10", "Mk10", (2017, 2022), aliases=("fk8", "fk7", "mk10")),
    ),
    trims=(
        Trim("S", "s", ("s",), tier=1),
        Trim("SE", "se", ("se",), tier=2),
        Trim("ES", "es", ("es",), tier=3),
        Trim("EX", "ex", ("ex",), tier=3),
        Trim("Type S", "type-s", ("type s",), tier=4),
        Trim("Type R", "type-r", ("type r", "typer"), tier=5, performance="super", perf_badge=True, engines=(
            E("2.0 i-VTEC 200", 1998, "petrol", 200, years=(2001, 2011)),
            E("2.0 VTEC Turbo 310", 1996, "petrol", 310, years=(2015, 2017)),
            E("2.0 VTEC Turbo 320", 1996, "petrol", 320, years=(2017, 2022)),
        )),
    ),
)

HONDA = Make("Honda", "honda", ("honda",), (CIVIC,))

FIXTURE_MAKES: tuple[Make, ...] = (VOLKSWAGEN, BMW, AUDI, MERCEDES, FORD, MINI, HONDA)
