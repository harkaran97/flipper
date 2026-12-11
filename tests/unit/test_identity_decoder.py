"""
test_identity_decoder.py

Unit tests for vehicle_identity.normalise and vehicle_identity.decoder against the
fixture catalogue (fixtures_catalogue.py): glued tokens, generation codes, badge-borrowing
trims vs performance badges, item specifics precedence, hints, year-only generation
inference and overlap ambiguity, engine facts, and a speed bound.

Run from the repo root:
    python3 -m pytest tests/unit/test_identity_decoder.py -q
"""
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.services.vehicle_identity.decoder import decode  # noqa: E402
from app.services.vehicle_identity.normalise import normalise, split_glued  # noqa: E402
from tests.unit.fixtures_catalogue import FIXTURE_MAKES  # noqa: E402


def d(title, specifics=None, **kw):
    return decode(title, specifics, catalogue=FIXTURE_MAKES, **kw)


# ── normalise ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("raw,expected", [
    ("VW GOLF", "vw golf"),
    ("Citroën C4", "citroen c4"),
    ("Škoda Octavia vRS", "skoda octavia vrs"),
    ("GOLF GTIMK6", "golf gti mk6"),
    ("golf mk6gti", "golf mk6 gti"),
    ("2.0TDI", "2.0 tdi"),
    ("1.6tdci", "1.6 tdci"),
    ("2.0 TDI", "2.0 tdi"),
    ("1.6L", "1.6"),
    ("2.0 litre", "2.0"),
    ("1.4ltr tsi", "1.4 tsi"),
    ("320DMSPORT", "320 d m sport"),
    ("320d M-Sport", "320 d m sport"),
    ("320dSE", "320 d se"),
    ("118d", "118 d"),
    ("M135i", "m135 i"),
    ("M 135i", "m135 i"),
    ("335 i", "335 i"),
    ("xDrive30d", "xdrive30 d"),
    ("C220CDI", "c220 cdi"),
    ("C 220 d", "c220 d"),
    ("C220d", "c220 d"),
    ("C 63 AMG", "c63 amg"),
    ("c63amg", "c63 amg"),
    ("A45 AMG", "a45 amg"),
    ("E300h", "e300 h"),
    ("Mk7.5", "mk7.5"),
    ("MK 7.5", "mk7.5"),
    ("mk 7", "mk7"),
    ("MK VII", "mk7"),
    ("mkvii", "mk7"),
    ("Mk IV", "mk4"),
    ("mk v", "mk5"),
    ("MKVI", "mk6"),
    ("mark 4", "mk4"),
    ("Mark II", "mk2"),
    ("Golf R-Line", "golf r line"),
    ("golf rline", "golf r line"),
    ("A3 S-Line", "a3 s line"),
    ("A3SLINE", "a3 s line"),
    ("Fiesta ST-Line", "fiesta st line"),
    ("fiesta stline", "fiesta st line"),
    ("AMG-Line", "amg line"),
    ("amgline", "amg line"),
    ("GT-Line", "gt line"),
    ("N-Line", "n line"),
    ("nline", "n line"),
    ("Civic TYPER", "civic type r"),
    ("Type-R", "type r"),
    ("Mini COOPERS", "mini cooper s"),
    ("COOPERSD", "cooper sd"),
    ("golfgti", "golf gti"),
    ("V.W. Golf", "vw golf"),
    ("R.S.", "rs"),
    ("1,998cc", "1998cc"),
    ("1998 cc", "1998cc"),
    ("140 BHP", "140ps"),
    ("140bhp", "140ps"),
    ("150hp", "150ps"),
    ("150 PS", "150ps"),
    ("110 kW", "110kw"),
    ("5 door", "5dr"),
    ("5-door", "5dr"),
    ("3dr", "3dr"),
    ("facelift", "facelift"),
    ("face lift", "facelift"),
    ("FL", "facelift"),
    ("LCI", "facelift"),
    ("pre-facelift", "prefacelift"),
    ("pre facelift", "prefacelift"),
    ("PFL", "prefacelift"),
    ("4 wheel drive", "awd"),
    ("4x4", "awd"),
    ("Golf Plus", "golf plus"),
    ("Golf+", "golf plus"),
    ("T-Roc", "t roc"),
    ("ULEZ golf", "golf"),
    ("golf FSH HPI CLEAR", "golf"),
    ("golf LONG MOT", "golf long"),
    ("SPARES OR REPAIR golf", "golf"),
    ("spares/repair golf", "golf"),
    ("CAT S golf s", "golf s"),
    ("cat n golf", "golf"),
    ("golf 78k miles", "golf"),
    ("golf 78,000 miles", "golf"),
    ("golf £1,995", "golf"),
    ("golf mot until june 2025", "golf"),
    ("golf mot 06/2025", "golf"),
    ("golf no reserve", "golf"),
    ("golf l@@k", "golf"),
    ("golf 4motion", "golf 4motion"),
    ("golf motorsport", "golf motorsport"),
    ("  lots   of   space ", "lots of space"),
    ("", ""),
])
def test_normalise(raw, expected):
    assert normalise(raw) == expected


def test_normalise_keeps_noise_when_asked():
    assert normalise("golf spares", drop_noise=False) == "golf spares"


def test_normalise_is_idempotent():
    for raw in ("VW GOLF GTIMK6 2.0TDI 140BHP 5DR", "320DMSPORT E90", "C 220 d AMG-Line", "Mk VII R-Line"):
        once = normalise(raw)
        assert normalise(once) == once


@pytest.mark.parametrize("raw,expected", [
    ("golfgti", "golf gti"),
    ("fiestast", "fiesta st"),
    ("focusrs", "focus rs"),
    ("golf", "golf"),
    ("seats", "seats"),
    ("series", "series"),
    ("excellent", "excellent"),
])
def test_split_glued(raw, expected):
    vocab = frozenset({"golf", "gti", "fiesta", "st", "focus", "rs", "seat", "series"})
    assert split_glued(raw, vocab) == expected


# ── decode: the hard trim distinctions ───────────────────────────────────────

CASES = [
    # Golf family: R vs R-Line vs R32 vs GTI vs GTD vs GT
    ("2009 VW Golf GT 2.0 TDI 140", dict(make="volkswagen", model="golf", trim="gt", performance="warm",
                                          perf_badge=None, fuel="diesel", year=2009,
                                          generation=None, generation_candidates=("mk5", "mk6"))),
    ("VW Golf R 2.0 TSI 4Motion DSG 2015", dict(trim="r", perf_badge="r", performance="super", generation="mk7",
                                                 transmission="automatic", drivetrain="awd", power_ps=300)),
    ("Volkswagen Golf R-Line 1.6 TDI 2014", dict(trim="r-line", perf_badge=None, performance="std", trim_tier=4)),
    ("VW GOLF R LINE 2.0 TDI", dict(trim="r-line", perf_badge=None)),
    ("vw golf rline tdi", dict(trim="r-line", perf_badge=None, fuel="diesel")),
    ("VW GOLF RLINE 2017", dict(trim="r-line", generation="mk7", generation_candidates=("mk7", "mk7-5"))),
    ("VW Golf R32 3.2 V6 2006", dict(trim="r32", perf_badge="r32", generation="mk5", engine_cc=3189)),
    ("Golf R32 Mk4 2003", dict(trim="r32", generation="mk4", power_ps=241)),
    ("VW Golf GTI 2.0 TFSI 2007", dict(trim="gti", perf_badge="gti", generation="mk5", power_ps=200)),
    ("VW Golf GTD 2.0 TDI 2010", dict(trim="gtd", perf_badge=None, performance="warm", generation="mk6",
                                      power_ps=170)),
    ("Golf GTD Mk7 2.0 TDI 184", dict(trim="gtd", generation="mk7", power_ps=184, fuel="diesel")),
    ("GOLF GT TSI 2007", dict(trim="gt", fuel="petrol", generation="mk5")),
    ("Golf 2.0 TSI 300 4motion 2016", dict(trim="r", perf_badge="r", evidence_trim="engine: 2.0 tsi 300")),
    ("Golf 2.0 TSI 310 2018", dict(trim="r", generation="mk7-5")),
    ("Golf GTI Performance Mk7.5 DSG", dict(trim="gti-performance", perf_badge="gti-performance",
                                            generation="mk7-5", transmission="automatic")),
    ("Golf GTI PERFORMANCE PACK 2015", dict(trim="gti-performance")),
    ("Golf GTI Clubsport 2016", dict(trim="gti-clubsport", perf_badge="gti-clubsport")),
    ("VW GOLF GTI CLUB SPORT S", dict(trim="gti-clubsport")),
    ("VW GOLF GTIMK6 2.0TSI", dict(trim="gti", generation="mk6")),
    ("vw golf mk6gti", dict(trim="gti", generation="mk6")),
    ("VW Golf MK VI GTI", dict(trim="gti", generation="mk6")),
    ("VW Golf mkvii GTD", dict(trim="gtd", generation="mk7")),
    ("Golf V5 2.3 2001", dict(trim="v5", generation="mk4", engine_cc=2324)),
    ("Golf 1.6 SE 2005", dict(trim="se", trim_tier=2, generation="mk5", perf_badge=None)),
    ("Golf S 1.4 2010", dict(trim="s", trim_tier=1)),
    ("Golf Match Edition 1.6 TDI 2015", dict(trim="match", generation="mk7")),
    ("Golf Highline 2012", dict(trim="highline", trim_tier=3)),
    ("VW Golf 2.0 TDI 2011", dict(trim=None, perf_badge=None, generation="mk6", engine_cc=1968)),
    ("VW Golf 1.4 2009", dict(trim=None, generation=None, generation_candidates=("mk5", "mk6"))),
    # performance badge vetoed by "look", "wheels", "replica"
    ("Golf GTI wheels SE 2010", dict(trim="se", perf_badge=None)),
    ("Golf R32 replica 1.9 TDI", dict(perf_badge=None, fuel="diesel")),
    ("golf gti look 1.6 2006", dict(perf_badge=None, trim=None)),
    ("golf with r32 bumper 2005", dict(perf_badge=None)),
    ("Golf R-Line not a GTI", dict(trim="r-line", perf_badge=None)),
    # Polo / up!
    ("VW Polo GTI 1.4 TSI 2012", dict(model="polo", trim="gti", generation="6r", power_ps=180)),
    ("Polo R-Line 2019", dict(model="polo", trim="r-line", generation="aw")),
    ("VW up! GTI 2019", dict(model="up", trim="gti", perf_badge="gti")),
    ("VW Up Move Up 1.0 2014", dict(model="up", trim="move-up")),
    ("VW Golf Plus SE 2008", dict(model="golf-plus", trim="se")),
    ("VW Golf SV Match 2016", dict(make="volkswagen", model=None)),
    # BMW: M Sport vs M3, codes
    ("BMW 320d M Sport 2014", dict(make="bmw", model="3-series", trim="m-sport", perf_badge=None, trim_tier=4,
                                    fuel="diesel", engine_cc=1995, generation="f30")),
    ("BMW 320DMSPORT E90 2010 AUTO", dict(model="3-series", trim="m-sport", generation="e90",
                                          transmission="automatic", fuel="diesel")),
    ("BMW 3 Series 320i SE 2008", dict(trim="se", fuel="petrol", generation="e90")),
    ("BMW M3 E92 4.0 V8 2009", dict(trim="m3", perf_badge="m3", performance="super", generation="e90",
                                     engine_cc=3999, power_ps=420)),
    ("BMW M3 Competition F80 2017", dict(trim="m3", perf_badge="m3", engine_cc=2979)),
    ("2019 BMW M340i M Sport auto", dict(trim="m340i", perf_badge="m340i", generation="g20")),
    ("BMW 335i M Sport E92 2008", dict(trim="m-sport", perf_badge=None, engine_cc=2979, fuel="petrol")),
    ("BMW 330e M Sport 2018", dict(trim="m-sport", fuel="plugin-hybrid")),
    ("BMW 3 series m sport wheels 318d", dict(trim="m-sport", fuel="diesel", engine_cc=1995)),
    ("BMW 118d Sport 2013", dict(model="1-series", trim="sport", generation="f20", fuel="diesel")),
    ("BMW M135i 2014", dict(model="1-series", trim="m135i", perf_badge="m135i", generation="f20",
                            power_ps=320)),
    ("BMW M 135i F20", dict(model="1-series", trim="m135i")),
    ("BMW M140i Shadow Edition 2017", dict(model="1-series", trim="m140i")),
    ("BMW 130i M Sport 2008", dict(model="1-series", trim="130i", performance="warm")),
    ("BMW M2 Competition 2019", dict(model="m2", trim="competition", perf_badge="competition")),
    ("BMW M2 2017", dict(model="m2", trim="m2", perf_badge="m2")),
    # Audi: S line vs S3 vs RS3
    ("Audi A3 S line 2.0 TDI 2015", dict(make="audi", model="a3", trim="s-line", perf_badge=None, generation="8v",
                                         engine_cc=1968)),
    ("AUDI A3 SLINE 1.4 TFSI", dict(trim="s-line", fuel="petrol")),
    ("AUDI S3 SPORTBACK 2016 QUATTRO", dict(model="a3", trim="s3", perf_badge="s3", drivetrain="awd",
                                            body_type="hatchback", power_ps=300)),
    ("Audi RS 3 Sportback 2017", dict(model="a3", trim="rs3", perf_badge="rs3", performance="super")),
    ("Audi RS3 8P 2011", dict(trim="rs3", generation="8p", engine_cc=2480)),
    ("Audi A3 Black Edition 2.0 TDI 2014", dict(trim="black-edition", trim_tier=4)),
    ("Audi A3 SE Technik 1.6 TDI 2013", dict(trim="se")),
    ("Audi A4 B8 2.0 TDI S line Avant", dict(model="a4", trim="s-line", generation="b8", body_type="estate")),
    ("Audi S4 B8 2010", dict(model="a4", trim="s4", perf_badge="s4")),
    ("Audi RS4 Avant B7 2007", dict(model="a4", trim="rs4", body_type="estate")),
    # Mercedes: AMG Line vs C63 AMG, codes
    ("Mercedes C220d AMG Line 2016", dict(make="mercedes-benz", model="c-class", trim="amg-line", perf_badge=None,
                                          fuel="diesel", engine_cc=2143, generation="w205")),
    ("Mercedes-Benz C 220 d AMG Line", dict(model="c-class", trim="amg-line", fuel="diesel")),
    ("MERCEDES C220 CDI SPORT 2010", dict(model="c-class", trim="sport", generation="w204", fuel="diesel")),
    ("Mercedes C250 AMG Sport W204", dict(trim="amg-sport", generation="w204")),
    ("Mercedes-Benz C 63 AMG 2010", dict(trim="c63-amg", perf_badge="c63-amg", performance="super",
                                         engine_cc=6208)),
    ("Mercedes C63 AMG S Edition 507", dict(trim="c63-amg")),
    ("Mercedes C43 AMG 2018", dict(trim="c43-amg", perf_badge="c43-amg")),
    ("Merc A45 AMG 2015", dict(model="a-class", trim="a45-amg", perf_badge="a45-amg", power_ps=360)),
    ("Mercedes A35 AMG 2020", dict(model="a-class", trim="a35-amg")),
    ("Mercedes A180 CDI SE", dict(model="a-class", trim="se", fuel="diesel")),
    ("Mercedes A-Class AMG Line 2019", dict(model="a-class", trim="amg-line", perf_badge=None)),
    ("Mercedes C300h AMG Line", dict(model="c-class", fuel="hybrid")),
    # Ford: ST-Line vs ST, Zetec S, RS
    ("Ford Fiesta ST-Line 1.0 Ecoboost 2018", dict(make="ford", model="fiesta", trim="st-line", perf_badge=None,
                                                   generation="mk8", fuel="petrol")),
    ("Ford Fiesta ST-3 2016", dict(trim="st", perf_badge="st", generation="mk7", power_ps=182)),
    ("FORD FIESTA ST 200", dict(trim="st", perf_badge="st")),
    ("Fiesta ST 2019 1.5 Ecoboost", dict(trim="st", generation="mk8", power_ps=200)),
    ("Ford Fiesta Zetec S 1.6 2010", dict(trim="zetec-s", performance="warm", perf_badge=None)),
    ("Ford Fiesta Zetec 1.25 2011", dict(trim="zetec", trim_tier=2)),
    ("Ford Fiesta Titanium 1.0 Ecoboost 2015", dict(trim="titanium", trim_tier=3, engine_cc=999)),
    ("Ford Fiesta Mk7.5 Titanium", dict(trim="titanium", generation="mk7")),
    ("Ford Focus ST-3 2.0 2014", dict(model="focus", trim="st", generation="mk3")),
    ("Ford Focus ST TDCi 2016", dict(model="focus", trim="st", fuel="diesel")),
    ("Ford Focus ST-Line 2019", dict(model="focus", trim="st-line", perf_badge=None)),
    ("Ford Focus RS Mk2 2010", dict(model="focus", trim="rs", perf_badge="rs", generation="mk2")),
    ("Ford Focus RS500", dict(model="focus", trim="rs500", perf_badge="rs500", generation="mk2")),
    ("Ford Focus RS 2017 Mk3", dict(trim="rs", power_ps=350)),
    ("Ford Focus RS Line 2012", dict(trim=None, perf_badge=None)),
    # Mini: Cooper S vs Cooper SD vs Cooper vs JCW
    ("Mini Cooper SD 2012", dict(make="mini", model="hatch", trim="cooper-sd", perf_badge=None,
                                 performance="warm", fuel="diesel")),
    ("BMW MINI COOPER S R56 2008", dict(make="mini", trim="cooper-s", perf_badge="cooper-s", generation="r56")),
    ("MINI COOPERS 2015", dict(trim="cooper-s", generation="f56", engine_cc=1998)),
    ("Mini Cooper 1.6 2009", dict(trim="cooper", perf_badge=None)),
    ("Mini Cooper D 2011", dict(trim="cooper-d", fuel="diesel")),
    ("Mini One 1.4 2008", dict(trim="one", trim_tier=1)),
    ("Mini John Cooper Works 2016", dict(trim="jcw", perf_badge="jcw")),
    ("MINI JCW R56", dict(trim="jcw", generation="r56")),
    # Honda: Type R vs Type S
    ("Honda Civic Type R FN2", dict(make="honda", model="civic", trim="type-r", perf_badge="type-r",
                                    generation="mk8", engine_cc=1998)),
    ("Honda Civic TYPER FK8", dict(trim="type-r", generation="mk10", engine_cc=1996)),
    ("Honda Civic Type S 2.2 i-CTDi 2008", dict(trim="type-s", perf_badge=None)),
    ("Honda Civic 1.8 i-VTEC ES 2009", dict(trim="es", fuel="petrol")),
    ("Honda Civic EP3 Type-R", dict(trim="type-r", generation="mk7")),
]


@pytest.mark.parametrize("title,expected", CASES)
def test_decode_cases(title, expected):
    ident = d(title)
    expected = dict(expected)
    evidence_trim = expected.pop("evidence_trim", None)
    got = {k: getattr(ident, k) for k in expected}
    assert got == expected, f"{title!r} → {ident.as_dict()}"
    if evidence_trim:
        assert ident.evidence["trim"] == evidence_trim


# ── decode: make / model ──────────────────────────────────────────────────────

@pytest.mark.parametrize("title,make,model", [
    ("VW Golf", "volkswagen", "golf"),
    ("Volkswagen Golf", "volkswagen", "golf"),
    ("VOLKSWAGON GOLF", "volkswagen", "golf"),
    ("V.W. Polo", "volkswagen", "polo"),
    ("Golf GTI 2009", "volkswagen", "golf"),             # make inferred from the model
    ("Fiesta ST 2016", "ford", "fiesta"),
    ("Civic Type R", "honda", "civic"),
    ("320d M Sport Touring 2014", "bmw", "3-series"),     # make + model from a BMW code
    ("C220d AMG Line", "mercedes-benz", "c-class"),
    ("BMW 320d", "bmw", "3-series"),
    ("BMW E90 330d", "bmw", "3-series"),
    ("BMW 3er", "bmw", "3-series"),
    ("Mercedes Benz C Class", "mercedes-benz", "c-class"),
    ("Merc C63", "mercedes-benz", "c-class"),
    ("BMW Mini Cooper", "mini", "hatch"),
    ("Mini Cooper S", "mini", "hatch"),
    ("Up GTI 2019", None, None),                          # "up" alone is too common a word
    ("Peugeot 208 1.2", None, None),                      # not in the fixture catalogue
    ("", None, None),
])
def test_make_model(title, make, model):
    ident = d(title)
    assert (ident.make, ident.model) == (make, model)


def test_make_hint_used_when_title_has_no_make():
    assert d("Golf 2.0 2010", make_hint="Volkswagen").make == "volkswagen"
    assert d("3 Series 320d", make_hint="bmw").model == "3-series"
    assert d("Cooper S 2012", make_hint="MINI").trim == "cooper-s"


def test_title_make_beats_hint():
    assert d("Ford Focus", make_hint="Vauxhall").make == "ford"


@pytest.mark.parametrize("hint,model,trim", [
    ("Golf GTI", "golf", "gti"),
    ("320d", "3-series", None),
    ("C220", "c-class", None),
    ("3 Series", "3-series", None),
])
def test_model_hint(hint, model, trim):
    ident = d("2012 car spares", make_hint=None if model != "3-series" and model != "c-class" else None,
              model_hint=hint)
    assert ident.model == model
    if trim:
        assert ident.trim == trim


def test_model_hint_with_make_hint():
    ident = d("for sale 2014", make_hint="BMW", model_hint="320d")
    assert (ident.make, ident.model, ident.fuel) == ("bmw", "3-series", "diesel")


def test_title_model_beats_model_hint():
    assert d("VW Polo 2012", model_hint="Golf").model == "polo"


def test_golf_excludes_golf_plus_and_sv():
    assert d("VW Golf Plus 1.6").model == "golf-plus"
    assert d("VW Golf SV 1.4 TSI").model is None


# ── decode: item specifics ───────────────────────────────────────────────────

def test_specifics_list_and_dict_equivalent():
    as_list = [{"name": "Make", "value": "Volkswagen"}, {"name": "Model", "value": "Golf"},
               {"name": "Year", "value": "2014"}, {"name": "Engine Size", "value": "1968"},
               {"name": "Fuel Type", "value": "Diesel"}, {"name": "Transmission", "value": "Manual"}]
    as_dict = {a["name"]: a["value"] for a in as_list}
    a, b = d("Golf GTD", as_list), d("Golf GTD", as_dict)
    assert a.as_dict() == b.as_dict()
    assert (a.make, a.model, a.trim, a.year, a.engine_cc, a.fuel, a.transmission, a.generation) == \
        ("volkswagen", "golf", "gtd", 2014, 1968, "diesel", "manual", "mk7")


def test_title_more_specific_than_specifics_model():
    ident = d("VW Golf R 2.0 TSI", {"Make": "Volkswagen", "Model": "Golf", "Year": "2016"})
    assert ident.trim == "r" and ident.perf_badge == "r"


def test_specifics_model_with_trim():
    ident = d("lovely car", {"Make": "Volkswagen", "Model": "Golf GTI", "Year": "2011"})
    assert (ident.model, ident.trim, ident.generation) == ("golf", "gti", "mk6")


def test_specifics_trim_wins_over_title():
    ident = d("VW Golf GT", {"Make": "Volkswagen", "Model": "Golf", "Trim": "SE"})
    assert ident.trim == "se"
    assert ident.evidence["trim"].startswith("specifics")


def test_title_trim_more_specific_than_specifics_trim():
    ident = d("VW Golf GTI Clubsport", {"Make": "Volkswagen", "Model": "Golf", "Trim": "GTI"})
    assert ident.trim == "gti-clubsport"


def test_specifics_values_win():
    ident = d("Golf 1.6 TDI 2010 petrol auto", {"Make": "VW", "Model": "Golf", "Fuel Type": "Diesel",
                                                "Year": "2012", "Transmission": "Manual",
                                                "Engine Size": "2.0", "Body Type": "Estate"})
    assert (ident.fuel, ident.year, ident.transmission, ident.engine_cc, ident.body_type) == \
        ("diesel", 2012, "manual", 2000, "estate")


def test_specifics_bmw_model_code():
    ident = d("BMW for sale", {"Make": "BMW", "Model": "320d", "Year": "2016"})
    assert (ident.model, ident.fuel, ident.generation) == ("3-series", "diesel", "f30")


def test_specifics_variant_field():
    ident = d("BMW 3 Series", {"Make": "BMW", "Model": "3 Series", "Model Variant": "M Sport"})
    assert ident.trim == "m-sport"


@pytest.mark.parametrize("value,cc", [("1968", 1968), ("1968 cc", 1968), ("2.0", 2000), ("2.0 L", 2000),
                                      ("1,598", 1598), ("1.6L", 1600), ("2 litres", 2000)])
def test_specifics_engine_size(value, cc):
    assert d("VW Golf", {"Engine Size": value}).engine_cc == cc


@pytest.mark.parametrize("value,fuel", [("Petrol", "petrol"), ("Diesel", "diesel"), ("Hybrid", "hybrid"),
                                        ("Petrol Hybrid", "hybrid"), ("Plug-in Hybrid", "plugin-hybrid"),
                                        ("Electric", "electric"), ("LPG", "lpg")])
def test_specifics_fuel(value, fuel):
    assert d("VW Golf", {"Fuel Type": value}).fuel == fuel


@pytest.mark.parametrize("value,expected", [("Manual", "manual"), ("Automatic", "automatic"),
                                            ("Semi-Automatic", "automatic")])
def test_specifics_transmission(value, expected):
    assert d("VW Golf", {"Transmission": value}).transmission == expected


@pytest.mark.parametrize("value,ps", [("150 bhp", 150), ("110 kW", 150), ("300", 300)])
def test_specifics_power(value, ps):
    assert d("VW Golf", {"Power": value}).power_ps == ps


def test_specifics_unknown_values_ignored():
    ident = d("VW Golf GTI 2010", {"Make": "Unknown", "Model": "Does not apply", "Year": ""})
    assert (ident.make, ident.model, ident.year) == ("volkswagen", "golf", 2010)


# ── decode: generation and year ──────────────────────────────────────────────

@pytest.mark.parametrize("title,generation,candidates", [
    ("VW Golf 2006", "mk5", ()),
    ("VW Golf 2008", "mk5", ("mk5", "mk6")),                # changeover year: the outgoing one
    ("VW Golf 2009", None, ("mk5", "mk6")),                 # inside both runs: a toss-up
    ("VW Golf 59 reg", "mk6", ("mk6", "mk5")),             # a September plate: the incoming one
    ("VW Golf 2011", "mk6", ()),
    ("VW Golf 2013", "mk6", ("mk6", "mk7")),
    ("VW Golf 2017", "mk7", ("mk7", "mk7-5")),
    ("VW Golf 2022", "mk8", ()),
    ("VW Golf Mk6 2009", "mk6", ()),                       # alias beats year ambiguity
    ("VW Golf 5K 2009", "mk6", ()),                        # chassis code
    ("VW Golf 1K 2008", "mk5", ()),
    ("VW Golf 7.5 2017", "mk7", ("mk7", "mk7-5")),
    ("VW Golf mk7 facelift", "mk7-5", ()),
    ("VW Golf GTD 2009", None, ("mk5", "mk6")),
    ("VW Golf R32 2009", "mk5", ()),                       # R32 only in Mk4/Mk5 → breaks the 2009 tie
    ("VW Golf GTI Clubsport 2017", "mk7", ()),             # Clubsport: mk7 / mk8 → mk7
    ("VW Golf GTI Performance 2017", "mk7", ("mk7", "mk7-5")),
    ("VW Golf 2.0 TSI 310 2017", "mk7-5", ()),            # the engine's run fits Mk7.5 only
    ("BMW 3 Series 2005", "e46", ("e46", "e90")),
    ("BMW 3 Series E90 2005", "e90", ()),
    ("BMW 320d 2012", "e90", ("e90", "f30")),
    ("BMW M340i 2019", "g20", ()),
    ("BMW M135i 2019", "f20", ("f20", "f40")),
    ("Ford Fiesta 2008", "mk6", ("mk6", "mk7")),
    ("Ford Fiesta ST-Line 2017", "mk7", ("mk7", "mk8")),
    ("Golf GTI MK V", "mk5", ()),
    ("Honda Civic Type R", None, ()),
])
def test_generation(title, generation, candidates):
    ident = d(title)
    assert ident.generation == generation, ident.as_dict()
    assert ident.generation_candidates == candidates, ident.as_dict()


def test_r_2013_overlap():
    # Golf R exists in both Mk6 and Mk7 and 2013 is in both: must stay ambiguous unless an engine says otherwise
    ident = d("VW Golf R 2013")
    assert ident.generation is None or ident.generation in ("mk6", "mk7")
    assert d("VW Golf R 2013 2.0 TSI 300").generation == "mk7"


@pytest.mark.parametrize("title,year", [
    ("2009 VW Golf", 2009),
    ("VW Golf 2.0 TDI 2014", 2014),
    ("VW Golf 59 reg", 2009),
    ("VW Golf 09 plate", 2009),
    ("VW Golf 65 reg", 2015),
    ("VW Golf 2009 MOT until 2025", 2009),
    ("VW Golf 1998cc", None),
    ("VW Golf 78,000 miles", None),
    ("VW Golf 2009-2013 model", 2009),
])
def test_year(title, year):
    assert d(title).year == year


def test_year_hint_is_a_fallback():
    assert d("VW Golf GT", year_hint=2010).year == 2010
    assert d("VW Golf GT 2012", year_hint=2010).year == 2012
    assert d("VW Golf GT", {"Year": "2011"}, year_hint=2010).year == 2011


# ── decode: other fields ─────────────────────────────────────────────────────

@pytest.mark.parametrize("title,field,value", [
    ("VW Golf 1.6 TDI", "fuel", "diesel"),
    ("VW Golf 1.4 TSI", "fuel", "petrol"),
    ("VW Golf diesel", "fuel", "diesel"),
    ("VW Golf petrol 1.6", "fuel", "petrol"),
    ("VW Golf GTE plug-in hybrid", "fuel", "plugin-hybrid"),
    ("BMW 320i", "fuel", "petrol"),
    ("BMW 318d", "fuel", "diesel"),
    ("VW Golf DSG", "transmission", "automatic"),
    ("VW Golf auto", "transmission", "automatic"),
    ("VW Golf 6 speed manual", "transmission", "manual"),
    ("Audi A3 S tronic", "transmission", "automatic"),
    ("BMW 320d Steptronic", "transmission", "automatic"),
    ("Audi A3 quattro", "drivetrain", "awd"),
    ("BMW 320d xDrive", "drivetrain", "awd"),
    ("Golf R 4Motion", "drivetrain", "awd"),
    ("Golf estate", "body_type", "estate"),
    ("BMW 320d Touring", "body_type", "estate"),
    ("Audi A4 Avant", "body_type", "estate"),
    ("Golf Cabriolet", "body_type", "convertible"),
    ("BMW 3 Series Coupe", "body_type", "coupe"),
    ("BMW 320d Saloon", "body_type", "saloon"),
    ("VW Golf 5dr", "body_type", "hatchback"),
    ("VW Polo 1.2", "body_type", "hatchback"),               # the model's only body type
    ("VW Golf 140bhp", "power_ps", 140),
    ("VW Golf 110kw", "power_ps", 150),
    ("VW Golf 1.6", "engine_cc", 1600),
    ("VW Golf 1,598cc", "engine_cc", 1598),
    ("VW Golf 1.6 TDI 2012", "engine_cc", 1598),             # litres refined by the engine
    ("VW Golf GTI 2011", "engine_cc", 1984),                 # from the trim's only engine for the year
    ("VW Golf GTI 2011", "power_ps", 210),
])
def test_other_fields(title, field, value):
    assert getattr(d(title), field) == value


def test_evidence_is_filled():
    ident = d("2015 VW Golf R 2.0 TSI DSG estate")
    for key in ("make", "model", "trim", "year", "engine_cc", "fuel", "transmission", "body_type", "generation"):
        assert key in ident.evidence, key
    assert ident.evidence["make"] == "vw"
    assert ident.evidence["model"] == "golf"
    assert ident.evidence["trim"] == "r"


def test_decode_none_and_garbage():
    assert d(None).make is None
    assert d("!!!").make is None
    assert d("spares or repair").model is None


def test_default_catalogue_does_not_crash():
    """decode() without a catalogue uses the real catalogue (may still be empty / partial)."""
    try:
        from app.services.vehicle_identity.catalogue import all_makes
        all_makes()
    except Exception as exc:  # the real catalogue is being written by other modules
        pytest.skip(f"real catalogue not importable: {exc}")
    decode("2009 VW Golf GT 2.0 TDI")


# ── speed ─────────────────────────────────────────────────────────────────────

def test_decode_speed():
    titles = [t for t, _ in CASES]
    titles = (titles * (1000 // len(titles) + 1))[:1000]
    titles = [f"{t} {i}" for i, t in enumerate(titles)]          # defeat the normalise cache
    d(titles[0])                                                  # compile
    start = time.perf_counter()
    for t in titles:
        d(t)
    per_title_ms = (time.perf_counter() - start) * 1000 / len(titles)
    assert per_title_ms < 5, f"{per_title_ms:.2f} ms per title"


# ── regressions reported by the catalogue authors ────────────────────────────

from app.services.vehicle_identity.schema import Engine, Generation, Make, Model, Trim  # noqa: E402

_LEON_TRIMS = (Trim("FR", "fr", ("fr",), tier=4),
               Trim("Cupra", "cupra", ("cupra",), tier=5, performance="hot", perf_badge=True,
                    engines=(Engine("2.0 TSI 280", 1984, "petrol", 280),), excludes=("cupra r",)),
               Trim("Cupra R", "cupra-r", ("cupra r",), tier=5, performance="super", perf_badge=True,
                    engines=(Engine("2.0 TSI 265", 1984, "petrol", 265),)))
REGRESSION_MAKES = (
    Make("SEAT", "seat", ("seat",), (Model("Leon", "leon", ("leon",), (Generation("5f", "5F", (2013, 2020)),),
                                           _LEON_TRIMS),)),
    Make("Cupra", "cupra", ("cupra",), (Model("Leon", "leon", ("leon", "cupra leon"),
                                              (Generation("kl", "KL", (2020, 2026)),),
                                              (Trim("VZ2", "vz2", ("vz2",), tier=4),)),)),
    Make("Fiat", "fiat", ("fiat",), (Model("500", "500", ("500",), (Generation("312", "312", (2008, 2024)),),
                                           (Trim("Lounge", "lounge", ("lounge",)),), excludes=("abarth",)),)),
    Make("Abarth", "abarth", ("abarth",), (Model("595", "595", ("595", "500 abarth"),
                                                 (Generation("312", "312", (2008, 2024)),),
                                                 (Trim("Competizione", "competizione", ("competizione",), tier=5,
                                                       performance="hot", perf_badge=True,
                                                       engines=(Engine("1.4 T-Jet 180", 1368, "petrol", 180),)),)),)),
    Make("Peugeot", "peugeot", ("peugeot",), (
        Model("208", "208", ("208",), (Generation("a9", "A9", (2012, 2019)),),
              (Trim("GTi", "gti", ("gti",), tier=5, performance="hot", perf_badge=True,
                    engines=(Engine("1.6 THP 208", 1598, "petrol", 208),)),)),
        Model("2008", "2008", ("2008",), (Generation("a94", "A94", (2013, 2019)),),
              (Trim("GT Line", "gt-line", ("gt line",), tier=4),)))),
    Make("Land Rover", "land-rover", ("land rover",), (
        Model("Discovery", "discovery", ("discovery", "land rover discovery"),
              (Generation("d4", "D4", (2009, 2017)),), excludes=("discovery sport",)),
        Model("Discovery Sport", "discovery-sport", ("discovery sport",), (Generation("l550", "L550", (2015, 2026)),)))),
    Make("Kia", "kia", ("kia",), (Model("EV6", "ev6", ("ev6",), (Generation("cv", "CV", (2021, 2026)),),
                                        (Trim("GT", "gt", ("ev6 gt", "gt"), tier=5, performance="super", perf_badge=True,
                                              engines=(Engine("GT AWD", None, "electric", 585),)),
                                         Trim("GT-Line", "gt-line", ("gt line",), tier=4))),)),
)


@pytest.mark.parametrize("title,make,model,trim,year", [
    ("SEAT Leon Cupra 280 2015", "seat", "leon", "cupra", 2015),
    ("leon cupra 2016", "seat", "leon", "cupra", 2016),
    ("Seat Leon Cupra R 2014", "seat", "leon", "cupra-r", 2014),
    ("Cupra Leon VZ2 2021", "cupra", "leon", "vz2", 2021),
    ("Fiat 500 Abarth 595 Competizione", "abarth", "595", "competizione", None),
    ("Fiat 500 Lounge 2015", "fiat", "500", "lounge", 2015),
    ("Peugeot 208 GTi 2008", "peugeot", "208", "gti", 2008),
    ("Peugeot 2008 GT Line", "peugeot", "2008", "gt-line", None),
    ("2016 Peugeot 2008", "peugeot", "2008", None, 2016),
    ("Land Rover Discovery Sport 2017", "land-rover", "discovery-sport", None, 2017),
    ("Land Rover Discovery 4 2012", "land-rover", "discovery", None, 2012),
    ("Kia EV6 GT-Line 2022", "kia", "ev6", "gt-line", 2022),
    ("Kia EV6 GT 2023", "kia", "ev6", "gt", 2023),
])
def test_regressions(title, make, model, trim, year):
    ident = decode(title, catalogue=REGRESSION_MAKES)
    assert (ident.make, ident.model, ident.trim, ident.year) == (make, model, trim, year), ident.as_dict()


def test_single_generation_without_year():
    assert decode("Kia EV6 GT-Line", catalogue=REGRESSION_MAKES).generation == "cv"


@pytest.mark.parametrize("raw,expected", [
    ("911 Turbo S 991", "911 turbo s 991"),
    ("Boxster S 987", "boxster s 987"),
    ("Golf S 140 TDI", "golf s 140 tdi"),
    ("S 500 L", "s500 l"),
    ("E 350 CDI", "e350 cdi"),
])
def test_mercedes_join_only_for_mercedes_numbers(raw, expected):
    assert normalise(raw) == expected


# ── decode on the real catalogue: round-3 behaviours ─────────────────────────

def real(title, specifics=None):
    return decode(title, specifics)


@pytest.mark.parametrize("title,make,model", [
    ("POLO GTI 1.4 TSI TWINCHARGER 2011", "volkswagen", "polo"),   # "twincharger" is not twin + Charger
    ("polo gti twin charger 2011", "volkswagen", "polo"),           # a tie between makes: trims, then position
    ("308 Allure 1.6 BlueHDi 2016", "peugeot", "308"),              # number model backed by a trim
    ("308 2016", "peugeot", "308"),                                 # ... or by a year in range
    ("500 miles 2015", None, None),                                 # a quantity, not a model
    ("transit tipper 2.4 tdci 2006", "ford", "transit"),            # ordinary word + Ford engine technology
    ("BMW 220d M Sport coupe 2015", "bmw", "2-series"),
    ("BMW 218i 2016", "bmw", "2-series"),
    ("BMW 320d GT M Sport", "bmw", "3-series-gt"),
    ("Ford Feista Edge 1.25 2010", "ford", "fiesta"),               # typo fixed before "Edge" can be the model
])
def test_real_make_model(title, make, model):
    ident = real(title)
    assert (ident.make, ident.model) == (make, model), ident.as_dict()


@pytest.mark.parametrize("title,trim", [
    ("KIA SPORTAGE 1.7 CRDI 2 2013", "grade-2"),
    ("Kia Picanto 1.0 2 2013", "grade-2"),
    ("MITSUBISHI ASX 1.8 DI-D 3 2012", "three"),
    ("Qashqai 360 1.5 dci 2013", "360"),
    ("Kia ceed 2 owners 2012", None),                                # "2 owners" is not a grade
    ("renault clio 1.5dci expresion 2003", "expression"),            # typo'd trim
    ("MINI COOPER D 1.6 2010 PEPPER PACK", "cooper-d"),              # a pack never beats a grade
    ("Porsche Cayenne 3.0 Diesel Tiptronic 2011", "diesel"),         # a gearbox word never wins
    ("Fiat Ducato 2.3 Multijet Maxi 2011", "maxi"),                  # nor an engine technology word
    ("audi a3 s line 2.0 tdi 2014 rs3 grille", "s-line"),            # vetoed badge doesn't exclude the base trim
    ("MINI COOPER WITH JCW KIT 1.6 2009", "cooper"),
])
def test_real_trim(title, trim):
    ident = real(title)
    assert ident.trim == trim, ident.as_dict()
    assert ident.perf_badge is None


@pytest.mark.parametrize("title,specifics,fuel", [
    ("Jaguar F-Pace 2.0d R-Sport 2017", None, "diesel"),
    ("Subaru Outback 2.5i SE 2010", None, "petrol"),
    ("MITSUBISHI L200 2.5DID WARRIOR 60 REG", None, "diesel"),
    ("Mini Clubman One D 2011", None, "diesel"),
    ("HONDA CIVIC 2.2 I-CTDI SPORT 2008", None, "diesel"),
    ("Mitsubishi Outlander PHEV GX4h 2015", {"Fuel Type": "Hybrid-Electric"}, "plugin-hybrid"),
    ("Tesla Model S 85 2014", None, "electric"),
])
def test_real_fuel(title, specifics, fuel):
    assert real(title, specifics).fuel == fuel


@pytest.mark.parametrize("title,variant", [
    ("LEXUS RX 400H SE 2006", "rx400h"), ("Lexus IS 220d Sport 2008", "is220d"), ("Lexus IS250 SE", "is250"),
])
def test_real_lexus_variant(title, variant):
    assert real(title).variant == variant


def test_real_sst_is_automatic_and_gearbox_words_not_typos():
    assert real("Mitsubishi Lancer Ralliart 2.0 2009 TC-SST").transmission == "automatic"
    assert real("Audi A4 2.0 TDI stronic 2012").model == "a4"            # "stronic" is not the Kia Stonic


def test_real_generation_from_trim_years_and_engine():
    assert real("VOLVO S60 R").generation == "mk1"
    assert real("skoda octavia vrs 2.0 tfsi 2007").generation == "1z"
