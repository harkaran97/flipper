"""
matching.py

Decides whether a comparable car is apples-to-apples with the subject car, given both
VehicleIdentity values from decoder.decode.

compare(subject, comp) -> MatchResult with tier "exact" / "close" / "loose" / "reject"
and a reason for every downgrade. Unknown is NOT a wildcard on identity fields: a
comparable that cannot show it is the same car is downgraded or rejected.

Rules:
- make and model both known and equal, else reject;
- perf_badge equal (both None or the same trim slug), else reject — so a Golf R is never
  valued against a GTI, and a Golf R subject rejects a Golf whose trim is unknown;
  a std / warm subject rejects a hot / super comparable even without a badge;
- warm trims (Golf GT / GTD, Fiesta Zetec S): a different warm trim or a std comparable
  is loose at best; an unknown trim is loose at best;
- generation: both known → must be equal; comparable unknown → its year-derived
  candidates must contain the subject's (one candidate = known; several = loose at
  best); subject unknown → comparable must be inside the subject's candidates (close at
  best); both ambiguous the same way → close, or exact for the same year, trim and engine;
- year: exact ≤ 1 year apart, close ≤ 2, loose ≤ 3, else reject; unknown → close at best;
- fuel: both known and different → reject; unknown → close at best;
- engine size: within 10 % exact, 20 % close (of the smaller engine), else reject;
  unknown → close at best;
- transmission: both known and different → close at best;
- engine variant: model codes both known and different (118d vs 120d) → close at best;
  power both known and > 8 % apart → close, > 25 % → loose;
- std trims: same tier → exact, 1 apart → close, 2 apart → loose, 3+ → reject; an unknown
  trim → close at best.

identity_key(identity) gives the index key make|model|generation|class|litres|fuel|
transmission ('?' for unknown parts). widen(pairs, min_count) picks the tightest set of
tiers that holds enough comparables.
"""
from app.services.vehicle_identity.identity import MATCH_TIERS, MatchResult, VehicleIdentity

_RANK = {t: i for i, t in enumerate(MATCH_TIERS)}       # exact 0 … reject 3
_PERF_CLASSES = ("hot", "super")


class _Verdict:
    def __init__(self):
        self.tier = "exact"
        self.reasons: list[str] = []

    def cap(self, tier: str, reason: str) -> None:
        """Lower the tier to at most `tier` (no-op when already lower) and record why."""
        if _RANK[tier] > _RANK[self.tier]:
            self.tier = tier
        self.reasons.append(f"{tier}: {reason}")

    def result(self) -> MatchResult:
        return MatchResult(tier=self.tier, reasons=self.reasons)


def _reject(reason: str) -> MatchResult:
    return MatchResult(tier="reject", reasons=[reason])


def compare(subject: VehicleIdentity, comp: VehicleIdentity) -> MatchResult:
    """How comparable `comp` is to `subject` (see module docstring for the rules)."""
    # make / model
    if not subject.make or not comp.make:
        return _reject("make unknown")
    if subject.make != comp.make:
        return _reject(f"make {comp.make} ≠ {subject.make}")
    if not subject.model or not comp.model:
        return _reject("model unknown")
    if subject.model != comp.model:
        return _reject(f"model {comp.model} ≠ {subject.model}")

    v = _Verdict()

    # performance identity
    if subject.perf_badge != comp.perf_badge:
        if subject.perf_badge and comp.trim is None:
            return _reject(f"subject is a {subject.perf_badge}, comparable trim unknown")
        return _reject(f"performance model {comp.perf_badge or 'none'} ≠ {subject.perf_badge or 'none'}")
    if not subject.perf_badge:
        if comp.performance in _PERF_CLASSES:
            return _reject(f"comparable is a {comp.performance} car, subject is not")
        if subject.performance in _PERF_CLASSES:
            return _reject(f"subject is a {subject.performance} car, comparable is not")
        if subject.trim is None and comp.performance == "warm":
            v.cap("loose", "comparable is a warm trim, subject trim unknown")

    # generation
    rejected = _generation(subject, comp, v)
    if rejected:
        return rejected

    # year
    if subject.year and comp.year:
        gap = abs(subject.year - comp.year)
        if gap > 3:
            return _reject(f"year {comp.year} vs {subject.year}")
        if gap == 3:
            v.cap("loose", f"year {comp.year} vs {subject.year}")
        elif gap == 2:
            v.cap("close", f"year {comp.year} vs {subject.year}")
    else:
        v.cap("close", _unknown("year", subject.year, comp.year))

    # fuel
    if subject.fuel and comp.fuel:
        if subject.fuel != comp.fuel:
            return _reject(f"fuel {comp.fuel} ≠ {subject.fuel}")
    else:
        v.cap("close", _unknown("fuel", subject.fuel, comp.fuel))

    # engine size
    if subject.engine_cc and comp.engine_cc:
        diff = abs(comp.engine_cc - subject.engine_cc) / min(comp.engine_cc, subject.engine_cc)
        if diff > 0.20:
            return _reject(f"engine {comp.engine_cc}cc vs {subject.engine_cc}cc")
        if diff > 0.10:
            v.cap("close", f"engine {comp.engine_cc}cc vs {subject.engine_cc}cc")
    else:
        v.cap("close", _unknown("engine size", subject.engine_cc, comp.engine_cc))

    # engine variant: same size but another engine (118d 143ps vs 120d 184ps)
    if subject.variant and comp.variant and subject.variant != comp.variant:
        v.cap("close", f"variant {comp.variant} ≠ {subject.variant}")
    if subject.power_ps and comp.power_ps:
        pdiff = abs(comp.power_ps - subject.power_ps) / min(comp.power_ps, subject.power_ps)
        if pdiff > 0.25:
            v.cap("loose", f"power {comp.power_ps}ps vs {subject.power_ps}ps")
        elif pdiff > 0.08:
            v.cap("close", f"power {comp.power_ps}ps vs {subject.power_ps}ps")

    # transmission
    if subject.transmission and comp.transmission and subject.transmission != comp.transmission:
        v.cap("close", f"transmission {comp.transmission} ≠ {subject.transmission}")

    # trims (perf badges already equal)
    if not subject.perf_badge:
        _std_trims(subject, comp, v)
    return v.result()


def _generation(subject: VehicleIdentity, comp: VehicleIdentity, v: _Verdict) -> MatchResult | None:
    # a generation guessed from a changeover year still counts as ambiguous here
    sg = None if len(subject.generation_candidates) > 1 else subject.generation
    cg = None if len(comp.generation_candidates) > 1 else comp.generation
    if sg and cg:
        if sg != cg:
            return _reject(f"generation {cg} ≠ {sg}")
        return None
    if sg and not cg:
        cands = comp.generation_candidates
        if not cands:
            return _reject("comparable generation unknown")
        if sg not in cands:
            return _reject(f"comparable generation {'/'.join(cands)} ≠ {sg}")
        if len(cands) > 1:
            v.cap("loose", f"comparable generation ambiguous ({'/'.join(cands)})")
        return None
    # subject generation unknown
    scands = subject.generation_candidates
    if not scands:
        if cg or comp.generation_candidates:
            v.cap("loose", "subject generation unknown")
            return None
        return _reject("generation unknown on both")
    if cg:
        if cg not in scands:
            return _reject(f"generation {cg} not one of {'/'.join(scands)}")
        v.cap("close", f"subject generation ambiguous ({'/'.join(scands)})")
        return None
    ccands = comp.generation_candidates
    if not ccands:
        return _reject("comparable generation unknown")
    if not set(ccands) & set(scands):
        return _reject(f"generation {'/'.join(ccands)} vs {'/'.join(scands)}")
    if tuple(sorted(ccands)) == tuple(sorted(scands)):
        same_car = (subject.year and subject.year == comp.year and subject.trim and subject.trim == comp.trim
                    and subject.engine_cc and comp.engine_cc
                    and abs(subject.engine_cc - comp.engine_cc) <= 0.05 * subject.engine_cc)
        if not same_car:
            # same year, trim and engine: the same car whichever generation it is
            v.cap("close", f"generation ambiguous ({'/'.join(scands)}) on both")
    else:
        v.cap("loose", f"generation {'/'.join(ccands)} vs {'/'.join(scands)}")
    return None


def _unknown(what: str, subject_value, comp_value) -> str:
    if subject_value is None and comp_value is None:
        return f"{what} unknown on both"
    return f"{'subject' if subject_value is None else 'comp'} {what} unknown"


def _std_trims(subject: VehicleIdentity, comp: VehicleIdentity, v: _Verdict) -> None:
    s_warm, c_warm = subject.performance == "warm", comp.performance == "warm"
    if s_warm or c_warm:
        if subject.trim and comp.trim and subject.trim == comp.trim:
            return
        if comp.trim is None:
            v.cap("loose", f"subject is a warm {subject.trim}, comparable trim unknown")
        elif s_warm and c_warm:
            v.cap("loose", f"warm trim {comp.trim} ≠ {subject.trim}")
        elif c_warm:
            v.cap("loose", f"comparable is a warm {comp.trim}, subject is std")
        else:
            v.cap("loose", f"subject is a warm {subject.trim}, comparable is std {comp.trim}")
        return
    if subject.trim_tier is None or comp.trim_tier is None:
        v.cap("close", _unknown("trim", subject.trim_tier, comp.trim_tier))
        return
    gap = abs(subject.trim_tier - comp.trim_tier)
    if gap == 1:
        v.cap("close", f"trim {comp.trim} vs {subject.trim}")
    elif gap == 2:
        v.cap("loose", f"trim {comp.trim} vs {subject.trim}")
    elif gap >= 3:
        v.cap("reject", f"trim {comp.trim} vs {subject.trim}")


def _litres(cc: int | None) -> str | None:
    return f"{round(cc / 1000, 1):.1f}" if cc else None


def identity_key(identity: VehicleIdentity) -> str:
    """
    make|model|generation|class|litres|fuel|transmission, '?' for unknown parts. class is
    the perf badge slug for a performance model, "w<tier>-<trim>" for a warm trim, else
    "t<tier>". A generation guessed from a changeover year counts as unknown.
    e.g. 'volkswagen|golf|mk6|w3-gt|2.0|diesel|manual'.
    """
    if identity.perf_badge:
        cls = identity.perf_badge
    elif identity.performance == "warm" and identity.trim:
        cls = f"w{identity.trim_tier or '?'}-{identity.trim}"
    elif identity.trim_tier is not None:
        cls = f"t{identity.trim_tier}"
    else:
        cls = None
    gen = None if len(identity.generation_candidates) > 1 else identity.generation
    parts = (identity.make, identity.model, gen, cls, _litres(identity.engine_cc),
             identity.fuel, identity.transmission)
    return "|".join(p if p else "?" for p in parts)


def widen(pairs, min_count: int = 3) -> list:
    """
    From (item, MatchResult) pairs, the items of the tightest tiers that together hold at
    least `min_count` (exact; else exact + close; else + loose). Rejects are never
    returned. Fewer than `min_count` usable items → all usable items.
    """
    usable = [(item, r) for item, r in pairs if r.tier != "reject"]
    chosen: list = []
    for tier in ("exact", "close", "loose"):
        chosen.extend(item for item, r in usable if r.tier == tier)
        if len(chosen) >= min_count:
            break
    return chosen


def tier_rank(tier: str) -> int:
    """0 for exact … 3 for reject, for sorting."""
    return _RANK[tier]
