"""
catalogue/japan.py

UK catalogue data for the Japanese makes: Toyota, Lexus, Honda, Nissan, Infiniti,
Mazda, Mitsubishi, Subaru and Suzuki. Covers every model sold new in the UK from
~1995 to 2026 plus the grey imports that are common on UK eBay (Skyline GT-R,
Silvia, Supra Mk4, early Lancer Evolutions, Integra Type R, Alphard, Figaro...).

Pure data, built with a few small helpers so trim/generation aliases get their
spacing variants ("t spirit" / "t-spirit" / "tspirit") automatically. Performance
derivatives (Type R, GR Yaris, Evo, WRX STI, Nismo, MPS, Swift Sport...) are
perf_badge trims of their parent model, each with its engines; badge-borrowing
trims (GR Sport, F Sport, Type S, N-Connecta...) are std trims.
"""
from dataclasses import replace

from app.services.vehicle_identity.schema import Engine, Generation, Make, Model, Trim

_ROMAN = ("", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii")


def _ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _variants(phrases) -> tuple[str, ...]:
    """Lower-case each phrase and add its spaced / hyphenated / glued variants."""
    out: list[str] = []
    for phrase in phrases:
        if phrase.startswith("re:"):
            forms = [phrase]
        else:
            p = phrase.lower()
            forms = [p]
            if " " in p or "-" in p:
                parts = p.replace("-", " ").split()
                forms += [" ".join(parts), "-".join(parts), "".join(parts)]
        for f in forms:
            if f not in out:
                out.append(f)
    return tuple(out)


def mk(n: int, *extra: str) -> tuple[str, ...]:
    """Generation aliases for the n-th generation: 'mk6', 'mk vi', '6th gen'..."""
    r = _ROMAN[n]
    return (*extra, f"mk{n}", f"mk {n}", f"mk{r}", f"mk {r}", f"{_ordinal(n)} gen",
            f"{_ordinal(n)} generation")


def E(label: str, cc: int | None, fuel: str, ps: int | None = None, *aliases: str,
      years: tuple[int, int] | None = None) -> Engine:
    return Engine(label, cc, fuel, ps, tuple(a.lower() for a in aliases), years)


def G(slug: str, name: str, years: tuple[int, int], *aliases: str, fl: int | None = None,
      engines: tuple[Engine, ...] = ()) -> Generation:
    return Generation(slug, name, years, _variants(aliases), fl, tuple(engines))


def T(name: str, slug: str, *aliases: str, tier: int = 2, perf: str = "std",
      gens: tuple[str, ...] = (), engines: tuple[Engine, ...] = (),
      excludes: tuple[str, ...] = (), years: tuple[int, int] | None = None) -> Trim:
    """An ordinary (non perf-badge) trim."""
    return Trim(name, slug, _variants(aliases or (name,)), tier, perf, False, years,
                tuple(gens), tuple(engines), _variants(excludes))


def P(name: str, slug: str, *aliases: str, perf: str = "hot", gens: tuple[str, ...] = (),
      engines: tuple[Engine, ...] = (), excludes: tuple[str, ...] = (),
      years: tuple[int, int] | None = None) -> Trim:
    """A performance-badge trim: a distinct performance model (tier 5)."""
    return Trim(name, slug, _variants(aliases or (name,)), 5, perf, True, years,
                tuple(gens), tuple(engines), _variants(excludes))


def M(name: str, slug: str, aliases: tuple[str, ...], segment: str, body: tuple[str, ...],
      gens: tuple[Generation, ...], trims: tuple[Trim, ...] = (),
      excludes: tuple[str, ...] = ()) -> Model:
    return Model(name, slug, _variants(aliases), tuple(gens), tuple(trims), tuple(body),
                 segment, _variants(excludes))


def only(trim: Trim, *gens: str) -> Trim:
    """A shared trim restricted to some generations of one model."""
    return replace(trim, generations=tuple(gens))


HATCH = ("hatchback",)
HATCH_EST = ("hatchback", "estate")
SALOON_EST = ("saloon", "estate")
SUV = ("suv",)
MPV = ("mpv",)
VAN = ("van",)
PICKUP = ("pickup",)
COUPE = ("coupe",)
ROADSTER = ("convertible",)

# =====================================================================================
# TOYOTA
# =====================================================================================

TY_GS = T("GS", "gs", tier=1)
TY_CDX = T("CDX", "cdx", tier=3)
TY_T2 = T("T2", "t2", tier=1)
TY_T3 = T("T3", "t3", tier=2)
TY_T3X = T("T3-X", "t3-x", tier=2)
TY_T4 = T("T4", "t4", tier=3)
TY_T180 = T("T180", "t180", tier=3, perf="warm",
            engines=(E("2.2 D-4D D-CAT 177", 2231, "diesel", 177, "d-cat", "dcat", "2.2 d-cat"),))
TY_TSPIRIT = T("T Spirit", "t-spirit", tier=3)
TY_TR = T("TR", "tr", tier=2)
TY_TRX = T("T-Sport", "t-sport", "t sport", "tsport", tier=3, perf="warm")
TY_SR = T("SR", "sr", tier=3, perf="warm")
TY_COLOUR = T("Colour Collection", "colour-collection", "colour collection", tier=2)
TY_ZINC = T("Zinc", "zinc", tier=2)
TY_ACTIVE = T("Active", "active", tier=1)
TY_ICON = T("Icon", "icon", tier=2, excludes=("icon tech", "icon plus"))
TY_ICON_TECH = T("Icon Tech", "icon-tech", "icon tech", "icon plus", tier=2)
TY_SPORT = T("Sport", "sport", tier=2, excludes=("gr sport", "t sport", "t-sport"))
TY_EXCEL = T("Excel", "excel", tier=3)
TY_DESIGN = T("Design", "design", tier=3)
TY_DYNAMIC = T("Dynamic", "dynamic", tier=3)
TY_GR_SPORT = T("GR Sport", "gr-sport", "gr sport", "grsport", tier=4)
TY_BUSINESS = T("Business Edition", "business-edition", "business edition", "business edition plus", tier=2)
TY_PREMIERE = T("Premiere Edition", "premiere-edition", "premiere edition", "launch edition", tier=3)
TY_INVINCIBLE = T("Invincible", "invincible", tier=3, excludes=("invincible x",))
TY_ORANGE = T("Orange Edition", "orange-edition", "orange edition", tier=3)
TY_EXCLUSIVE = T("Exclusive", "exclusive", tier=3)
TY_MOON = T("Moon", "moon", tier=2)
TY_X_PLAY = T("X-Play", "x-play", tier=2)
TY_X_CITE = T("X-Cite", "x-cite", tier=3)
TY_Y20 = T("Y20", "y20", tier=2)
TY_ADVENTURE = T("Adventure", "adventure", tier=3)
TY_TREK = T("Trek", "trek", tier=3)

# --- Aygo / Aygo X -------------------------------------------------------------------
AYGO = M(
    "Aygo", "aygo", ("aygo",), "city", HATCH,
    gens=(
        G("ab10", "Mk1 (AB10)", (2005, 2014), *mk(1, "ab10"), fl=2012,
          engines=(E("1.0 VVT-i", 998, "petrol", 68, "1kr-fe", "vvti"),
                   E("1.4 D-4D", 1398, "diesel", 54, "d-4d", "d4d"))),
        G("ab40", "Mk2 (AB40)", (2014, 2022), *mk(2, "ab40"), fl=2018,
          engines=(E("1.0 VVT-i 69", 998, "petrol", 69, "vvt-i"),
                   E("1.0 VVT-i 72", 998, "petrol", 72, years=(2018, 2022)))),
    ),
    trims=(TY_ACTIVE, T("Aygo", "base", "plus", tier=1), TY_MOON, TY_X_PLAY, TY_X_CITE,
           T("X-Pression", "x-pression", tier=3), T("X-Clusiv", "x-clusiv", tier=3),
           T("X-Trend", "x-trend", tier=3), T("X-Pure", "x-pure", tier=1),
           T("X-Claim", "x-claim", tier=3), T("X-Cite Bi-Tone", "x-cite-bi-tone", "bi-tone", tier=3),
           T("Go", "go", tier=2), T("Fire", "fire", tier=2), T("Platinum", "platinum", tier=3),
           T("Ice", "ice", tier=2), T("Blue", "blue", tier=2)),
    excludes=("aygo x", "aygox"),
)

AYGO_X = M(
    "Aygo X", "aygo-x", ("aygo x", "aygo-x", "aygox", "aygo x cross"), "city", HATCH,
    gens=(G("ab70", "Mk1 (AB70)", (2022, 2026), *mk(1, "ab70"),
            engines=(E("1.0 VVT-i 72", 998, "petrol", 72, "vvt-i"),
                     E("1.5 Hybrid 116", 1490, "hybrid", 116, years=(2025, 2026)))),),
    trims=(T("Pure", "pure", tier=1), T("Edge", "edge", tier=2), TY_EXCLUSIVE,
           T("Air Edge", "air-edge", "air edge", tier=3), T("Limited Edition", "limited-edition", "limited edition", tier=3),
           T("Undercover", "undercover", tier=3), TY_GR_SPORT, T("Air Exclusive", "air-exclusive", "air exclusive", tier=3)),
)

# --- Yaris ---------------------------------------------------------------------------
_GR_YARIS_ENGINES = (
    E("1.6 G16E-GTS 261", 1618, "petrol", 261, "g16e", "g16e-gts", "gr-four", years=(2020, 2024)),
    E("1.6 G16E-GTS 280", 1618, "petrol", 280, "g16e", years=(2024, 2026)),
)
YARIS = M(
    "Yaris", "yaris", ("yaris",), "supermini", HATCH,
    gens=(
        G("xp10", "Mk1 (XP10)", (1999, 2005), *mk(1, "xp10", "p1"), fl=2003,
          engines=(E("1.0 VVT-i", 998, "petrol", 68, "1sz-fe"), E("1.3 VVT-i", 1299, "petrol", 86, "2sz-fe"),
                   E("1.5 VVT-i T-Sport", 1497, "petrol", 106, "1nz-fe"),
                   E("1.4 D-4D", 1364, "diesel", 75, "d-4d", "d4d"))),
        G("xp90", "Mk2 (XP90)", (2006, 2011), *mk(2, "xp90", "p9"), fl=2009,
          engines=(E("1.0 VVT-i", 998, "petrol", 69), E("1.33 Dual VVT-i", 1329, "petrol", 101),
                   E("1.3 VVT-i", 1298, "petrol", 87), E("1.8 VVT-i SR", 1798, "petrol", 133, "2zr-fe"),
                   E("1.4 D-4D", 1364, "diesel", 90, "d-4d", "d4d"))),
        G("xp130", "Mk3 (XP130)", (2011, 2020), *mk(3, "xp130", "p13"), fl=2014,
          engines=(E("1.0 VVT-i", 998, "petrol", 69), E("1.33 Dual VVT-i", 1329, "petrol", 99),
                   E("1.5 VVT-i", 1496, "petrol", 111, years=(2017, 2020)),
                   E("1.5 Hybrid", 1497, "hybrid", 100, "hybrid", "hsd"),
                   E("1.4 D-4D", 1364, "diesel", 90, "d-4d", "d4d"))),
        G("xp210", "Mk4 (XP210)", (2020, 2026), *mk(4, "xp210", "p21"), fl=2024,
          engines=(E("1.5 Hybrid 116", 1490, "hybrid", 116, "hybrid", "self charging"),
                   E("1.5 Hybrid 130", 1490, "hybrid", 130, years=(2024, 2026)),
                   E("1.0 VVT-i 72", 998, "petrol", 72), E("1.5 VVT-i 125", 1490, "petrol", 125))),
    ),
    trims=(
        TY_GS, TY_CDX, TY_T2, TY_T3, TY_T4, TY_TSPIRIT, TY_TR, TY_COLOUR, TY_ZINC, TY_ACTIVE,
        TY_ICON, TY_ICON_TECH, TY_SPORT, TY_EXCEL, TY_DESIGN, TY_DYNAMIC, TY_Y20, TY_BUSINESS,
        T("Sol", "sol", tier=2), T("Blue", "blue", tier=2), T("Edition", "edition", tier=2),
        T("Bi-Tone", "bi-tone", tier=3), T("Premiere Edition", "premiere-edition", "premiere edition", tier=3),
        T("Envy", "envy", tier=2), T("Mode", "mode", tier=2), T("Hybrid Trend", "trend", "trend", tier=2),
        T("Hybrid Excel", "hybrid-excel", "hybrid excel", tier=3),
        TY_GR_SPORT,
        replace(TY_TRX, generations=("xp10",),
                engines=(E("1.5 VVT-i T-Sport", 1497, "petrol", 106, "1nz-fe"),)),
        replace(TY_SR, generations=("xp90",),
                engines=(E("1.8 VVT-i SR", 1798, "petrol", 133, "2zr-fe"),)),
        P("GR Yaris", "gr-yaris", "gr yaris", "gryaris", "gr four", "gr-four", "circuit pack", "convenience pack",
          perf="super", gens=("xp210",), engines=_GR_YARIS_ENGINES,
          excludes=("gr sport", "grsport"), years=(2020, 2026)),
    ),
    excludes=("yaris cross", "yaris verso", "yaris gr sport cross"),
)

YARIS_CROSS = M(
    "Yaris Cross", "yaris-cross", ("yaris cross", "yariscross"), "suv", SUV,
    gens=(G("xp210", "Mk1 (XP210)", (2021, 2026), *mk(1), fl=2024,
            engines=(E("1.5 Hybrid 116", 1490, "hybrid", 116), E("1.5 Hybrid 130", 1490, "hybrid", 130, years=(2024, 2026)))),),
    trims=(TY_ICON, TY_DESIGN, TY_DYNAMIC, TY_EXCEL, TY_GR_SPORT, TY_PREMIERE,
           T("Adventure", "adventure", tier=3), T("Premiere", "premiere", tier=3)),
)

YARIS_VERSO = M(
    "Yaris Verso", "yaris-verso", ("yaris verso",), "mpv", MPV,
    gens=(G("xp20", "Mk1", (2000, 2005), *mk(1)),),
    trims=(TY_GS, TY_CDX, TY_T3, T("Sol", "sol"), T("Verso", "base", tier=1)),
)

# --- Corolla -------------------------------------------------------------------------
_T_SPORT_COROLLA = (
    E("1.8 VVTL-i T-Sport", 1796, "petrol", 192, "2zz-ge", "vvtl-i", "vvtli", years=(2001, 2006)),
)
COROLLA = M(
    "Corolla", "corolla", ("corolla",), "small-family", ("hatchback", "saloon", "estate"),
    gens=(
        G("e110", "E110", (1997, 2002), *mk(8, "e110", "e11"), fl=2000,
          engines=(E("1.4 VVT-i", 1398, "petrol", 97), E("1.6 VVT-i", 1598, "petrol", 110),
                   E("2.0 D", 1975, "diesel", 72), E("2.0 D-4D", 1995, "diesel", 90))),
        G("e120", "E120", (2002, 2007), *mk(9, "e120", "e12"), fl=2004,
          engines=(E("1.4 VVT-i", 1398, "petrol", 97), E("1.6 VVT-i", 1598, "petrol", 110),
                   E("1.4 D-4D", 1364, "diesel", 90), E("2.0 D-4D", 1995, "diesel", 116),
                   E("2.2 D-4D D-CAT", 2231, "diesel", 177))),
        G("e210", "E210", (2019, 2026), *mk(12, "e210", "e21"), fl=2023,
          engines=(E("1.8 Hybrid 122", 1798, "hybrid", 122, "1.8 hybrid"),
                   E("2.0 Hybrid 184", 1987, "hybrid", 184, "2.0 hybrid"),
                   E("1.8 Hybrid 140", 1798, "hybrid", 140, years=(2023, 2026)),
                   E("2.0 Hybrid 196", 1987, "hybrid", 196, years=(2023, 2026)),
                   E("1.2 Turbo", 1197, "petrol", 116, "1.2t"))),
    ),
    trims=(
        TY_GS, TY_CDX, TY_T2, TY_T3, TY_T4, TY_TSPIRIT, T("Colour Collection", "colour-collection", tier=2),
        T("Sportif", "sportif", tier=3), T("Sport", "sport", tier=2, excludes=("gr sport", "t sport", "t-sport")),
        TY_ICON, TY_ICON_TECH, TY_DESIGN, TY_EXCEL, TY_TREK, TY_BUSINESS, TY_GR_SPORT,
        T("Commercial", "commercial", tier=1), T("Premiere Edition", "premiere-edition", "premiere edition", tier=3),
        P("T Sport", "t-sport", "t sport", "t-sport", "tsport", "vvtl-i", "vvtli", gens=("e110", "e120"),
          engines=_T_SPORT_COROLLA, excludes=("compressor",)),
        P("T Sport Compressor", "t-sport-compressor", "t sport compressor", "compressor", "supercharged",
          gens=("e120",), engines=(E("1.8 VVTL-i Compressor", 1796, "petrol", 225, "compressor", years=(2005, 2006)),)),
        P("GR Corolla", "gr-corolla", "gr corolla", "grcorolla", "circuit edition", "morizo",
          perf="super", gens=("e210",), excludes=("gr sport", "grsport"),
          engines=(E("1.6 G16E-GTS 304", 1618, "petrol", 304, "g16e", years=(2023, 2026)),)),
    ),
    excludes=("corolla verso", "corolla cross"),
)

COROLLA_VERSO = M(
    "Corolla Verso", "corolla-verso", ("corolla verso",), "mpv", MPV,
    gens=(G("e120", "Mk1 (E120)", (2002, 2004), *mk(1)), G("ar10", "Mk2 (AR10)", (2004, 2009), *mk(2), fl=2007)),
    trims=(TY_T2, TY_T3, TY_TSPIRIT, T("T180", "t180", tier=3, perf="warm"), TY_COLOUR),
)

# --- Auris ---------------------------------------------------------------------------
AURIS = M(
    "Auris", "auris", ("auris",), "small-family", HATCH_EST,
    gens=(
        G("e150", "Mk1 (E150)", (2007, 2012), *mk(1, "e150", "e15"), fl=2010,
          engines=(E("1.33 Dual VVT-i", 1329, "petrol", 101), E("1.4 VVT-i", 1398, "petrol", 97),
                   E("1.6 VVT-i", 1598, "petrol", 124), E("1.8 Hybrid", 1798, "hybrid", 136, "hsd"),
                   E("1.8 VVT-i SR180", 1798, "petrol", 147, "sr180"), E("1.4 D-4D", 1364, "diesel", 90),
                   E("2.0 D-4D", 1998, "diesel", 126), E("2.2 D-4D D-CAT", 2231, "diesel", 177))),
        G("e180", "Mk2 (E180)", (2013, 2019), *mk(2, "e180", "e18"), fl=2015,
          engines=(E("1.33 Dual VVT-i", 1329, "petrol", 99), E("1.2T", 1197, "petrol", 116, "1.2 turbo"),
                   E("1.6 Valvematic", 1598, "petrol", 132), E("1.8 Hybrid", 1798, "hybrid", 136, "hsd"),
                   E("1.4 D-4D", 1364, "diesel", 90), E("1.6 D-4D", 1598, "diesel", 112),
                   E("2.0 D-4D", 1998, "diesel", 124))),
    ),
    trims=(TY_T2, TY_T3, TY_TR, TY_TSPIRIT, TY_COLOUR, TY_ACTIVE, TY_ICON, TY_ICON_TECH, TY_SPORT,
           TY_EXCEL, TY_DESIGN, TY_BUSINESS, T("Touring Sports", "touring-sports", "touring sports", "ts", tier=2),
           T("Edition", "edition", tier=2), T("Freedom", "freedom", tier=2), T("Hybrid Excel", "hybrid-excel", tier=3),
           T("Hybrid T4", "hybrid-t4", tier=3), T("Hybrid T Spirit", "hybrid-t-spirit", tier=3),
           T("SR180", "sr180", "sr 180", tier=3, perf="warm", gens=("e150",),
             engines=(E("1.8 VVT-i SR180", 1798, "petrol", 147),)),
           T("SR", "sr", tier=3, perf="warm", gens=("e150",), excludes=("sr180", "sr 180"),
             engines=(E("2.2 D-4D D-CAT", 2231, "diesel", 177),))),
)

# --- C-HR ----------------------------------------------------------------------------
C_HR = M(
    "C-HR", "c-hr", ("c-hr", "chr", "c hr", "c-hr+"), "suv", SUV,
    gens=(
        G("ax10", "Mk1 (AX10)", (2016, 2023), *mk(1, "ax10"), fl=2020,
          engines=(E("1.8 Hybrid 122", 1798, "hybrid", 122), E("2.0 Hybrid 184", 1987, "hybrid", 184, years=(2020, 2023)),
                   E("1.2T", 1197, "petrol", 116, "1.2 turbo"))),
        G("ax20", "Mk2 (AX20)", (2023, 2026), *mk(2, "ax20"),
          engines=(E("1.8 Hybrid 140", 1798, "hybrid", 140), E("2.0 Hybrid 197", 1987, "hybrid", 197),
                   E("2.0 Plug-in Hybrid 223", 1987, "plugin-hybrid", 223, "phev", "plug-in"))),
    ),
    trims=(TY_ICON, TY_DESIGN, TY_DYNAMIC, TY_EXCEL, TY_GR_SPORT, TY_ORANGE, TY_PREMIERE,
           T("Launch Edition", "launch-edition", "launch edition", tier=3), T("Business Edition", "business-edition", tier=2),
           T("GR Sport Premiere", "gr-sport-premiere", "gr sport premiere", tier=4), T("Lime Edition", "lime-edition", tier=3)),
)

# --- RAV4 ----------------------------------------------------------------------------
RAV4 = M(
    "RAV4", "rav4", ("rav4", "rav 4", "rav-4"), "suv", SUV,
    gens=(
        G("xa10", "Mk1 (XA10)", (1994, 2000), *mk(1, "xa10")),
        G("xa20", "Mk2 (XA20)", (2000, 2005), *mk(2, "xa20"), fl=2003,
          engines=(E("1.8 VVT-i", 1794, "petrol", 125), E("2.0 VVT-i", 1998, "petrol", 150), E("2.0 D-4D", 1995, "diesel", 116))),
        G("xa30", "Mk3 (XA30)", (2006, 2012), *mk(3, "xa30"), fl=2009,
          engines=(E("2.0 VVT-i", 1998, "petrol", 152), E("2.2 D-4D", 2231, "diesel", 136),
                   E("2.2 D-CAT", 2231, "diesel", 177, "d-cat"))),
        G("xa40", "Mk4 (XA40)", (2013, 2018), *mk(4, "xa40"), fl=2016,
          engines=(E("2.0 D-4D", 1998, "diesel", 124), E("2.2 D-4D", 2231, "diesel", 150),
                   E("2.5 Hybrid", 2494, "hybrid", 197, "hybrid"), E("2.0 Valvematic", 1987, "petrol", 151))),
        G("xa50", "Mk5 (XA50)", (2019, 2026), *mk(5, "xa50"), fl=2022,
          engines=(E("2.5 Hybrid 218", 2487, "hybrid", 218, "hybrid"), E("2.5 Hybrid AWD-i 222", 2487, "hybrid", 222, "awd-i"),
                   E("2.5 Plug-in Hybrid 306", 2487, "plugin-hybrid", 306, "phev", "plug-in"))),
    ),
    trims=(T("GX", "gx", tier=1), T("XT-R", "xt-r", tier=3), T("XT3", "xt3", tier=2), T("XT4", "xt4", tier=3),
           T("XT5", "xt5", tier=3), TY_TSPIRIT, TY_TR, TY_COLOUR, TY_ACTIVE, TY_ICON, TY_INVINCIBLE, TY_EXCEL,
           TY_DESIGN, TY_DYNAMIC, TY_BUSINESS, TY_ADVENTURE, TY_GR_SPORT, T("Commercial", "commercial", tier=1),
           T("Black Edition", "black-edition", "black edition", tier=3), T("Arctic", "arctic", tier=2),
           T("Edition S", "edition-s", "edition s", tier=3),
           T("T180", "t180", tier=3, perf="warm", gens=("xa30",),
             engines=(E("2.2 D-4D D-CAT 177", 2231, "diesel", 177, "d-cat"),))),
)

# --- Prius / Prius+ / Mirai ----------------------------------------------------------
PRIUS = M(
    "Prius", "prius", ("prius",), "small-family", HATCH,
    gens=(
        G("nhw11", "Mk1 (NHW11)", (2000, 2003), *mk(1, "nhw11", "nhw10")),
        G("nhw20", "Mk2 (NHW20)", (2004, 2009), *mk(2, "nhw20", "xw20"),
          engines=(E("1.5 VVT-i Hybrid", 1497, "hybrid", 111, "1nz-fxe"),)),
        G("zvw30", "Mk3 (ZVW30)", (2009, 2015), *mk(3, "zvw30", "xw30"), fl=2012,
          engines=(E("1.8 VVT-i Hybrid", 1798, "hybrid", 136, "2zr-fxe"),
                   E("1.8 Plug-in Hybrid", 1798, "plugin-hybrid", 136, "plug-in", "phv"))),
        G("xw50", "Mk4 (XW50)", (2016, 2022), *mk(4, "xw50", "zvw50"), fl=2019,
          engines=(E("1.8 VVT-i Hybrid", 1798, "hybrid", 122),
                   E("1.8 Plug-in Hybrid", 1798, "plugin-hybrid", 122, "plug-in", "phev"))),
        G("xw60", "Mk5 (XW60)", (2023, 2026), *mk(5, "xw60"),
          engines=(E("2.0 Plug-in Hybrid 223", 1987, "plugin-hybrid", 223, "plug-in", "phev"),)),
    ),
    trims=(T("Prius", "base", tier=1), TY_T3, TY_T4, TY_TSPIRIT, TY_ACTIVE, TY_ICON, TY_BUSINESS, TY_EXCEL,
           TY_DESIGN, T("Business Edition Plus", "business-edition-plus", "business edition plus", tier=2),
           T("Plug-in", "plug-in", "plug in", "plugin", tier=3), T("Excel Plug-in", "excel-plug-in", tier=3)),
    excludes=("prius+", "prius plus", "prius +", "prius v"),
)

PRIUS_PLUS = M(
    "Prius+", "prius-plus", ("prius+", "prius plus", "prius +"), "mpv", MPV,
    gens=(G("zvw40", "Mk1 (ZVW40)", (2012, 2021), *mk(1, "zvw40"), fl=2015,
            engines=(E("1.8 Hybrid", 1798, "hybrid", 136),)),),
    trims=(TY_ICON, TY_EXCEL, TY_BUSINESS, T("Excel Plus", "excel-plus", tier=3)),
)

MIRAI = M(
    "Mirai", "mirai", ("mirai",), "exec", ("saloon",),
    gens=(G("jpd10", "Mk1", (2016, 2020), *mk(1, "jpd10")), G("jpd20", "Mk2", (2021, 2026), *mk(2, "jpd20"))),
    trims=(T("Design", "design", tier=2), T("Excel", "excel", tier=3)),
)

# --- Avensis / Avensis Verso / Camry -------------------------------------------------
AVENSIS = M(
    "Avensis", "avensis", ("avensis",), "family", ("saloon", "hatchback", "estate"),
    gens=(
        G("t220", "Mk1 (T220)", (1997, 2003), *mk(1, "t220", "t22"), fl=2000,
          engines=(E("1.6 VVT-i", 1598, "petrol", 110), E("1.8 VVT-i", 1794, "petrol", 129),
                   E("2.0 VVT-i", 1998, "petrol", 150), E("2.0 D-4D", 1995, "diesel", 110))),
        G("t250", "Mk2 (T250)", (2003, 2009), *mk(2, "t250", "t25"), fl=2006,
          engines=(E("1.6 VVT-i", 1598, "petrol", 110), E("1.8 VVT-i", 1794, "petrol", 129),
                   E("2.0 VVT-i", 1998, "petrol", 147), E("2.4 VVT-i", 2362, "petrol", 163),
                   E("2.0 D-4D", 1995, "diesel", 116), E("2.2 D-4D", 2231, "diesel", 150),
                   E("2.2 D-CAT", 2231, "diesel", 177, "d-cat"))),
        G("t270", "Mk3 (T270)", (2009, 2018), *mk(3, "t270", "t27"), fl=2012,
          engines=(E("1.6 Valvematic", 1598, "petrol", 132), E("1.8 Valvematic", 1798, "petrol", 147),
                   E("2.0 Valvematic", 1987, "petrol", 152), E("2.0 D-4D", 1998, "diesel", 126),
                   E("2.2 D-4D", 2231, "diesel", 150), E("2.2 D-CAT", 2231, "diesel", 177),
                   E("1.6 D-4D", 1598, "diesel", 112, years=(2015, 2018)))),
    ),
    trims=(TY_GS, TY_CDX, TY_T2, TY_T3, T("T3-S", "t3-s", tier=2), TY_T3X, TY_T4, TY_TSPIRIT, TY_TR,
           TY_COLOUR, T("T Sport", "t-sport", "t sport", "tsport", tier=3, perf="warm", gens=("t220", "t250")),
           T("T180", "t180", tier=3, perf="warm", gens=("t250", "t270")),
           TY_ACTIVE, TY_ICON, TY_ICON_TECH, TY_EXCEL, TY_BUSINESS, T("Sport", "sport", tier=2, excludes=("t sport", "t-sport")),
           T("Tourer", "tourer", tier=2), T("Advance", "advance", tier=2), T("Elite", "elite", tier=3),
           T("Commercial", "commercial", tier=1)),
    excludes=("avensis verso",),
)

AVENSIS_VERSO = M(
    "Avensis Verso", "avensis-verso", ("avensis verso", "picnic verso"), "mpv", MPV,
    gens=(G("m20", "Mk1", (2001, 2005), *mk(1)),),
    trims=(TY_GS, TY_CDX, TY_T2, TY_T3, TY_TSPIRIT),
)

CAMRY = M(
    "Camry", "camry", ("camry",), "exec", ("saloon",),
    gens=(G("xv20", "XV20", (1996, 2001), "xv20"), G("xv30", "XV30", (2001, 2004), "xv30"),
          G("xv70", "XV70", (2019, 2025), "xv70", engines=(E("2.5 Hybrid", 2487, "hybrid", 218),))),
    trims=(TY_GS, TY_CDX, T("V6", "v6", tier=3), TY_DESIGN, TY_EXCEL),
)

# --- Verso / Verso-S / Picnic / Previa / Estima / Alphard / Vellfire -----------------
VERSO = M(
    "Verso", "verso", ("verso",), "mpv", MPV,
    gens=(G("ar20", "Mk1 (AR20)", (2009, 2018), *mk(1, "ar20"), fl=2013,
            engines=(E("1.6 Valvematic", 1598, "petrol", 132), E("1.8 Valvematic", 1798, "petrol", 147),
                     E("2.0 D-4D", 1998, "diesel", 126), E("2.2 D-4D", 2231, "diesel", 150),
                     E("1.6 D-4D", 1598, "diesel", 112))),),
    trims=(TY_T2, TY_T3, TY_TR, TY_TSPIRIT, TY_ACTIVE, TY_ICON, TY_ICON_TECH, TY_EXCEL, TY_DESIGN, TY_BUSINESS,
           T("Design Plus", "design-plus", tier=3), T("Shadow", "shadow", tier=3)),
    excludes=("verso-s", "verso s", "yaris verso", "corolla verso", "avensis verso", "proace verso", "picnic verso"),
)

VERSO_S = M(
    "Verso-S", "verso-s", ("verso-s", "verso s"), "mpv", MPV,
    gens=(G("xp120", "Mk1", (2011, 2015), *mk(1)),),
    trims=(TY_T2, TY_TR, TY_TSPIRIT),
)

PICNIC = M("Picnic", "picnic", ("picnic",), "mpv", MPV,
           gens=(G("xm10", "Mk1", (1996, 2001), *mk(1)),), trims=(TY_GS, TY_CDX),
           excludes=("picnic verso",))

PREVIA = M(
    "Previa", "previa", ("previa",), "mpv", MPV,
    gens=(G("xr10", "Mk1 (XR10)", (1990, 1999), *mk(1)), G("xr30", "Mk2 (XR30)", (2000, 2005), *mk(2)),
          G("xr50", "Mk3 (XR50)", (2006, 2008), *mk(3))),
    trims=(TY_GS, TY_CDX, TY_T3, TY_TSPIRIT, T("GL", "gl", tier=1)),
)

ESTIMA = M("Estima", "estima", ("estima", "lucida", "emina"), "mpv", MPV,
           gens=(G("xr10", "Mk1", (1990, 1999), *mk(1)), G("xr30", "Mk2", (2000, 2005), *mk(2)),
                 G("xr50", "Mk3", (2006, 2019), *mk(3))),
           trims=(T("Aeras", "aeras", tier=3), T("Hybrid", "hybrid", tier=3), T("G", "g", tier=2)))

ALPHARD = M("Alphard", "alphard", ("alphard",), "mpv", MPV,
            gens=(G("ah10", "Mk1 (AH10)", (2002, 2008), *mk(1, "anh10", "ath10")),
                  G("ah20", "Mk2 (AH20)", (2008, 2015), *mk(2, "anh20", "ath20")),
                  G("ah30", "Mk3 (AH30)", (2015, 2023), *mk(3, "agh30", "ayh30")),
                  G("ah40", "Mk4 (AH40)", (2023, 2026), *mk(4, "agh40"))),
            trims=(T("Executive Lounge", "executive-lounge", "executive lounge", tier=3),
                   T("SC", "sc", tier=3), T("Hybrid", "hybrid", tier=2), T("G", "g", tier=2)))

VELLFIRE = M("Vellfire", "vellfire", ("vellfire",), "mpv", MPV,
             gens=(G("ah20", "Mk1 (AH20)", (2008, 2015), *mk(1, "anh20")),
                   G("ah30", "Mk2 (AH30)", (2015, 2023), *mk(2, "agh30", "ayh30")),
                   G("ah40", "Mk3 (AH40)", (2023, 2026), *mk(3))),
             trims=(T("Executive Lounge", "executive-lounge", "executive lounge", tier=3),
                    T("Z G Edition", "z-g-edition", "z g edition", "zg", tier=3), T("Golden Eyes", "golden-eyes", tier=3),
                    T("Hybrid", "hybrid", tier=2)))

GRANVIA = M("Granvia", "granvia", ("granvia", "grand hiace"), "mpv", MPV,
            gens=(G("h10", "Mk1", (1995, 2002), *mk(1)),), trims=(T("Q", "q", tier=2),))

# --- Land Cruiser / Hilux / Highlander -----------------------------------------------
LAND_CRUISER = M(
    "Land Cruiser", "land-cruiser", ("land cruiser", "landcruiser", "land-cruiser"), "suv", SUV,
    gens=(
        G("j90", "J90 (Colorado)", (1996, 2002), "j90", "j95", "colorado", "kzj90", "kzj95"),
        G("j100", "J100 (Amazon)", (1998, 2007), "j100", "amazon", "100 series", "hdj100", "uzj100"),
        G("j120", "J120", (2003, 2009), "j120", "j125", "120 series", "lc120",
          engines=(E("3.0 D-4D", 2982, "diesel", 166, "1kd-ftv"), E("4.0 V6", 3956, "petrol", 249))),
        G("j200", "J200 (V8)", (2008, 2015), "j200", "v8", "200 series", "lc200",
          engines=(E("4.5 D-4D V8", 4461, "diesel", 286, "1vd-ftv"),)),
        G("j150", "J150", (2009, 2024), "j150", "150 series", "lc150", fl=2017,
          engines=(E("3.0 D-4D", 2982, "diesel", 190), E("2.8 D-4D", 2755, "diesel", 177, "1gd-ftv"),
                   E("2.8 D-4D 204", 2755, "diesel", 204, years=(2020, 2024)))),
        G("j250", "J250", (2024, 2026), "j250", "250 series", "lc250",
          engines=(E("2.8 D-4D 204", 2755, "diesel", 204),)),
        G("j70", "J70 (LC70)", (1985, 2007), "j70", "lc70", "bj70", "hzj70", "hzj73", "hzj78", "troopy"),
    ),
    trims=(T("GX", "gx", tier=1), T("VX", "vx", tier=3), T("Colorado", "colorado-trim", "colorado gx", "colorado vx", tier=2),
           T("LC2", "lc2", tier=1), T("LC3", "lc3", tier=2), T("LC4", "lc4", tier=3), T("LC5", "lc5", tier=3),
           T("Active", "active", tier=1), T("Icon", "icon", tier=2), T("Invincible", "invincible", tier=3),
           T("Utility", "utility", tier=1), T("Commercial", "commercial", tier=1), T("Excel", "excel", tier=3),
           T("Invincible 7", "invincible-7", "invincible 7", tier=3), T("Premiere Edition", "premiere-edition", tier=3),
           T("Amazon", "amazon-trim", "amazon v8", tier=3), T("Platinum", "platinum", tier=3)),
)

HILUX = M(
    "Hilux", "hilux", ("hilux", "hi-lux", "hi lux"), "van", PICKUP,
    gens=(
        G("n140", "6th gen (N140-N170)", (1997, 2005), *mk(6, "n140", "n150", "n160", "n170", "ln165", "kzn165")),
        G("an10", "7th gen (AN10/AN30)", (2005, 2016), *mk(7, "an10", "an20", "an30", "kun25", "kun26", "vigo"), fl=2011,
          engines=(E("2.5 D-4D", 2494, "diesel", 144, "2kd-ftv"), E("3.0 D-4D", 2982, "diesel", 171, "1kd-ftv"))),
        G("an120", "8th gen (AN120/AN130)", (2016, 2026), *mk(8, "an120", "an130", "revo", "gun126"), fl=2020,
          engines=(E("2.4 D-4D", 2393, "diesel", 150, "2gd-ftv"), E("2.8 D-4D", 2755, "diesel", 204, "1gd-ftv"),
                   E("2.8 D-4D Hybrid 48V", 2755, "hybrid", 204, "48v"))),
    ),
    trims=(T("HL2", "hl2", tier=1), T("HL3", "hl3", tier=2), T("EX", "ex", tier=1), T("Raider", "raider", tier=2),
           T("Active", "active", tier=1), T("Icon", "icon", tier=2), T("Invincible", "invincible", tier=3,
                                                                          excludes=("invincible x", "invincible 50")),
           T("Invincible X", "invincible-x", "invincible x", tier=3), T("Invincible 50", "invincible-50", "invincible 50", tier=3),
           T("Mountain", "mountain", tier=3), T("Legend", "legend", tier=3), T("Highlander", "highlander-trim", "highlander", tier=3),
           T("Hi-Lux", "hilux-base", "workmate", tier=1), T("Utility", "utility", tier=1),
           T("Commercial", "commercial", tier=1), T("GR Sport", "gr-sport", "gr sport", "grsport", tier=4),
           T("Arctic Trucks", "arctic-trucks", "arctic trucks", "at35", tier=4), T("Tiger", "tiger", tier=2)),
)

HIGHLANDER = M("Highlander", "highlander", ("highlander",), "suv", SUV,
               gens=(G("xu70", "Mk4 (XU70)", (2021, 2026), *mk(4, "xu70"),
                       engines=(E("2.5 Hybrid AWD-i", 2487, "hybrid", 248),)),),
               trims=(TY_EXCEL, T("Premium Edition", "premium-edition", tier=3)),
               excludes=("hilux highlander",))

BZ4X = M("bZ4X", "bz4x", ("bz4x", "bz 4x", "bz-4x"), "suv", SUV,
         gens=(G("ea10", "Mk1", (2022, 2026), *mk(1), fl=2025,
                 engines=(E("Electric FWD 204", None, "electric", 204, "fwd"),
                          E("Electric AWD 218", None, "electric", 218, "awd"))),),
         trims=(T("Pure", "pure", tier=1), T("Motion", "motion", tier=2), T("Vision", "vision", tier=3),
                TY_ICON, TY_DESIGN, TY_EXCEL))

URBAN_CRUISER = M(
    "Urban Cruiser", "urban-cruiser", ("urban cruiser", "urbancruiser"), "suv", SUV,
    gens=(G("xp110", "Mk1 (XP110)", (2009, 2014), *mk(1, "xp110"),
            engines=(E("1.33 Dual VVT-i", 1329, "petrol", 101), E("1.4 D-4D", 1364, "diesel", 90))),
          G("ev", "Mk2 (electric)", (2025, 2026), *mk(2), engines=(E("Electric 144", None, "electric", 144),
                                                                   E("Electric 174", None, "electric", 174)))),
    trims=(T("Urban Cruiser", "base", tier=2), T("Mid", "mid", tier=2), TY_ICON, TY_DESIGN, TY_EXCEL),
)

IQ = M("iQ", "iq", ("iq",), "city", HATCH,
       gens=(G("aj10", "Mk1 (AJ10)", (2009, 2015), *mk(1, "aj10"),
               engines=(E("1.0 VVT-i", 998, "petrol", 68), E("1.33 Dual VVT-i", 1329, "petrol", 98))),),
       trims=(T("iQ", "base", tier=1), T("iQ2", "iq2", tier=2), T("iQ3", "iq3", tier=3),
              T("Blue", "blue", tier=2), T("Shine", "shine", tier=3),
              T("GRMN Supercharger", "grmn", "grmn", "supercharger", tier=4, perf="warm")))

STARLET = M("Starlet", "starlet", ("starlet", "glanza"), "supermini", HATCH,
            gens=(G("p90", "P90", (1996, 1999), "p90", "ep91", "ep90"),),
            trims=(T("CD", "cd", tier=1), T("Sportif", "sportif", tier=2),
                   P("Glanza V", "glanza-v", "glanza v", "glanza turbo", "ep91 turbo", gens=("p90",),
                     engines=(E("1.3 4E-FTE Turbo", 1331, "petrol", 135, "4e-fte"),))))

PASEO = M("Paseo", "paseo", ("paseo",), "sports", COUPE,
          gens=(G("l50", "Mk2", (1995, 1999), *mk(2, "el54")),), trims=(T("Paseo", "base", tier=2),))

SOARER = M("Soarer", "soarer", ("soarer",), "sports", COUPE,
           gens=(G("z30", "Z30", (1991, 2000), "z30", "jzz30", "uzz30", "uzz31", "uzz32"),),
           trims=(T("GT-T", "gt-t", "gt-t", "gtt", "twin turbo", tier=3, perf="warm"), T("V8", "v8", tier=3)))

CHASER = M("Chaser", "chaser", ("chaser",), "exec", ("saloon",),
           gens=(G("x100", "X100", (1996, 2001), "x100", "jzx100"),),
           trims=(P("Tourer V", "tourer-v", "tourer v", "1jz-gte", gens=("x100",),
                    engines=(E("2.5 1JZ-GTE", 2491, "petrol", 280, "1jz"),)),
                  T("Avante", "avante", tier=2)))

MARK_II = M("Mark II", "mark-ii", ("mark ii", "mark 2", "mark2", "markii"), "exec", ("saloon",),
            gens=(G("x100", "X100", (1996, 2000), "x100", "jzx100"), G("x110", "X110", (2000, 2004), "x110", "jzx110")),
            trims=(P("Tourer V", "tourer-v", "tourer v", "ir-v", gens=("x100", "x110"),
                     engines=(E("2.5 1JZ-GTE", 2491, "petrol", 280, "1jz"),)),
                   T("Grande", "grande", tier=2)))

CROWN = M("Crown", "crown", ("crown",), "exec", ("saloon",),
          gens=(G("s170", "S170", (1999, 2003), "s170"), G("s180", "S180", (2003, 2008), "s180")),
          trims=(T("Athlete", "athlete", tier=3), T("Royal Saloon", "royal-saloon", tier=3)))

# --- Supra / GT86 / GR86 / Celica / MR2 ----------------------------------------------
SUPRA = M(
    "Supra", "supra", ("supra", "gr supra"), "sports", COUPE,
    gens=(
        G("a70", "Mk3 (A70)", (1986, 1993), *mk(3, "a70", "ma70", "jza70"),
          engines=(E("3.0 7M-GTE Turbo", 2954, "petrol", 235, "7m-gte", "7mgte"),)),
        G("a80", "Mk4 (A80)", (1993, 2002), *mk(4, "a80", "jza80"),
          engines=(E("3.0 2JZ-GE", 2997, "petrol", 225, "2jz-ge", "2jzge"),
                   E("3.0 2JZ-GTE Twin Turbo", 2997, "petrol", 330, "2jz-gte", "2jzgte", "2jz"))),
        G("a90", "Mk5 (A90)", (2019, 2026), *mk(5, "a90", "a91", "j29"),
          engines=(E("3.0 B58 340", 2998, "petrol", 340, "b58"),
                   E("2.0 B48 258", 1998, "petrol", 258, "b48", "2.0"))),
    ),
    trims=(
        T("Turbo", "turbo", "turbo a", tier=3, perf="warm", gens=("a70",), excludes=("twin turbo", "non turbo")),
        T("Non-turbo", "non-turbo", "non turbo", "2jz-ge", "sz", "sz-r", tier=3, perf="warm", gens=("a80",),
          engines=(E("3.0 2JZ-GE", 2997, "petrol", 225, "2jz-ge"),)),
        P("Twin Turbo", "twin-turbo", "twin turbo", "tt", "2jz-gte", "2jzgte", "rz", "rz-s", "gz",
          perf="super", gens=("a80",), excludes=("non turbo", "non-turbo"),
          engines=(E("3.0 2JZ-GTE Twin Turbo", 2997, "petrol", 330, "2jz-gte", "2jz", years=(1993, 2002)),)),
        T("Pro", "pro", "3.0 pro", tier=4, perf="hot", gens=("a90",)),
        P("A90 Edition", "a90-edition", "a90 edition", "fuji speedway", perf="super", gens=("a90",),
          engines=(E("3.0 B58 340", 2998, "petrol", 340, "b58"),)),
        P("Jarama Racetrack Edition", "jarama-racetrack-edition", "jarama", "jarama racetrack",
          perf="super", gens=("a90",), engines=(E("3.0 B58 340", 2998, "petrol", 340, "b58"),)),
        P("Lightweight", "lightweight", "lightweight pro", perf="super", gens=("a90",),
          engines=(E("3.0 B58 340", 2998, "petrol", 340, "b58"),)),
        P("Final Edition", "final-edition", "final edition", "a90 final edition", perf="super", gens=("a90",),
          engines=(E("3.0 B58 435", 2998, "petrol", 435, "b58", years=(2025, 2026)),)),
    ),
)

GT86 = M(
    "GT86", "gt86", ("gt86", "gt 86", "gt-86", "ft86", "toyota 86"), "sports", COUPE,
    gens=(G("zn6", "ZN6", (2012, 2021), "zn6", fl=2017,
            engines=(E("2.0 D-4S Boxer", 1998, "petrol", 200, "fa20", "4u-gse", "d-4s"),)),),
    trims=(T("GT86", "base", "primo", tier=2, perf="hot"), T("Pro", "pro", tier=3, perf="hot"),
           T("TRD", "trd", tier=4, perf="hot"), T("Blue Edition", "blue-edition", "blue edition", tier=3, perf="hot"),
           T("Orange Edition", "orange-edition", "orange edition", tier=3, perf="hot"),
           T("Black Edition", "black-edition", "black edition", tier=3, perf="hot"),
           T("Club Series", "club-series", "club series", tier=3, perf="hot"),
           T("Aero", "aero", tier=3, perf="hot"), T("Giallo", "giallo", tier=3, perf="hot"),
           T("Fuji Speedway", "fuji-speedway", "fuji speedway", tier=3, perf="hot")),
    excludes=("gr86", "gr 86", "brz"),
)

GR86 = M(
    "GR86", "gr86", ("gr86", "gr 86", "gr-86"), "sports", COUPE,
    gens=(G("zn8", "ZN8", (2022, 2026), "zn8",
            engines=(E("2.4 Boxer", 2387, "petrol", 234, "fa24"),)),),
    trims=(T("GR86", "base", tier=3, perf="hot"), T("Club Edition", "club-edition", "club edition", tier=3, perf="hot")),
)

CELICA = M(
    "Celica", "celica", ("celica",), "sports", COUPE,
    gens=(
        G("t180", "Mk5 (T180)", (1990, 1993), *mk(5, "t180", "st182", "st185")),
        G("t200", "Mk6 (T200)", (1994, 1999), *mk(6, "t200", "st202", "st205", "at200")),
        G("t230", "Mk7 (T230)", (1999, 2006), *mk(7, "t230", "zzt230", "zzt231"), fl=2002,
          engines=(E("1.8 VVT-i", 1794, "petrol", 143, "1zz-fe"), E("1.8 VVTL-i", 1796, "petrol", 192, "2zz-ge"))),
    ),
    trims=(T("ST", "st", tier=1), T("GT", "gt", tier=3, excludes=("gt-four", "gt four", "gt4")),
           T("VVT-i", "vvt-i", "vvt-i", "vvti", "1.8 vvti", tier=2, gens=("t230",)),
           T("Cabriolet", "cabriolet", tier=3),
           P("T Sport", "t-sport", "t sport", "t-sport", "tsport", "190", "vvtl-i", "vvtli", "2zz",
             gens=("t230",), engines=(E("1.8 VVTL-i", 1796, "petrol", 192, "2zz-ge", years=(2000, 2006)),)),
           P("GT-Four", "gt-four", "gt-four", "gt four", "gt4", "st205", "st185", perf="super", gens=("t180", "t200"),
             engines=(E("2.0 3S-GTE Turbo ST185", 1998, "petrol", 208, "3s-gte", years=(1990, 1993)),
                      E("2.0 3S-GTE Turbo ST205", 1998, "petrol", 242, "3s-gte", years=(1994, 1999))))),
)

MR2 = M(
    "MR2", "mr2", ("mr2", "mr 2", "mr-2", "mr-s", "mr s"), "sports", ("coupe", "convertible"),
    gens=(
        G("w10", "Mk1 (W10)", (1985, 1989), *mk(1, "w10", "aw11")),
        G("w20", "Mk2 (W20)", (1990, 1999), *mk(2, "w20", "sw20", "sw21", "rev 2", "rev 3"),
          engines=(E("2.0 3S-FE", 1998, "petrol", 121, "3s-fe"), E("2.0 3S-GE", 1998, "petrol", 158, "3s-ge"),
                   E("2.0 3S-GTE Turbo", 1998, "petrol", 245, "3s-gte"))),
        G("w30", "Mk3 (W30 Roadster)", (2000, 2007), *mk(3, "w30", "zzw30", "roadster", "spyder"), fl=2003,
          engines=(E("1.8 VVT-i", 1794, "petrol", 140, "1zz-fe"),)),
    ),
    trims=(T("GT", "gt", tier=3, excludes=("gt t-bar", "gt t bar", "gts")), T("GT T-Bar", "gt-t-bar", "gt t-bar", "t-bar",
                                                                              "t bar", "tbar", tier=3),
           T("Roadster", "roadster-trim", "roadster", tier=2, gens=("w30",)),
           T("Roadster SMT", "smt", "smt", "sequential", tier=2, gens=("w30",)),
           T("TF300", "tf300", "tf 300", tier=4, gens=("w30",)), T("Daytona", "daytona", tier=3, gens=("w30",)),
           T("Sport", "sport", tier=3, gens=("w30",)), T("Edition", "edition", tier=3),
           P("Turbo", "turbo", "gt-s", "gt turbo", "3s-gte", "rev 3 turbo", gens=("w20",),
             engines=(E("2.0 3S-GTE Turbo", 1998, "petrol", 245, "3s-gte"),))),
)

# --- Vans ----------------------------------------------------------------------------
PROACE = M(
    "Proace", "proace", ("proace",), "van", VAN,
    gens=(G("mk1", "Mk1", (2013, 2016), *mk(1)), G("mk2", "Mk2", (2016, 2026), *mk(2), fl=2024,
            engines=(E("1.5 D-4D", 1499, "diesel", 120), E("2.0 D-4D", 1997, "diesel", 150),
                     E("Electric", None, "electric", 136, "proace electric")))),
    trims=(T("Active", "active", tier=1), T("Icon", "icon", tier=2), T("Comfort", "comfort", tier=2),
           T("Design", "design", tier=3), T("Panel Van", "panel-van", "panel van", tier=1),
           T("Crew Cab", "crew-cab", "crew cab", "doublecab", tier=2)),
    excludes=("proace city", "proace verso", "proace max"),
)

PROACE_CITY = M("Proace City", "proace-city", ("proace city",), "van", VAN,
                gens=(G("mk1", "Mk1", (2020, 2026), *mk(1)),),
                trims=(T("Active", "active", tier=1), T("Icon", "icon", tier=2), T("Design", "design", tier=3)),
                excludes=("proace city verso",))

PROACE_VERSO = M("Proace Verso", "proace-verso", ("proace verso", "proace city verso"), "mpv", MPV,
                 gens=(G("mk1", "Mk1", (2016, 2026), *mk(1)),),
                 trims=(T("Shuttle", "shuttle", tier=1), T("Family", "family", tier=2), T("VIP", "vip", tier=3),
                        T("Design", "design", tier=2)))

PROACE_MAX = M("Proace Max", "proace-max", ("proace max",), "van", VAN,
               gens=(G("mk1", "Mk1", (2024, 2026), *mk(1)),), trims=(T("Icon", "icon", tier=2),))

HIACE = M("HiAce", "hiace", ("hiace", "hi-ace", "hi ace"), "van", VAN,
          gens=(G("h100", "H100", (1989, 2004), "h100"), G("h200", "H200", (2004, 2012), "h200")),
          trims=(T("Powervan", "powervan", tier=2), T("Super Custom", "super-custom", tier=3)),
          excludes=("grand hiace",))

DYNA = M("Dyna", "dyna", ("dyna",), "van", VAN, gens=(G("u300", "U300", (2001, 2012), "u300"),),
         trims=(T("Dropside", "dropside", tier=1),))

TOYOTA = Make("Toyota", "toyota", aliases=("toyota",), models=(
    AYGO, AYGO_X, YARIS, YARIS_CROSS, YARIS_VERSO, COROLLA, COROLLA_VERSO, AURIS, C_HR, RAV4, PRIUS,
    PRIUS_PLUS, MIRAI, AVENSIS, AVENSIS_VERSO, CAMRY, VERSO, VERSO_S, PICNIC, PREVIA, ESTIMA, ALPHARD,
    VELLFIRE, GRANVIA, LAND_CRUISER, HILUX, HIGHLANDER, BZ4X, URBAN_CRUISER, IQ, STARLET, PASEO,
    SOARER, CHASER, MARK_II, CROWN, SUPRA, GT86, GR86, CELICA, MR2, PROACE, PROACE_CITY, PROACE_VERSO,
    PROACE_MAX, HIACE, DYNA,
))

# =====================================================================================
# LEXUS
# =====================================================================================

LX_SE = T("SE", "se", tier=2, excludes=("se-l", "se l", "sel"))
LX_SEL = T("SE-L", "se-l", "se l", "sel", tier=3)
LX_S = T("S", "s", tier=1)
LX_SPORT = T("Sport", "sport", tier=2, excludes=("f sport", "fsport", "f-sport", "sport design"))
LX_LUXURY = T("Luxury", "luxury", tier=3)
LX_PREMIER = T("Premier", "premier", tier=3)
LX_TAKUMI = T("Takumi", "takumi", tier=3)
LX_FSPORT = T("F Sport", "f-sport", "f sport", "fsport", "f-sport", tier=4)
LX_EXEC = T("Executive Edition", "executive-edition", "executive edition", "executive", tier=2)
LX_ADVANCE = T("Advance", "advance", tier=2)
LX_PREMIUM = T("Premium", "premium", "premium pack", tier=3)
LX_LIMITED = T("Limited Edition", "limited-edition", "limited edition", tier=3)
LX_SPORT_DESIGN = T("Sport Design", "sport-design", "sport design", tier=3)
LX_ADVANCED = T("Advanced Plus", "advanced-plus", "advanced plus", "premium plus", tier=3)
LX_COMMON = (LX_S, LX_SE, LX_SEL, LX_SPORT, LX_LUXURY, LX_PREMIER, LX_TAKUMI, LX_FSPORT, LX_EXEC,
             LX_ADVANCE, LX_PREMIUM, LX_LIMITED, LX_SPORT_DESIGN, LX_ADVANCED)

IS = M(
    "IS", "is", ("is", "is200", "is 200", "is300", "is 300", "is220d", "is 220d", "is250", "is 250",
                 "is200t", "is 200t", "is300h", "is 300h", "is-f", "is f", "isf", "is250c", "is 250c"),
    "exec", ("saloon", "estate", "convertible"),
    gens=(
        G("xe10", "Mk1 (XE10)", (1999, 2005), *mk(1, "xe10", "sportcross"),
          engines=(E("IS 200 2.0", 1988, "petrol", 155, "is200", "is 200", "1g-fe"),
                   E("IS 300 3.0", 2997, "petrol", 214, "is300", "is 300", "2jz-ge"))),
        G("xe20", "Mk2 (XE20)", (2005, 2013), *mk(2, "xe20"), fl=2008,
          engines=(E("IS 220d 2.2", 2231, "diesel", 177, "is220d", "is 220d"),
                   E("IS 250 2.5 V6", 2500, "petrol", 208, "is250", "is 250", "4gr-fse"),
                   E("IS 200d 2.2", 2231, "diesel", 150, "is200d", "is 200d"))),
        G("xe30", "Mk3 (XE30)", (2013, 2020), *mk(3, "xe30"), fl=2017,
          engines=(E("IS 300h 2.5 Hybrid", 2494, "hybrid", 223, "is300h", "is 300h"),
                   E("IS 250 2.5 V6", 2500, "petrol", 208, "is250"),
                   E("IS 200t 2.0 Turbo", 1998, "petrol", 245, "is200t", "is 200t"))),
    ),
    trims=LX_COMMON + (
        P("IS F", "is-f", "is-f", "is f", "isf", "is f 5.0", perf="super", gens=("xe20",),
          excludes=("f sport", "fsport", "f-sport"),
          engines=(E("IS F 5.0 V8", 4969, "petrol", 423, "2ur-gse", "5.0 v8", years=(2008, 2013)),)),
    ),
)

GS = M(
    "GS", "gs", ("gs", "gs300", "gs 300", "gs430", "gs 430", "gs450h", "gs 450h", "gs250", "gs 250",
                 "gs300h", "gs 300h", "gs460", "gs 460", "gs f", "gs-f", "gsf"),
    "exec", ("saloon",),
    gens=(
        G("s160", "Mk2 (S160)", (1998, 2005), *mk(2, "s160"),
          engines=(E("GS 300 3.0", 2997, "petrol", 222, "gs300"), E("GS 430 4.3 V8", 4293, "petrol", 283, "gs430"))),
        G("s190", "Mk3 (S190)", (2005, 2011), *mk(3, "s190"),
          engines=(E("GS 300 3.0 V6", 2995, "petrol", 249, "gs300"), E("GS 450h Hybrid", 3456, "hybrid", 345, "gs450h"),
                   E("GS 460 V8", 4608, "petrol", 347, "gs460"))),
        G("l10", "Mk4 (L10)", (2012, 2018), *mk(4, "l10"),
          engines=(E("GS 250 2.5 V6", 2500, "petrol", 209, "gs250"), E("GS 300h 2.5 Hybrid", 2494, "hybrid", 223, "gs300h"),
                   E("GS 450h Hybrid", 3456, "hybrid", 345, "gs450h"))),
    ),
    trims=LX_COMMON + (
        P("GS F", "gs-f", "gs-f", "gs f", "gsf", perf="super", gens=("l10",), excludes=("f sport", "fsport"),
          engines=(E("GS F 5.0 V8", 4969, "petrol", 477, "2ur-gse", years=(2016, 2018)),)),
    ),
)

LS = M(
    "LS", "ls", ("ls", "ls400", "ls 400", "ls430", "ls 430", "ls460", "ls 460", "ls600h", "ls 600h", "ls500h", "ls 500h"),
    "luxury", ("saloon",),
    gens=(G("xf20", "Mk2 (XF20)", (1995, 2000), *mk(2, "xf20"), engines=(E("LS 400 4.0 V8", 3969, "petrol", 264, "ls400"),)),
          G("xf30", "Mk3 (XF30)", (2001, 2006), *mk(3, "xf30"), engines=(E("LS 430 4.3 V8", 4293, "petrol", 282, "ls430"),)),
          G("xf40", "Mk4 (XF40)", (2006, 2017), *mk(4, "xf40"), fl=2012,
            engines=(E("LS 460 4.6 V8", 4608, "petrol", 380, "ls460"), E("LS 600h 5.0 Hybrid", 4969, "hybrid", 445, "ls600h"))),
          G("xf50", "Mk5 (XF50)", (2018, 2026), *mk(5, "xf50"), engines=(E("LS 500h 3.5 Hybrid", 3456, "hybrid", 359, "ls500h"),))),
    trims=LX_COMMON,
)

RX = M(
    "RX", "rx", ("rx", "rx300", "rx 300", "rx350", "rx 350", "rx400h", "rx 400h", "rx450h", "rx 450h", "rx450h+",
                 "rx500h", "rx 500h", "rx200t", "rx 200t"),
    "suv", SUV,
    gens=(
        G("xu10", "Mk1 (XU10)", (2000, 2003), *mk(1, "xu10"), engines=(E("RX 300 3.0 V6", 2995, "petrol", 201, "rx300"),)),
        G("xu30", "Mk2 (XU30)", (2003, 2009), *mk(2, "xu30"),
          engines=(E("RX 300 3.0 V6", 2995, "petrol", 204, "rx300"), E("RX 400h Hybrid", 3311, "hybrid", 272, "rx400h"))),
        G("al10", "Mk3 (AL10)", (2009, 2015), *mk(3, "al10"), fl=2012,
          engines=(E("RX 450h Hybrid", 3456, "hybrid", 299, "rx450h"),)),
        G("al20", "Mk4 (AL20)", (2016, 2022), *mk(4, "al20"), fl=2019,
          engines=(E("RX 450h Hybrid", 3456, "hybrid", 313, "rx450h"), E("RX 200t 2.0 Turbo", 1998, "petrol", 238, "rx200t"))),
        G("ala10", "Mk5 (ALA10)", (2023, 2026), *mk(5, "ala10"),
          engines=(E("RX 350h Hybrid", 2487, "hybrid", 250, "rx350h"), E("RX 450h+ Plug-in", 2487, "plugin-hybrid", 309, "rx450h+"),
                   E("RX 500h Turbo Hybrid", 2393, "hybrid", 371, "rx500h"))),
    ),
    trims=LX_COMMON + (T("RX L", "rx-l", "rx l", "rx450hl", "7 seat", tier=3, gens=("al20",)),),
)

NX = M("NX", "nx", ("nx", "nx300h", "nx 300h", "nx200t", "nx 200t", "nx300", "nx 300", "nx350h", "nx 350h",
                    "nx450h+", "nx 450h+"), "suv", SUV,
       gens=(G("az10", "Mk1 (AZ10)", (2014, 2021), *mk(1, "az10"), fl=2017,
               engines=(E("NX 300h Hybrid", 2494, "hybrid", 197, "nx300h"), E("NX 200t 2.0 Turbo", 1998, "petrol", 238, "nx200t"))),
             G("az20", "Mk2 (AZ20)", (2022, 2026), *mk(2, "az20"),
               engines=(E("NX 350h Hybrid", 2487, "hybrid", 244, "nx350h"),
                        E("NX 450h+ Plug-in", 2487, "plugin-hybrid", 309, "nx450h+")))),
       trims=LX_COMMON)

UX = M("UX", "ux", ("ux", "ux250h", "ux 250h", "ux300e", "ux 300e", "ux300h", "ux 300h"), "suv", SUV,
       gens=(G("za10", "Mk1 (ZA10)", (2019, 2026), *mk(1, "za10"), fl=2023,
               engines=(E("UX 250h Hybrid", 1987, "hybrid", 184, "ux250h"), E("UX 300e Electric", None, "electric", 204, "ux300e"),
                        E("UX 300h Hybrid", 1987, "hybrid", 199, "ux300h"))),),
       trims=LX_COMMON)

CT = M("CT", "ct", ("ct", "ct200h", "ct 200h"), "small-family", HATCH,
       gens=(G("a10", "Mk1 (A10)", (2011, 2020), *mk(1, "zwa10"), fl=2014,
               engines=(E("CT 200h 1.8 Hybrid", 1798, "hybrid", 136, "ct200h"),)),),
       trims=LX_COMMON)

RC = M("RC", "rc", ("rc", "rc300h", "rc 300h", "rc200t", "rc 200t", "rc f", "rc-f", "rcf"), "sports", COUPE,
       gens=(G("xc10", "Mk1 (XC10)", (2015, 2024), *mk(1, "xc10"), fl=2019,
               engines=(E("RC 300h Hybrid", 2494, "hybrid", 223, "rc300h"), E("RC 200t 2.0 Turbo", 1998, "petrol", 245, "rc200t"))),),
       trims=LX_COMMON + (
           P("RC F", "rc-f", "rc f", "rcf", "rc-f", perf="super", gens=("xc10",), excludes=("f sport", "fsport", "track edition"),
             engines=(E("RC F 5.0 V8", 4969, "petrol", 477, "2ur-gse"),)),
           P("RC F Track Edition", "rc-f-track-edition", "rc f track edition", "track edition", perf="super",
             gens=("xc10",), engines=(E("RC F 5.0 V8", 4969, "petrol", 464, "2ur-gse"),)),
           P("RC F Carbon", "rc-f-carbon", "rc f carbon", "carbon", perf="super", gens=("xc10",),
             engines=(E("RC F 5.0 V8", 4969, "petrol", 477, "2ur-gse"),)),
       ))

LC = M("LC", "lc", ("lc", "lc500", "lc 500", "lc500h", "lc 500h"), "sports", ("coupe", "convertible"),
       gens=(G("z100", "Mk1 (Z100)", (2017, 2026), *mk(1, "urz100", "gwz100"),
               engines=(E("LC 500 5.0 V8", 4969, "petrol", 477, "lc500"), E("LC 500h 3.5 Hybrid", 3456, "hybrid", 359, "lc500h"))),),
       trims=(LX_SPORT, T("Sport+", "sport-plus", "sport+", "sport plus", tier=3), LX_LIMITED,
              T("Ultimate Edition", "ultimate-edition", "ultimate edition", tier=3),
              T("Convertible", "convertible", tier=3), T("Structural Blue", "structural-blue", "structural blue", tier=3)))

SC = M("SC", "sc", ("sc430", "sc 430", "sc"), "sports", ROADSTER,
       gens=(G("z40", "Mk2 (Z40)", (2001, 2010), *mk(2, "uzz40"), engines=(E("SC 430 4.3 V8", 4293, "petrol", 286, "sc430"),)),),
       trims=(T("SC 430", "base", tier=3),))

ES = M("ES", "es", ("es", "es300h", "es 300h"), "exec", ("saloon",),
       gens=(G("xz10", "Mk7 (XZ10)", (2019, 2025), *mk(7, "axzh10"), engines=(E("ES 300h Hybrid", 2487, "hybrid", 218, "es300h"),)),),
       trims=LX_COMMON)

LBX = M("LBX", "lbx", ("lbx",), "suv", SUV,
        gens=(G("mk1", "Mk1", (2024, 2026), *mk(1), engines=(E("1.5 Hybrid", 1490, "hybrid", 136),)),),
        trims=(T("Urban", "urban", tier=1), T("Elegant", "elegant", tier=2), T("Emotion", "emotion", tier=2),
               T("Relax", "relax", tier=3), T("Premium Plus", "premium-plus", "premium plus", tier=3),
               T("Origin Edition", "origin-edition", "origin edition", tier=3),
               P("LBX Morizo RR", "morizo-rr", "morizo rr", "morizo", gens=("mk1",),
                 engines=(E("1.6 G16E-GTS", 1618, "petrol", 304, "g16e"),))))

RZ = M("RZ", "rz", ("rz", "rz450e", "rz 450e", "rz300e", "rz 300e"), "suv", SUV,
       gens=(G("mk1", "Mk1", (2023, 2026), *mk(1), engines=(E("RZ 450e Electric", None, "electric", 313, "rz450e"),
                                                           E("RZ 300e Electric", None, "electric", 204, "rz300e"))),),
       trims=LX_COMMON)

LFA = M("LFA", "lfa", ("lfa",), "sports", COUPE,
        gens=(G("lfa10", "LFA10", (2010, 2012), "lfa10", engines=(E("4.8 V10", 4805, "petrol", 560, "1lr-gue"),)),),
        trims=(T("LFA", "base", tier=3, perf="super"), P("Nurburgring Package", "nurburgring", "nurburgring", "nürburgring",
                                                       perf="super", gens=("lfa10",),
                                                       engines=(E("4.8 V10", 4805, "petrol", 571),))))

LEXUS = Make("Lexus", "lexus", aliases=("lexus",), models=(IS, GS, LS, RX, NX, UX, CT, RC, LC, SC, ES, LBX, RZ, LFA))

# =====================================================================================
# HONDA
# =====================================================================================

HO_S = T("S", "s", tier=1)
HO_SE = T("SE", "se", tier=2, excludes=("se plus", "se-t"))
HO_SE_PLUS = T("SE Plus", "se-plus", "se plus", "se+", tier=2)
HO_ES = T("ES", "es", tier=3, excludes=("es-t", "es gt", "es plus"))
HO_ES_T = T("ES-T", "es-t", "es gt", "es plus", tier=3)
HO_EX = T("EX", "ex", tier=3, excludes=("ex plus", "ex gt", "ex sport"))
HO_EX_PLUS = T("EX Plus", "ex-plus", "ex plus", "ex gt", tier=3)
HO_SPORT = T("Sport", "sport", tier=4, excludes=("sport plus", "sport line", "type r", "type-r"))
HO_SPORT_PLUS = T("Sport Plus", "sport-plus", "sport plus", "sport+", tier=4)
HO_SR = T("SR", "sr", tier=3)
HO_EXEC = T("Executive", "executive", tier=3)
HO_COMFORT = T("Comfort", "comfort", tier=2)
HO_ELEGANCE = T("Elegance", "elegance", tier=2)
HO_ADVANCE = T("Advance", "advance", tier=3, excludes=("advance style",))
HO_ADV_STYLE = T("Advance Style", "advance-style", "advance style", tier=3)
HO_LIFESTYLE = T("Lifestyle", "lifestyle", tier=3)
HO_PRESTIGE = T("Prestige", "prestige", tier=3)
HO_TYPE_S = T("Type S", "type-s", "type s", "type-s", "types", tier=4, excludes=("type r", "type-r"))
HO_SI = T("Si", "si", tier=3)
HO_IVTEC = T("i-VTEC", "i-vtec", "ivtec", tier=2)
HO_BLACK = T("Black Edition", "black-edition", "black edition", tier=3)
HO_LADDER = (HO_S, HO_SE, HO_SE_PLUS, HO_ES, HO_ES_T, HO_EX, HO_EX_PLUS, HO_SPORT, HO_SPORT_PLUS, HO_SR,
             HO_EXEC, HO_COMFORT, HO_ELEGANCE, HO_ADVANCE, HO_ADV_STYLE, HO_LIFESTYLE, HO_PRESTIGE)

JAZZ = M(
    "Jazz", "jazz", ("jazz", "fit"), "supermini", HATCH,
    gens=(
        G("gd", "Mk1 (GD)", (2002, 2008), *mk(1, "gd", "gd1", "gd3"), fl=2005,
          engines=(E("1.2 i-DSI", 1246, "petrol", 78, "i-dsi", "idsi"), E("1.4 i-DSI", 1339, "petrol", 83, "i-dsi", "idsi"))),
        G("ge", "Mk2 (GE)", (2008, 2015), *mk(2, "ge", "ge6", "ge8", "gp1"), fl=2011,
          engines=(E("1.2 i-VTEC", 1198, "petrol", 90), E("1.4 i-VTEC", 1339, "petrol", 99), E("1.3 Hybrid IMA", 1339, "hybrid", 98, "ima"))),
        G("gk", "Mk3 (GK)", (2015, 2020), *mk(3, "gk", "gk3", "gk5"), fl=2018,
          engines=(E("1.3 i-VTEC", 1318, "petrol", 102), E("1.5 i-VTEC Sport", 1498, "petrol", 130, years=(2018, 2020)))),
        G("gr", "Mk4 (GR)", (2020, 2026), *mk(4, "gr", "e:hev", "gr3"), fl=2023,
          engines=(E("1.5 i-MMD e:HEV 109", 1498, "hybrid", 109, "e:hev", "ehev"), E("1.5 e:HEV 122", 1498, "hybrid", 122, years=(2023, 2026)))),
    ),
    trims=HO_LADDER + (HO_SI, T("Crosstar", "crosstar", "cross star", tier=3, gens=("gr",)),
                       T("Elegance Plus", "elegance-plus", "elegance plus", tier=2), T("Style", "style", tier=2),
                       T("Hybrid HE", "hybrid-he", tier=2), T("Hybrid HS", "hybrid-hs", tier=3), T("Hybrid HX", "hybrid-hx", tier=3),
                       T("Crosstar Advance", "crosstar-advance", "crosstar advance", tier=3), T("i-SHIFT", "i-shift", tier=2)),
)

_CTR_ENGINES = (
    E("1.6 B16B EK9", 1595, "petrol", 185, "b16b", "ek9", years=(1997, 2000)),
    E("2.0 K20A2 EP3", 1998, "petrol", 200, "k20a2", "k20", "ep3", years=(2001, 2005)),
    E("2.0 K20Z4 FN2", 1998, "petrol", 201, "k20z4", "k20", "fn2", years=(2007, 2011)),
    E("2.0 K20A FD2", 1998, "petrol", 225, "k20a", "fd2", years=(2007, 2010)),
    E("2.0 VTEC Turbo FK2", 1996, "petrol", 310, "k20c1", "fk2", years=(2015, 2017)),
    E("2.0 VTEC Turbo FK8", 1996, "petrol", 320, "k20c1", "fk8", years=(2017, 2021)),
    E("2.0 VTEC Turbo FL5", 1996, "petrol", 329, "k20c1", "fl5", years=(2023, 2026)),
)
CIVIC = M(
    "Civic", "civic", ("civic",), "small-family", ("hatchback", "saloon", "estate", "coupe"),
    gens=(
        G("mk6", "6th gen (EJ/EK/MB)", (1995, 2001), *mk(6, "ej", "ek", "ek3", "ek4", "ek9", "mb", "mc", "aerodeck"),
          engines=(E("1.4i", 1396, "petrol", 90), E("1.5 VTEC-E", 1493, "petrol", 114), E("1.6 VTi", 1590, "petrol", 160, "vti", "b16a2"),
                   E("1.8 VTi", 1797, "petrol", 169, "b18c"), E("2.0 TD", 1994, "diesel", 105))),
        G("mk7", "7th gen (EP/EU/ES)", (2001, 2006), *mk(7, "ep", "ep1", "ep2", "ep3", "eu", "es", "em2", "ep4"), fl=2004,
          engines=(E("1.4 i-LS", 1396, "petrol", 90), E("1.6 i-VTEC", 1590, "petrol", 110), E("1.7 CTDi", 1686, "diesel", 100, "ctdi"),
                   E("2.0 i-VTEC", 1998, "petrol", 160))),
        G("mk8", "8th gen (FN/FK/FD)", (2006, 2011), *mk(8, "fn", "fk", "fn1", "fn2", "fn3", "fk1", "fk3", "fd", "fd2", "ufo"), fl=2009,
          engines=(E("1.4 i-DSI", 1339, "petrol", 83), E("1.4 i-VTEC", 1339, "petrol", 99), E("1.8 i-VTEC", 1799, "petrol", 140, "r18"),
                   E("2.2 i-CTDi", 2204, "diesel", 140, "i-ctdi", "ictdi"), E("1.3 IMA Hybrid", 1339, "hybrid", 115, "ima"))),
        G("mk9", "9th gen (FK1/FK2/FK3/FB)", (2012, 2017), *mk(9, "fk2", "fb", "fk9"), fl=2015,
          engines=(E("1.4 i-VTEC", 1339, "petrol", 100), E("1.8 i-VTEC", 1798, "petrol", 142),
                   E("2.2 i-DTEC", 2199, "diesel", 150, "i-dtec", "idtec"), E("1.6 i-DTEC", 1597, "diesel", 120, "i-dtec", "idtec"))),
        G("mk10", "10th gen (FK7/FK8/FC)", (2017, 2022), *mk(10, "fk7", "fk8", "fc", "fc1", "fk6"), fl=2020,
          engines=(E("1.0 VTEC Turbo", 988, "petrol", 129, "vtec turbo"), E("1.5 VTEC Turbo", 1498, "petrol", 182, "vtec turbo"),
                   E("1.6 i-DTEC", 1597, "diesel", 120, "i-dtec"))),
        G("mk11", "11th gen (FL)", (2022, 2026), *mk(11, "fl", "fl1", "fl4", "fl5", "e:hev"),
          engines=(E("2.0 e:HEV", 1993, "hybrid", 184, "e:hev", "ehev"),)),
    ),
    trims=HO_LADDER + (
        HO_TYPE_S, HO_SI, HO_IVTEC, HO_BLACK,
        T("VTi", "vti", "vti-s", "vtis", tier=3, perf="warm", gens=("mk6", "mk7"),
          engines=(E("1.6 VTi", 1590, "petrol", 160, "b16a2"), E("1.8 VTi", 1797, "petrol", 169, "b18c"))),
        T("LS", "ls", tier=2), T("i-SHIFT", "i-shift", tier=2), T("Tourer", "tourer", tier=2, gens=("mk9",)),
        T("EX GT", "ex-gt", "ex gt", tier=3, gens=("mk9",)),
        T("Sport Line", "sport-line", "sport line", tier=4, gens=("mk11",), excludes=("type r",)),
        T("Hybrid", "hybrid", "ima", tier=2),
        P("Type R", "type-r", "type r", "type-r", "typer", "ctr", "ep3", "fn2", "fk2", "fk8", "fl5", "ek9", "fd2",
          gens=("mk6", "mk7", "mk8", "mk9", "mk10", "mk11"), engines=_CTR_ENGINES,
          excludes=("type r gt", "type-r gt", "gt", "mugen", "limited edition", "championship white", "black edition",
                    "sport line", "heritage", "type r replica", "type r body kit", "type r kit", "type r look", "replica")),
        P("Type R GT", "type-r-gt", "type r gt", "type-r gt", "ctr gt", "fk2 gt", "fk8 gt", gens=("mk9", "mk10"),
          engines=_CTR_ENGINES[4:6]),
        P("Type R Limited Edition", "type-r-limited-edition", "type r limited edition", "limited edition", gens=("mk10",),
          engines=(E("2.0 VTEC Turbo FK8", 1996, "petrol", 320, "k20c1", years=(2020, 2021)),)),
        P("Type R Sport Line", "type-r-sport-line", "type r sport line", gens=("mk10",),
          engines=(E("2.0 VTEC Turbo FK8", 1996, "petrol", 320, "k20c1", years=(2020, 2021)),)),
        P("Type R Black Edition", "type-r-black-edition", "type r black edition", gens=("mk10", "mk11"),
          engines=(E("2.0 VTEC Turbo FK8", 1996, "petrol", 320, "k20c1"),)),
        P("Type R Championship White", "type-r-championship-white", "championship white", "type r cw", "fn2 cw",
          gens=("mk8",), engines=(_CTR_ENGINES[2],)),
        P("Type R Heritage", "type-r-heritage", "type r heritage", "heritage", gens=("mk8",),
          engines=(_CTR_ENGINES[2],)),
        P("Type R Premium", "type-r-premium", "type r premium", "premium", gens=("mk7",), engines=(_CTR_ENGINES[1],)),
        P("Mugen", "mugen", "mugen type r", "civic mugen", "mugen rr", gens=("mk8",),
          engines=(E("2.2 Mugen", 2157, "petrol", 240, years=(2009, 2011)),)),
    ),
    excludes=("civic crx", "crx", "cr-x"),
)

ACCORD = M(
    "Accord", "accord", ("accord",), "family", ("saloon", "estate", "coupe"),
    gens=(
        G("mk5", "5th gen (CC/CE)", (1993, 1998), *mk(5, "cc", "ce", "cd")),
        G("mk6", "6th gen (CG/CH)", (1998, 2002), *mk(6, "cg", "ch", "ch1"), fl=2001,
          engines=(E("1.8i", 1850, "petrol", 136), E("2.0i", 1997, "petrol", 147), E("2.2 VTEC Type R", 2157, "petrol", 212, "h22a7"))),
        G("mk7", "7th gen (CL/CM/CN)", (2003, 2008), *mk(7, "cl", "cl7", "cl9", "cm", "cn", "cn1"), fl=2006,
          engines=(E("2.0 i-VTEC", 1998, "petrol", 155), E("2.4 i-VTEC", 2354, "petrol", 190, "k24"),
                   E("2.2 i-CTDi", 2204, "diesel", 140, "i-ctdi", "ictdi"))),
        G("mk8", "8th gen (CU/CW)", (2008, 2015), *mk(8, "cu", "cw", "cu2"), fl=2011,
          engines=(E("2.0 i-VTEC", 1997, "petrol", 156), E("2.4 i-VTEC", 2354, "petrol", 201), E("2.2 i-DTEC", 2199, "diesel", 150),
                   E("2.2 i-DTEC 180", 2199, "diesel", 180))),
    ),
    trims=HO_LADDER + (
        T("Type S", "type-s", "type s", "type-s", "types", tier=4, perf="warm", gens=("mk7", "mk8"), excludes=("type r",),
          engines=(E("2.4 i-VTEC", 2354, "petrol", 190), E("2.2 i-DTEC 180", 2199, "diesel", 180))),
        T("Tourer", "tourer", tier=2), T("VTEC", "vtec", "vtec sport", tier=2, excludes=("i-vtec", "ivtec")),
        P("Type R", "type-r", "type r", "type-r", "typer", "ch1", "h22", gens=("mk6",),
          engines=(E("2.2 VTEC Type R", 2157, "petrol", 212, "h22a7", years=(1998, 2002)),)),
    ),
)

INTEGRA = M(
    "Integra", "integra", ("integra", "dc2", "dc5"), "sports", COUPE,
    gens=(G("dc2", "DC2", (1996, 2001), "dc2", "dc4", "dc2r"), G("dc5", "DC5", (2001, 2006), "dc5", "rsx")),
    trims=(T("GS-R", "gs-r", "gsr", "si vtec", tier=3, perf="warm"), T("Type S", "type-s", "type s", tier=4, perf="warm", gens=("dc5",)),
           P("Type R", "type-r", "type r", "type-r", "typer", "itr", "dc2r", "dc5r", gens=("dc2", "dc5"),
             engines=(E("1.8 B18C Type R", 1797, "petrol", 190, "b18c", "b18c6", years=(1996, 2001)),
                      E("2.0 K20A Type R", 1998, "petrol", 220, "k20a", years=(2001, 2006))))),
)

CR_V = M(
    "CR-V", "cr-v", ("cr-v", "crv", "cr v"), "suv", SUV,
    gens=(G("rd1", "Mk1 (RD1)", (1997, 2001), *mk(1, "rd1")),
          G("rd5", "Mk2 (RD4-RD8)", (2002, 2006), *mk(2, "rd5", "rd7", "rd8"), fl=2005,
            engines=(E("2.0 i-VTEC", 1998, "petrol", 150), E("2.2 i-CTDi", 2204, "diesel", 140))),
          G("re", "Mk3 (RE)", (2007, 2012), *mk(3, "re", "re5", "re6"), fl=2010,
            engines=(E("2.0 i-VTEC", 1997, "petrol", 150), E("2.2 i-CTDi", 2204, "diesel", 140), E("2.2 i-DTEC", 2199, "diesel", 150))),
          G("rm", "Mk4 (RM)", (2012, 2018), *mk(4, "rm"), fl=2015,
            engines=(E("2.0 i-VTEC", 1997, "petrol", 155), E("1.6 i-DTEC", 1597, "diesel", 120), E("1.6 i-DTEC 160", 1597, "diesel", 160),
                     E("2.2 i-DTEC", 2199, "diesel", 150))),
          G("rw", "Mk5 (RW)", (2018, 2023), *mk(5, "rw"),
            engines=(E("1.5 VTEC Turbo", 1498, "petrol", 173), E("2.0 i-MMD Hybrid", 1993, "hybrid", 184, "i-mmd", "e:hev"))),
          G("rs", "Mk6 (RS)", (2023, 2026), *mk(6, "e:phev"),
            engines=(E("2.0 e:HEV", 1993, "hybrid", 184, "e:hev"), E("2.0 e:PHEV", 1993, "plugin-hybrid", 184, "e:phev", "phev")))),
    trims=HO_LADDER + (HO_BLACK, T("SE-T", "se-t", tier=2), T("i-CTDi", "i-ctdi", tier=2)),
)

HR_V = M(
    "HR-V", "hr-v", ("hr-v", "hrv", "hr v"), "suv", SUV,
    gens=(G("gh", "Mk1 (GH)", (1999, 2005), *mk(1, "gh")),
          G("ru", "Mk2 (RU)", (2015, 2021), *mk(2, "ru"), fl=2018,
            engines=(E("1.5 i-VTEC", 1498, "petrol", 130), E("1.6 i-DTEC", 1597, "diesel", 120),
                     E("1.5 VTEC Turbo Sport", 1498, "petrol", 182, years=(2019, 2021)))),
          G("rv", "Mk3 (RV)", (2021, 2026), *mk(3, "rv", "e:hev"), engines=(E("1.5 e:HEV", 1498, "hybrid", 131, "e:hev"),))),
    trims=HO_LADDER + (T("Sport VTEC Turbo", "sport-turbo", "sport vtec turbo", tier=4, perf="warm", gens=("ru",)),),
)

CR_Z = M("CR-Z", "cr-z", ("cr-z", "crz", "cr z"), "sports", COUPE,
         gens=(G("zf1", "Mk1 (ZF1/ZF2)", (2010, 2016), *mk(1, "zf1", "zf2"), fl=2013,
                 engines=(E("1.5 i-VTEC IMA Hybrid", 1497, "hybrid", 124, "ima"),
                          E("1.5 i-VTEC IMA Hybrid 137", 1497, "hybrid", 137, years=(2013, 2016)))),),
         trims=(HO_S, T("Sport", "sport", tier=2), T("GT", "gt", tier=3), T("GT-T", "gt-t", tier=3),
                T("Mugen", "mugen", tier=4, perf="warm")))

INSIGHT = M("Insight", "insight", ("insight",), "small-family", HATCH,
            gens=(G("ze1", "Mk1 (ZE1)", (2000, 2006), *mk(1, "ze1")),
                  G("ze2", "Mk2 (ZE2)", (2009, 2014), *mk(2, "ze2"), engines=(E("1.3 IMA Hybrid", 1339, "hybrid", 98, "ima"),))),
            trims=(HO_SE, HO_ES, HO_ES_T, HO_EX, T("HE", "he", tier=2), T("HS", "hs", tier=3), T("HX", "hx", tier=3),
                   T("HS-T", "hs-t", tier=3)))

S2000 = M("S2000", "s2000", ("s2000", "s 2000", "s2k"), "sports", ROADSTER,
          gens=(G("ap1", "AP1", (1999, 2003), "ap1", engines=(E("2.0 F20C", 1997, "petrol", 240, "f20c"),)),
                G("ap2", "AP2", (2004, 2009), "ap2", fl=2006, engines=(E("2.0 F20C", 1997, "petrol", 240, "f20c"),))),
          trims=(T("S2000", "base", tier=2, perf="hot"), T("GT", "gt", "hardtop", tier=3, perf="hot"),
                 P("Edition 100", "edition-100", "edition 100", "100 edition", gens=("ap1",),
                   engines=(E("2.0 F20C", 1997, "petrol", 240, "f20c", years=(2000, 2000)),)),
                 P("Ultimate Edition", "ultimate-edition", "ultimate edition", "ultimate", gens=("ap2",),
                   engines=(E("2.0 F20C", 1997, "petrol", 240, "f20c", years=(2009, 2009)),)),
                 P("Type S", "type-s", "type s", "cr", gens=("ap2",),
                   engines=(E("2.2 F22C1", 2157, "petrol", 240, "f22c", years=(2007, 2009)),))))

NSX = M("NSX", "nsx", ("nsx",), "sports", COUPE,
        gens=(G("na1", "NA1", (1990, 1997), "na1", "mk1"), G("na2", "NA2", (1997, 2005), "na2", fl=2002),
              G("nc1", "NC1", (2016, 2022), "nc1", "mk2", engines=(E("3.5 V6 Twin Turbo Hybrid", 3493, "hybrid", 581),))),
        trims=(T("NSX", "base", tier=3, perf="super"), T("NSX-T", "nsx-t", "nsx-t", "type t", "targa", tier=3, perf="super"),
               P("Type R", "type-r", "type r", "nsx-r", "nsxr", perf="super", gens=("na1", "na2"),
                 engines=(E("3.0 C30A", 2977, "petrol", 280, "c30a", years=(1992, 1995)),
                          E("3.2 C32B", 3179, "petrol", 290, "c32b", years=(2002, 2005)))),
               P("Type S", "type-s", "type s", "type s zero", perf="super", gens=("na2", "nc1"),
                 engines=(E("3.2 C32B", 3179, "petrol", 280, "c32b"), E("3.5 V6 Hybrid Type S", 3493, "hybrid", 610)))))

PRELUDE = M("Prelude", "prelude", ("prelude",), "sports", COUPE,
            gens=(G("bb1", "4th gen (BB1)", (1992, 1996), *mk(4, "bb1", "bb4")),
                  G("bb6", "5th gen (BB6)", (1997, 2001), *mk(5, "bb6", "bb8"),
                    engines=(E("2.0i", 1997, "petrol", 133), E("2.2 VTi VTEC", 2157, "petrol", 200, "h22a", "vti"))),
                  G("bf1", "6th gen", (2025, 2026), *mk(6, "e:hev"), engines=(E("2.0 e:HEV", 1993, "hybrid", 200),))),
            trims=(T("2.0i", "2-0i", "2.0i", tier=2), T("VTi", "vti", "vtec", tier=3, perf="warm"),
                   T("SH", "sh", "type sh", "4ws", tier=3, perf="warm"), T("Type S", "type-s", "type s", tier=4, perf="warm")))

HONDA_E = M("e", "e", ("honda e",), "city", HATCH,
            gens=(G("zc7", "Mk1", (2020, 2024), *mk(1, "zc7"), engines=(E("Electric 136", None, "electric", 136),
                                                                       E("Electric 154", None, "electric", 154))),),
            trims=(T("e", "base", tier=2), T("Advance", "advance", tier=3)))

STREAM = M("Stream", "stream", ("stream",), "mpv", MPV, gens=(G("rn", "Mk1", (2001, 2006), *mk(1, "rn1", "rn3")),),
           trims=(HO_SE, HO_SPORT, HO_EXEC))
FR_V = M("FR-V", "fr-v", ("fr-v", "frv", "fr v", "edix"), "mpv", MPV, gens=(G("be", "Mk1", (2004, 2009), *mk(1, "be")),),
         trims=(HO_SE, HO_ES, HO_EX, HO_SPORT))
LEGEND = M("Legend", "legend", ("legend",), "luxury", ("saloon",),
           gens=(G("ka9", "KA9", (1996, 2004), "ka9"), G("kb1", "KB1", (2006, 2010), "kb1")), trims=(T("Legend", "base", tier=3),))
LOGO = M("Logo", "logo", ("logo",), "supermini", HATCH, gens=(G("ga3", "GA3", (1999, 2001), "ga3"),), trims=(HO_S, HO_SE))
ELEMENT = M("Element", "element", ("element",), "suv", SUV, gens=(G("yh2", "YH2", (2003, 2006), "yh2"),), trims=(T("Element", "base"),))
SHUTTLE = M("Shuttle", "shuttle", ("shuttle", "odyssey"), "mpv", MPV,
            gens=(G("ra1", "RA1", (1995, 1999), "ra1"), G("rb1", "RB (Odyssey)", (2003, 2013), "rb1", "rb3")),
            trims=(T("Absolute", "absolute", tier=3), T("Shuttle", "base")))
ZR_V = M("ZR-V", "zr-v", ("zr-v", "zrv", "zr v"), "suv", SUV,
         gens=(G("rz", "Mk1", (2023, 2026), *mk(1), engines=(E("2.0 e:HEV", 1993, "hybrid", 184, "e:hev"),)),),
         trims=(HO_ELEGANCE, HO_SPORT, HO_ADVANCE))
E_NY1 = M("e:Ny1", "e-ny1", ("e:ny1", "eny1", "e ny1"), "suv", SUV,
          gens=(G("mk1", "Mk1", (2023, 2026), *mk(1), engines=(E("Electric 204", None, "electric", 204),)),),
          trims=(HO_ELEGANCE, HO_ADVANCE))
BEAT = M("Beat", "beat", ("beat",), "sports", ROADSTER, gens=(G("pp1", "PP1", (1991, 1996), "pp1"),), trims=(T("Beat", "base"),))
CRX = M("CRX", "crx", ("crx", "cr-x", "civic crx", "del sol"), "sports", COUPE,
        gens=(G("eg2", "Del Sol (EG2)", (1992, 1998), "eg2", "del sol", "eh6"),),
        trims=(T("ESi", "esi", tier=2), T("VTi", "vti", tier=3, perf="warm")))

HONDA = Make("Honda", "honda", aliases=("honda",), models=(
    JAZZ, CIVIC, ACCORD, INTEGRA, CR_V, HR_V, CR_Z, INSIGHT, S2000, NSX, PRELUDE, HONDA_E, STREAM, FR_V,
    LEGEND, LOGO, ELEMENT, SHUTTLE, ZR_V, E_NY1, BEAT, CRX,
))

# =====================================================================================
# NISSAN
# =====================================================================================

NI_VISIA = T("Visia", "visia", tier=1)
NI_ACENTA = T("Acenta", "acenta", tier=2, excludes=("acenta premium", "acenta plus"))
NI_ACENTA_P = T("Acenta Premium", "acenta-premium", "acenta premium", "acenta plus", tier=2)
NI_NCONNECTA = T("N-Connecta", "n-connecta", "n-connecta", "nconnecta", "n connecta", tier=3)
NI_NTEC = T("N-Tec", "n-tec", "n-tec", "ntec", "n tec", tier=3, excludes=("n-tec+", "n-tec plus", "ntec+"))
NI_NTEC_P = T("N-Tec+", "n-tec-plus", "n-tec+", "n-tec plus", "ntec+", "ntec plus", tier=3)
NI_NDESIGN = T("N-Design", "n-design", "n-design", "ndesign", tier=3)
NI_NSPORT = T("N-Sport", "n-sport", "n-sport", "nsport", tier=4)
NI_NVISION = T("N-Vision", "n-vision", tier=3)
NI_TEKNA = T("Tekna", "tekna", tier=3, excludes=("tekna+", "tekna plus"))
NI_TEKNA_P = T("Tekna+", "tekna-plus", "tekna+", "tekna plus", tier=3)
NI_SHIRO = T("Shiro", "shiro", tier=3)
NI_360 = T("360", "360", "n-tec 360", tier=3)
NI_BLACK = T("Black Edition", "black-edition", "black edition", tier=3)
NI_PREMIERE = T("Premiere Edition", "premiere-edition", "premiere edition", tier=3)
NI_S = T("S", "s", tier=1)
NI_SE = T("SE", "se", tier=2, excludes=("se+", "se plus"))
NI_SVE = T("SVE", "sve", tier=3)
NI_SX = T("SX", "sx", tier=2)
NI_SPORT = T("Sport", "sport", tier=2, excludes=("n-sport", "nsport"))
NI_LADDER = (NI_VISIA, NI_ACENTA, NI_ACENTA_P, NI_NCONNECTA, NI_NTEC, NI_NTEC_P, NI_NDESIGN, NI_NSPORT,
             NI_TEKNA, NI_TEKNA_P, NI_SHIRO, NI_BLACK, NI_PREMIERE)

MICRA = M(
    "Micra", "micra", ("micra", "march"), "supermini", ("hatchback", "convertible"),
    gens=(
        G("k11", "K11", (1993, 2002), *mk(2, "k11"), fl=1998,
          engines=(E("1.0", 998, "petrol", 54, "cg10de"), E("1.3", 1275, "petrol", 75, "cg13de"))),
        G("k12", "K12", (2003, 2010), *mk(3, "k12", "c+c"), fl=2005,
          engines=(E("1.2 16v", 1240, "petrol", 80, "cr12de"), E("1.4 16v", 1386, "petrol", 88, "cr14de"),
                   E("1.6 160SR", 1598, "petrol", 110, "hr16de"), E("1.5 dCi", 1461, "diesel", 82, "dci", "k9k"))),
        G("k13", "K13", (2011, 2017), *mk(4, "k13"), fl=2013,
          engines=(E("1.2", 1198, "petrol", 80, "hr12de"), E("1.2 DIG-S", 1198, "petrol", 98, "dig-s", "digs"))),
        G("k14", "K14", (2017, 2023), *mk(5, "k14"), fl=2021,
          engines=(E("0.9 IG-T", 898, "petrol", 90, "ig-t", "igt"), E("1.0 IG-T", 999, "petrol", 100, "ig-t", "igt"),
                   E("1.0 DIG-T 117", 999, "petrol", 117, "dig-t"), E("1.5 dCi", 1461, "diesel", 90, "dci"),
                   E("1.0 71", 999, "petrol", 71))),
        G("k15", "Mk6 (electric)", (2025, 2026), *mk(6), engines=(E("Electric 122", None, "electric", 122),
                                                                  E("Electric 150", None, "electric", 150))),
    ),
    trims=NI_LADDER + (NI_S, NI_SE, NI_SVE, NI_SX, NI_SPORT, T("GX", "gx", tier=1), T("Equation", "equation", tier=1),
                       T("Spirita", "spirita", tier=2), T("Initia", "initia", tier=2), T("Activ", "activ", tier=2),
                       T("Bolero", "bolero", tier=2), T("Active Luxury", "active-luxury", "active luxury", tier=3),
                       T("Spirit", "spirit", tier=2), T("Urban", "urban", tier=2), T("Kanjo", "kanjo", tier=3),
                       T("Ignite", "ignite", tier=2), T("Elle", "elle", tier=2), T("Red", "red", tier=2),
                       T("C+C", "c-c", "c+c", "cc", "convertible", tier=3, gens=("k12",)),
                       T("160SR", "160sr", "160 sr", "160-sr", tier=3, perf="warm", gens=("k12",),
                         engines=(E("1.6 160SR", 1598, "petrol", 110, "hr16de"),)),
                       T("Nismo", "nismo", tier=4, perf="warm", gens=("k13", "k14"))),
    excludes=("micra c+c sport",),
)

NOTE = M("Note", "note", ("note",), "supermini", HATCH,
         gens=(G("e11", "E11", (2006, 2013), *mk(1, "e11"), fl=2009,
                 engines=(E("1.4", 1386, "petrol", 88), E("1.6", 1598, "petrol", 110), E("1.5 dCi", 1461, "diesel", 86, "dci"))),
               G("e12", "E12", (2013, 2017), *mk(2, "e12"),
                 engines=(E("1.2", 1198, "petrol", 80), E("1.2 DIG-S", 1198, "petrol", 98), E("1.5 dCi", 1461, "diesel", 90)))),
         trims=NI_LADDER + (NI_S, NI_SE, NI_SVE, T("Pure", "pure", tier=2), T("Ignite", "ignite", tier=2),
                            T("Pulse", "pulse", tier=2), T("Urbis", "urbis", tier=2)))

_JUKE_NISMO = (E("1.6 DIG-T Nismo", 1618, "petrol", 200, "mr16ddt", "dig-t", years=(2013, 2014)),)
_JUKE_NISMO_RS = (E("1.6 DIG-T Nismo RS", 1618, "petrol", 218, "mr16ddt", "dig-t", years=(2014, 2017)),)
JUKE = M(
    "Juke", "juke", ("juke",), "suv", SUV,
    gens=(G("f15", "Mk1 (F15)", (2010, 2019), *mk(1, "f15"), fl=2014,
            engines=(E("1.6", 1598, "petrol", 94), E("1.6 117", 1598, "petrol", 117), E("1.2 DIG-T", 1197, "petrol", 115, "dig-t"),
                     E("1.6 DIG-T", 1618, "petrol", 190, "dig-t"), E("1.5 dCi", 1461, "diesel", 110, "dci"))),
          G("f16", "Mk2 (F16)", (2019, 2026), *mk(2, "f16"), fl=2024,
            engines=(E("1.0 DIG-T", 999, "petrol", 114, "dig-t"), E("1.6 Hybrid", 1598, "hybrid", 143, "hybrid", "e-power")))),
    trims=NI_LADDER + (T("Bose Personal Edition", "bose-personal-edition", "bose", tier=3),
                       T("Enigma", "enigma", tier=3), T("Kiiro", "kiiro", tier=3), T("Ferrari Edition", "ferrari-edition", tier=3),
                       T("Pure Drive", "pure-drive", "pure drive", tier=2), T("Ministry of Sound", "ministry-of-sound", tier=3),
                       T("N-Tec Bi-Tone", "n-tec-bi-tone", "bi-tone", tier=3), T("Rock", "rock", tier=3),
                       P("Nismo", "nismo", "nismo", gens=("f15",), engines=_JUKE_NISMO, excludes=("nismo rs", "nismors")),
                       P("Nismo RS", "nismo-rs", "nismo rs", "nismors", gens=("f15",), engines=_JUKE_NISMO_RS)),
)

QASHQAI = M(
    "Qashqai", "qashqai", ("qashqai", "quashqai", "qashqi", "qasqai", "dualis"), "suv", SUV,
    gens=(
        G("j10", "J10", (2007, 2013), *mk(1, "j10"), fl=2010,
          engines=(E("1.6", 1598, "petrol", 115, "hr16de"), E("2.0", 1997, "petrol", 141, "mr20de"),
                   E("1.5 dCi", 1461, "diesel", 106, "dci"), E("1.6 dCi", 1598, "diesel", 130, "dci", years=(2011, 2013)),
                   E("2.0 dCi", 1995, "diesel", 150, "dci"))),
        G("j11", "J11", (2014, 2021), *mk(2, "j11"), fl=2017,
          engines=(E("1.2 DIG-T", 1197, "petrol", 115, "dig-t"), E("1.3 DIG-T 140", 1332, "petrol", 140, "dig-t", years=(2018, 2021)),
                   E("1.3 DIG-T 160", 1332, "petrol", 160, "dig-t", years=(2018, 2021)), E("1.6 DIG-T", 1618, "petrol", 163, "dig-t"),
                   E("1.5 dCi", 1461, "diesel", 110, "dci"), E("1.6 dCi", 1598, "diesel", 130, "dci"))),
        G("j12", "J12", (2021, 2026), *mk(3, "j12", "e-power"), fl=2024,
          engines=(E("1.3 DIG-T MHEV 140", 1332, "petrol", 140, "mhev", "mild hybrid"),
                   E("1.3 DIG-T MHEV 158", 1332, "petrol", 158, "mhev"), E("1.5 e-Power", 1497, "hybrid", 190, "e-power", "epower"))),
    ),
    trims=NI_LADDER + (NI_360,
                       T("Pure Drive", "pure-drive", "pure drive", tier=2), T("Ultima", "ultima", tier=3),
                       T("Platinum", "platinum", tier=3), T("Bose Personal Edition", "bose-personal-edition", "bose", tier=3),
                       T("Midnight Edition", "midnight-edition", "midnight edition", tier=3), T("Xtronic", "xtronic", tier=2),
                       T("Visia Plus", "visia-plus", "visia plus", tier=1)),
    excludes=("qashqai+2", "qashqai +2", "qashqai plus 2", "qashqai plus2"),
)

QASHQAI_PLUS_2 = M("Qashqai+2", "qashqai-plus-2", ("qashqai+2", "qashqai +2", "qashqai plus 2", "qashqai plus2"), "suv", SUV,
                   gens=(G("j10", "J10", (2008, 2014), "j10", "jj10", fl=2010),),
                   trims=(NI_VISIA, NI_ACENTA, NI_NTEC, NI_TEKNA, NI_360))

X_TRAIL = M(
    "X-Trail", "x-trail", ("x-trail", "xtrail", "x trail"), "suv", SUV,
    gens=(G("t30", "T30", (2001, 2007), *mk(1, "t30"), fl=2004,
            engines=(E("2.0", 1998, "petrol", 140), E("2.5", 2488, "petrol", 165), E("2.2 dCi", 2184, "diesel", 136, "dci"))),
          G("t31", "T31", (2007, 2014), *mk(2, "t31"), fl=2010,
            engines=(E("2.0", 1997, "petrol", 141), E("2.0 dCi", 1995, "diesel", 150, "dci"), E("2.0 dCi 173", 1995, "diesel", 173, "dci"))),
          G("t32", "T32", (2014, 2022), *mk(3, "t32"), fl=2017,
            engines=(E("1.6 dCi", 1598, "diesel", 130, "dci"), E("1.6 DIG-T", 1618, "petrol", 163, "dig-t"),
                     E("2.0 dCi", 1995, "diesel", 177, "dci"), E("1.7 dCi", 1749, "diesel", 150, "dci"))),
          G("t33", "T33", (2022, 2026), *mk(4, "t33"),
            engines=(E("1.5 e-Power", 1497, "hybrid", 204, "e-power"), E("1.5 e-4orce", 1497, "hybrid", 213, "e-4orce"),
                     E("1.5 MHEV", 1497, "petrol", 163, "mhev")))),
    trims=NI_LADDER + (NI_SE, NI_SVE, NI_SPORT, T("Aventura", "aventura", tier=3), T("Columbia", "columbia", tier=3),
                       T("Platinum", "platinum", tier=3), T("Trek", "trek", tier=2), T("Ultima", "ultima", tier=3),
                       T("Ultra", "ultra", tier=3)),
)

LEAF = M("Leaf", "leaf", ("leaf",), "small-family", HATCH,
         gens=(G("ze0", "Mk1 (ZE0/AZE0)", (2011, 2017), *mk(1, "ze0", "aze0", "24kwh", "30kwh"), fl=2013,
                 engines=(E("Electric 24kWh", None, "electric", 109, "24kwh"), E("Electric 30kWh", None, "electric", 109, "30kwh"))),
               G("ze1", "Mk2 (ZE1)", (2018, 2025), *mk(2, "ze1", "40kwh", "62kwh"),
                 engines=(E("Electric 40kWh", None, "electric", 150, "40kwh"), E("Electric e+ 62kWh", None, "electric", 217, "62kwh", "e+"))),
               G("ze2", "Mk3", (2025, 2026), *mk(3), engines=(E("Electric 75kWh", None, "electric", 218),))),
         trims=NI_LADDER + (T("e+", "e-plus", "e+", "e plus", tier=3), T("Flex", "flex", tier=1), T("Twelve", "twelve", tier=3),
                            NI_SVE,
                            T("2.Zero", "2-zero", "2.zero", "2 zero", tier=3), T("Gigabit", "gigabit", tier=3)))

_Z_ENGINES = (E("3.5 V6 VQ35DE", 3498, "petrol", 280, "vq35de", years=(2003, 2006)),
              E("3.5 V6 VQ35HR", 3498, "petrol", 313, "vq35hr", years=(2007, 2009)))
NISSAN_350Z = M("350Z", "350z", ("350z", "350 z", "fairlady", "fairlady z"), "sports", ("coupe", "convertible"),
                gens=(G("z33", "Z33", (2003, 2009), "z33", "hr", "de", fl=2007, engines=_Z_ENGINES),),
                trims=(T("350Z", "base", tier=2, perf="hot"), T("GT", "gt", tier=3, perf="hot",
                                                               excludes=("gt pack", "gt4", "gt 4")),
                       T("GT Pack", "gt-pack", "gt pack", tier=3, perf="hot"), T("Roadster", "roadster", tier=3, perf="hot"),
                       P("GT4", "gt4", "gt 4", "gt-4", gens=("z33",), engines=(_Z_ENGINES[0],)),
                       P("35th Anniversary", "35th-anniversary", "35th anniversary", "35th", gens=("z33",), engines=(_Z_ENGINES[0],)),
                       P("Nismo", "nismo", "nismo", "380rs", gens=("z33",), engines=(E("3.5 V6", 3498, "petrol", 313),))))

NISSAN_370Z = M("370Z", "370z", ("370z", "370 z"), "sports", ("coupe", "convertible"),
                gens=(G("z34", "Z34", (2009, 2020), "z34", fl=2013, engines=(E("3.7 V6 VQ37VHR", 3696, "petrol", 328, "vq37vhr"),)),),
                trims=(T("370Z", "base", tier=2, perf="hot"), T("GT", "gt", tier=3, perf="hot", excludes=("gt edition",)),
                       T("GT Edition", "gt-edition", "gt edition", tier=3, perf="hot"), T("Roadster", "roadster", tier=3, perf="hot"),
                       T("Black Edition", "black-edition", "black edition", tier=3, perf="hot"),
                       P("Nismo", "nismo", "nismo", gens=("z34",),
                         engines=(E("3.7 V6 Nismo", 3696, "petrol", 344, "vq37vhr", years=(2013, 2020)),)),
                       P("50th Anniversary", "50th-anniversary", "50th anniversary", "heritage edition", gens=("z34",),
                         engines=(E("3.7 V6", 3696, "petrol", 328, "vq37vhr"),))))

NISSAN_300ZX = M("300ZX", "300zx", ("300zx", "300 zx"), "sports", COUPE,
                 gens=(G("z32", "Z32", (1990, 2000), "z32"),),
                 trims=(T("300ZX", "base", "na", tier=3, perf="warm"),
                        P("Twin Turbo", "twin-turbo", "twin turbo", "tt", gens=("z32",),
                          engines=(E("3.0 VG30DETT", 2960, "petrol", 280, "vg30dett"),))))

_GTR_ENGINES = (E("3.8 VR38DETT 480", 3799, "petrol", 480, "vr38dett", "vr38", years=(2008, 2010)),
                E("3.8 VR38DETT 530", 3799, "petrol", 530, "vr38dett", years=(2011, 2011)),
                E("3.8 VR38DETT 550", 3799, "petrol", 550, "vr38dett", years=(2012, 2016)),
                E("3.8 VR38DETT 570", 3799, "petrol", 570, "vr38dett", years=(2017, 2025)))
GT_R = M(
    "GT-R", "gt-r", ("gt-r", "gtr", "gt r", "r35"), "sports", COUPE,
    gens=(G("r35", "R35", (2008, 2025), "r35", "cba-r35", "dba-r35", fl=2011, engines=_GTR_ENGINES),),
    trims=(T("GT-R", "base", "pure", "pure edition", tier=2, perf="super"), T("Premium", "premium", "premium edition", tier=3, perf="super"),
           T("Black Edition", "black-edition", "black edition", tier=3, perf="super"),
           T("Recaro", "recaro", tier=3, perf="super"), T("Prestige", "prestige", "prestige edition", tier=3, perf="super"),
           T("Egoist", "egoist", tier=3, perf="super"), T("Gentleman Edition", "gentleman-edition", tier=3, perf="super"),
           P("Track Edition", "track-edition", "track edition", "track pack", perf="super", gens=("r35",), engines=_GTR_ENGINES[2:]),
           P("Nismo", "nismo", "nismo", perf="super", gens=("r35",),
             engines=(E("3.8 VR38DETT Nismo", 3799, "petrol", 600, "vr38dett", years=(2014, 2025)),)),
           P("T-Spec", "t-spec", "t-spec", "tspec", perf="super", gens=("r35",), engines=(_GTR_ENGINES[3],)),
           P("45th Anniversary", "45th-anniversary", "45th anniversary", perf="super", gens=("r35",), engines=(_GTR_ENGINES[2],)),
           P("50th Anniversary", "50th-anniversary", "50th anniversary", perf="super", gens=("r35",), engines=(_GTR_ENGINES[3],)),
           P("SpecV", "spec-v", "spec v", "specv", perf="super", gens=("r35",), engines=(_GTR_ENGINES[0],))),
    excludes=("skyline", "r32", "r33", "r34", "bnr32", "bcnr33", "bnr34", "gt-r34", "gtr34"),
)

SKYLINE = M(
    "Skyline", "skyline", ("skyline", "r32 gtr", "r33 gtr", "r34 gtr", "r32 gt-r", "r33 gt-r", "r34 gt-r",
                           "bnr32", "bcnr33", "bnr34"),
    "sports", ("coupe", "saloon"),
    gens=(G("r32", "R32", (1989, 1994), "r32", "bnr32", "hcr32", "hnr32"),
          G("r33", "R33", (1993, 1998), "r33", "bcnr33", "ecr33", "enr33"),
          G("r34", "R34", (1998, 2002), "r34", "bnr34", "er34", "enr34"),
          G("v35", "V35", (2001, 2006), "v35"), G("v36", "V36", (2006, 2014), "v36")),
    trims=(
        T("GTS", "gts", tier=2, perf="std", excludes=("gts-t", "gts t", "gtst", "gts25t", "gts-4", "gts4", "gts 25t")),
        T("GTS-t", "gts-t", "gts-t", "gtst", "gts t", "gts25t", "gts-25t", "gts 25t", "type m", "gt-t", "gtt", "25gt-t", "25gt turbo",
          tier=3, perf="warm", gens=("r32", "r33", "r34"),
          engines=(E("2.0 RB20DET", 1998, "petrol", 215, "rb20det", "rb20"), E("2.5 RB25DET", 2498, "petrol", 250, "rb25det", "rb25"),
                   E("2.5 RB25DET NEO", 2498, "petrol", 280, "rb25det neo", "neo"))),
        T("GTS-4", "gts-4", "gts-4", "gts4", "25gt-four", tier=3, perf="warm", gens=("r32", "r33", "r34")),
        T("25GT", "25gt", "25gt", "25 gt", tier=2, gens=("r34",), excludes=("25gt-t", "25gt t", "25gt turbo")),
        T("350GT", "350gt", "350gt", "350 gt", "coupe 350gt", tier=3, gens=("v35", "v36")),
        P("GT-R", "gt-r", "gt-r", "gtr", "gt r", "rb26", "rb26dett", perf="super", gens=("r32", "r33", "r34"),
          excludes=("v-spec", "vspec", "v spec", "m-spec", "mspec", "nur", "nür", "400r", "lm limited", "replica", "gtr replica",
                    "gtr conversion", "gt-r conversion", "gtr look", "gtr body", "gtr kit", "gtr bumper", "gtr spec"),
          engines=(E("2.6 RB26DETT", 2568, "petrol", 280, "rb26dett", "rb26"),)),
        P("GT-R V-Spec", "gt-r-v-spec", "v-spec", "vspec", "v spec", "v-spec ii", "vspec2", "v-spec 2", perf="super",
          gens=("r32", "r33", "r34"), excludes=("nur", "nür"), engines=(E("2.6 RB26DETT", 2568, "petrol", 280, "rb26dett"),)),
        P("GT-R M-Spec", "gt-r-m-spec", "m-spec", "mspec", "m spec", perf="super", gens=("r34",), excludes=("nur", "nür"),
          engines=(E("2.6 RB26DETT", 2568, "petrol", 280, "rb26dett"),)),
        P("GT-R Nur", "gt-r-nur", "nur", "nür", "v-spec ii nur", "m-spec nur", perf="super", gens=("r34",),
          engines=(E("2.6 RB26DETT N1", 2568, "petrol", 280, "rb26dett"),)),
        P("Nismo 400R", "nismo-400r", "400r", "nismo 400r", perf="super", gens=("r33",),
          engines=(E("2.8 RBX-GT2", 2771, "petrol", 400),)),
        P("GT-R LM Limited", "gt-r-lm-limited", "lm limited", perf="super", gens=("r33",),
          engines=(E("2.6 RB26DETT", 2568, "petrol", 280, "rb26dett"),)),
    ),
)

SILVIA = M(
    "Silvia", "silvia", ("silvia",), "sports", ("coupe", "convertible"),
    gens=(G("s13", "S13", (1988, 1994), "s13", "ps13"), G("s14", "S14", (1993, 1999), "s14", "s14a", "kouki", "zenki"),
          G("s15", "S15", (1999, 2002), "s15")),
    trims=(T("J's", "js", "j's", "js", tier=1, perf="std"), T("Q's", "qs", "q's", "qs", tier=2, perf="warm"),
           T("Spec-S", "spec-s", "spec-s", "specs", "spec s", tier=2, perf="warm", gens=("s15",)),
           P("K's", "ks", "k's", "ks", "sr20det", "ca18det", gens=("s13", "s14"),
             engines=(E("1.8 CA18DET", 1809, "petrol", 175, "ca18det", years=(1988, 1990)),
                      E("2.0 SR20DET", 1998, "petrol", 205, "sr20det", "sr20", years=(1991, 1994)),
                      E("2.0 SR20DET", 1998, "petrol", 220, "sr20det", "sr20", years=(1993, 1999)))),
           P("Spec-R", "spec-r", "spec-r", "specr", "spec r", gens=("s15",),
             engines=(E("2.0 SR20DET", 1998, "petrol", 250, "sr20det", "sr20", years=(1999, 2002)),)),
           P("Autech", "autech", "autech version", "style a", gens=("s14", "s15"),
             engines=(E("2.0 SR20DE Autech", 1998, "petrol", 200, "sr20de"),)),
           T("Varietta", "varietta", "convertible", tier=3, gens=("s15",))),
)

NISSAN_200SX = M("200SX", "200sx", ("200sx", "200 sx"), "sports", COUPE,
                 gens=(G("s13", "S13", (1989, 1994), "s13", "rs13"), G("s14", "S14", (1995, 2000), "s14", "s14a", "kouki", "zenki")),
                 trims=(T("200SX", "base", "turbo", tier=2, perf="hot"), T("Touring", "touring", tier=3, perf="hot"),
                        T("Special Edition", "special-edition", "special edition", tier=3, perf="hot")))

NISSAN_180SX = M("180SX", "180sx", ("180sx", "180 sx", "240sx", "sileighty"), "sports", COUPE,
                 gens=(G("rps13", "RPS13", (1989, 1998), "rps13", "rs13", "kouki", "zenki"),),
                 trims=(T("Type X", "type-x", "type x", tier=3, perf="hot"), T("Type R", "type-r", "type r", tier=2, perf="hot")))

NAVARA = M(
    "Navara", "navara", ("navara", "np300", "np 300", "frontier"), "van", PICKUP,
    gens=(G("d22", "D22", (1997, 2005), "d22"),
          G("d40", "D40", (2005, 2015), "d40", fl=2010,
            engines=(E("2.5 dCi", 2488, "diesel", 174, "yd25", "dci"), E("2.5 dCi 190", 2488, "diesel", 190, "dci"),
                     E("3.0 V6 dCi", 2993, "diesel", 231, "v9x", "v6"))),
          G("d23", "D23 (NP300)", (2016, 2022), "d23", "np300", fl=2019,
            engines=(E("2.3 dCi 160", 2298, "diesel", 160, "dci"), E("2.3 dCi 190", 2298, "diesel", 190, "dci")))),
    trims=NI_LADDER + (T("Outlaw", "outlaw", tier=3), T("Aventura", "aventura", tier=3), T("Trek-1", "trek-1", tier=3),
                       T("Platinum", "platinum", tier=3), T("King Cab", "king-cab", "king cab", tier=1),
                       T("Double Cab", "double-cab", "double cab", "d/cab", tier=2), T("Off Roader AT32", "at32", "at32", tier=4),
                       T("Warrior", "warrior", tier=4), T("Stealth", "stealth", tier=3), T("Tekna Sport", "tekna-sport", tier=3)),
)

PULSAR = M("Pulsar", "pulsar", ("pulsar",), "small-family", HATCH,
           gens=(G("c13", "C13", (2014, 2018), "c13",
                   engines=(E("1.2 DIG-T", 1197, "petrol", 115), E("1.6 DIG-T", 1618, "petrol", 190), E("1.5 dCi", 1461, "diesel", 110))),
                 G("n14", "N14 (GTI-R)", (1990, 1994), "n14")),
           trims=NI_LADDER + (P("GTI-R", "gti-r", "gti-r", "gtir", gens=("n14",),
                                engines=(E("2.0 SR20DET", 1998, "petrol", 230, "sr20det"),)),))

ALMERA = M("Almera", "almera", ("almera",), "small-family", ("hatchback", "saloon"),
           gens=(G("n15", "N15", (1995, 2000), *mk(1, "n15"), fl=1998), G("n16", "N16", (2000, 2006), *mk(2, "n16"), fl=2003,
                   engines=(E("1.5", 1498, "petrol", 90), E("1.8", 1769, "petrol", 116), E("2.2 dCi", 2184, "diesel", 112, "dci")))),
           trims=(NI_S, NI_SE, NI_SVE, NI_SX, NI_SPORT, T("Equation", "equation", tier=1), T("GX", "gx", tier=1),
                  T("Tekna", "tekna", tier=3), T("Ambience", "ambience", tier=2), T("Elle", "elle", tier=2),
                  T("GTi", "gti", tier=4, perf="warm", gens=("n15",), engines=(E("2.0 GTi", 1998, "petrol", 143, "sr20de"),))),
           excludes=("almera tino",))

ALMERA_TINO = M("Almera Tino", "almera-tino", ("almera tino", "tino"), "mpv", MPV,
                gens=(G("v10", "V10", (2000, 2006), "v10"),), trims=(NI_S, NI_SE, NI_SVE, T("Tekna", "tekna", tier=3)))

PRIMERA = M("Primera", "primera", ("primera",), "family", ("saloon", "hatchback", "estate"),
            gens=(G("p11", "P11", (1996, 2002), *mk(2, "p11"), fl=1999), G("p12", "P12", (2002, 2007), *mk(3, "p12"))),
            trims=(NI_S, NI_SE, NI_SVE, NI_SX, NI_SPORT, T("GX", "gx", tier=1), T("Equation", "equation", tier=1),
                   T("Tekna", "tekna", tier=3), T("Elle", "elle", tier=2), T("Ambience", "ambience", tier=2),
                   T("Ambience Plus", "ambience-plus", "ambience+", tier=2), T("Tekna T-Spec", "t-spec", "t-spec", tier=3),
                   T("GT", "gt", tier=4, perf="warm", gens=("p11",), engines=(E("2.0 GT", 1998, "petrol", 150, "sr20de"),))))

ELGRAND = M("Elgrand", "elgrand", ("elgrand",), "mpv", MPV,
            gens=(G("e50", "E50", (1997, 2002), "e50"), G("e51", "E51", (2002, 2010), "e51"), G("e52", "E52", (2010, 2026), "e52")),
            trims=(T("Highway Star", "highway-star", "highway star", tier=3), T("Rider", "rider", tier=3), T("V", "v", tier=2)))

SERENA = M("Serena", "serena", ("serena",), "mpv", MPV,
           gens=(G("c23", "C23", (1993, 2001), "c23"), G("c25", "C25", (2005, 2010), "c25"), G("c26", "C26", (2010, 2016), "c26")),
           trims=(T("Highway Star", "highway-star", "highway star", tier=3), T("SE", "se", tier=2)))

FIGARO = M("Figaro", "figaro", ("figaro",), "city", ROADSTER,
           gens=(G("fk10", "FK10", (1991, 1992), "fk10"),),
           trims=(T("Figaro", "base", tier=2), T("Topaz Mist", "topaz-mist", "topaz mist", tier=2),
                  T("Pale Aqua", "pale-aqua", "pale aqua", tier=2), T("Emerald Green", "emerald-green", "emerald green", tier=2),
                  T("Lapis Grey", "lapis-grey", "lapis grey", tier=2)))

STAGEA = M("Stagea", "stagea", ("stagea",), "family", ("estate",),
           gens=(G("wc34", "WC34", (1996, 2001), "wc34"), G("m35", "M35", (2001, 2007), "m35")),
           trims=(T("RS Four", "rs-four", "rs four", "rs4", tier=3, perf="warm"),
                  P("260RS", "260rs", "260rs", "260 rs", "autech 260rs", perf="super", gens=("wc34",),
                    engines=(E("2.6 RB26DETT", 2568, "petrol", 280, "rb26dett"),)),
                  T("25t RS Four", "25t", "25t", "rs four v", tier=3, perf="warm")))

CUBE = M("Cube", "cube", ("cube",), "mpv", MPV,
         gens=(G("z11", "Z11", (2002, 2008), "z11"), G("z12", "Z12", (2010, 2012), "z12")),
         trims=(T("Cube", "base", tier=2), T("Kaizen", "kaizen", tier=3)))

MURANO = M("Murano", "murano", ("murano",), "suv", SUV,
           gens=(G("z50", "Z50", (2005, 2008), "z50"), G("z51", "Z51", (2008, 2015), "z51",
                                                           engines=(E("2.5 dCi", 2488, "diesel", 190), E("3.5 V6", 3498, "petrol", 256)))),
           trims=(T("Murano", "base", tier=3),))

PATHFINDER = M("Pathfinder", "pathfinder", ("pathfinder",), "suv", SUV,
               gens=(G("r51", "R51", (2005, 2012), "r51", fl=2010,
                       engines=(E("2.5 dCi", 2488, "diesel", 174), E("3.0 V6 dCi", 2993, "diesel", 231))),),
               trims=(T("Sport", "sport", tier=2), T("Aventura", "aventura", tier=3), T("Tekna", "tekna", tier=3),
                      T("Acenta", "acenta", tier=2), T("Platinum", "platinum", tier=3)))

PATROL = M("Patrol", "patrol", ("patrol",), "suv", SUV,
           gens=(G("y61", "Y61", (1998, 2010), "y61", "gu"), G("y60", "Y60", (1988, 1998), "y60", "gq")),
           trims=(T("SE", "se", tier=2), T("SVE", "sve", tier=3), T("GR", "gr", tier=2)))

TERRANO = M("Terrano", "terrano", ("terrano", "terrano ii", "terrano 2"), "suv", SUV,
            gens=(G("r20", "R20 (Terrano II)", (1993, 2006), "r20"),),
            trims=(T("SE", "se", tier=2), T("SVE", "sve", tier=3), T("S", "s", tier=1), T("Sport", "sport", tier=2)))

PIXO = M("Pixo", "pixo", ("pixo",), "city", HATCH, gens=(G("ua0", "Mk1", (2009, 2013), *mk(1)),),
         trims=(T("Visia", "visia", tier=1), T("Acenta", "acenta", tier=2), T("N-Tec", "n-tec", "ntec", tier=3)))

ARIYA = M("Ariya", "ariya", ("ariya",), "suv", SUV,
          gens=(G("fe0", "Mk1", (2022, 2026), *mk(1), engines=(E("63kWh", None, "electric", 218), E("87kWh", None, "electric", 242),
                                                               E("87kWh e-4orce", None, "electric", 306, "e-4orce"))),),
          trims=(T("Advance", "advance", tier=2), T("Engage", "engage", tier=1), T("Evolve", "evolve", tier=3),
                 T("Evolve+", "evolve-plus", "evolve+", tier=3), T("Nismo", "nismo", tier=4, perf="hot")))

NV200 = M("NV200", "nv200", ("nv200", "nv 200", "e-nv200", "env200", "e nv200"), "van", VAN,
          gens=(G("m20", "M20", (2009, 2022), "m20", engines=(E("1.5 dCi", 1461, "diesel", 90), E("Electric", None, "electric", 109))),),
          trims=(T("SE", "se", tier=2), T("Acenta", "acenta", tier=2), T("Tekna", "tekna", tier=3), T("Visia", "visia", tier=1),
                 T("Combi", "combi", tier=2), T("Evalia", "evalia", tier=3)))

NV250 = M("NV250", "nv250", ("nv250", "nv 250"), "van", VAN, gens=(G("x61", "X61", (2019, 2021), "x61"),),
          trims=(T("Visia", "visia", tier=1), T("Acenta", "acenta", tier=2), T("Tekna", "tekna", tier=3)))

NV300 = M("NV300", "nv300", ("nv300", "nv 300"), "van", VAN, gens=(G("x82", "X82", (2016, 2021), "x82"),),
          trims=(T("Visia", "visia", tier=1), T("Acenta", "acenta", tier=2), T("Tekna", "tekna", tier=3)))

NV400 = M("NV400", "nv400", ("nv400", "nv 400"), "van", VAN, gens=(G("x62", "X62", (2011, 2021), "x62"),),
          trims=(T("SE", "se", tier=2), T("Tekna", "tekna", tier=3)))

PRIMASTAR = M("Primastar", "primastar", ("primastar",), "van", VAN,
              gens=(G("x83", "X83", (2002, 2014), "x83"), G("x82", "X82", (2021, 2026), "x82")),
              trims=(T("SE", "se", tier=2), T("Acenta", "acenta", tier=2), T("Tekna", "tekna", tier=3), T("Visia", "visia", tier=1)))

INTERSTAR = M("Interstar", "interstar", ("interstar",), "van", VAN,
              gens=(G("x70", "X70", (2003, 2010), "x70"), G("x62", "X62", (2022, 2026), "x62")),
              trims=(T("SE", "se", tier=2), T("Acenta", "acenta", tier=2), T("Tekna", "tekna", tier=3)))

TOWNSTAR = M("Townstar", "townstar", ("townstar",), "van", VAN,
             gens=(G("xfk", "Mk1", (2022, 2026), *mk(1)),),
             trims=(T("Visia", "visia", tier=1), T("Acenta", "acenta", tier=2), T("Tekna", "tekna", tier=3)))

CABSTAR = M("Cabstar", "cabstar", ("cabstar",), "van", VAN, gens=(G("f24", "F24", (2006, 2013), "f24"),),
            trims=(T("Tipper", "tipper", tier=1), T("Dropside", "dropside", tier=1)))

NISSAN = Make("Nissan", "nissan", aliases=("nissan", "datsun"), models=(
    MICRA, NOTE, JUKE, QASHQAI, QASHQAI_PLUS_2, X_TRAIL, LEAF, NISSAN_350Z, NISSAN_370Z, NISSAN_300ZX, GT_R, SKYLINE,
    SILVIA, NISSAN_200SX, NISSAN_180SX, NAVARA, PULSAR, ALMERA, ALMERA_TINO, PRIMERA, ELGRAND, SERENA, FIGARO,
    STAGEA, CUBE, MURANO, PATHFINDER, PATROL, TERRANO, PIXO, ARIYA, NV200, NV250, NV300, NV400, PRIMASTAR,
    INTERSTAR, TOWNSTAR, CABSTAR,
))

# =====================================================================================
# INFINITI
# =====================================================================================

IN_TRIMS = (T("SE", "se", tier=2), T("GT", "gt", tier=3, excludes=("gt premium", "gt-premium")),
            T("GT Premium", "gt-premium", "gt premium", tier=3), T("Premium", "premium", tier=3, excludes=("gt premium", "premium tech")),
            T("Premium Tech", "premium-tech", "premium tech", tier=3), T("Sport", "sport", tier=4, excludes=("sport tech", "red sport")),
            T("Sport Tech", "sport-tech", "sport tech", tier=4), T("S", "s", tier=4), T("Luxe", "luxe", tier=2),
            T("Business Executive", "business-executive", "business executive", tier=2),
            T("Executive", "executive", tier=3), T("City Black", "city-black", "city black", tier=3))

Q30 = M("Q30", "q30", ("q30",), "small-family", HATCH,
        gens=(G("h15", "H15", (2016, 2019), "h15", engines=(E("1.5d", 1461, "diesel", 109), E("2.2d", 2143, "diesel", 170),
                                                            E("1.6t", 1595, "petrol", 122), E("2.0t", 1991, "petrol", 211))),),
        trims=IN_TRIMS)
QX30 = M("QX30", "qx30", ("qx30",), "suv", SUV, gens=(G("h15", "H15", (2016, 2019), "h15"),), trims=IN_TRIMS)
Q50 = M("Q50", "q50", ("q50",), "exec", ("saloon",),
        gens=(G("v37", "V37", (2013, 2019), "v37", engines=(E("2.2d", 2143, "diesel", 170), E("3.5 Hybrid", 3498, "hybrid", 364),
                                                            E("2.0t", 1991, "petrol", 211))),),
        trims=IN_TRIMS + (P("Red Sport 400", "red-sport-400", "red sport 400", "red sport", gens=("v37",),
                            engines=(E("3.0t V6", 2997, "petrol", 405, "vr30ddtt"),)),))
Q60 = M("Q60", "q60", ("q60",), "sports", COUPE,
        gens=(G("cv37", "CV37", (2016, 2019), "cv37", engines=(E("2.0t", 1991, "petrol", 211),)),),
        trims=IN_TRIMS + (P("Red Sport 400", "red-sport-400", "red sport 400", "red sport", gens=("cv37",),
                            engines=(E("3.0t V6", 2997, "petrol", 405, "vr30ddtt"),)),))
Q70 = M("Q70", "q70", ("q70", "m30d", "m35h", "m37"), "exec", ("saloon",),
        gens=(G("y51", "Y51 (M/Q70)", (2010, 2018), "y51", engines=(E("3.0d V6", 2993, "diesel", 238, "m30d"),
                                                                  E("3.5 Hybrid", 3498, "hybrid", 364, "m35h"),
                                                                  E("2.2d", 2143, "diesel", 170))),),
        trims=IN_TRIMS)
QX50 = M("QX50", "qx50", ("qx50", "ex37", "ex30d"), "suv", SUV,
         gens=(G("j50", "J50 (EX)", (2010, 2017), "j50"),), trims=IN_TRIMS)
QX70 = M("QX70", "qx70", ("qx70", "fx", "fx30d", "fx37", "fx50", "fx35", "fx45"), "suv", SUV,
         gens=(G("s50", "S50 (FX)", (2004, 2008), "s50"), G("s51", "S51 (FX/QX70)", (2009, 2017), "s51",
                                                             engines=(E("3.0d V6", 2993, "diesel", 238, "fx30d"),
                                                                      E("3.7 V6", 3696, "petrol", 320, "fx37"),
                                                                      E("5.0 V8", 5026, "petrol", 390, "fx50")))),
         trims=IN_TRIMS)
G37 = M("G37", "g37", ("g37", "g 37", "q60 coupe", "g37s"), "sports", ("coupe", "convertible", "saloon"),
        gens=(G("v36", "V36", (2009, 2013), "v36", engines=(E("3.7 V6", 3696, "petrol", 320, "vq37vhr"),)),),
        trims=IN_TRIMS)

INFINITI = Make("Infiniti", "infiniti", aliases=("infiniti", "infinity"), models=(Q30, QX30, Q50, Q60, Q70, QX50, QX70, G37))

# =====================================================================================
# MAZDA
# =====================================================================================

MZ_TS = T("TS", "ts", tier=1, excludes=("ts2",))
MZ_TS2 = T("TS2", "ts2", tier=2)
MZ_S = T("S", "s", tier=1)
MZ_SE = T("SE", "se", tier=2, excludes=("se-l", "se l", "sel"))
MZ_SEL = T("SE-L", "se-l", "se l", "sel", "se-l nav", "se-l lux", "se-l nav+", tier=3)
MZ_SPORT = T("Sport", "sport", tier=3, excludes=("gt sport", "gt-sport", "sport nav", "sport lux", "sport black",
                                                 "sport tech", "sport venture"))
MZ_SPORT_NAV = T("Sport Nav", "sport-nav", "sport nav", "sport nav+", "sport nav plus", "sport lux", tier=3)
MZ_SPORT_BLACK = T("Sport Black", "sport-black", "sport black", tier=3)
MZ_GT_SPORT = T("GT Sport", "gt-sport", "gt sport", "gt sport nav", "gt sport tech", "gt sport nav+", tier=3)
MZ_TAMURA = T("Tamura", "tamura", tier=2)
MZ_TAKUYA = T("Takuya", "takuya", tier=3)
MZ_TAKUMI = T("Takumi", "takumi", tier=3)
MZ_KURO = T("Kuro", "kuro", tier=3)
MZ_HOMURA = T("Homura", "homura", tier=3)
MZ_SKYACTIV = T("SE-L Lux", "se-l-lux", "se-l lux", "sel lux", tier=3)
MZ_EXCL = T("Exclusive-Line", "exclusive-line", "exclusive line", tier=3)
MZ_PRIME = T("Prime-Line", "prime-line", "prime line", tier=1)
MZ_CENTRE = T("Centre-Line", "centre-line", "centre line", "center line", tier=2)
MZ_GT = T("GT", "gt", tier=3, excludes=("gt sport", "gt-sport"))
MZ_TAKAMI = T("Takami", "takami", tier=3)
MZ_VENTURE = T("Venture Edition", "venture-edition", "venture edition", "venture", tier=3)
MZ_BLACK_TECH = T("Black Tech Edition", "black-tech-edition", "black tech edition", tier=3)
MZ_ICON = T("Icon", "icon", tier=2)
MZ_HOMURA_PLUS = T("Homura Plus", "homura-plus", "homura plus", tier=3)
MZ_AGILE = T("Agile", "agile", tier=2)
MZ_EXCLUSIVE = T("Exclusive", "exclusive", tier=3, excludes=("exclusive-line", "exclusive line"))
MZ_LADDER = (MZ_TS, MZ_TS2, MZ_S, MZ_SE, MZ_SEL, MZ_SPORT, MZ_SPORT_NAV, MZ_SPORT_BLACK, MZ_GT_SPORT, MZ_TAMURA, MZ_TAKUYA,
             MZ_TAKUMI, MZ_KURO, MZ_HOMURA, MZ_SKYACTIV, MZ_EXCL, MZ_PRIME, MZ_CENTRE, MZ_GT, MZ_VENTURE, MZ_BLACK_TECH)

MAZDA2 = M(
    "Mazda2", "mazda2", ("mazda2", "mazda 2", "mazda-2", "demio"), "supermini", HATCH,
    gens=(G("dy", "DY", (2003, 2007), *mk(1, "dy"), fl=2005,
            engines=(E("1.25", 1242, "petrol", 75), E("1.4", 1388, "petrol", 80), E("1.6", 1598, "petrol", 100),
                     E("1.4 D", 1399, "diesel", 68))),
          G("de", "DE", (2007, 2015), *mk(2, "de"), fl=2010,
            engines=(E("1.3", 1349, "petrol", 75), E("1.3 86", 1349, "petrol", 86), E("1.5", 1498, "petrol", 103),
                     E("1.4 D", 1399, "diesel", 68), E("1.6 D", 1560, "diesel", 95))),
          G("dj", "DJ", (2015, 2024), *mk(3, "dj"), fl=2020,
            engines=(E("1.5 Skyactiv-G 75", 1496, "petrol", 75, "skyactiv-g"), E("1.5 Skyactiv-G 90", 1496, "petrol", 90),
                     E("1.5 Skyactiv-G 115", 1496, "petrol", 115), E("1.5 Skyactiv-D", 1499, "diesel", 105, "skyactiv-d"))),
          G("xp210", "Mazda2 Hybrid (XP210)", (2022, 2026), "hybrid", "mazda2 hybrid",
            engines=(E("1.5 Hybrid", 1490, "hybrid", 116),))),
    trims=MZ_LADDER + (MZ_AGILE, MZ_EXCLUSIVE, MZ_HOMURA_PLUS, T("Pure", "pure", tier=1), T("Select", "select", tier=2),
                       T("Capella", "capella", tier=2), T("Sport Venture", "sport-venture", "sport venture", tier=3),
                       T("Antares", "antares", tier=2), T("Kanjo", "kanjo", tier=3), T("Sakura", "sakura", tier=3),
                       T("Red Edition", "red-edition", "red edition", tier=3)),
)

_MPS3 = (E("2.3 MZR DISI Turbo", 2261, "petrol", 260, "mzr", "disi", "l3-vdt"),)
MAZDA3 = M(
    "Mazda3", "mazda3", ("mazda3", "mazda 3", "mazda-3", "axela"), "small-family", ("hatchback", "saloon"),
    gens=(G("bk", "BK", (2004, 2009), *mk(1, "bk"), fl=2006,
            engines=(E("1.4", 1349, "petrol", 84), E("1.6", 1598, "petrol", 105), E("2.0", 1999, "petrol", 150),
                     E("1.6 D", 1560, "diesel", 109), E("2.0 D", 1998, "diesel", 143))),
          G("bl", "BL", (2009, 2013), *mk(2, "bl"), fl=2011,
            engines=(E("1.6", 1598, "petrol", 105), E("2.0", 1999, "petrol", 150), E("1.6 D", 1560, "diesel", 115),
                     E("2.2 D", 2184, "diesel", 150))),
          G("bm", "BM", (2013, 2019), *mk(3, "bm", "bn"), fl=2017,
            engines=(E("2.0 Skyactiv-G 120", 1998, "petrol", 120, "skyactiv-g"), E("2.0 Skyactiv-G 165", 1998, "petrol", 165),
                     E("1.5 Skyactiv-D", 1499, "diesel", 105), E("2.2 Skyactiv-D", 2191, "diesel", 150, "skyactiv-d"))),
          G("bp", "BP", (2019, 2026), *mk(4, "bp"), fl=2024,
            engines=(E("2.0 Skyactiv-G 122", 1998, "petrol", 122), E("2.0 Skyactiv-X 180", 1998, "petrol", 180, "skyactiv-x"),
                     E("2.0 e-Skyactiv-X 186", 1998, "petrol", 186, "e-skyactiv x"), E("2.5 e-Skyactiv-G 140", 2488, "petrol", 140),
                     E("1.8 Skyactiv-D", 1759, "diesel", 116)))),
    trims=MZ_LADDER + (MZ_AGILE, MZ_EXCLUSIVE, MZ_HOMURA_PLUS, MZ_ICON, T("Tamura II", "tamura-ii", tier=2) if False else MZ_TAKAMI,
                       T("Sport Lux", "sport-lux", tier=3) if False else T("Kanjo", "kanjo", tier=3),
                       T("Carbon Edition", "carbon-edition", "carbon edition", tier=3), T("Fastback", "fastback", tier=2),
                       P("MPS", "mps", "mps", "mazdaspeed", "mazdaspeed3", "mazdaspeed 3", gens=("bk", "bl"),
                         engines=(replace(_MPS3[0], years=(2006, 2009)), replace(_MPS3[0], label="2.3 MZR DISI Turbo BL",
                                                                                    years=(2009, 2013))))),
    excludes=("cx-3", "cx3", "cx 3"),
)

MAZDA6 = M(
    "Mazda6", "mazda6", ("mazda6", "mazda 6", "mazda-6", "atenza"), "family", ("saloon", "hatchback", "estate"),
    gens=(G("gg", "GG/GY", (2002, 2007), *mk(1, "gg", "gy"), fl=2005,
            engines=(E("1.8", 1798, "petrol", 120), E("2.0", 1999, "petrol", 141), E("2.3", 2261, "petrol", 166),
                     E("2.0 D", 1998, "diesel", 136), E("2.3 MZR DISI Turbo MPS", 2261, "petrol", 260))),
          G("gh", "GH", (2008, 2012), *mk(2, "gh"), fl=2010,
            engines=(E("1.8", 1798, "petrol", 120), E("2.0", 1999, "petrol", 147), E("2.5", 2488, "petrol", 170),
                     E("2.0 D", 1998, "diesel", 140), E("2.2 D", 2184, "diesel", 163))),
          G("gj", "GJ/GL", (2013, 2023), *mk(3, "gj", "gl"), fl=2018,
            engines=(E("2.0 Skyactiv-G 145", 1998, "petrol", 145), E("2.0 Skyactiv-G 165", 1998, "petrol", 165),
                     E("2.5 Skyactiv-G 194", 2488, "petrol", 194), E("2.2 Skyactiv-D 150", 2191, "diesel", 150),
                     E("2.2 Skyactiv-D 175", 2191, "diesel", 175)))),
    trims=MZ_LADDER + (MZ_EXCLUSIVE, MZ_HOMURA_PLUS, MZ_TAKAMI, T("Kanjo", "kanjo", tier=3),
                       T("Sport Nav+", "sport-nav-plus", "sport nav+ tourer", tier=3),
                       P("MPS", "mps", "mps", "mazdaspeed", "mazdaspeed6", "mazdaspeed 6", gens=("gg",),
                         engines=(E("2.3 MZR DISI Turbo", 2261, "petrol", 260, "mzr", "disi", years=(2005, 2007)),))),
    excludes=("cx-60", "cx60", "cx 60"),
)

MX5 = M(
    "MX-5", "mx-5", ("mx-5", "mx5", "mx 5", "eunos", "eunos roadster", "miata", "roadster"), "sports", ("convertible", "coupe"),
    gens=(G("na", "NA (Mk1)", (1989, 1998), *mk(1, "na", "eunos", "eunos roadster"),
            engines=(E("1.6", 1597, "petrol", 115, "b6"), E("1.8", 1839, "petrol", 131, "bp"))),
          G("nb", "NB (Mk2/2.5)", (1998, 2005), *mk(2, "nb", "nbfl", "mk2.5", "mk 2.5", "nb fl"), fl=2001,
            engines=(E("1.6", 1597, "petrol", 110), E("1.8", 1839, "petrol", 146))),
          G("nc", "NC (Mk3)", (2005, 2015), *mk(3, "nc", "nc1", "nc2", "nc3", "mk3.5", "roadster coupe", "rc"), fl=2009,
            engines=(E("1.8", 1798, "petrol", 126), E("2.0", 1999, "petrol", 160))),
          G("nd", "ND (Mk4)", (2015, 2026), *mk(4, "nd", "nd2", "rf", "mx-5 rf"), fl=2024,
            engines=(E("1.5 Skyactiv-G", 1496, "petrol", 131), E("2.0 Skyactiv-G 160", 1998, "petrol", 160),
                     E("2.0 Skyactiv-G 184", 1998, "petrol", 184, years=(2018, 2026))))),
    trims=MZ_LADDER + (MZ_ICON, MZ_EXCLUSIVE, MZ_HOMURA_PLUS, T("SE-L Nav", "se-l-nav-mx5", "se-l nav", tier=3) if False else
                       T("Sport Tech", "sport-tech", "sport tech", "sport tech nav", tier=3),
                       T("Arashi", "arashi", tier=3), T("Kizuna", "kizuna", tier=3), T("Kazari", "kazari", tier=3),
                       T("Phoenix", "phoenix", tier=3), T("Monaco", "monaco", tier=3), T("Isola", "isola", tier=3),
                       T("Icon", "icon-nb", "le mans", tier=3) if False else T("Le Mans", "le-mans", "le mans", tier=3),
                       T("Miyako", "miyako", tier=3), T("Z-Sport", "z-sport", "z sport", tier=3), T("Sakura", "sakura", tier=3),
                       T("Niseko", "niseko", tier=3), T("Indiana", "indiana", tier=3), T("Harumi", "harumi", tier=3),
                       T("Roadster Coupe", "roadster-coupe", "roadster coupe", "powered hardtop", tier=3, gens=("nc",)),
                       T("Sport Venture", "sport-venture", "sport venture", tier=3),
                       P("BBR Turbo", "bbr-turbo", "bbr turbo", "bbr", gens=("na",),
                         engines=(E("1.6 BBR Turbo", 1597, "petrol", 150, years=(1991, 1993)),)),
                       P("Mazdaspeed", "mazdaspeed", "mazdaspeed", "mx-5 turbo", gens=("nb",),
                         engines=(E("1.8 Turbo", 1839, "petrol", 180, years=(2004, 2005)),)),
                       P("25th Anniversary", "25th-anniversary", "25th anniversary", perf="warm", gens=("nc",),
                         engines=(E("2.0", 1999, "petrol", 160, years=(2014, 2015)),)),
                       P("30th Anniversary", "30th-anniversary", "30th anniversary", perf="warm", gens=("nd",),
                         engines=(E("2.0 Skyactiv-G 184", 1998, "petrol", 184, years=(2019, 2019)),)),
                       P("35th Anniversary", "35th-anniversary", "35th anniversary", perf="warm", gens=("nd",),
                         engines=(E("2.0 Skyactiv-G 184", 1998, "petrol", 184, years=(2024, 2025)),)),
                       P("20th Anniversary", "20th-anniversary", "20th anniversary", perf="warm", gens=("nc",),
                         engines=(E("1.8", 1798, "petrol", 126), E("2.0", 1999, "petrol", 160)))),
)

RX7 = M("RX-7", "rx-7", ("rx-7", "rx7", "rx 7", "efini"), "sports", COUPE,
        gens=(G("fc", "FC", (1985, 1992), *mk(2, "fc", "fc3s"), engines=(E("1.3 13B Turbo", 1308, "petrol", 200, "13b"),)),
              G("fd", "FD", (1992, 2002), *mk(3, "fd", "fd3s"), engines=(E("1.3 13B-REW Twin Turbo", 1308, "petrol", 280, "13b-rew", "13b"),))),
        trims=(T("Type R", "type-r", "type r", tier=3, perf="hot", excludes=("type rs", "type rb", "type r bathurst")),
               T("Type RS", "type-rs", "type rs", tier=3, perf="hot"), T("Type RB", "type-rb", "type rb", tier=2, perf="hot"),
               T("Type R Bathurst", "bathurst", "bathurst", tier=3, perf="hot"), T("Turbo II", "turbo-ii", "turbo ii", tier=3, perf="hot"),
               P("Spirit R", "spirit-r", "spirit r", "spiritr", perf="super", gens=("fd",),
                 engines=(E("1.3 13B-REW Twin Turbo", 1308, "petrol", 280, "13b-rew", years=(2002, 2002)),))))

RX8 = M("RX-8", "rx-8", ("rx-8", "rx8", "rx 8"), "sports", COUPE,
        gens=(G("se3p", "SE3P", (2003, 2012), "se3p", "renesis", fl=2008,
                engines=(E("1.3 Renesis 192", 1308, "petrol", 192, "renesis", "192"), E("1.3 Renesis 231", 1308, "petrol", 231, "renesis", "231"))),),
        trims=(T("RX-8 192", "192", "192", "192ps", tier=2, perf="warm"), T("RX-8 231", "231", "231", "231ps", "hi power", tier=3, perf="hot"),
               T("PZ", "pz", tier=3, perf="hot"), T("Nemesis", "nemesis", tier=3, perf="hot"), T("Kuro", "kuro", tier=3, perf="hot"),
               T("Evolve", "evolve", tier=3, perf="hot"), T("Shinka", "shinka", tier=3, perf="hot"),
               T("R3", "r3", tier=4, perf="hot"), T("40th Anniversary", "40th-anniversary", "40th anniversary", tier=3, perf="hot")))

CX3 = M("CX-3", "cx-3", ("cx-3", "cx3", "cx 3"), "suv", SUV,
        gens=(G("dk", "DK", (2015, 2021), *mk(1, "dk"), fl=2018,
                engines=(E("2.0 Skyactiv-G 120", 1998, "petrol", 120), E("2.0 Skyactiv-G 150", 1998, "petrol", 150),
                         E("1.5 Skyactiv-D", 1499, "diesel", 105), E("1.8 Skyactiv-D", 1759, "diesel", 115))),),
        trims=MZ_LADDER + (T("Red Edition", "red-edition", "red edition", tier=3), T("Exclusive", "exclusive", tier=3,
                                                                                    excludes=("exclusive-line",))))

CX30 = M("CX-30", "cx-30", ("cx-30", "cx30", "cx 30"), "suv", SUV,
         gens=(G("dm", "DM", (2019, 2026), *mk(1, "dm"), engines=(E("2.0 Skyactiv-G 122", 1998, "petrol", 122),
                                                                  E("2.0 Skyactiv-X 180", 1998, "petrol", 180, "skyactiv-x"),
                                                                  E("2.5 e-Skyactiv-G 140", 2488, "petrol", 140))),),
         trims=MZ_LADDER + (T("Exclusive", "exclusive", tier=3, excludes=("exclusive-line",)), T("Nagisa", "nagisa", tier=3),
                            T("Carbon Edition", "carbon-edition", "carbon edition", tier=3)))

CX5 = M("CX-5", "cx-5", ("cx-5", "cx5", "cx 5"), "suv", SUV,
        gens=(G("ke", "KE", (2012, 2017), *mk(1, "ke"), fl=2015,
                engines=(E("2.0 Skyactiv-G 165", 1998, "petrol", 165), E("2.2 Skyactiv-D 150", 2191, "diesel", 150),
                         E("2.2 Skyactiv-D 175", 2191, "diesel", 175))),
              G("kf", "KF", (2017, 2026), *mk(2, "kf"), fl=2022,
                engines=(E("2.0 Skyactiv-G 165", 1998, "petrol", 165), E("2.5 Skyactiv-G 194", 2488, "petrol", 194),
                         E("2.2 Skyactiv-D 150", 2191, "diesel", 150), E("2.2 Skyactiv-D 184", 2191, "diesel", 184))),
              G("kg", "Mk3", (2026, 2026), *mk(3))),
        trims=MZ_LADDER + (T("Newground", "newground", tier=3), T("Exclusive", "exclusive", tier=3, excludes=("exclusive-line",)),
                           T("Sport Edition", "sport-edition", "sport edition", tier=3), T("Kuro Edition", "kuro-edition", tier=3)))

CX60 = M("CX-60", "cx-60", ("cx-60", "cx60", "cx 60"), "suv", SUV,
         gens=(G("kh", "KH", (2022, 2026), *mk(1), engines=(E("2.5 e-Skyactiv PHEV", 2488, "plugin-hybrid", 327, "phev"),
                                                            E("3.3 e-Skyactiv D 200", 3283, "diesel", 200),
                                                            E("3.3 e-Skyactiv D 254", 3283, "diesel", 254))),),
         trims=(MZ_EXCL, MZ_HOMURA, MZ_TAKUMI, T("Exclusive-Line", "exclusive-line", tier=2) if False else MZ_PRIME,
                T("Homura Plus", "homura-plus", "homura plus", tier=3)))

CX80 = M("CX-80", "cx-80", ("cx-80", "cx80", "cx 80"), "suv", SUV,
         gens=(G("kl", "Mk1", (2024, 2026), *mk(1)),), trims=(MZ_EXCL, MZ_HOMURA, MZ_TAKUMI))

CX7 = M("CX-7", "cx-7", ("cx-7", "cx7", "cx 7"), "suv", SUV,
        gens=(G("er", "ER", (2007, 2012), *mk(1, "er"), engines=(E("2.3 Turbo", 2261, "petrol", 260), E("2.2 D", 2184, "diesel", 173))),),
        trims=(MZ_SPORT, MZ_SPORT_NAV, MZ_SEL))

MX30 = M("MX-30", "mx-30", ("mx-30", "mx30", "mx 30"), "suv", SUV,
         gens=(G("dr", "DR", (2020, 2026), *mk(1), engines=(E("Electric", None, "electric", 145, "e-skyactiv"),
                                                            E("R-EV", 830, "plugin-hybrid", 170, "r-ev"))),),
         trims=(MZ_SPORT_NAV, MZ_GT_SPORT, MZ_PRIME, MZ_EXCL, MZ_HOMURA, MZ_TAKUMI,
                T("First Edition", "first-edition", "first edition", tier=3), T("Makoto", "makoto", tier=3),
                T("Edition R", "edition-r", "edition r", tier=3)))

MAZDA5 = M("Mazda5", "mazda5", ("mazda5", "mazda 5", "mazda-5", "premacy"), "mpv", MPV,
           gens=(G("cp", "Premacy (CP)", (1999, 2005), "cp"), G("cr", "CR", (2005, 2010), "cr", fl=2008),
                 G("cw", "CW", (2010, 2015), "cw")),
           trims=MZ_LADDER + (T("Venture", "venture-5", "venture edition 5", tier=3) if False else T("Activematic", "activematic"),))

MAZDA323 = M("323", "323", ("323", "323f", "familia"), "small-family", ("hatchback", "saloon", "estate"),
             gens=(G("bj", "BJ", (1998, 2003), "bj"), G("ba", "BA", (1994, 1998), "ba")),
             trims=(MZ_TS, MZ_TS2, T("GSi", "gsi", tier=3), T("Sportive", "sportive", tier=3), T("LXi", "lxi", tier=1)))

MAZDA626 = M("626", "626", ("626",), "family", ("saloon", "hatchback", "estate"),
             gens=(G("gf", "GF/GW", (1997, 2002), "gf", "gw"), G("ge", "GE", (1992, 1997), "ge")),
             trims=(MZ_TS, MZ_TS2, T("GSi", "gsi", tier=3), T("Sport", "sport", tier=3), T("Execellence", "excellence", tier=3)))

MAZDA121 = M("121", "121", ("121",), "supermini", HATCH,
             gens=(G("dw", "DW", (1996, 2003), "dw"),), trims=(T("Studio", "studio"), T("Cruise", "cruise"), T("LXi", "lxi")))

TRIBUTE = M("Tribute", "tribute", ("tribute",), "suv", SUV, gens=(G("ep", "EP", (2001, 2004), "ep"),),
            trims=(T("Tribute", "base"),))

BT50 = M("BT-50", "bt-50", ("bt-50", "bt50", "bt 50"), "van", PICKUP,
         gens=(G("j97m", "Mk1", (2006, 2011), *mk(1)), G("tf", "Mk3", (2021, 2025), *mk(3))),
         trims=(T("TS", "ts", tier=1), T("TS2", "ts2", tier=2), T("Raptor", "raptor-trim", "raptor", tier=3),
                T("Double Cab", "double-cab", "double cab", tier=2)))

MZ_BONGO = M("Bongo", "bongo", ("bongo", "bongo friendee", "friendee"), "mpv", MPV,
             gens=(G("sg", "Friendee (SG)", (1995, 2005), "sg", "sgl5", "sgle", "sgl3", "sgew"),),
             trims=(T("Auto Free Top", "auto-free-top", "auto free top", "afT", "aft", "elevating roof", tier=3),
                    T("City Runner", "city-runner", "city runner", tier=2), T("Aero", "aero", tier=3),
                    T("Hi-Roof", "hi-roof", "high roof", tier=2), T("RS-V", "rs-v", tier=3)))

MX3 = M("MX-3", "mx-3", ("mx-3", "mx3", "mx 3"), "sports", COUPE, gens=(G("ec", "EC", (1991, 1998), "ec"),),
        trims=(T("1.6i", "1-6i", "1.6i", tier=2), T("V6", "v6", "1.8 v6", tier=3, perf="warm")))

XEDOS = M("Xedos", "xedos", ("xedos", "xedos 6", "xedos 9", "xedos6", "xedos9"), "exec", ("saloon",),
          gens=(G("ca", "CA", (1992, 2002), "ca"),), trims=(T("SE", "se"), T("V6", "v6", tier=3)))

MAZDA = Make("Mazda", "mazda", aliases=("mazda",), models=(
    MAZDA2, MAZDA3, MAZDA6, MX5, RX7, RX8, CX3, CX30, CX5, CX60, CX80, CX7, MX30, MAZDA5, MAZDA323, MAZDA626,
    MAZDA121, TRIBUTE, BT50, MZ_BONGO, MX3, XEDOS,
))
