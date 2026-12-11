"""
test_identity_matching.py

Unit tests for vehicle_identity.matching: compare() tiers and reasons (performance badge,
warm trims, generation, year, fuel, engine size, transmission, std trim tiers),
identity_key() and widen(). Identities come from decode() on the fixture catalogue
(fixtures_catalogue.py) or are built directly.

Run from the repo root:
    python3 -m pytest tests/unit/test_identity_matching.py -q
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.services.vehicle_identity.decoder import decode  # noqa: E402
from app.services.vehicle_identity.identity import MatchResult, VehicleIdentity  # noqa: E402
from app.services.vehicle_identity.matching import compare, identity_key, tier_rank, widen  # noqa: E402
from tests.unit.fixtures_catalogue import FIXTURE_MAKES  # noqa: E402


def d(title, specifics=None):
    return decode(title, specifics, catalogue=FIXTURE_MAKES)


def tier(subject_title, comp_title):
    return compare(d(subject_title), d(comp_title)).tier


# ── the motivating case: a 2009 Golf GT ──────────────────────────────────────

GOLF_GT = "2009 VW Golf GT 2.0 TDI 140 manual"


@pytest.mark.parametrize("comp", [
    "2010 VW Golf R 2.0 TSI 4Motion",
    "2008 VW Golf R32 3.2 V6 DSG",
    "2016 VW Golf GTI Performance",
    "2009 VW Golf GTI 2.0 TFSI",
    "2002 VW Golf V5 2.3",
    "2015 VW Golf GTD 2.0 TDI 184",
    "2009 VW Golf GTD 2.0 TDI 170",       # warm, but a different warm trim → loose at best (not reject)
    "2015 VW Golf GT 2.0 TDI 150",        # other generation
    "2009 VW Golf GT 1.4 TSI 170 manual",  # petrol
    "2009 VW Polo GTI",
    "2009 BMW 320d M Sport",
])
def test_golf_gt_not_valued_against_other_cars(comp):
    result = compare(d(GOLF_GT), d(comp))
    if "GTD 2.0 TDI 170" in comp:
        assert result.tier == "loose"
    else:
        assert result.tier == "reject", (comp, result)


@pytest.mark.parametrize("comp,expected", [
    ("2009 VW Golf GT 2.0 TDI 140 manual", "close"),     # both ambiguous Mk5/Mk6 in 2009
    ("2009 VW Golf Mk6 GT 2.0 TDI manual", "close"),
    ("2010 VW Golf GT 2.0 TDI manual", "loose"),         # 2010 = Mk6 only vs subject Mk5/Mk6 → close cap; trim same
    ("2009 VW Golf SE 2.0 TDI", "loose"),                # comp std vs subject warm
    ("2009 VW Golf 2.0 TDI", "loose"),                   # comp trim unknown
])
def test_golf_gt_usable_comparables(comp, expected):
    result = compare(d(GOLF_GT), d(comp))
    assert result.usable
    assert tier_rank(result.tier) <= tier_rank(expected), (comp, result)


# ── performance badges ───────────────────────────────────────────────────────

@pytest.mark.parametrize("subject,comp", [
    ("2016 Golf R", "2016 Golf GTI"),
    ("2016 Golf R", "2016 Golf R-Line 2.0 TSI"),
    ("2016 Golf R", "2016 Golf GTD"),
    ("2016 Golf R", "2016 Golf GT"),
    ("2016 Golf R", "2016 Golf 2.0 TSI"),                # comp trim unknown
    ("2016 Golf GTI", "2016 Golf GTI Performance"),
    ("2016 Golf GTI", "2016 Golf GTI Clubsport"),
    ("2016 Golf R-Line", "2016 Golf R"),
    ("2016 Golf 1.4 TSI", "2016 Golf R"),                # subject trim unknown, comp is a perf model
    ("2014 BMW 320d M Sport", "2014 BMW M3"),
    ("2014 BMW M3", "2014 BMW 335i M Sport"),
    ("2015 Audi A3 S line", "2015 Audi S3"),
    ("2015 Audi S3", "2015 Audi RS3"),
    ("2016 Mercedes C220d AMG Line", "2016 Mercedes C63 AMG"),
    ("2016 Mercedes C43 AMG", "2016 Mercedes C63 AMG"),
    ("2018 Ford Fiesta ST-Line", "2018 Ford Fiesta ST"),
    ("2012 Ford Fiesta Zetec S", "2012 Ford Fiesta ST"),
    ("2012 Mini Cooper SD", "2012 Mini Cooper S"),
    ("2012 Mini Cooper S", "2012 Mini JCW"),
    ("2008 Honda Civic Type S", "2008 Honda Civic Type R"),
    ("2009 Ford Focus RS", "2009 Ford Focus RS500"),
])
def test_performance_badges_never_mix(subject, comp):
    assert tier(subject, comp) == "reject"
    assert tier(comp, subject) == "reject"


@pytest.mark.parametrize("subject,comp,expected", [
    ("2016 VW Golf R 2.0 TSI DSG", "2016 VW Golf R 2.0 TSI DSG", "exact"),
    ("2016 VW Golf R DSG", "2017 VW Golf R DSG", "loose"),          # 2017 Mk7/Mk7.5 ambiguous
    ("2015 VW Golf R DSG", "2016 VW Golf R manual", "close"),
    ("2014 BMW M3 F80", "2015 BMW M3 F80", "exact"),
    ("2015 Audi S3 2.0 TFSI", "2016 Audi S3 2.0 TFSI", "exact"),
    ("2010 Mercedes C63 AMG", "2011 Mercedes C63 AMG", "exact"),
    ("2016 Ford Fiesta ST-2", "2015 Ford Fiesta ST-3", "exact"),
    ("2010 Honda Civic Type R FN2", "2009 Honda Civic Type R", "exact"),
])
def test_same_performance_model(subject, comp, expected):
    assert tier(subject, comp) == expected, compare(d(subject), d(comp)).reasons


def test_perf_subject_with_unknown_comp_trim_rejects_with_reason():
    result = compare(d("2016 Golf R"), d("2016 Golf 2.0 TSI"))
    assert result.tier == "reject"
    assert "trim unknown" in result.reasons[0]


# ── generations ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("subject,comp,expected", [
    ("2011 Golf GTI", "2011 Golf GTI", "exact"),
    ("2011 Golf GTI Mk6", "2014 Golf GTI Mk7", "reject"),
    ("2013 Golf GTI Mk7", "2013 Golf GTI Mk6", "reject"),             # same year, other generation
    ("2011 Golf GTI", "Golf GTI", "reject"),                          # comp year and generation unknown
    ("2011 Golf GTI", "Golf GTI Mk6", "close"),                       # comp year unknown → close at best
    ("2012 Golf GTI", "2013 Golf GTI", "loose"),                      # 2013: Mk6/Mk7 ambiguous
    ("2010 Golf SE 1.6 TDI", "2004 Golf SE 1.6 TDI", "reject"),
])
def test_generations(subject, comp, expected):
    assert tier(subject, comp) == expected, compare(d(subject), d(comp)).reasons


def test_subject_generation_unknown_comp_inside_candidates():
    result = compare(d("2009 Golf GTI"), d("2009 Golf GTI Mk6"))
    assert result.tier == "close"
    assert compare(d("2009 Golf GTI"), d("2005 Golf GTI Mk4")).tier == "reject"


# ── year, fuel, engine, transmission ─────────────────────────────────────────

@pytest.mark.parametrize("subject,comp,expected", [
    ("2011 Golf SE 1.6 TDI manual", "2011 Golf SE 1.6 TDI manual", "exact"),
    ("2011 Golf SE 1.6 TDI manual", "2012 Golf SE 1.6 TDI manual", "exact"),
    ("2010 Golf SE 1.6 TDI manual", "2012 Golf SE 1.6 TDI manual", "close"),
    ("2010 Golf SE 1.6 TDI manual", "2013 Golf Mk6 SE 1.6 TDI manual", "loose"),
    ("2009 Golf Mk6 SE 1.6 TDI manual", "2013 Golf Mk6 SE 1.6 TDI manual", "reject"),
    ("2011 Golf SE 1.6 TDI manual", "2011 Golf SE 1.4 TSI manual", "reject"),      # fuel
    ("2011 Golf SE 2.0 TDI manual", "2011 Golf SE 1.6 TDI manual", "reject"),      # 20 % + engine
    ("2011 Golf SE 1.6 TDI manual", "2011 Golf SE 1.8 diesel manual", "close"),    # 12.6 % engine
    ("2011 Golf SE 1.6 TDI manual", "2011 Golf SE 1.6 TDI DSG", "close"),          # transmission
    ("2011 Golf SE 1.6 TDI manual", "2011 Golf SE manual", "close"),               # comp engine unknown
    ("2011 Golf SE diesel manual", "2011 Golf SE diesel manual", "close"),         # engine size unknown
])
def test_year_fuel_engine_transmission(subject, comp, expected):
    assert tier(subject, comp) == expected, compare(d(subject), d(comp)).reasons


# ── std trim tiers and warm trims ────────────────────────────────────────────

@pytest.mark.parametrize("subject,comp,expected", [
    ("2011 Golf SE 1.6 TDI", "2011 Golf Match 1.6 TDI", "close"),    # same tier 2; fuel/cc fine → capped by nothing else
    ("2011 Golf S 1.6 TDI", "2011 Golf SE 1.6 TDI", "close"),
    ("2011 Golf S 1.6 TDI", "2011 Golf Highline 1.6 TDI", "loose"),
    ("2011 Golf S 1.6 TDI", "2011 Golf R-Line 1.6 TDI", "reject"),
    ("2011 Golf SE 1.6 TDI", "2011 Golf 1.6 TDI", "close"),          # comp trim unknown
    ("2014 BMW 320d SE", "2014 BMW 320d M Sport", "loose"),
    ("2014 BMW 320d Sport", "2014 BMW 320d M Sport", "loose"),
    ("2014 BMW 320d M Sport", "2014 BMW 320d M Sport", "close"),     # transmission/body unknown fine; tier equal
    ("2012 Fiesta Zetec S 1.6", "2012 Fiesta Zetec 1.6", "loose"),   # warm vs std
    ("2012 Fiesta Zetec 1.6", "2012 Fiesta Zetec S 1.6", "loose"),
    ("2012 Mini Cooper SD", "2012 Mini Cooper D", "reject"),         # warm vs std, but 1995 vs 1560 cc
])
def test_trims(subject, comp, expected):
    result = compare(d(subject), d(comp))
    assert tier_rank(result.tier) >= tier_rank("exact")
    if expected in ("reject", "loose"):
        assert result.tier == expected, result.reasons
    else:
        assert tier_rank(result.tier) <= tier_rank(expected), result.reasons


# ── direct identities ────────────────────────────────────────────────────────

def ident(**kw):
    base = dict(make="volkswagen", model="golf", generation="mk6", trim="se", trim_tier=2, performance="std",
                engine_cc=1598, fuel="diesel", transmission="manual", year=2011)
    base.update(kw)
    return VehicleIdentity(**base)


@pytest.mark.parametrize("comp_kw,expected", [
    ({}, "exact"),
    ({"make": None}, "reject"),
    ({"make": "ford"}, "reject"),
    ({"model": None}, "reject"),
    ({"model": "polo"}, "reject"),
    ({"perf_badge": "gti", "trim": "gti", "trim_tier": 5, "performance": "hot"}, "reject"),
    ({"performance": "hot", "trim": "x", "trim_tier": 5}, "reject"),
    ({"generation": "mk5"}, "reject"),
    ({"generation": None, "generation_candidates": ("mk6",)}, "exact"),
    ({"generation": None, "generation_candidates": ("mk5", "mk6")}, "loose"),
    ({"generation": None, "generation_candidates": ()}, "reject"),
    ({"generation": None, "generation_candidates": ("mk5",)}, "reject"),
    ({"year": 2012}, "exact"),
    ({"year": 2013}, "close"),
    ({"year": 2014}, "loose"),
    ({"year": 2015}, "reject"),
    ({"year": None}, "close"),
    ({"fuel": "petrol"}, "reject"),
    ({"fuel": None}, "close"),
    ({"engine_cc": 1700}, "exact"),
    ({"engine_cc": 1850}, "close"),
    ({"engine_cc": 1968}, "reject"),
    ({"engine_cc": None}, "close"),
    ({"transmission": "automatic"}, "close"),
    ({"transmission": None}, "exact"),
    ({"trim": "match", "trim_tier": 2}, "exact"),
    ({"trim": "s", "trim_tier": 1}, "close"),
    ({"trim": "gt", "trim_tier": 3, "performance": "warm"}, "loose"),
    ({"trim": "highline", "trim_tier": 3}, "close"),
    ({"trim": "r-line", "trim_tier": 4}, "loose"),
    ({"trim": None, "trim_tier": None, "performance": None}, "close"),
])
def test_compare_direct(comp_kw, expected):
    result = compare(ident(), ident(**comp_kw))
    assert result.tier == expected, result.reasons
    if expected != "exact":
        assert result.reasons


def test_reject_on_std_tier_gap_three():
    assert compare(ident(trim="s", trim_tier=1), ident(trim="r-line", trim_tier=4)).tier == "reject"


def test_subject_generation_unknown_without_candidates():
    s = ident(generation=None, generation_candidates=(), year=None)
    assert compare(s, ident(generation=None, generation_candidates=(), year=None)).tier == "reject"
    assert compare(s, ident()).tier == "loose"


def test_reasons_list_each_downgrade():
    result = compare(ident(), ident(year=2013, transmission="automatic", engine_cc=None))
    assert result.tier == "close"
    assert len(result.reasons) == 3


@pytest.mark.parametrize("comp_kw,expected", [
    ({"variant": "116d"}, "close"),                         # same 1.6 diesel, different engine variant
    ({"power_ps": 105}, "exact"),                           # within 8%
    ({"power_ps": 120}, "close"),                           # 9-25% apart
    ({"power_ps": 150}, "loose"),                           # more than 25% apart
])
def test_engine_variant_and_power(comp_kw, expected):
    subject = ident(variant="114d", power_ps=100)
    base = {"variant": "114d", "power_ps": 100}
    base.update(comp_kw)
    assert compare(subject, ident(**base)).tier == expected


def test_unknown_reasons_name_the_side():
    assert any("comp" in r and "fuel" in r for r in compare(ident(), ident(fuel=None)).reasons)
    assert any("subject" in r and "fuel" in r for r in compare(ident(fuel=None), ident()).reasons)


def test_same_ambiguous_generation_same_car_is_exact():
    amb = dict(generation=None, generation_candidates=("mk5", "mk6"), year=2009)
    assert compare(ident(**amb), ident(**amb)).tier == "exact"
    assert compare(ident(**amb), ident(**dict(amb, trim="s", trim_tier=1))).tier == "close"


def test_generation_guessed_from_changeover_year_stays_ambiguous():
    # "VW Golf 2008" decodes as mk5 (likeliest) but keeps mk6 as a candidate
    guessed = d("VW Golf 2008")
    assert guessed.generation == "mk5" and guessed.generation_candidates == ("mk5", "mk6")
    assert compare(d("VW Golf 2008"), d("VW Golf Mk6 2008")).tier != "reject"
    assert identity_key(guessed).split("|")[2] == "?"


def test_usable_property():
    assert MatchResult("loose").usable
    assert not MatchResult("reject").usable


# ── identity_key / widen ─────────────────────────────────────────────────────

def test_identity_key():
    assert identity_key(ident()) == "volkswagen|golf|mk6|t2|1.6|diesel|manual"
    assert identity_key(d("2016 VW Golf R 2.0 TSI DSG")) == "volkswagen|golf|mk7|r|2.0|petrol|automatic"
    assert identity_key(d("2011 VW Golf GT 2.0 TDI manual")) == "volkswagen|golf|mk6|w3-gt|2.0|diesel|manual"
    assert identity_key(VehicleIdentity()) == "?|?|?|?|?|?|?"


def test_identity_key_separates_perf_and_std():
    keys = {identity_key(d(t)) for t in ("2016 Golf R manual", "2016 Golf R-Line 2.0 TSI manual",
                                         "2016 Golf GTI manual", "2016 Golf GTD manual", "2016 Golf GT manual")}
    assert len(keys) == 5


def test_widen():
    pairs = [("a", MatchResult("exact")), ("b", MatchResult("close")), ("c", MatchResult("close")),
             ("d", MatchResult("loose")), ("e", MatchResult("reject"))]
    assert widen(pairs, 1) == ["a"]
    assert widen(pairs, 3) == ["a", "b", "c"]
    assert widen(pairs, 4) == ["a", "b", "c", "d"]
    assert widen(pairs, 10) == ["a", "b", "c", "d"]
    assert widen([], 3) == []
