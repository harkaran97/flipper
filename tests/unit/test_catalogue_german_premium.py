"""
Invariants of the German-premium catalogue data (BMW, Alpina, Mini, Mercedes-Benz, Smart)
plus a handful of decode checks on the hard cases this group exists for (M Sport vs M3,
AMG Line vs C63, Cooper S vs Cooper SD vs JCW, X5 M vs X5 M Sport, 3 Series vs 3 Series GT).
"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.services.vehicle_identity.catalogue import all_makes  # noqa: E402
from app.services.vehicle_identity.catalogue.german_premium import MAKES  # noqa: E402
from app.services.vehicle_identity.normalise import normalise  # noqa: E402
from app.services.vehicle_identity.schema import FUELS, PERFORMANCE_CLASSES  # noqa: E402

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EXPECTED_MAKES = {"bmw", "alpina", "mini", "mercedes-benz", "smart"}

# Alias strings deliberately shared by two trims of one model: (make, model, alias).
# The plain "csl" / "gts" / "black series" phrases are each owned by exactly one trim per
# model, so nothing needs listing today.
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


def _all_engines(model):
    for g in model.generations:
        yield from g.engines
    for t in model.trims:
        yield from t.engines


def test_expected_makes_present_and_registered():
    assert {m.slug for m in MAKES} == EXPECTED_MAKES
    assert EXPECTED_MAKES <= {m.slug for m in all_makes()}


def test_slugs_follow_convention_and_are_unique():
    for make in MAKES:
        assert SLUG_RE.match(make.slug), make.slug
        assert make.aliases, make.slug
        model_slugs = [m.slug for m in make.models]
        assert len(model_slugs) == len(set(model_slugs)), (make.slug, model_slugs)
        for model in make.models:
            where = f"{make.slug}/{model.slug}"
            assert SLUG_RE.match(model.slug), where
            assert model.generations, where
            gen_slugs = [g.slug for g in model.generations]
            trim_slugs = [t.slug for t in model.trims]
            assert len(gen_slugs) == len(set(gen_slugs)), (where, gen_slugs)
            assert len(trim_slugs) == len(set(trim_slugs)), (where, trim_slugs)
            for s in gen_slugs + trim_slugs:
                assert SLUG_RE.match(s), (where, s)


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
            else:
                assert t.tier <= 4, where


def test_engines_valid():
    for make, model in _models():
        for e in _all_engines(model):
            where = (make.slug, model.slug, e.label)
            assert e.fuel in FUELS, where
            if e.fuel == "electric":
                assert e.cc is None, where
            else:
                assert e.cc and 500 <= e.cc <= 7000, where
            if e.power_ps is not None:
                assert 40 <= e.power_ps <= 900, where
            if e.years:
                assert 1985 <= e.years[0] <= e.years[1] <= 2027, where


def test_engine_labels_unique_within_generation():
    for make, model in _models():
        for g in model.generations:
            labels = [e.label for e in g.engines]
            assert len(labels) == len(set(labels)), (model.slug, g.slug, labels)


def test_no_alias_shared_between_trims_of_a_model():
    for make, model in _models():
        owner: dict[str, str] = {}
        for t in model.trims:
            for a in set(t.aliases):
                if a in owner and owner[a] != t.slug:
                    assert (make.slug, model.slug, a) in SHARED_ALIASES, (make.slug, model.slug, a, owner[a], t.slug)
                owner[a] = t.slug


def test_aliases_survive_noise_removal():
    """No catalogue phrase may be eaten by the title noise filter (e.g. 'c 200k' as a mileage)."""
    for make, model in _models():
        phrases = list(model.aliases)
        for t in model.trims:
            phrases += t.aliases
        for g in model.generations:
            phrases += g.aliases
        phrases += [a for e in _all_engines(model) for a in e.aliases]
        for a in phrases:
            if not a.startswith("re:"):
                assert normalise(a) == normalise(a, drop_noise=False), (model.slug, a)


def test_raw_regex_aliases_compile():
    for make, model in _models():
        for t in model.trims:
            for a in t.aliases:
                if a.startswith("re:"):
                    re.compile(a[3:])


def test_badge_borrowing_trims_are_std():
    for make_slug, model_slug, trim_slug in (
            ("bmw", "3-series", "m-sport"), ("bmw", "x5", "m-sport"), ("mercedes-benz", "c-class", "amg-line"),
            ("mercedes-benz", "c-class", "amg-sport"), ("mercedes-benz", "a-class", "amg-line-premium"),
            ("smart", "fortwo", "brabus-line"), ("mini", "hatch", "sport")):
        t = _trim(make_slug, model_slug, trim_slug)
        assert not t.perf_badge and t.performance == "std", (model_slug, trim_slug)


def test_key_performance_classes():
    assert _trim("bmw", "3-series", "m3").performance == "super"
    assert _trim("bmw", "1-series", "m135i").performance == "hot"
    assert _trim("mini", "hatch", "cooper-s").performance == "hot"
    assert _trim("mini", "hatch", "john-cooper-works").performance == "super"
    sd = _trim("mini", "hatch", "cooper-sd")
    assert sd.performance == "std" and not sd.perf_badge
    assert _trim("mercedes-benz", "c-class", "c43-amg").performance == "hot"
    assert _trim("mercedes-benz", "c-class", "c63-amg").performance == "super"
    assert _trim("mercedes-benz", "a-class", "a45-s-amg").perf_badge
    assert set(_trim("bmw", "3-series", "m3").generations) == {"e30", "e36", "e46", "e90", "f30", "g20"}


def test_counts():
    n_models = sum(len(m.models) for m in MAKES)
    n_trims = sum(len(mo.trims) for _, mo in _models())
    assert n_models >= 90
    assert n_trims >= 900


DECODE_CASES = [
    ("BMW 320d M Sport 2012 F30 Auto", "bmw", "3-series", "m-sport", None),
    ("BMW 320DMSPORT E90 2009", "bmw", "3-series", "m-sport", None),
    ("BMW M3 E46 Coupe SMG", "bmw", "3-series", "m3", "m3"),
    ("BMW E46 M3 CSL", "bmw", "3-series", "m3-csl", "m3-csl"),
    ("BMW M3 COMPETITION G80 2022", "bmw", "3-series", "m3-competition", "m3-competition"),
    ("BMW M340i xDrive M Sport", "bmw", "3-series", "m340i", "m340i"),
    ("BMW 320d GT M Sport", "bmw", "3-series-gt", "m-sport", None),
    ("BMW X5 M Sport xDrive30d 2015", "bmw", "x5", "m-sport", None),
    ("BMW X5 M Competition 2021", "bmw", "x5", "x5-m-competition", "x5-m-competition"),
    ("BMW 1M Coupe", "bmw", "1-series", "1m", "1m"),
    ("BMW Alpina B3 Biturbo", "alpina", "b3", "biturbo", None),
    ("MINI COOPER S 1.6 R56 2008", "mini", "hatch", "cooper-s", "cooper-s"),
    ("Mini Cooper SD Countryman", "mini", "countryman", "cooper-sd", None),
    ("Mini One 1.4 Pepper", "mini", "hatch", "one", None),
    ("MINI JOHN COOPER WORKS GP", "mini", "hatch", "gp", "gp"),
    ("Mini Cooper S JCW kit R53", "mini", "hatch", "cooper-s", "cooper-s"),
    ("MERCEDES C220 CDI SPORT W204", "mercedes-benz", "c-class", "sport", None),
    ("Mercedes C220d AMG Line", "mercedes-benz", "c-class", "amg-line", None),
    ("Mercedes-Benz C63 AMG W204", "mercedes-benz", "c-class", "c63-amg", "c63-amg"),
    ("Mercedes C63 S AMG Estate 2016", "mercedes-benz", "c-class", "c63-s-amg", "c63-s-amg"),
    ("Mercedes A45 S AMG", "mercedes-benz", "a-class", "a45-s-amg", "a45-s-amg"),
    ("Mercedes AMG GT S", "mercedes-benz", "amg-gt", "gt-s", "gt-s"),
    ("Mercedes V220 CDI Marco Polo", "mercedes-benz", "marco-polo", None, None),
    ("Smart ForTwo Brabus 2010", "smart", "fortwo", "brabus", "brabus"),
    ("Smart fortwo Passion Brabus Line", "smart", "fortwo", "brabus-line", None),
]


@pytest.mark.parametrize("title,make,model,trim,perf", DECODE_CASES)
def test_decode_hard_cases(title, make, model, trim, perf):
    from app.services.vehicle_identity.decoder import decode
    ident = decode(title)
    assert (ident.make, ident.model, ident.trim, ident.perf_badge) == (make, model, trim, perf)
