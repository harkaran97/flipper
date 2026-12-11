"""
schema.py

The data shapes of Flipper's vehicle catalogue: make → model → generations + trims
(+ engines). The catalogue is pure data (one module per make group in catalogue/),
read by decoder.py to turn a listing title / item specifics into a VehicleIdentity,
and by matching.py to decide whether two cars are apples-to-apples.

Conventions (every catalogue module follows them — the decoder and the test corpus
rely on them):

- slug: lowercase ASCII, words joined by "-": "volkswagen", "golf", "3-series",
  "c-class", "range-rover-sport", "mk6", "f20".
- Performance derivatives are TRIMS of their parent model with perf_badge=True:
  Golf R and Golf GTI are trims of Golf; M3 is a trim of 3 Series; RS3 and S3 of A3;
  C63 AMG of C-Class; Focus RS / ST of Focus; Civic Type R of Civic; Fiesta ST of Fiesta.
  Exception: a car sold as its own model line (BMW M2, Audi TT/R8, Toyota GR86, Honda
  NSX, Alpine A110, Mazda MX-5) is a Model.
- Trim.performance is the class of the car: "std" (ordinary), "warm" (sporty trim with
  a stronger engine but not a hot hatch: Golf GT/GTD, Fiesta Zetec S, 118d M Sport is
  NOT warm — it is std), "hot" (GTI, ST, Type R, S3, M135i, Cupra, vRS), "super"
  (Golf R, RS3, M3, C63, Focus RS, A45). Two cars with different perf_badge trims are
  never comparable, whatever their class.
- Badge-borrowing appearance trims (R-Line, S line, M Sport, ST-Line, AMG Line,
  GT Line, N Line, RS Line, FR, Type S…) are std trims with perf_badge=False. Each
  catalogue lists them so they are recognised BEFORE the performance badge they
  contain ("R-Line" must never decode as "R").
- Trim.tier ranks equipment within std trims: 1 entry (S, Access, Entry, Life),
  2 mid (SE, Zetec, Design, Match, Sport), 3 high (SEL, Titanium, GT, Highline,
  Elegance, Vignale), 4 sporty-look top (R-Line, M Sport, S line, ST-Line, AMG Line).
  Performance trims use tier 5.
- Aliases are plain phrases, matched case-insensitively on word boundaries after
  normalisation (see decoder.normalise). A phrase starting "re:" is a raw regex.
  Put the most specific phrases first; the decoder also prefers the longest match.
- Generation.years is the UK first-registration range (inclusive). Overlapping years
  between generations are allowed (run-out stock); the decoder then needs an alias or
  another clue (engine, facelift) and otherwise reports the generation as ambiguous.
"""
from dataclasses import dataclass, field

FUELS = ("petrol", "diesel", "hybrid", "plugin-hybrid", "electric", "lpg")
PERFORMANCE_CLASSES = ("std", "warm", "hot", "super")


@dataclass(frozen=True)
class Engine:
    """An engine option. cc None for electric."""
    label: str                       # "2.0 TSI 300", "1.6 TDI", "M135i 3.0"
    cc: int | None
    fuel: str                        # one of FUELS
    power_ps: int | None = None
    aliases: tuple[str, ...] = ()    # extra phrases: "tsi 300", "ea888", "n55"
    years: tuple[int, int] | None = None


@dataclass(frozen=True)
class Trim:
    """A trim / version. Performance derivatives are trims with perf_badge=True."""
    name: str                        # canonical display: "GTI", "R", "R-Line", "SE", "M Sport"
    slug: str                        # "gti", "r", "r-line", "se", "m-sport"
    aliases: tuple[str, ...] = ()    # phrases that identify it in a title
    tier: int = 2                    # see module docstring
    performance: str = "std"         # one of PERFORMANCE_CLASSES
    perf_badge: bool = False         # a distinct performance model (never comparable to another)
    years: tuple[int, int] | None = None
    generations: tuple[str, ...] = ()  # generation slugs it exists in; () = any
    engines: tuple[Engine, ...] = ()   # the engines this trim came with (perf trims: always fill)
    excludes: tuple[str, ...] = ()   # phrases that, when present, veto this trim (e.g. "line")


@dataclass(frozen=True)
class Generation:
    """A generation / chassis code of a model."""
    slug: str                        # "mk6", "f20", "w205", "8v", "mk3-5"
    name: str                        # "Mk6", "F20", "W205", "8V", "Mk3.5"
    years: tuple[int, int]           # UK first-registration range, inclusive
    aliases: tuple[str, ...] = ()    # "mk6", "mk 6", "mkvi", "typ 5k", "5k", "vi"
    facelift_year: int | None = None
    engines: tuple[Engine, ...] = ()


@dataclass(frozen=True)
class Model:
    name: str                        # "Golf", "3 Series", "C-Class", "Range Rover Sport"
    slug: str                        # "golf", "3-series", "c-class", "range-rover-sport"
    aliases: tuple[str, ...] = ()    # "golf", "320d"-style codes go in trims/engines, not here
    generations: tuple[Generation, ...] = ()
    trims: tuple[Trim, ...] = ()
    body_types: tuple[str, ...] = ()  # "hatchback", "estate", "saloon", "coupe", "convertible", "suv", "mpv", "van", "pickup"
    segment: str | None = None       # "city", "supermini", "small-family", "family", "exec", "luxury", "suv", "sports", "mpv", "van"
    excludes: tuple[str, ...] = ()   # phrases that veto this model (e.g. Golf: "golf plus", "golf sv" are own models)


@dataclass(frozen=True)
class Make:
    name: str                        # "Volkswagen"
    slug: str                        # "volkswagen"
    aliases: tuple[str, ...] = ()    # "vw", "volkswagen", "v.w."
    models: tuple[Model, ...] = field(default_factory=tuple)
