"""
test_catalogue_invariants.py

Generic invariants every vehicle catalogue must satisfy, checked on the fixture catalogue
and on the real one (catalogue.all_makes()): slug formats and uniqueness, make aliases
that would make make-detection ambiguous, performance trims with engines, sane years,
valid enum values, trim → generation references, aliases that survive normalisation,
and round trips through the decoder ("<make> <model>" decodes to that model;
"<make> <model> <perf trim alias>" decodes to that trim).

Run from the repo root:
    python3 -m pytest tests/unit/test_catalogue_invariants.py -q
"""
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from app.services.vehicle_identity.decoder import decode  # noqa: E402
from app.services.vehicle_identity.normalise import normalise  # noqa: E402
from app.services.vehicle_identity.schema import FUELS, PERFORMANCE_CLASSES  # noqa: E402
from tests.unit.fixtures_catalogue import FIXTURE_MAKES  # noqa: E402

_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_YEAR_MIN, _YEAR_MAX = 1945, 2027


def _real_makes():
    from app.services.vehicle_identity.catalogue import all_makes
    return all_makes()


@pytest.fixture(params=["fixture", "real"])
def makes(request):
    if request.param == "fixture":
        return FIXTURE_MAKES
    try:
        real = _real_makes()
    except Exception as exc:  # a catalogue module that does not import is itself a failure
        pytest.fail(f"real catalogue does not import: {exc!r}")
    if not real:
        pytest.skip("real catalogue is empty")
    return real


def _plain_aliases(aliases):
    return [a for a in aliases if not a.startswith("re:")]


def _walk(makes):
    for make in makes:
        for model in make.models:
            yield make, model


def test_slugs_well_formed_and_unique(makes):
    problems = []
    seen_makes = set()
    for make in makes:
        if not _SLUG_RE.match(make.slug):
            problems.append(f"make slug {make.slug!r}")
        if make.slug in seen_makes:
            problems.append(f"make {make.slug} twice")
        seen_makes.add(make.slug)
        models = set()
        for model in make.models:
            if not _SLUG_RE.match(model.slug):
                problems.append(f"{make.slug}: model slug {model.slug!r}")
            if model.slug in models:
                problems.append(f"{make.slug}: model {model.slug} twice")
            models.add(model.slug)
            gens = set()
            for g in model.generations:
                if not _SLUG_RE.match(g.slug):
                    problems.append(f"{make.slug}/{model.slug}: generation slug {g.slug!r}")
                if g.slug in gens:
                    problems.append(f"{make.slug}/{model.slug}: generation {g.slug} twice")
                gens.add(g.slug)
            for t in model.trims:
                if not _SLUG_RE.match(t.slug):
                    problems.append(f"{make.slug}/{model.slug}: trim slug {t.slug!r}")
    assert not problems, "\n".join(problems)


def test_make_aliases_unambiguous(makes):
    owners: dict[str, set[str]] = {}
    for make in makes:
        for a in (*_plain_aliases(make.aliases), make.name, make.slug.replace("-", " ")):
            owners.setdefault(normalise(a, drop_noise=False), set()).add(make.slug)
    clashes = {a: sorted(o) for a, o in owners.items() if len(o) > 1}
    assert not clashes, clashes


def test_model_aliases_unambiguous_within_make(makes):
    problems = []
    for make in makes:
        owners: dict[str, set[str]] = {}
        for model in make.models:
            for a in (*_plain_aliases(model.aliases), model.name):
                owners.setdefault(normalise(a, drop_noise=False), set()).add(model.slug)
        problems += [f"{make.slug}: {a!r} → {sorted(o)}" for a, o in owners.items() if len(o) > 1]
    assert not problems, "\n".join(problems)


def test_performance_trims_have_engines(makes):
    missing = [f"{make.slug}/{model.slug}/{t.slug}" for make, model in _walk(makes)
               for t in model.trims if t.perf_badge and not t.engines]
    assert not missing, missing


def test_performance_badges_are_not_std(makes):
    bad = [f"{make.slug}/{model.slug}/{t.slug}" for make, model in _walk(makes)
           for t in model.trims if t.perf_badge and t.performance == "std"]
    assert not bad, bad


def test_enums_and_tiers(makes):
    problems = []
    for make, model in _walk(makes):
        for t in model.trims:
            if t.performance not in PERFORMANCE_CLASSES:
                problems.append(f"{make.slug}/{model.slug}/{t.slug}: performance {t.performance!r}")
            if not 1 <= t.tier <= 5:
                problems.append(f"{make.slug}/{model.slug}/{t.slug}: tier {t.tier}")
            for e in t.engines:
                if e.fuel not in FUELS:
                    problems.append(f"{make.slug}/{model.slug}/{t.slug}: fuel {e.fuel!r}")
        for g in model.generations:
            for e in g.engines:
                if e.fuel not in FUELS:
                    problems.append(f"{make.slug}/{model.slug}/{g.slug}: fuel {e.fuel!r}")
    assert not problems, "\n".join(problems)


def _bad_years(years):
    return years is not None and not (_YEAR_MIN <= years[0] <= years[1] <= _YEAR_MAX)


def test_years_sane(makes):
    problems = []
    for make, model in _walk(makes):
        if not model.generations:
            problems.append(f"{make.slug}/{model.slug}: no generations")
        for g in model.generations:
            if _bad_years(g.years):
                problems.append(f"{make.slug}/{model.slug}/{g.slug}: years {g.years}")
            if g.facelift_year and not g.years[0] <= g.facelift_year <= g.years[1]:
                problems.append(f"{make.slug}/{model.slug}/{g.slug}: facelift {g.facelift_year}")
            for e in g.engines:
                if _bad_years(e.years):
                    problems.append(f"{make.slug}/{model.slug}/{g.slug}/{e.label}: years {e.years}")
        for t in model.trims:
            if _bad_years(t.years):
                problems.append(f"{make.slug}/{model.slug}/{t.slug}: years {t.years}")
            for e in t.engines:
                if _bad_years(e.years):
                    problems.append(f"{make.slug}/{model.slug}/{t.slug}/{e.label}: years {e.years}")
    assert not problems, "\n".join(problems)


def test_trim_generations_exist(makes):
    problems = []
    for make, model in _walk(makes):
        gens = {g.slug for g in model.generations}
        for t in model.trims:
            for g in t.generations:
                if g not in gens:
                    problems.append(f"{make.slug}/{model.slug}/{t.slug}: unknown generation {g!r}")
    assert not problems, "\n".join(problems)


def test_aliases_survive_normalisation(makes):
    """An alias that normalises to nothing, or that noise removal changes, can never match."""
    problems = []

    def check(where, aliases):
        for a in aliases:
            if a.startswith("re:"):
                try:
                    re.compile(a[3:])
                except re.error as exc:
                    problems.append(f"{where}: bad regex {a!r} ({exc})")
                continue
            n = normalise(a, drop_noise=False)
            if not n:
                problems.append(f"{where}: alias {a!r} normalises to nothing")
            elif normalise(a) != n:
                problems.append(f"{where}: alias {a!r} contains a noise word ({normalise(a)!r})")

    for make in makes:
        check(make.slug, make.aliases)
        for model in make.models:
            where = f"{make.slug}/{model.slug}"
            check(where, (*model.aliases, model.name))
            for g in model.generations:
                check(f"{where}/{g.slug}", g.aliases)
            for t in model.trims:
                check(f"{where}/{t.slug}", (*t.aliases, t.name))
                for e in t.engines:
                    check(f"{where}/{t.slug}/{e.label}", e.aliases)
    assert not problems, "\n".join(problems)


def test_make_model_round_trip(makes):
    """'<make name> <model name>' decodes to that make and model."""
    problems = []
    for make, model in _walk(makes):
        title = f"{make.name} {model.name}"
        ident = decode(title, catalogue=makes)
        if (ident.make, ident.model) != (make.slug, model.slug):
            problems.append(f"{title!r} → {ident.make}/{ident.model}")
    assert not problems, "\n".join(problems)


def test_performance_trim_round_trip(makes):
    """'<year> <make> <model> <perf trim name>' decodes to that trim (or one with the same slug)."""
    problems = []
    for make, model in _walk(makes):
        gens = {g.slug: g for g in model.generations}
        for t in model.trims:
            if not t.perf_badge or normalise(t.name) == normalise(model.name):
                continue
            if t.years:
                year = t.years[0]
            elif t.generations and t.generations[0] in gens:
                year = gens[t.generations[0]].years[0]
            else:
                year = None
            label = next((a for a in t.aliases if not a.startswith("re:")), t.name)
            title = " ".join(str(p) for p in (year, make.name, model.name, label) if p)
            ident = decode(title, catalogue=makes)
            if ident.perf_badge != t.slug:
                problems.append(f"{title!r} → trim {ident.trim} badge {ident.perf_badge}")
    assert not problems, "\n".join(problems)
