"""
Invariants of the mainstream-European catalogue data (Ford, Vauxhall, Peugeot,
Citroen, DS, Renault, Dacia, Fiat, Abarth, Alfa Romeo, Jeep, Volvo).
"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.services.vehicle_identity.catalogue import all_makes  # noqa: E402
from app.services.vehicle_identity.catalogue.mainstream_eu import MAKES  # noqa: E402
from app.services.vehicle_identity.schema import FUELS, PERFORMANCE_CLASSES  # noqa: E402

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EXPECTED_MAKES = {"ford", "vauxhall", "peugeot", "citroen", "ds", "renault", "dacia", "fiat",
                  "abarth", "alfa-romeo", "jeep", "volvo"}

# Alias strings deliberately shared by two trims of one model: (make, model, alias).
SHARED_ALIASES: set[tuple[str, str, str]] = set()


def _models():
    for make in MAKES:
        for model in make.models:
            yield make, model


def _model(make_slug, model_slug):
    for make, model in _models():
        if make.slug == make_slug and model.slug == model_slug:
            return model
    raise KeyError((make_slug, model_slug))


def _trim(make_slug, model_slug, trim_slug):
    for trim in _model(make_slug, model_slug).trims:
        if trim.slug == trim_slug:
            return trim
    raise KeyError(trim_slug)


def test_expected_makes_present_and_registered():
    assert {m.slug for m in MAKES} == EXPECTED_MAKES
    registered = {m.slug for m in all_makes()}
    assert EXPECTED_MAKES <= registered


def test_slugs_follow_convention_and_are_unique():
    assert len({m.slug for m in MAKES}) == len(MAKES)
    for make in MAKES:
        assert SLUG_RE.match(make.slug), make.slug
        assert make.aliases, make.slug
        model_slugs = [m.slug for m in make.models]
        assert len(model_slugs) == len(set(model_slugs)), (make.slug, model_slugs)
        for model in make.models:
            where = f"{make.slug}/{model.slug}"
            assert SLUG_RE.match(model.slug), where
            assert model.aliases, where
            assert model.generations, where
            gen_slugs = [g.slug for g in model.generations]
            trim_slugs = [t.slug for t in model.trims]
            assert len(gen_slugs) == len(set(gen_slugs)), where
            assert len(trim_slugs) == len(set(trim_slugs)), (where, trim_slugs)
            for slug in gen_slugs + trim_slugs:
                assert SLUG_RE.match(slug), (where, slug)


def test_aliases_are_lowercase_and_non_empty():
    for make, model in _models():
        phrases = list(make.aliases) + list(model.aliases) + list(model.excludes)
        for g in model.generations:
            phrases += list(g.aliases)
        for t in model.trims:
            assert t.aliases, (model.slug, t.slug)
            phrases += list(t.aliases) + list(t.excludes)
        for p in phrases:
            assert p and p == p.strip(), (model.slug, p)
            if not p.startswith("re:"):
                assert p == p.lower(), (model.slug, p)
            else:
                re.compile(p[3:])


def test_generation_years_sane():
    for make, model in _models():
        for g in model.generations:
            start, end = g.years
            assert 1985 <= start <= end <= 2027, (make.slug, model.slug, g.slug, g.years)
            if g.facelift_year is not None:
                assert start <= g.facelift_year <= end, (model.slug, g.slug)


def test_trims_valid():
    for make, model in _models():
        gen_slugs = {g.slug for g in model.generations}
        for t in model.trims:
            where = (make.slug, model.slug, t.slug)
            assert t.performance in PERFORMANCE_CLASSES, where
            assert 1 <= t.tier <= 5, where
            assert set(t.generations) <= gen_slugs, (where, t.generations)
            if t.perf_badge:
                assert t.performance in ("warm", "hot", "super"), where
                assert t.engines, where
                assert t.tier == 5, where


def test_engines_valid():
    for make, model in _models():
        engines = [e for g in model.generations for e in g.engines]
        engines += [e for t in model.trims for e in t.engines]
        for e in engines:
            where = (make.slug, model.slug, e.label)
            assert e.fuel in FUELS, where
            if e.fuel == "electric":
                assert e.cc is None, where
            else:
                assert e.cc and 500 < e.cc < 8000, where
            if e.power_ps is not None:
                assert 40 <= e.power_ps <= 800, where
            if e.years:
                assert e.years[0] <= e.years[1], where


def test_no_alias_shared_between_trims_of_a_model():
    for make, model in _models():
        seen: dict[str, str] = {}
        for t in model.trims:
            for a in t.aliases:
                if a in seen and seen[a] != t.slug:
                    assert (make.slug, model.slug, a) in SHARED_ALIASES, (make.slug, model.slug, a, seen[a], t.slug)
                seen[a] = t.slug


def test_no_alias_shared_between_generations_of_a_model():
    for make, model in _models():
        seen: dict[str, str] = {}
        for g in model.generations:
            for a in g.aliases:
                assert a not in seen or seen[a] == g.slug, (make.slug, model.slug, a, seen.get(a), g.slug)
                seen[a] = g.slug


def test_no_model_alias_shared_within_make():
    for make in MAKES:
        seen: dict[str, str] = {}
        for model in make.models:
            for a in model.aliases:
                assert a not in seen, (make.slug, a, seen.get(a), model.slug)
                seen[a] = model.slug


@pytest.mark.parametrize("make,model,trim", [
    ("ford", "fiesta", "st-line"), ("ford", "focus", "st-line"), ("vauxhall", "corsa", "sri"),
    ("vauxhall", "astra", "gs-line"), ("peugeot", "208", "gt-line"), ("renault", "clio", "rs-line"),
    ("renault", "megane", "gt-line"), ("volvo", "v40", "r-design"), ("volvo", "xc60", "r-design"),
    ("ds", "ds-3", "performance-line"),
])
def test_badge_borrowing_trims_are_std(make, model, trim):
    t = _trim(make, model, trim)
    assert t.perf_badge is False
    assert t.performance == "std"


@pytest.mark.parametrize("make,model,trim,perf", [
    ("ford", "fiesta", "st", "hot"), ("ford", "fiesta", "st200", "hot"), ("ford", "focus", "st", "hot"),
    ("ford", "focus", "rs", "super"), ("ford", "focus", "rs500", "super"), ("ford", "puma", "st", "hot"),
    ("ford", "ranger", "raptor", "hot"), ("vauxhall", "corsa", "vxr", "hot"),
    ("vauxhall", "astra", "vxr", "hot"), ("vauxhall", "astra-gtc", "vxr", "hot"),
    ("vauxhall", "insignia", "vxr", "hot"), ("peugeot", "208", "gti", "hot"),
    ("peugeot", "rcz", "rcz-r", "hot"), ("renault", "clio", "rs-200", "hot"),
    ("renault", "megane", "rs-275-trophy", "hot"), ("fiat", "panda", "100hp", "hot"),
    ("alfa-romeo", "giulia", "quadrifoglio", "super"), ("volvo", "v70", "r", "hot"),
    ("volvo", "s60", "polestar-engineered", "hot"), ("citroen", "saxo", "vts", "hot"),
])
def test_performance_trims(make, model, trim, perf):
    t = _trim(make, model, trim)
    assert t.perf_badge is True
    assert t.performance == perf
    assert t.engines


def test_st_excludes_st_line():
    st = _trim("ford", "fiesta", "st")
    assert "st-line" in st.excludes and "st line" in st.excludes
    assert {"st-2", "st-3", "st180", "st150"} <= set(st.aliases)


def test_volvo_r_excludes_r_design():
    r = _trim("volvo", "v70", "r")
    assert "r-design" in r.excludes and "r design" in r.excludes


def test_sibling_models_excluded():
    assert "c-max" in _model("ford", "focus").excludes
    assert "gtc" in _model("vauxhall", "astra").excludes
    assert "astra van" in _model("vauxhall", "astra").excludes
    assert "stepway" in _model("dacia", "sandero").excludes
    assert "mach-e" in _model("ford", "mustang").excludes
    assert "abarth" in _model("fiat", "500").excludes
    assert "c3 aircross" in _model("citroen", "c3").excludes
    assert "transit custom" in _model("ford", "transit").excludes


def test_fiesta_mk7_5_is_its_own_generation():
    gens = {g.slug: g for g in _model("ford", "fiesta").generations}
    assert gens["mk7-5"].years == (2013, 2017)
    assert "mk7.5" in gens["mk7-5"].aliases
