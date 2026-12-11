"""
identity.py

VehicleIdentity — what Flipper knows about one car after decoding its title and item
specifics against the catalogue (decoder.decode), and MatchResult — the verdict of
matching.compare(subject, comparable).

Every field is None when unknown. Unknown is NOT a wildcard: matching.compare treats a
comparable that cannot show it is the same car (e.g. performance trim unknown when the
subject is a Golf R) as a different car at the strict tiers.
"""
from dataclasses import asdict, dataclass, field

MATCH_TIERS = ("exact", "close", "loose", "reject")


@dataclass
class VehicleIdentity:
    make: str | None = None              # make slug: "volkswagen"
    model: str | None = None             # model slug: "golf"
    generation: str | None = None        # generation slug: "mk6" (likeliest guess when ambiguous)
    generation_candidates: tuple[str, ...] = ()  # possible generations when ambiguous (guess first)
    trim: str | None = None              # trim slug: "gti", "r", "r-line", "se"
    trim_tier: int | None = None
    performance: str | None = None       # "std" | "warm" | "hot" | "super"
    perf_badge: str | None = None        # trim slug when the trim is a performance model, else None
    engine_cc: int | None = None
    fuel: str | None = None
    power_ps: int | None = None
    transmission: str | None = None      # "manual" | "automatic"
    drivetrain: str | None = None        # "fwd" | "rwd" | "awd"
    body_type: str | None = None
    year: int | None = None
    variant: str | None = None           # model / engine code: "320d", "c220d", "d4", "is250"
    evidence: dict[str, str] = field(default_factory=dict)  # field → the text that decided it

    def as_dict(self) -> dict:
        d = asdict(self)
        d["generation_candidates"] = list(self.generation_candidates)
        return d


@dataclass
class MatchResult:
    tier: str                            # one of MATCH_TIERS
    reasons: list[str] = field(default_factory=list)  # why it isn't a tighter tier

    @property
    def usable(self) -> bool:
        return self.tier != "reject"
