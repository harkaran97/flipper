"""
test_catalogue_vag.py

Invariants of the VW Group catalogue data (catalogue/vag.py): slug conventions,
uniqueness, sane years, performance trims carry engines, fuels are valid, trim
generations exist, aliases are not shared between trims of one model, plus spot
checks of the coverage the decoder relies on (Golf generations / perf trims,
Audi S/RS, Cupra as its own make, Porsche 911 generations).

Run from the repo root:
    python3 -m pytest tests/unit/test_catalogue_vag.py -q
"""
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.services.vehicle_identity.catalogue import all_makes, vag
from app.services.vehicle_identity.schema import FUELS, PERFORMANCE_CLASSES

SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
BODY_TYPES = {"hatchback", "estate", "saloon", "coupe", "convertible", "suv", "mpv", "van", "pickup"}
SEGMENTS = {"city", "supermini", "small-family", "family", "exec", "luxury", "suv", "sports", "mpv", "van"}

# Aliases deliberately shared by two trims of one model: none at present.
ALLOWED_SHARED_ALIASES: dict[tuple[str, str], set[str]] = {}


def _models():
    for make in vag.MAKES:
        for model in make.models:
            yield make, model


def _model(make_slug, model_slug):
    make = next(m for m in vag.MAKES if m.slug == make_slug)
    return next(m for m in make.models if m.slug == model_slug)


def _trim(model, slug):
    return next(t for t in model.trims if t.slug == slug)


def test_registry_includes_vag_makes():
    slugs = {m.slug for m in all_makes()}
    assert {"volkswagen", "audi", "seat", "cupra", "skoda", "porsche"} <= slugs


def test_slugs_follow_convention_and_are_unique():
    assert len({m.slug for m in vag.MAKES}) == len(vag.MAKES)
    for make in vag.MAKES:
        assert SLUG_RE.match(make.slug), make.slug
        model_slugs = [m.slug for m in make.models]
        assert len(model_slugs) == len(set(model_slugs)), make.slug
        for model in make.models:
            assert SLUG_RE.match(model.slug), model.slug
            gen_slugs = [g.slug for g in model.generations]
            trim_slugs = [t.slug for t in model.trims]
            assert len(gen_slugs) == len(set(gen_slugs)), (model.slug, gen_slugs)
            assert len(trim_slugs) == len(set(trim_slugs)), (model.slug, trim_slugs)
            for s in gen_slugs + trim_slugs:
                assert SLUG_RE.match(s), (model.slug, s)


def test_every_model_has_a_generation_and_sane_years():
    for make, model in _models():
        assert model.generations, (make.slug, model.slug)
        for g in model.generations:
            start, end = g.years
            assert 1985 <= start <= end <= 2027, (model.slug, g.slug, g.years)
            if g.facelift_year is not None:
                assert start <= g.facelift_year <= end, (model.slug, g.slug)


def test_model_body_and_segment_values():
    for make, model in _models():
        assert model.body_types and set(model.body_types) <= BODY_TYPES, (model.slug, model.body_types)
        assert model.segment in SEGMENTS, (model.slug, model.segment)


def test_trim_fields_valid():
    for make, model in _models():
        gen_slugs = {g.slug for g in model.generations}
        for t in model.trims:
            assert t.performance in PERFORMANCE_CLASSES, (model.slug, t.slug)
            assert 1 <= t.tier <= 5, (model.slug, t.slug)
            assert t.aliases, (model.slug, t.slug)
            for g in t.generations:
                assert g in gen_slugs, (model.slug, t.slug, g)
            if t.years:
                assert 1985 <= t.years[0] <= t.years[1] <= 2027, (model.slug, t.slug)
            if t.perf_badge:
                assert t.performance in ("hot", "super", "warm"), (model.slug, t.slug)
                assert t.engines, (model.slug, t.slug)
                assert t.tier == 5, (model.slug, t.slug)


def test_engines_valid():
    for make, model in _models():
        engines = [e for g in model.generations for e in g.engines]
        engines += [e for t in model.trims for e in t.engines]
        for e in engines:
            assert e.fuel in FUELS, (model.slug, e.label)
            if e.fuel == "electric":
                assert e.cc is None, (model.slug, e.label)
            else:
                assert e.cc and 600 <= e.cc <= 7000, (model.slug, e.label)
            if e.power_ps is not None:
                assert 40 <= e.power_ps <= 1100, (model.slug, e.label)
            if e.years:
                assert 1985 <= e.years[0] <= e.years[1] <= 2027, (model.slug, e.label)


def test_aliases_lowercase_and_regexes_compile():
    for make in vag.MAKES:
        for a in make.aliases:
            assert a == a.lower()
        for model in make.models:
            phrases = list(model.aliases) + list(model.excludes)
            for g in model.generations:
                phrases += list(g.aliases)
            for t in model.trims:
                phrases += list(t.aliases) + list(t.excludes)
            for p in phrases:
                if p.startswith("re:"):
                    re.compile(p[3:])
                else:
                    assert p == p.lower() and p == p.strip() and p, (model.slug, p)


def test_no_alias_shared_between_trims_of_a_model():
    for make, model in _models():
        seen: dict[str, str] = {}
        allowed = ALLOWED_SHARED_ALIASES.get((make.slug, model.slug), set())
        for t in model.trims:
            for a in t.aliases:
                if a in seen and seen[a] != t.slug:
                    assert a in allowed, f"{make.slug}/{model.slug}: {a!r} in {seen[a]} and {t.slug}"
                seen.setdefault(a, t.slug)


def test_no_generation_alias_shared_within_model():
    for make, model in _models():
        seen: dict[str, str] = {}
        for g in model.generations:
            for a in g.aliases:
                assert a not in seen or seen[a] == g.slug, f"{model.slug}: {a!r} in {seen.get(a)} and {g.slug}"
                seen[a] = g.slug


def test_golf_generations_and_trims():
    golf = _model("volkswagen", "golf")
    gens = {g.slug: g for g in golf.generations}
    for slug in ("mk3", "mk4", "mk5", "mk6", "mk7", "mk7-5", "mk8", "mk8-5"):
        assert slug in gens
    assert gens["mk7-5"].years == (2017, 2020)
    assert gens["mk8"].years[0] == 2020 and gens["mk8-5"].years[0] == 2024
    expected = {
        "s", "e", "se", "match", "match-edition", "gt", "gt-edge", "bluemotion", "life", "style", "active",
        "black-edition", "r-line", "gti", "gti-performance", "gti-clubsport", "gti-clubsport-s", "gti-tcr",
        "gti-edition-30", "gti-edition-35", "gti-edition-40", "gti-pirelli", "gtd", "gte", "r32", "r",
        "r-20-years", "r-performance", "e-golf",
    }
    assert expected <= {t.slug for t in golf.trims}
    assert "convertible" in golf.body_types
    assert {"golf plus", "golf sv"} <= set(golf.excludes)
    vw_models = {m.slug for m in vag.VOLKSWAGEN.models}
    assert {"golf-plus", "golf-sv", "polo", "scirocco", "passat", "tiguan", "t-roc", "up", "transporter",
            "caddy", "crafter", "amarok", "california"} <= vw_models


def test_golf_performance_classes():
    golf = _model("volkswagen", "golf")
    gt, gtd, gti, r, rline = (_trim(golf, s) for s in ("gt", "gtd", "gti", "r", "r-line"))
    assert not gt.perf_badge and gt.performance == "warm" and gt.tier == 3
    assert gtd.perf_badge and gtd.performance == "warm"
    assert gti.perf_badge and gti.performance == "hot"
    assert r.perf_badge and r.performance == "super"
    assert not rline.perf_badge and rline.performance == "std" and rline.tier == 4
    assert "r-line" in r.excludes and "r32" in r.excludes
    for slug in ("gti-clubsport", "gti-edition-30", "gti-tcr", "r32", "r-20-years"):
        assert _trim(golf, slug).perf_badge


def test_transporter_generations():
    t = _model("volkswagen", "transporter")
    assert [g.slug for g in t.generations] == ["t4", "t5", "t5-1", "t6", "t6-1", "t7"]
    assert t.segment == "van"


def test_audi_s_and_rs():
    perf = {
        "a1": {"s1"}, "a3": {"s3", "rs3"}, "a4": {"s4", "rs4"}, "a5": {"s5", "rs5"}, "a6": {"s6", "rs6"},
        "a7": {"s7", "rs7"}, "a8": {"s8"}, "q3": {"rsq3"}, "q5": {"sq5"}, "q7": {"sq7"}, "q8": {"sq8", "rsq8"},
        "tt": {"tts", "tt-rs"},
    }
    for model_slug, slugs in perf.items():
        model = _model("audi", model_slug)
        for s in slugs:
            t = _trim(model, s)
            assert t.perf_badge, (model_slug, s)
        s_line = _trim(model, "s-line") if any(t.slug == "s-line" for t in model.trims) else None
        if s_line:
            assert not s_line.perf_badge and s_line.tier == 4
    assert _trim(_model("audi", "a3"), "rs3").performance == "super"
    assert _trim(_model("audi", "a3"), "s3").performance == "hot"
    assert {"r8", "tt", "e-tron-gt", "q4-e-tron"} <= {m.slug for m in vag.AUDI.models}


def test_seat_cupra_split():
    leon = _model("seat", "leon")
    cupra = _trim(leon, "cupra")
    assert cupra.perf_badge and set(cupra.generations) <= {"1m", "1p", "5f"}
    assert _trim(leon, "cupra-r").perf_badge
    assert not _trim(leon, "fr").perf_badge
    for s in ("se", "se-technology", "xcellence", "fr"):
        _trim(leon, s)
    assert {m.slug for m in vag.CUPRA.models} >= {"formentor", "born", "leon", "ateca"}
    assert all(g.years[0] >= 2018 for m in vag.CUPRA.models for g in m.generations)


def test_skoda_trims():
    octavia = _model("skoda", "octavia")
    assert _trim(octavia, "vrs").perf_badge
    for s in ("se-l", "laurin-klement", "sportline"):
        assert not _trim(octavia, s).perf_badge
    assert not _trim(_model("skoda", "fabia"), "monte-carlo").perf_badge
    assert _trim(_model("skoda", "fabia"), "vrs").perf_badge
    assert {"kodiaq", "karoq", "superb"} <= {m.slug for m in vag.SKODA.models}


def test_porsche_coverage():
    p911 = _model("porsche", "911")
    assert {"996", "997", "991", "992"} <= {g.slug for g in p911.generations}
    for s in ("carrera", "carrera-s", "carrera-4s", "gts", "turbo", "turbo-s", "gt3", "gt3-rs", "gt2-rs"):
        assert _trim(p911, s).perf_badge, s
    assert {"986", "987", "981", "718"} <= {g.slug for g in _model("porsche", "boxster").generations}
    cayman = _model("porsche", "cayman")
    for s in ("s", "gts", "gt4"):
        assert _trim(cayman, s).perf_badge
    assert _trim(_model("porsche", "boxster"), "spyder").perf_badge
    assert {"cayenne", "macan", "panamera", "taycan"} <= {m.slug for m in vag.PORSCHE.models}


@pytest.mark.parametrize("make_slug,alias", [("volkswagen", "vw"), ("skoda", "škoda"), ("cupra", "cupra")])
def test_make_aliases(make_slug, alias):
    make = next(m for m in vag.MAKES if m.slug == make_slug)
    assert alias in make.aliases
