"""
test_catalogue_japan.py

Invariants of the Japanese-makes catalogue data (catalogue/japan.py): slug conventions,
uniqueness, sane years, performance trims carry engines, fuels are valid, trim
generations exist, aliases are not shared between trims of one model, plus spot checks
of the coverage the decoder relies on (Civic Type R per generation, GR Yaris vs GR
Sport, Lancer Evolutions and FQ specials, Impreza WRX / STI, Skyline GT-R vs R35 GT-R).

Run from the repo root:
    python3 -m pytest tests/unit/test_catalogue_japan.py -q
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.services.vehicle_identity.catalogue import all_makes, japan  # noqa: E402
from app.services.vehicle_identity.schema import FUELS, PERFORMANCE_CLASSES  # noqa: E402

SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
BODY_TYPES = {"hatchback", "estate", "saloon", "coupe", "convertible", "suv", "mpv", "van", "pickup"}
SEGMENTS = {"city", "supermini", "small-family", "family", "exec", "luxury", "suv", "sports", "mpv", "van"}
JAPAN_MAKES = {"toyota", "lexus", "honda", "nissan", "infiniti", "mazda", "mitsubishi", "subaru", "suzuki"}

# Aliases deliberately shared by two trims of one model: none at present.
# Generic aliases deliberately shared by several trims; the decoder settles them by year
# (a bare "1999 Lancer Evo" is the Evo VI).
ALLOWED_SHARED_ALIASES: dict[tuple[str, str], set[str]] = {
    ("mitsubishi", "lancer"): {"evo", "evolution", "lancer evo", "lancer evolution", "lancer-evo", "lancerevo",
                               "lancer-evolution", "lancerevolution"},
}


def _models():
    for make in japan.MAKES:
        for model in make.models:
            yield make, model


def _model(make_slug, model_slug):
    make = next(m for m in japan.MAKES if m.slug == make_slug)
    return next(m for m in make.models if m.slug == model_slug)


def _trim(model, slug):
    return next(t for t in model.trims if t.slug == slug)


def test_registry_includes_japan_makes():
    slugs = {m.slug for m in all_makes()}
    assert JAPAN_MAKES <= slugs
    assert {m.slug for m in japan.MAKES} == JAPAN_MAKES


def test_slugs_follow_convention_and_are_unique():
    for make in japan.MAKES:
        assert SLUG_RE.match(make.slug), make.slug
        model_slugs = [m.slug for m in make.models]
        assert len(model_slugs) == len(set(model_slugs)), make.slug
        for model in make.models:
            assert SLUG_RE.match(model.slug), model.slug
            gen_slugs = [g.slug for g in model.generations]
            trim_slugs = [t.slug for t in model.trims]
            assert len(gen_slugs) == len(set(gen_slugs)), (model.slug, gen_slugs)
            assert len(trim_slugs) == len(set(trim_slugs)), (model.slug, sorted(trim_slugs))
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
        assert model.aliases, model.slug


def test_trim_fields_are_valid():
    for make, model in _models():
        gen_slugs = {g.slug for g in model.generations}
        for t in model.trims:
            assert t.performance in PERFORMANCE_CLASSES, (model.slug, t.slug)
            assert 1 <= t.tier <= 5, (model.slug, t.slug)
            assert t.aliases, (model.slug, t.slug)
            assert set(t.generations) <= gen_slugs, (model.slug, t.slug, t.generations)
            if t.perf_badge:
                assert t.performance in ("warm", "hot", "super"), (model.slug, t.slug)
                assert t.engines, (model.slug, t.slug)
                assert t.tier == 5, (model.slug, t.slug)


def test_engines_are_valid():
    for make, model in _models():
        engines = [e for g in model.generations for e in g.engines] + [e for t in model.trims for e in t.engines]
        for e in engines:
            assert e.fuel in FUELS, (model.slug, e.label)
            if e.fuel == "electric":
                assert e.cc is None, (model.slug, e.label)
            else:
                assert e.cc and 500 <= e.cc <= 7000, (model.slug, e.label)
            if e.years:
                assert 1985 <= e.years[0] <= e.years[1] <= 2027, (model.slug, e.label)


def test_aliases_are_lowercase():
    for make, model in _models():
        phrases = list(make.aliases) + list(model.aliases) + list(model.excludes)
        phrases += [a for g in model.generations for a in g.aliases]
        phrases += [a for t in model.trims for a in t.aliases + t.excludes]
        for p in phrases:
            assert p == p.lower() or p.startswith("re:"), (model.slug, p)


def test_no_alias_shared_between_trims_of_a_model():
    for make, model in _models():
        seen: dict[str, str] = {}
        for t in model.trims:
            for a in t.aliases:
                if a in seen and seen[a] != t.slug:
                    allowed = ALLOWED_SHARED_ALIASES.get((make.slug, model.slug), set())
                    assert a in allowed, (model.slug, a, seen[a], t.slug)
                seen.setdefault(a, t.slug)


def test_no_model_alias_shared_within_make():
    for make in japan.MAKES:
        seen: dict[str, str] = {}
        for model in make.models:
            for a in model.aliases:
                assert seen.get(a, model.slug) == model.slug, (make.slug, a, seen.get(a), model.slug)
                seen[a] = model.slug


def test_civic_type_r_covers_every_generation():
    civic = _model("honda", "civic")
    ctr = _trim(civic, "type-r")
    assert ctr.perf_badge and ctr.performance == "hot"
    assert {"mk7", "mk8", "mk9", "mk10", "mk11"} <= set(ctr.generations)
    for code in ("ep3", "fn2", "fk2", "fk8", "fl5"):
        assert code in ctr.aliases
    assert _trim(civic, "type-r-gt").perf_badge
    type_s = _trim(civic, "type-s")
    assert not type_s.perf_badge and type_s.performance == "std"


def test_gr_yaris_is_distinct_from_gr_sport():
    yaris = _model("toyota", "yaris")
    gr = _trim(yaris, "gr-yaris")
    assert gr.perf_badge and gr.performance == "super" and gr.generations == ("xp210",)
    assert not _trim(yaris, "gr-sport").perf_badge
    corolla = _model("toyota", "corolla")
    assert _trim(corolla, "gr-corolla").perf_badge
    assert not _trim(corolla, "gr-sport").perf_badge


def test_lancer_evolutions_and_fq_specials():
    lancer = _model("mitsubishi", "lancer")
    for slug in ("evo-iv", "evo-v", "evo-vi", "evo-vi-tme", "evo-vii", "evo-viii", "evo-viii-mr", "evo-ix",
                 "evo-ix-mr", "evo-x", "fq-300", "fq-330", "fq-360", "fq-400", "ralliart"):
        assert _trim(lancer, slug).perf_badge, slug
    assert "fq" in _trim(lancer, "evo-viii").excludes


def test_impreza_wrx_sti_and_generations():
    imp = _model("subaru", "impreza")
    assert {"classic", "bugeye", "blobeye", "hawkeye"} <= {g.slug for g in imp.generations}
    wrx, sti = _trim(imp, "wrx"), _trim(imp, "wrx-sti")
    assert wrx.perf_badge and wrx.performance == "hot"
    assert sti.perf_badge and sti.performance == "super"
    assert "sti" in wrx.excludes
    for slug in ("p1", "22b"):
        assert _trim(imp, slug).perf_badge


def test_skyline_gtr_is_not_the_r35():
    gtr = _model("nissan", "gt-r")
    assert "skyline" in gtr.excludes and "r34" in gtr.excludes
    sky = _model("nissan", "skyline")
    assert {"r32", "r33", "r34"} <= {g.slug for g in sky.generations}
    assert _trim(sky, "gt-r").perf_badge
    assert not _trim(sky, "gts-t").perf_badge


def test_badge_borrowing_trims_are_std():
    checks = [("lexus", "is", "f-sport"), ("nissan", "qashqai", "n-connecta"), ("toyota", "c-hr", "gr-sport")]
    for make, model, trim in checks:
        t = _trim(_model(make, model), trim)
        assert not t.perf_badge and t.performance == "std", (model, trim)
    assert _trim(_model("lexus", "is"), "is-f").perf_badge
    assert _trim(_model("suzuki", "swift"), "sport").perf_badge
    assert _trim(_model("mazda", "mazda3"), "mps").perf_badge


def test_sibling_model_excludes():
    assert "yaris cross" in _model("toyota", "yaris").excludes
    assert "aygo x" in _model("toyota", "aygo").excludes
    assert "qashqai+2" in _model("nissan", "qashqai").excludes
    assert "grand vitara" in _model("suzuki", "vitara").excludes
    assert "proace city" in _model("toyota", "proace").excludes
