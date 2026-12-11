"""
test_catalogue_rest.py

Invariants of the "rest" catalogue group (catalogue/rest.py): Hyundai, Kia, Genesis,
MG, Rover, Land Rover, Jaguar, Tesla, Polestar, Chevrolet, Saab, SsangYong, Lotus,
Alpine, Daihatsu, Proton, Dodge, Chrysler, Cadillac, the supercar/luxury makes, the
recent Chinese brands and Isuzu / Iveco / LDV.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.services.vehicle_identity.catalogue import all_makes  # noqa: E402
from app.services.vehicle_identity.catalogue.rest import MAKES  # noqa: E402
from app.services.vehicle_identity.normalise import normalise  # noqa: E402
from app.services.vehicle_identity.schema import FUELS, PERFORMANCE_CLASSES  # noqa: E402

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EXPECTED_MAKES = {
    "hyundai", "kia", "genesis", "mg", "rover", "land-rover", "jaguar", "tesla", "polestar", "chevrolet", "saab",
    "ssangyong", "lotus", "alpine", "daihatsu", "proton", "dodge", "chrysler", "cadillac", "lamborghini",
    "ferrari", "maserati", "bentley", "rolls-royce", "aston-martin", "mclaren", "levc", "byd", "omoda", "jaecoo",
    "leapmotor", "ora", "xpeng", "isuzu", "iveco", "ldv",
}

# Alias strings deliberately shared by two trims of one model: (make, model, alias).
# None so far — shared Kia numbered-trim aliases are generated per trim number.
SHARED_ALIASES: set[tuple[str, str, str]] = set()

# Model phrases of one make that may overlap word-wise (the overlap never occurs in a real
# title): (make, phrase ending, phrase starting).
MODEL_OVERLAPS_OK = {("rover", "city rover"), ("jaguar", "xj s")}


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
    assert EXPECTED_MAKES <= {m.slug for m in all_makes()}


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
            assert model.aliases and model.generations and model.segment, where
            gen_slugs = [g.slug for g in model.generations]
            trim_slugs = [t.slug for t in model.trims]
            assert len(gen_slugs) == len(set(gen_slugs)), where
            assert len(trim_slugs) == len(set(trim_slugs)), (where, trim_slugs)
            for slug in gen_slugs + trim_slugs:
                assert SLUG_RE.match(slug), (where, slug)


def test_aliases_are_lowercase_non_empty_and_regexes_compile():
    for make, model in _models():
        phrases = list(make.aliases) + list(model.aliases) + list(model.excludes)
        for g in model.generations:
            phrases += list(g.aliases)
        for t in model.trims:
            assert t.aliases, (model.slug, t.slug)
            phrases += list(t.aliases) + list(t.excludes)
        for p in phrases:
            assert p and p == p.strip(), (model.slug, p)
            if p.startswith("re:"):
                re.compile(p[3:])
            else:
                assert p == p.lower(), (model.slug, p)


def test_no_alias_shared_by_two_trims_of_a_model():
    for make, model in _models():
        seen: dict[str, str] = {}
        for t in model.trims:
            for alias in t.aliases:
                other = seen.get(alias)
                if other and other != t.slug:
                    assert (make.slug, model.slug, alias) in SHARED_ALIASES, (model.slug, alias, other, t.slug)
                seen[alias] = t.slug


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
                assert e.cc and 500 < e.cc < 9000, where
            if e.years:
                assert 1985 <= e.years[0] <= e.years[1] <= 2027, where


def test_range_rover_family_members_exclude_each_other():
    rr = _model("land-rover", "range-rover")
    for phrase in ("range rover sport", "evoque", "velar"):
        assert phrase in rr.excludes
    sport = _model("land-rover", "range-rover-sport")
    assert "evoque" in sport.excludes and "velar" in sport.excludes
    assert _trim("land-rover", "range-rover-sport", "svr").performance == "super"
    assert not _trim("land-rover", "range-rover", "autobiography").perf_badge
    assert "discovery sport" in _model("land-rover", "discovery").excludes


def test_badge_borrowing_trims_are_not_performance():
    for make, model, slug in (("hyundai", "i30", "n-line"), ("kia", "ceed", "gt-line"), ("kia", "stinger", "gt-line"),
                              ("jaguar", "xf", "r-sport"), ("land-rover", "range-rover-velar", "r-dynamic")):
        t = _trim(make, model, slug)
        assert not t.perf_badge and t.performance == "std", (model, slug)


def test_performance_derivatives_are_distinct_badges():
    for make, model, slug, perf in (("hyundai", "i30", "n", "hot"), ("hyundai", "i30", "n-performance", "hot"),
                                    ("hyundai", "i30", "fastback-n", "hot"), ("hyundai", "i20", "n", "hot"),
                                    ("hyundai", "ioniq-5", "n", "super"), ("kia", "ceed", "gt", "hot"),
                                    ("kia", "stinger", "gt-s", "hot"), ("kia", "ev6", "gt", "super"),
                                    ("mg", "mg4", "xpower", "hot"), ("mg", "zt", "260", "hot"),
                                    ("jaguar", "xf", "xfr", "super"), ("jaguar", "f-type", "svr", "super"),
                                    ("tesla", "model-3", "performance", "hot"), ("tesla", "model-s", "plaid", "super"),
                                    ("saab", "9-3", "viggen", "hot"), ("saab", "9-3", "aero", "hot")):
        t = _trim(make, model, slug)
        assert t.perf_badge and t.performance == perf, (model, slug)
    n = _trim("hyundai", "i30", "n")
    assert "n line" in n.excludes and "n performance" in n.excludes
    assert "gt-line" in _trim("kia", "ceed", "gt").excludes


def test_kia_numbered_trim_regexes():
    two = _trim("kia", "sportage", "grade-2")
    regexes = [re.compile(a[3:]) for a in two.aliases if a.startswith("re:")]

    def hit(text):
        return any(r.search(text) for r in regexes)

    assert hit("kia sportage 2 crdi")
    assert hit("kia sportage 1.7 crdi 2 5dr")
    assert not hit("kia sportage 2.0 crdi kx-2")
    assert not hit("kia sportage 1.6 gdi 3 5dr")
    for trim in _model("kia", "picanto").trims:
        for phrase in (trim.name, trim.slug):
            assert not normalise(phrase).isdigit(), phrase


def _phrases(aliases, name, slug):
    """The phrases the decoder builds for an entry (aliases + name + slug, normalised)."""
    out = set()
    for a in (*aliases, name, slug.replace("-", " ")):
        if a and not a.startswith("re:"):
            out.add(normalise(a, drop_noise=False))
    return out


def _overlaps(items):
    """(p, q) pairs where the end of phrase p is the start of a longer phrase q: the decoder
    scans phrases left to right without overlap, so p would swallow the start of q."""
    for p, owner_p in items:
        pw = p.split()
        for q, owner_q in items:
            qw = q.split()
            if owner_p != owner_q and any(pw[-k:] == qw[:k] and len(qw) > k for k in range(1, len(pw))):
                yield p, q


def test_model_prefixed_trim_aliases_never_swallow_another_trim():
    """'ev6 gt' would eat the 'gt' of 'ev6 gt line' — a trim alias that starts with the
    model's own name must not overlap the start of another trim's phrase."""
    for make, model in _models():
        model_words = {normalise(a, drop_noise=False) for a in (*model.aliases, model.name)}
        items = [(p, t.slug) for t in model.trims for p in _phrases(t.aliases, t.name, t.slug)]
        for p, q in _overlaps(items):
            assert not any(p.startswith(m + " ") for m in model_words), (model.slug, p, q)


def test_model_phrases_do_not_swallow_each_other():
    for make in MAKES:
        items = [(p, m.slug) for m in make.models for p in _phrases(m.aliases, m.name, m.slug)]
        for p, q in _overlaps(items):
            assert (make.slug, p) in MODEL_OVERLAPS_OK, (make.slug, p, q)


def test_ceed_excludes_proceed_and_xceed():
    ceed = _model("kia", "ceed")
    assert {"proceed", "xceed"} <= set(ceed.excludes)
    assert "ioniq 5" in _model("hyundai", "ioniq").excludes
