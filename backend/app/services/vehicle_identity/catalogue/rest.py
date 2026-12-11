"""
catalogue/rest.py

UK catalogue data for the "rest" make group: Hyundai, Kia, Genesis, MG, Rover,
Land Rover, Jaguar, Tesla, Polestar, Chevrolet, Saab, SsangYong, Lotus, Alpine,
Daihatsu, Proton, Dodge, Chrysler, Cadillac, Lamborghini, Ferrari, Maserati,
Bentley, Rolls-Royce, Aston Martin, McLaren, the recent Chinese brands sold in the
UK (LEVC, BYD, Omoda, Jaecoo, Leapmotor, Ora, Xpeng) and the light-commercial makes
Isuzu, Iveco and LDV.

Pure data following the conventions in ../schema.py. The small helpers below only
build Engine / Generation / Trim / Model values; they hold no logic of their own.

Notes on choices made here:
- Each Range Rover family member (Range Rover, Sport, Evoque, Velar) is its own Model
  and carries excludes so "Range Rover Sport" never decodes as Range Rover.
- MG's ZS name was used twice (Rover-era saloon 2001-2005, SAIC SUV 2017+): one Model
  with a "rover-era" generation, trims restricted by generation.
- Kia's numbered trims ("2", "3") are matched by regex next to the model name or
  between the engine size and a body/gearbox word, never as a bare digit.
- Electric versions sold under the same name (Kona Electric, e-Niro, ZS EV) are
  engines of the model (fuel "electric"), not separate models.
"""
import re

from app.services.vehicle_identity.schema import Engine, Generation, Make, Model, Trim

_ROMAN = {1: "i", 2: "ii", 3: "iii", 4: "iv", 5: "v", 6: "vi", 7: "vii", 8: "viii", 9: "ix"}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("'", "").replace("+", " plus")).strip("-")


def _v(phrase: str) -> tuple[str, ...]:
    """The common spellings of a phrase: "gt-line" → gt-line, gt line, gtline."""
    p = phrase.lower()
    out = [p]
    if "-" in p:
        out += [p.replace("-", " "), p.replace("-", "")]
    elif " " in p and len(p.split()) == 2:
        out += [p.replace(" ", "-"), p.replace(" ", "")]
    return tuple(dict.fromkeys(out))


def _mk(n: int) -> tuple[str, ...]:
    r = _ROMAN[n]
    return (f"mk{n}", f"mk {n}", f"mk{r}", f"mk {r}", f"mark {n}")


def _gen_n(n: int) -> tuple[str, ...]:
    suffix = {1: "st", 2: "nd", 3: "rd"}.get(n, "th")
    return (f"{n}{suffix} gen", f"{n}{suffix} generation", f"gen {n}")


def E(label: str, cc: int | None, fuel: str, ps: int | None = None, *aliases: str,
      years: tuple[int, int] | None = None) -> Engine:
    return Engine(label, cc, fuel, ps, tuple(aliases), years)


def G(slug: str, name: str, years: tuple[int, int], *aliases: str, fl: int | None = None,
      engines: tuple[Engine, ...] = ()) -> Generation:
    return Generation(slug, name, years, tuple(dict.fromkeys(aliases)), fl, tuple(engines))


def T(name: str, *aliases: str, tier: int = 2, slug: str | None = None, perf: str = "std",
      gens: tuple[str, ...] = (), excludes: tuple[str, ...] = (), years: tuple[int, int] | None = None,
      engines: tuple[Engine, ...] = ()) -> Trim:
    """An equipment trim (perf_badge False)."""
    return Trim(name, slug or _slug(name), tuple(dict.fromkeys(aliases or _v(name))), tier, perf, False,
                years, tuple(gens), tuple(engines), tuple(excludes))


def P(name: str, *aliases: str, perf: str = "hot", engines: tuple[Engine, ...] = (),
      slug: str | None = None, gens: tuple[str, ...] = (), excludes: tuple[str, ...] = (),
      years: tuple[int, int] | None = None) -> Trim:
    """A performance derivative (perf_badge True, tier 5)."""
    return Trim(name, slug or _slug(name), tuple(dict.fromkeys(aliases or _v(name))), 5, perf, True,
                years, tuple(gens), tuple(engines), tuple(excludes))


def M(name: str, gens: tuple[Generation, ...], trims: tuple[Trim, ...], bodies: tuple[str, ...],
      segment: str, *aliases: str, excludes: tuple[str, ...] = (), slug: str | None = None) -> Model:
    return Model(name, slug or _slug(name), tuple(dict.fromkeys(aliases or _v(name))), tuple(gens),
                 tuple(trims), tuple(bodies), segment, tuple(excludes))


def one_gen(years: tuple[int, int], *aliases: str, fl: int | None = None,
            engines: tuple[Engine, ...] = ()) -> tuple[Generation, ...]:
    """A model line with a single generation (slug "mk1")."""
    return (G("mk1", "Mk1", years, *(_mk(1) + aliases), fl=fl, engines=engines),)


# Exclusions shared by trims whose name is the start of a longer trim name.
_NOT_N_LINE = ("n line", "n-line", "nline")
_NOT_GT_LINE = ("gt line", "gt-line", "gtline")
_NOT_R_SPORT = ("r-sport", "r sport", "rsport", "r-dynamic", "r dynamic", "rdynamic")


# ---------------------------------------------------------------------------
# Hyundai
# ---------------------------------------------------------------------------

_H_STD = (
    T("Classic", tier=1), T("Comfort", tier=2), T("Style", tier=2), T("Active", tier=2),
    T("GSI", "gsi", tier=1), T("CDX", "cdx", tier=3), T("SE", tier=2), T("SE Nav", *_v("se nav"), tier=3),
    T("Premium", tier=3), T("Premium SE", "premium se", tier=3), T("Premium Nav", "premium nav", tier=3),
    T("Go", "go!", "go se", tier=2), T("Play", tier=2), T("Blue", "blue drive", "bluedrive", tier=1),
    T("S", "s", tier=1), T("SE Connect", "se connect", tier=2), T("Ultimate", tier=3),
    T("Advance", tier=2), T("Edition", tier=2), T("MPi", tier=1),
)


def _h_std(*names: str) -> tuple[Trim, ...]:
    by = {t.name: t for t in _H_STD}
    return tuple(by[n] for n in names)


_H_N_LINE = T("N Line", *_v("n line"), tier=4, excludes=("n line s", "n-line s"))
_H_N_LINE_S = T("N Line S", "n line s", "n-line s", "nline s", tier=4)

HYUNDAI_MODELS = (
    M("i10",
      (G("pa", "Mk1 (PA)", (2008, 2013), *_mk(1), "pa", fl=2011),
       G("ia", "Mk2 (IA)", (2014, 2019), *_mk(2), "ia", fl=2017),
       G("ac3", "Mk3 (AC3)", (2020, 2026), *_mk(3), "ac3", fl=2024)),
      _h_std("Classic", "Comfort", "Style", "Active", "SE", "Premium", "Premium SE", "Blue", "Go", "Play",
             "Advance", "MPi") + (_H_N_LINE, T("Connect", tier=2), T("Turbo Edition", "turbo edition", tier=3)),
      ("hatchback",), "city", "i10", "i 10"),
    M("i20",
      (G("pb", "Mk1 (PB)", (2009, 2014), *_mk(1), "pb", fl=2012),
       G("gb", "Mk2 (GB)", (2015, 2020), *_mk(2), "gb", fl=2018),
       G("bc3", "Mk3 (BC3)", (2020, 2026), *_mk(3), "bc3", fl=2023)),
      _h_std("Classic", "Comfort", "Style", "Active", "SE", "Premium", "Premium SE", "Premium Nav", "Blue", "Go",
             "Play", "SE Connect", "Ultimate", "Advance", "MPi")
      + (_H_N_LINE, T("Turbo Edition", "turbo edition", tier=3),
         P("N", "i20 n", "i20n", "i20 n 1.6", excludes=_NOT_N_LINE, gens=("bc3",),
           engines=(E("1.6 T-GDi N", 1598, "petrol", 204, "t-gdi 204", years=(2021, 2023)),))),
      ("hatchback", "coupe"), "supermini", "i20", "i 20"),
    M("i30",
      (G("fd", "Mk1 (FD)", (2007, 2012), *_mk(1), "fd", fl=2010),
       G("gd", "Mk2 (GD)", (2012, 2017), *_mk(2), "gd", fl=2015),
       G("pd", "Mk3 (PD)", (2017, 2024), *_mk(3), "pd", "pde", fl=2020)),
      _h_std("Classic", "Comfort", "Style", "Active", "SE", "SE Nav", "Premium", "Premium SE", "Blue", "Go",
             "Edition")
      + (_H_N_LINE, _H_N_LINE_S,
         P("Turbo", "i30 turbo", "1.6 t-gdi turbo", "turbo", gens=("gd",),
           excludes=("turbo edition",), perf="warm",
           engines=(E("1.6 T-GDi", 1591, "petrol", 186, "t-gdi 186", years=(2015, 2017)),)),
         P("N", "i30 n", "i30n", gens=("pd",),
           excludes=_NOT_N_LINE + ("n performance", "fastback", "performance pack"),
           engines=(E("2.0 T-GDi N 250", 1998, "petrol", 250, "t-gdi 250", years=(2017, 2020)),)),
         P("N Performance", "n performance", "i30n performance", "i30 n performance", "performance pack",
           gens=("pd",), excludes=("fastback",),
           engines=(E("2.0 T-GDi N 275", 1998, "petrol", 275, "t-gdi 275", years=(2017, 2020)),
                    E("2.0 T-GDi N 280", 1998, "petrol", 280, "t-gdi 280", years=(2021, 2024)))),
         P("Fastback N", "fastback n", "i30 fastback n", "i30n fastback", "i30 n fastback", gens=("pd",),
           engines=(E("2.0 T-GDi N 275", 1998, "petrol", 275, years=(2019, 2020)),
                    E("2.0 T-GDi N 280", 1998, "petrol", 280, years=(2021, 2024))))),
      ("hatchback", "estate", "fastback"), "small-family", "i30", "i 30"),
    M("i40", one_gen((2011, 2019), "vf", fl=2015),
      _h_std("Active", "Style", "SE", "SE Nav", "Premium", "Blue"), ("saloon", "estate"), "family", "i40"),
    M("ix20", one_gen((2010, 2019), "jc", fl=2015),
      _h_std("Classic", "Active", "Style", "SE", "Premium", "Blue") + (T("Black Edition", "black edition", tier=3),),
      ("mpv",), "mpv", "ix20", "ix 20"),
    M("ix35", one_gen((2010, 2015), "lm", fl=2013),
      _h_std("Classic", "Style", "Active", "SE", "Premium", "SE Nav", "Blue") + (T("Go", "go!", tier=2),),
      ("suv",), "suv", "ix35", "ix 35"),
    M("Tucson",
      (G("jm", "Mk1 (JM)", (2004, 2010), *_mk(1), "jm"),
       G("tl", "Mk2 (TL)", (2015, 2020), *_mk(2), "tl", fl=2018),
       G("nx4", "Mk3 (NX4)", (2021, 2026), *_mk(3), "nx4", fl=2024,
         engines=(E("1.6 T-GDi", 1598, "petrol", 150), E("1.6 T-GDi Hybrid", 1598, "hybrid", 230, "hev"),
                  E("1.6 T-GDi Plug-in Hybrid", 1598, "plugin-hybrid", 265, "phev")))),
      _h_std("GSI", "CDX", "S", "SE", "SE Nav", "Premium", "Premium SE", "SE Connect", "Ultimate", "Go", "Blue")
      + (_H_N_LINE, _H_N_LINE_S, T("Sport Edition", "sport edition", tier=3)),
      ("suv",), "suv", "tucson", "tuscon"),
    M("Santa Fe",
      (G("sm", "Mk1 (SM)", (2001, 2006), *_mk(1), "sm"),
       G("cm", "Mk2 (CM)", (2006, 2012), *_mk(2), "cm", fl=2010),
       G("dm", "Mk3 (DM)", (2012, 2018), *_mk(3), "dm", fl=2016),
       G("tm", "Mk4 (TM)", (2018, 2024), *_mk(4), "tm", fl=2021),
       G("mx5", "Mk5 (MX5)", (2024, 2026), *_mk(5), "mx5")),
      _h_std("GSI", "CDX", "Style", "Premium", "Premium SE", "SE", "Ultimate")
      + (T("CDX+", "cdx+", "cdx plus", tier=3), T("Executive", tier=3), T("Calligraphy", tier=3)),
      ("suv",), "suv", "santa fe", "santafe", "santa-fe"),
    M("Kona",
      (G("os", "Mk1 (OS)", (2017, 2023), *_mk(1), "os", fl=2021,
         engines=(E("1.0 T-GDi", 998, "petrol", 120), E("1.6 T-GDi", 1591, "petrol", 177),
                  E("1.6 GDi Hybrid", 1580, "hybrid", 141, "hev"),
                  E("Kona Electric 39kWh", None, "electric", 136, "kona electric", "electric 39kwh", "39kwh"),
                  E("Kona Electric 64kWh", None, "electric", 204, "electric 64kwh", "64kwh", "kona ev"))),
       G("sx2", "Mk2 (SX2)", (2023, 2026), *_mk(2), "sx2",
         engines=(E("1.0 T-GDi", 998, "petrol", 120), E("1.6 GDi Hybrid", 1580, "hybrid", 141, "hev"),
                  E("Kona Electric 48kWh", None, "electric", 156, "48kwh", "kona electric"),
                  E("Kona Electric 65kWh", None, "electric", 218, "65kwh", "kona ev")))),
      _h_std("S", "SE", "SE Connect", "Premium", "Premium SE", "Ultimate", "Play", "Advance")
      + (_H_N_LINE, _H_N_LINE_S,
         P("N", "kona n", gens=("os",), excludes=_NOT_N_LINE,
           engines=(E("2.0 T-GDi N", 1998, "petrol", 280, years=(2021, 2023)),))),
      ("suv",), "suv", "kona"),
    M("Ioniq", one_gen((2016, 2022), "ae", fl=2019,
                       engines=(E("1.6 GDi Hybrid", 1580, "hybrid", 141, "hybrid"),
                                E("1.6 GDi Plug-in", 1580, "plugin-hybrid", 141, "plug-in", "phev"),
                                E("Electric 28kWh", None, "electric", 120, "28kwh"),
                                E("Electric 38kWh", None, "electric", 136, "38kwh"))),
      _h_std("SE", "Premium", "Premium SE"), ("hatchback",), "small-family", "ioniq",
      excludes=("ioniq 5", "ioniq5", "ioniq 6", "ioniq6", "ioniq 9")),
    M("Ioniq 5", one_gen((2021, 2026), "ne", fl=2024,
                         engines=(E("58kWh RWD", None, "electric", 170, "58kwh"),
                                  E("73kWh RWD", None, "electric", 218, "73kwh"),
                                  E("77kWh AWD", None, "electric", 325, "77kwh", "awd"),
                                  E("84kWh", None, "electric", 229, "84kwh"))),
      _h_std("SE Connect", "Premium", "Ultimate")
      + (T("Project 45", "project 45", tier=3), _H_N_LINE,
         P("N", "ioniq 5 n", "ioniq5 n", "ioniq 5n", perf="super", excludes=_NOT_N_LINE,
           engines=(E("84kWh N", None, "electric", 650, years=(2024, 2026)),))),
      ("suv", "hatchback"), "suv", "ioniq 5", "ioniq5"),
    M("Ioniq 6", one_gen((2022, 2026), "ce",
                         engines=(E("53kWh RWD", None, "electric", 151), E("77kWh RWD", None, "electric", 229),
                                  E("77kWh AWD", None, "electric", 325))),
      _h_std("Premium", "Ultimate") + (T("First Edition", "first edition", tier=3), _H_N_LINE),
      ("saloon",), "family", "ioniq 6", "ioniq6"),
    M("Ioniq 9", one_gen((2025, 2026)), _h_std("Premium", "Ultimate") + (T("Calligraphy", tier=3),),
      ("suv",), "suv", "ioniq 9", "ioniq9"),
    M("Bayon", one_gen((2021, 2026), "bc3 cuv", fl=2024),
      _h_std("SE Connect", "Premium", "Ultimate"), ("suv",), "suv", "bayon"),
    M("Getz", one_gen((2002, 2009), "tb", fl=2005),
      _h_std("GSI", "CDX", "Blue") + (T("Cool", tier=1), T("Ice", tier=1), T("Sport", tier=2)),
      ("hatchback",), "supermini", "getz"),
    M("Coupe",
      (G("rd", "Mk1 (RD)", (1996, 2002), *_mk(1), "rd", "tiburon", fl=1999),
       G("gk", "Mk2 (GK)", (2002, 2009), *_mk(2), "gk", fl=2007)),
      (T("SE", tier=2), T("S", "s", tier=1), T("SII", "sii", "s ii", tier=2), T("SIII", "siii", "s iii", tier=3),
       T("TSIII", "tsiii", tier=3), T("F2 Evolution", "f2 evolution", "f2", tier=3),
       T("V6", "v6", tier=3, engines=(E("2.7 V6", 2656, "petrol", 165),))),
      ("coupe",), "sports", "coupe", "hyundai coupe",
      excludes=("fastback", "veloster", "i30", "i 30", "i20", "i 20", "genesis", "accent")),
    M("Veloster", one_gen((2012, 2015), "fs"),
      (T("Veloster", "veloster 1.6", tier=1), T("Sport", tier=2),
       P("Turbo", "veloster turbo", "turbo", perf="warm",
         engines=(E("1.6 T-GDi", 1591, "petrol", 186, years=(2013, 2015)),))),
      ("hatchback",), "sports", "veloster"),
    M("Accent", (G("x3", "Mk2 (X3)", (1995, 2000), *_mk(2), "x3"), G("lc", "Mk3 (LC)", (2000, 2006), *_mk(3), "lc")),
      _h_std("GSI", "CDX") + (T("Si", tier=2), T("LS", tier=2)), ("hatchback", "saloon"), "supermini", "accent"),
    M("Amica", one_gen((1999, 2008)), _h_std("Classic", "GSI", "CDX") + (T("Si", tier=2),),
      ("hatchback",), "city", "amica"),
    M("Atoz", one_gen((1998, 2003)), _h_std("GSI") + (T("Si", tier=2),), ("hatchback",), "city", "atoz"),
    M("Lantra", one_gen((1995, 2000), "j2"), _h_std("GSI", "CDX"), ("saloon", "estate"), "small-family", "lantra"),
    M("Elantra", (G("xd", "XD", (2001, 2006), *_mk(3), "xd"),), _h_std("GSI", "CDX") + (T("SE", tier=2),),
      ("hatchback", "saloon"), "small-family", "elantra"),
    M("Matrix", one_gen((2001, 2010), "fc", fl=2008), _h_std("GSI", "CDX", "Classic", "Comfort", "Style"),
      ("mpv",), "mpv", "matrix"),
    M("Sonata", (G("ef", "EF", (1998, 2005), "ef"), G("nf", "NF", (2005, 2010), "nf")),
      _h_std("GSI", "CDX") + (T("V6", "v6", tier=3),), ("saloon",), "family", "sonata"),
    M("XG", one_gen((1999, 2005)), (T("XG30", "xg30", "xg 30", tier=3),), ("saloon",), "exec", "xg", "xg30"),
    M("Trajet", one_gen((2000, 2008)), _h_std("GSI", "CDX"), ("mpv",), "mpv", "trajet"),
    M("Terracan", one_gen((2002, 2008)), _h_std("CDX") + (T("Classic", tier=1),), ("suv",), "suv", "terracan"),
    M("i800", one_gen((2008, 2019), "tq", fl=2018), _h_std("Style", "Premium", "SE"), ("mpv",), "mpv", "i800", "i 800"),
    M("iLoad", one_gen((2008, 2019), "tq", fl=2018), (T("SE", tier=2), T("S", "s", tier=1)), ("van",), "van",
      "iload", "i load", "i-load", "h1", "h-1"),
    M("Nexo", one_gen((2019, 2026)), _h_std("Premium"), ("suv",), "suv", "nexo"),
    M("Inster", one_gen((2025, 2026)), (T("01", "inster 01", tier=1), T("02", "inster 02", tier=2), T("03", "inster 03", tier=3),
                                        T("Cross", tier=3)),
      ("hatchback",), "city", "inster"),
)

# ---------------------------------------------------------------------------
# Genesis
# ---------------------------------------------------------------------------

_GEN_STD = (T("Premium", tier=2), T("Luxury", tier=3), T("Sport", tier=4), T("Sport Plus", "sport plus", tier=4),
            T("Innovation", tier=3), T("Creator", tier=3))
GENESIS_MODELS = (
    M("G70", one_gen((2021, 2025), "ik", engines=(E("2.0T", 1998, "petrol", 245), E("2.2D", 2199, "diesel", 200))),
      _GEN_STD, ("saloon", "estate"), "exec", "g70", "g70 shooting brake"),
    M("G80", (G("rg3", "RG3", (2021, 2026), "rg3",
                engines=(E("2.5T", 2497, "petrol", 304), E("2.2D", 2199, "diesel", 210),
                         E("Electrified 87kWh", None, "electric", 370, "electrified"))),),
      _GEN_STD, ("saloon",), "exec", "g80", "electrified g80"),
    M("GV60", one_gen((2022, 2026), engines=(E("77kWh", None, "electric", 229),)),
      _GEN_STD + (P("Performance", "gv60 performance", perf="hot",
                    engines=(E("77kWh AWD Performance", None, "electric", 490),)),),
      ("suv",), "suv", "gv60"),
    M("GV70", one_gen((2021, 2026), engines=(E("2.5T", 2497, "petrol", 304), E("2.2D", 2199, "diesel", 210),
                                             E("Electrified", None, "electric", 490, "electrified"))),
      _GEN_STD, ("suv",), "suv", "gv70"),
    M("GV80", one_gen((2021, 2026), engines=(E("2.5T", 2497, "petrol", 304), E("3.0D", 2996, "diesel", 278))),
      _GEN_STD, ("suv",), "suv", "gv80"),
)


# ---------------------------------------------------------------------------
# Kia
# ---------------------------------------------------------------------------

_KIA_BODY_WORDS = (r"(?:\d\s*dr|\d\s*door|auto|automatic|manual|dct|isg|ecodynamics|hatchback|hatch|estate|"
                   r"sportswagon|sw|air|plus)")
_KIA_ENGINE_WORDS = r"(?:crdi|cvvt|gdi|t-gdi|tgdi|mpi|isg|ecodynamics\+?|mhev|hybrid|phev)?"


def _kia_numbered(model_words: str, *numbers: int) -> tuple[Trim, ...]:
    """Kia's numbered trims (1-4): the digit right after the model name, or between the
    engine size and a body/gearbox word ("1.4 crdi 2 5dr")."""
    trims = []
    for n in numbers:
        aliases = (rf"re:\b(?:{model_words})\s+{n}(?![\d.,])(?!\s+\d(?:\s|$))",
                   rf"re:\b\d\.\d\s*{_KIA_ENGINE_WORDS}\s*{n}\s+{_KIA_BODY_WORDS}\b")
        if n <= 2:
            aliases += (f"{n} air",)
        trims.append(T(str(n), *aliases, tier=min(n, 3)))
    return tuple(trims)


def _kia_kx(*numbers: int) -> tuple[Trim, ...]:
    return tuple(T(f"KX-{n}", f"kx-{n}", f"kx {n}", f"kx{n}", tier=min(n, 3)) for n in numbers)


_K_GT_LINE = T("GT-Line", *_v("gt-line"), tier=4, excludes=("gt-line s", "gt line s", "gtline s"))
_K_GT_LINE_S = T("GT-Line S", "gt-line s", "gt line s", "gtline s", tier=4)
_K_FIRST = T("First Edition", "first edition", tier=3)


def _k(*names: str) -> tuple[Trim, ...]:
    std = {
        "LX": T("LX", tier=1), "GS": T("GS", tier=2), "LS": T("LS", tier=2), "SE": T("SE", tier=2),
        "Strike": T("Strike", tier=1), "Chilli": T("Chilli", tier=2), "Zest": T("Zest", tier=2),
        "VR7": T("VR7", "vr7", "vr-7", tier=3), "SR7": T("SR7", "sr7", "sr-7", tier=3), "City": T("City", tier=1),
        "Halo": T("Halo", tier=2), "Connect": T("Connect", tier=2), "Edition": T("Edition", tier=3),
        "XE": T("XE", tier=1), "XS": T("XS", tier=3), "XT": T("XT", tier=3), "Titan": T("Titan", tier=3),
        "TR": T("TR", tier=3), "Shadow": T("Shadow", tier=3), "X-Line": T("X-Line", *_v("x-line"), tier=3),
        "Air": T("Air", tier=1), "Platinum": T("Platinum", tier=3),
    }
    return tuple(std[n] for n in names)


def _kia_gt(gens: tuple[str, ...], *aliases: str) -> Trim:
    return P("GT", *aliases, "gt", gens=gens, excludes=_NOT_GT_LINE,
             engines=(E("1.6 T-GDi GT 201", 1591, "petrol", 201, "t-gdi 201", years=(2013, 2018)),
                      E("1.6 T-GDi GT 204", 1591, "petrol", 204, "t-gdi 204", years=(2019, 2026))))


KIA_MODELS = (
    M("Picanto",
      (G("sa", "Mk1 (SA)", (2004, 2011), *_mk(1), "sa", fl=2008),
       G("ta", "Mk2 (TA)", (2011, 2017), *_mk(2), "ta", fl=2015),
       G("ja", "Mk3 (JA)", (2017, 2026), *_mk(3), "ja", fl=2020)),
      _kia_numbered("picanto", 1, 2, 3, 4)
      + _k("LX", "GS", "Strike", "Chilli", "Zest", "VR7", "SR7", "City", "Halo", "X-Line", "Shadow")
      + (_K_GT_LINE, _K_GT_LINE_S, T("Chill", tier=1), T("Pulse", tier=2)),
      ("hatchback",), "city", "picanto"),
    M("Rio",
      (G("dc", "Mk1 (DC)", (2000, 2005), *_mk(1), "dc"),
       G("jb", "Mk2 (JB)", (2005, 2011), *_mk(2), "jb", fl=2009),
       G("ub", "Mk3 (UB)", (2011, 2017), *_mk(3), "ub", fl=2015),
       G("yb", "Mk4 (YB)", (2017, 2023), *_mk(4), "yb", fl=2020)),
      _kia_numbered("rio", 1, 2, 3, 4)
      + _k("LX", "GS", "Strike", "Chilli", "Zest", "VR7", "SR7", "Connect", "Edition")
      + (_K_GT_LINE, _K_GT_LINE_S, T("Ice", tier=2), T("Mythos", tier=3), T("Halo", tier=2)),
      ("hatchback", "saloon"), "supermini", "rio"),
    M("Ceed",
      (G("ed", "Mk1 (ED)", (2007, 2012), *_mk(1), "ed", fl=2010),
       G("jd", "Mk2 (JD)", (2012, 2018), *_mk(2), "jd", fl=2015),
       G("cd", "Mk3 (CD)", (2018, 2026), *_mk(3), "cd", fl=2021)),
      _kia_numbered("ceed|cee'd|cee d", 1, 2, 3, 4)
      + _k("GS", "LS", "Strike", "Zest", "VR7", "SR7", "Connect", "Edition", "Shadow")
      + (_K_GT_LINE, _K_GT_LINE_S, T("3 Tech", "3 tech", tier=3), T("4 Tech", "4 tech", tier=3),
         _kia_gt(("jd", "cd"), "ceed gt", "cee'd gt", "cee d gt")),
      ("hatchback", "estate"), "small-family", "ceed", "cee'd", "cee d", "c'eed",
      excludes=("proceed", "pro ceed", "pro_cee'd", "pro cee'd", "pro_ceed", "procee'd", "xceed", "x ceed",
                "x-ceed")),
    M("ProCeed",
      (G("ed", "Mk1 (ED pro_cee'd)", (2008, 2012), *_mk(1), "ed"),
       G("jd", "Mk2 (JD pro_cee'd)", (2013, 2018), *_mk(2), "jd"),
       G("cd", "Mk3 (CD shooting brake)", (2019, 2026), *_mk(3), "cd", "shooting brake")),
      _kia_numbered("proceed|pro_cee'd|pro cee'd", 1, 2, 3, 4)
      + _k("GS", "LS", "Strike", "Zest", "SR7", "Shadow")
      + (_K_GT_LINE, _K_GT_LINE_S, _kia_gt(("jd", "cd"), "proceed gt", "pro_cee'd gt", "pro cee'd gt")),
      ("hatchback", "estate"), "small-family", "proceed", "pro ceed", "pro_cee'd", "pro cee'd", "pro_ceed",
      "procee'd"),
    M("XCeed", one_gen((2019, 2026), "cd", fl=2022),
      _kia_numbered("xceed|x ceed", 2, 3, 4) + (_K_FIRST, _K_GT_LINE, _K_GT_LINE_S) + _k("Edition"),
      ("hatchback", "suv"), "small-family", "xceed", "x ceed", "x-ceed"),
    M("Stinger", one_gen((2017, 2023), "ck", fl=2021),
      (_K_GT_LINE, _K_GT_LINE_S,
       P("GT S", "gt s", "gts", "gt-s", "stinger gt", "3.3 t-gdi", excludes=_NOT_GT_LINE,
         engines=(E("3.3 T-GDi V6", 3342, "petrol", 370, "3.3 t-gdi", "v6"),))),
      ("hatchback",), "exec", "stinger"),
    M("Sportage",
      (G("mk1", "Mk1", (1995, 2003), *_mk(1), "ja", "k00"),
       G("km", "Mk2 (KM)", (2005, 2010), *_mk(2), "km", fl=2008),
       G("sl", "Mk3 (SL)", (2010, 2016), *_mk(3), "sl", fl=2014),
       G("ql", "Mk4 (QL)", (2016, 2021), *_mk(4), "ql", fl=2018,
         engines=(E("1.6 GDi", 1591, "petrol", 132), E("1.6 T-GDi", 1591, "petrol", 177),
                  E("1.7 CRDi", 1685, "diesel", 115), E("2.0 CRDi", 1995, "diesel", 136),
                  E("1.6 CRDi 48V", 1598, "diesel", 136, "mhev", "48v"))),
       G("nq5", "Mk5 (NQ5)", (2021, 2026), *_mk(5), "nq5", fl=2025,
         engines=(E("1.6 T-GDi", 1598, "petrol", 150), E("1.6 T-GDi HEV", 1598, "hybrid", 230, "hev"),
                  E("1.6 T-GDi PHEV", 1598, "plugin-hybrid", 265, "phev")))),
      _kia_numbered("sportage", 1, 2, 3, 4) + _kia_kx(1, 2, 3, 4, 5)
      + _k("LX", "XE", "XS", "GS", "Titan", "Edition", "Connect", "Shadow")
      + (_K_GT_LINE, _K_GT_LINE_S, _K_FIRST, T("Pace", tier=3), T("Black Edition", "black edition", tier=3)),
      ("suv",), "suv", "sportage"),
    M("Sorento",
      (G("bl", "Mk1 (BL)", (2003, 2009), *_mk(1), "bl", fl=2007),
       G("xm", "Mk2 (XM)", (2010, 2015), *_mk(2), "xm", fl=2012),
       G("um", "Mk3 (UM)", (2015, 2020), *_mk(3), "um", fl=2018),
       G("mq4", "Mk4 (MQ4)", (2020, 2026), *_mk(4), "mq4", fl=2024)),
      _kia_numbered("sorento", 2, 3, 4) + _kia_kx(1, 2, 3, 4)
      + _k("XE", "XS", "XT", "GS", "LS", "Titan", "Platinum") + (_K_GT_LINE, T("Edition", tier=3)),
      ("suv",), "suv", "sorento"),
    M("Niro",
      (G("de", "Mk1 (DE)", (2016, 2022), *_mk(1), "de", fl=2019,
         engines=(E("1.6 GDi Hybrid", 1580, "hybrid", 141, "hybrid", "hev"),
                  E("1.6 GDi PHEV", 1580, "plugin-hybrid", 141, "phev", "plug-in"),
                  E("e-Niro 39kWh", None, "electric", 136, "39kwh"),
                  E("e-Niro 64kWh", None, "electric", 204, "e-niro", "eniro", "e niro", "64kwh"))),
       G("sg2", "Mk2 (SG2)", (2022, 2026), *_mk(2), "sg2",
         engines=(E("1.6 GDi HEV", 1580, "hybrid", 141, "hev"), E("1.6 GDi PHEV", 1580, "plugin-hybrid", 183, "phev"),
                  E("Niro EV 64.8kWh", None, "electric", 204, "niro ev", "64.8kwh")))),
      _kia_numbered("niro|e-niro|e niro", 1, 2, 3, 4) + (_K_FIRST, T("Connect", tier=2), T("Edition", tier=3)),
      ("suv",), "suv", "niro", "e-niro", "e niro", "eniro"),
    M("EV6", one_gen((2021, 2026), "cv", fl=2024,
                     engines=(E("58kWh RWD", None, "electric", 170, "58kwh"), E("77kWh RWD", None, "electric", 229),
                              E("77kWh AWD", None, "electric", 325, "awd"))),
      (T("Air", tier=1), _K_GT_LINE, _K_GT_LINE_S,
       P("GT", "ev6 gt", "gt", perf="super", excludes=_NOT_GT_LINE,
         engines=(E("77kWh GT", None, "electric", 585, years=(2022, 2024)),
                  E("84kWh GT", None, "electric", 650, years=(2025, 2026))))),
      ("suv",), "suv", "ev6"),
    M("EV3", one_gen((2024, 2026)), (T("Air", tier=1), _K_GT_LINE, _K_GT_LINE_S), ("suv",), "suv", "ev3"),
    M("EV9", one_gen((2023, 2026)), (T("Air", tier=1), _K_GT_LINE, _K_GT_LINE_S), ("suv",), "suv", "ev9"),
    M("Soul",
      (G("am", "Mk1 (AM)", (2009, 2013), *_mk(1), "am", fl=2012),
       G("ps", "Mk2 (PS)", (2014, 2019), *_mk(2), "ps",
         engines=(E("Soul EV 27kWh", None, "electric", 110, "soul ev", "27kwh"),)),
       G("sk3", "Mk3 (SK3, e-Soul)", (2019, 2023), *_mk(3), "sk3",
         engines=(E("e-Soul 64kWh", None, "electric", 204, "e-soul", "esoul", "e soul"),))),
      _kia_numbered("soul|e-soul", 1, 2, 3, 4)
      + (T("Quantum", tier=3), T("Connect", tier=2), T("Mixx", tier=3), T("Echo", tier=2), T("Shaker", tier=3),
         T("Burner", tier=3), T("Maxx", tier=3), T("Origin", tier=1), _K_FIRST, T("Explore", tier=3),
         T("Urban", tier=2)),
      ("hatchback", "suv"), "small-family", "soul", "e-soul", "e soul"),
    M("Venga", one_gen((2010, 2019), "yn", fl=2015),
      _kia_numbered("venga", 1, 2, 3, 4) + (T("Edition", tier=3),),
      ("mpv",), "mpv", "venga"),
    M("Carens",
      (G("mk1", "Mk1", (2000, 2006), *_mk(1), "rs", fl=2002),
       G("un", "Mk2 (UN)", (2006, 2013), *_mk(2), "un"),
       G("rp", "Mk3 (RP)", (2013, 2018), *_mk(3), "rp")),
      _kia_numbered("carens", 1, 2, 3, 4) + _k("LX", "GS", "TR", "VR7", "Connect") + (T("SE", tier=2),),
      ("mpv",), "mpv", "carens"),
    M("Stonic", one_gen((2017, 2026), "yb cuv", fl=2021),
      _kia_numbered("stonic", 1, 2, 3, 4) + (_K_FIRST, _K_GT_LINE, _K_GT_LINE_S, T("Connect", tier=2),
                                              T("Edition", tier=3)),
      ("suv",), "suv", "stonic"),
    M("Optima",
      (G("tf", "TF", (2012, 2015), "tf", fl=2014), G("jf", "JF", (2016, 2020), "jf", fl=2018,
                                                     engines=(E("1.7 CRDi", 1685, "diesel", 141),
                                                              E("2.0 GDi PHEV", 1999, "plugin-hybrid", 205, "phev")))),
      _kia_numbered("optima", 1, 2, 3, 4) + (_K_GT_LINE, _K_GT_LINE_S, T("Sportswagon", "sportswagon", tier=2)),
      ("saloon", "estate"), "family", "optima"),
    M("Magentis", (G("mk1", "Mk1", (2001, 2005), *_mk(1)), G("mg", "Mk2 (MG)", (2006, 2010), *_mk(2), "mg")),
      _k("LS", "GS") + (T("TR", tier=3),), ("saloon",), "family", "magentis"),
    M("Sedona",
      (G("mk1", "Mk1", (1999, 2006), *_mk(1)), G("vq", "Mk2 (VQ, Grand Carnival)", (2006, 2011), *_mk(2), "vq")),
      _k("LX", "GS", "LS", "SE", "TR"), ("mpv",), "mpv", "sedona", "grand carnival", "carnival"),
    M("Cerato", one_gen((2004, 2009), "ld"), _k("LX", "GS", "LS", "SE"), ("hatchback", "saloon"), "small-family",
      "cerato"),
    M("Clarus", one_gen((1996, 2001)), _k("LX", "GS", "SE"), ("saloon", "estate"), "family", "clarus"),
    M("Shuma", one_gen((1997, 2004)), _k("LX", "GS", "SE"), ("hatchback", "saloon"), "small-family", "shuma"),
    M("Pride", one_gen((1995, 2000)), _k("LX", "GS"), ("hatchback",), "supermini", "pride"),
    M("Mentor", one_gen((1995, 2000)), _k("LX", "GS", "SE"), ("hatchback", "saloon"), "small-family", "mentor"),
    M("PV5", one_gen((2025, 2026)), (T("Essential", tier=1), T("Plus", tier=2)), ("van", "mpv"), "van", "pv5"),
)


# ---------------------------------------------------------------------------
# MG (Rover-era MG and SAIC-era MG are one make)
# ---------------------------------------------------------------------------

_MG_SAIC = (T("Explore", tier=1), T("Excite", tier=1), T("SE", tier=2), T("SE EV", "se ev", tier=2),
            T("Exclusive", tier=3), T("Trophy", tier=3, excludes=("trophy 160",)), T("Long Range", "long range", tier=3),
            T("Standard Range", "standard range", tier=1), T("Extended Range", "extended range", tier=3),
            T("Style", tier=2), T("Design", tier=2), T("Form", tier=2), T("3Form", "3form", "3 form", tier=2),
            T("Form Sport", "form sport", tier=3), T("Sport", tier=4), T("Ignite", tier=3), T("Essence", tier=3),
            T("Comfort", tier=2), T("Luxury", tier=3))


def _mg(*names: str) -> tuple[Trim, ...]:
    by = {t.name: t for t in _MG_SAIC}
    return tuple(by[n] for n in names)


_MG_CLASSIC_STD = (T("Plus", "+", tier=3), T("Classic", tier=2), T("Expression", tier=2), T("Trophy SE", "trophy se", tier=3),
                   T("Stepspeed", "stepspeed", tier=2), T("Cool Blue", "cool blue", tier=2))

MG_MODELS = (
    M("MG3",
      (G("mk1", "Mk1", (2013, 2024), *_mk(1), fl=2018),
       G("mk2", "Mk2 (Hybrid+)", (2024, 2026), *_mk(2), "hybrid+",
         engines=(E("1.5 Hybrid+", 1498, "hybrid", 194, "hybrid+", "hybrid plus"),))),
      _mg("Explore", "Excite", "Exclusive", "Form", "3Form", "Form Sport", "Style", "SE", "Trophy"),
      ("hatchback",), "supermini", "mg3", "mg 3", excludes=("mg3 sw",)),
    M("MG4", one_gen((2022, 2026), "mg4 ev", fl=2025,
                     engines=(E("51kWh", None, "electric", 170, "51kwh"), E("64kWh", None, "electric", 204, "64kwh"),
                              E("77kWh", None, "electric", 245, "77kwh"))),
      _mg("SE", "Trophy", "Long Range", "Extended Range", "Essence")
      + (P("XPower", "xpower", "x power", "x-power", perf="hot",
           engines=(E("64kWh XPower", None, "electric", 435, years=(2023, 2026)),)),),
      ("hatchback",), "small-family", "mg4", "mg 4", "mg4 ev"),
    M("MG5", one_gen((2020, 2026), "mg5 ev", fl=2021,
                     engines=(E("52.5kWh", None, "electric", 156), E("61.1kWh", None, "electric", 156))),
      _mg("Excite", "Exclusive", "SE", "Trophy", "Long Range", "Standard Range"), ("estate",), "small-family",
      "mg5", "mg 5", "mg5 ev"),
    M("MG6", one_gen((2011, 2016), fl=2015),
      (T("S", "s", tier=1), T("SE", tier=2), T("TSE", "tse", tier=3), T("DTI-Tech", *_v("dti-tech"), tier=2),
       T("Magnette", tier=3), T("GT", "gt", tier=2)),
      ("hatchback", "saloon"), "family", "mg6", "mg 6", "mg6 gt", "mg6 magnette"),
    M("MG7", one_gen((2007, 2009)), (T("Classic", tier=2),), ("saloon",), "exec", "mg7", "mg 7"),
    M("GS", one_gen((2016, 2019)), _mg("Explore", "Excite", "Exclusive"), ("suv",), "suv", "mg gs", "gs"),
    M("ZR",
      one_gen((2001, 2005), fl=2004),
      (T("105", "zr 105", tier=1), T("120", "zr 120", tier=2), T("Trophy SE", "trophy se", tier=3),
       T("+", "zr+", "zr +", "zr plus", slug="plus", tier=3), T("Expression", tier=2),
       P("160", "zr 160", "zr160", engines=(E("1.8 VVC 160", 1796, "petrol", 160, "vvc", "k series vvc"),)),
       T("TD", "td", "td 100", "td 115", tier=2)),
      ("hatchback",), "supermini", "mg zr", "zr", "mgzr"),
    M("ZS",
      (G("rover-era", "Rover era (2001-2005)", (2001, 2005), "rover", "mg rover", "mgr", fl=2004),
       G("mk1", "Mk1 (SAIC)", (2017, 2024), *_mk(1), fl=2020,
         engines=(E("1.5 VTi-Tech", 1498, "petrol", 106), E("1.0 T-GDi", 999, "petrol", 111),
                  E("ZS EV 44.5kWh", None, "electric", 143, "zs ev", "44.5kwh"),
                  E("ZS EV 72kWh", None, "electric", 156, "72kwh", "long range"))),
       G("mk2", "Mk2 (SAIC)", (2024, 2026), *_mk(2),
         engines=(E("1.5 Hybrid+", 1498, "hybrid", 197, "hybrid+"),))),
      (T("120", "zs 120", tier=2, gens=("rover-era",)), T("+", "zs+", "zs plus", slug="plus", tier=3, gens=("rover-era",)),
       T("Classic", tier=2, gens=("rover-era",)),
       P("180", "zs 180", "zs180", perf="warm", gens=("rover-era",),
         engines=(E("2.5 KV6", 2497, "petrol", 177, "kv6", "v6"),)),
       T("TD", "zs td", "td", tier=2, gens=("rover-era",)))
      + _mg("Explore", "Excite", "Exclusive", "SE", "SE EV", "Trophy", "Long Range", "Standard Range", "Sport"),
      ("hatchback", "saloon", "suv"), "suv", "mg zs", "zs", "mgzs", "zs ev"),
    M("ZT",
      one_gen((2001, 2005), fl=2004),
      (T("120", "zt 120", tier=1), T("160", "zt 160", "zt-t 160", tier=2), T("+", "zt+", "zt plus", slug="plus", tier=3),
       T("CDTi", "cdti", "zt cdti", tier=2),
       P("190", "zt 190", "zt-t 190", "zt190", perf="warm", engines=(E("2.5 KV6 190", 2497, "petrol", 190, "kv6"),)),
       P("260", "zt 260", "zt-t 260", "zt260", "v8", engines=(E("4.6 V8", 4601, "petrol", 260, "v8", "4.6 v8"),))),
      ("saloon", "estate"), "family", "mg zt", "zt", "zt-t", "zt t", "mgzt"),
    M("XPower SV", one_gen((2003, 2005)),
      (P("SV-R", *_v("sv-r"), perf="super", engines=(E("5.0 V8 SV-R", 4996, "petrol", 400),)),),
      ("coupe",), "sports", "xpower sv", "mg sv", "x power sv"),
    M("MGF",
      one_gen((1995, 2002), "f", fl=2000),
      (T("1.8i", "1.8i", tier=2), T("Abingdon", tier=3),
       P("VVC", "vvc", perf="warm", engines=(E("1.8 VVC", 1796, "petrol", 145, "k series vvc"),)),
       P("Trophy 160", "trophy 160", "trophy", engines=(E("1.8 VVC 160", 1796, "petrol", 160),))) + _MG_CLASSIC_STD,
      ("convertible",), "sports", "mgf", "mg f", "mg-f"),
    M("TF",
      (G("mg-rover", "MG Rover (2002-2005)", (2002, 2005), "rover"),
       G("nac", "NAC/SAIC (2007-2011)", (2007, 2011), "nac", "lce", "le500")),
      (T("115", "tf 115", tier=1), T("120", "tf 120", tier=2), T("135", "tf 135", tier=3),
       T("Sprint", tier=3), T("Spark", tier=2), T("LE500", "le500", "le 500", tier=3),
       P("160", "tf 160", "tf160", engines=(E("1.8 VVC 160", 1796, "petrol", 160),)), T("Cool Blue", "cool blue", tier=2)),
      ("convertible",), "sports", "mg tf", "tf", "mgtf"),
    M("HS",
      (G("mk1", "Mk1", (2019, 2025), *_mk(1), fl=2023,
         engines=(E("1.5 T-GDi", 1490, "petrol", 162), E("1.5 PHEV", 1490, "plugin-hybrid", 258, "phev"))),
       G("mk2", "Mk2", (2025, 2026), *_mk(2),
         engines=(E("1.5 T-GDi", 1498, "petrol", 170), E("1.5 Hybrid+", 1498, "hybrid", 224, "hybrid+"),
                  E("1.5 PHEV", 1498, "plugin-hybrid", 272, "phev")))),
      _mg("Explore", "Excite", "Exclusive", "SE", "Trophy"), ("suv",), "suv", "mg hs", "hs", "ehs", "mg ehs"),
    M("Marvel R", one_gen((2021, 2023)), (T("Premium", tier=2), T("Performance", tier=3)), ("suv",), "suv",
      "marvel r", "marvel"),
    M("S5", one_gen((2024, 2026)), _mg("SE", "Trophy", "Long Range"), ("suv",), "suv", "s5", "s5 ev", "mg s5"),
    M("Cyberster", one_gen((2024, 2026), engines=(E("77kWh RWD", None, "electric", 340),)),
      (T("Trophy", tier=3),
       P("GT", "cyberster gt", "gt", "dual motor", perf="hot",
         engines=(E("77kWh AWD", None, "electric", 510),))),
      ("convertible",), "sports", "cyberster"),
    M("Maestro", one_gen((1995, 1998)), (T("Clubman", tier=2),), ("hatchback",), "small-family", "maestro", "mg maestro"),
)

# ---------------------------------------------------------------------------
# Rover
# ---------------------------------------------------------------------------

_R_STD = {
    "i": T("i", "i", tier=1), "iL": T("iL", "il", tier=2), "iS": T("iS", "is", tier=2), "iE": T("iE", "ie", tier=2),
    "iSi": T("iSi", "isi", tier=3), "iXS": T("iXS", "ixs", tier=3), "Club": T("Club", tier=2),
    "Club SE": T("Club SE", "club se", tier=3), "Impression": T("Impression", tier=2), "Spirit": T("Spirit", tier=2),
    "Connoisseur": T("Connoisseur", tier=3), "Connoisseur SE": T("Connoisseur SE", "connoisseur se", tier=3),
    "Classic": T("Classic", tier=1), "Contemporary": T("Contemporary", tier=3), "Si": T("Si", "si", tier=2),
    "SLi": T("SLi", "sli", tier=2), "GSi": T("GSi", "gsi", tier=3), "SEi": T("SEi", "sei", tier=3),
    "Ascot": T("Ascot", tier=2), "Kensington": T("Kensington", tier=3), "Sterling": T("Sterling", tier=3),
    "Quest": T("Quest", tier=1), "Rio": T("Rio", tier=1), "Knightsbridge": T("Knightsbridge", tier=3),
    "Sprite": T("Sprite", tier=1), "Tourer": T("Tourer", tier=2), "Sport": T("Sport", tier=2),
}


def _r(*names: str) -> tuple[Trim, ...]:
    return tuple(_R_STD[n] for n in names)


ROVER_MODELS = (
    M("25", one_gen((1999, 2005), "r3", fl=2004),
      _r("i", "iL", "iS", "iE", "iSi", "Club", "Club SE", "Impression", "Spirit", "Classic", "Knightsbridge")
      + (T("GSi", "gsi", tier=3),
         P("GTi", "gti", "25 gti", engines=(E("1.8 VVC 145", 1796, "petrol", 145, "vvc", "k series vvc"),)),
         T("Sprint", tier=2)),
      ("hatchback",), "supermini", "rover 25", "25", excludes=("streetwise",)),
    M("45", one_gen((1999, 2005), "hh-r", fl=2004),
      _r("i", "iL", "iS", "iXS", "Club", "Club SE", "Impression", "Spirit", "Classic", "Connoisseur",
         "Connoisseur SE", "Contemporary"),
      ("hatchback", "saloon"), "small-family", "rover 45", "45"),
    M("75", one_gen((1999, 2005), "r40", fl=2004),
      _r("Classic", "Club", "Club SE", "Connoisseur", "Connoisseur SE", "Contemporary", "Sterling")
      + (P("V8", "75 v8", "v8", engines=(E("4.6 V8", 4601, "petrol", 260, "4.6 v8"),)),),
      ("saloon", "estate"), "family", "rover 75", "75", "75 tourer"),
    M("200",
      (G("r8", "R8 (1989-1995)", (1989, 1996), "r8"), G("r3", "R3 (1995-1999)", (1995, 2000), "r3")),
      _r("i", "Si", "SLi", "SEi", "GSi", "Ascot", "Kensington", "Tourer")
      + (P("vi", "200 vi", "200vi", "vvc", perf="hot", gens=("r3",),
           engines=(E("1.8 VVC", 1796, "petrol", 145),)),
         P("BRM", "brm", "200 brm", gens=("r3",), engines=(E("1.8 VVC BRM", 1796, "petrol", 145),)),
         P("Turbo", "220 turbo", "220 gti turbo", "turbo coupe", gens=("r8",), excludes=("turbo d", "td"),
           engines=(E("2.0 T-Series Turbo", 1994, "petrol", 200),))),
      ("hatchback", "coupe", "convertible", "estate"), "small-family", "rover 200", "200", "214", "216", "218", "220"),
    M("400",
      (G("r8", "R8 (1990-1995)", (1990, 1995), "r8"), G("hh-r", "HH-R (1995-2000)", (1995, 2000), "hh-r")),
      _r("i", "Si", "SLi", "SEi", "GSi", "Tourer", "Kensington"),
      ("hatchback", "saloon", "estate"), "small-family", "rover 400", "400", "414", "416", "420"),
    M("600", one_gen((1993, 1999)), _r("i", "Si", "SLi", "GSi", "SEi"), ("saloon",), "family", "rover 600",
      "600", "618", "620", "623"),
    M("800", one_gen((1991, 1999)), _r("i", "Si", "SLi", "Sterling", "Club"), ("saloon", "coupe"), "exec",
      "rover 800", "800", "820", "825", "827"),
    M("Metro",
      one_gen((1990, 1998), "r6"),
      _r("i", "Si", "SLi", "GSi", "Quest", "Rio", "Sprite", "Kensington") + (T("Knightsbridge", tier=3),),
      ("hatchback",), "supermini", "metro", "rover 100", "rover metro", "100", "111", "114"),
    M("Streetwise", one_gen((2003, 2005)), (T("S", "s", tier=1), T("SE", tier=2)), ("hatchback",), "supermini",
      "streetwise"),
    M("CityRover", one_gen((2003, 2005)), (T("Solo", tier=1), T("Sprite", tier=1), T("Style", tier=2),
                                          T("Select", tier=3)),
      ("hatchback",), "city", "cityrover", "city rover"),
)

# ---------------------------------------------------------------------------
# Land Rover
# ---------------------------------------------------------------------------

_LR = {
    "S": T("S", "s", tier=1), "SE": T("SE", tier=2), "HSE": T("HSE", tier=3),
    "HSE Luxury": T("HSE Luxury", "hse luxury", tier=3), "GS": T("GS", tier=1), "XS": T("XS", tier=2),
    "ES": T("ES", tier=3), "Pure": T("Pure", tier=1), "Prestige": T("Prestige", tier=3),
    "Dynamic": T("Dynamic", tier=4, excludes=("dynamic se", "dynamic hse", "r-dynamic", "r dynamic", "rdynamic",
                                               "x-dynamic", "x dynamic", "hse dynamic", "autobiography dynamic",
                                               "svautobiography dynamic")),
    "Autobiography": T("Autobiography", tier=3, excludes=("autobiography dynamic", "svautobiography")),
    "Landmark": T("Landmark", tier=3), "Metropolitan": T("Metropolitan", tier=3),
    "First Edition": T("First Edition", "first edition", tier=3), "Black": T("Black", tier=3),
    "Commercial": T("Commercial", tier=1), "Kalahari": T("Kalahari", tier=2), "Pursuit": T("Pursuit", tier=2),
    "Adventurer": T("Adventurer", tier=2), "Freestyle": T("Freestyle", tier=2),
    "Sport": T("Sport", tier=4), "Urban Series": T("Urban Series", "urban series", tier=4),
    "R-Dynamic": T("R-Dynamic", *_v("r-dynamic"), tier=4,
                   excludes=("r-dynamic s", "r dynamic s", "r-dynamic se", "r dynamic se", "r-dynamic hse",
                             "r dynamic hse", "r-dynamic black", "r dynamic black")),
    "R-Dynamic S": T("R-Dynamic S", "r-dynamic s", "r dynamic s", "rdynamic s", tier=4),
    "R-Dynamic SE": T("R-Dynamic SE", "r-dynamic se", "r dynamic se", "rdynamic se", tier=4),
    "R-Dynamic HSE": T("R-Dynamic HSE", "r-dynamic hse", "r dynamic hse", "rdynamic hse", tier=4),
    "R-Dynamic Black": T("R-Dynamic Black", "r-dynamic black", "r dynamic black", tier=4),
    "Dynamic SE": T("Dynamic SE", "dynamic se", tier=4), "Dynamic HSE": T("Dynamic HSE", "dynamic hse", tier=4),
    "Autobiography Dynamic": T("Autobiography Dynamic", "autobiography dynamic", tier=4),
    "HSE Dynamic": T("HSE Dynamic", "hse dynamic", tier=4),
}


def _lr(*names: str) -> tuple[Trim, ...]:
    return tuple(_LR[n] for n in names)


_RR_EXCLUDES_SPORT = ("range rover sport", "range-rover sport", "rangerover sport", "range-rover-sport", "rr sport",
                      "rrs")
_RR_EXCLUDES_SMALL = ("evoque", "velar")

LAND_ROVER_MODELS = (
    M("Defender",
      (G("classic", "Classic (1983-2016)", (1990, 2016), "classic", "puma", "td5", "tdci", "200tdi", "300tdi", fl=2007,
         engines=(E("2.5 200Tdi", 2495, "diesel", 107, "200tdi"), E("2.5 300Tdi", 2495, "diesel", 111, "300tdi"),
                  E("2.5 Td5", 2495, "diesel", 122, "td5"), E("2.4 TDCi", 2402, "diesel", 122, "puma", "2.4 tdci"),
                  E("2.2 TDCi", 2198, "diesel", 122, "2.2 tdci"))),
       G("l663", "L663 (2020+)", (2020, 2026), "l663", "new defender", "new shape",
         engines=(E("D200", 2997, "diesel", 200, "d200"), E("D250", 2997, "diesel", 249, "d250"),
                  E("D300", 2997, "diesel", 300, "d300"), E("D240", 1999, "diesel", 240, "d240"),
                  E("P300", 1997, "petrol", 300, "p300"), E("P400", 2996, "petrol", 400, "p400"),
                  E("P400e", 1997, "plugin-hybrid", 404, "p400e")))),
      (T("County", tier=2, gens=("classic",)), T("XS", tier=3, gens=("classic",)),
       T("Hard Top", "hard top", "hardtop", tier=1), T("Station Wagon", "station wagon", tier=2, gens=("classic",)),
       T("Pick Up", "pick up", "pickup", tier=1, gens=("classic",)), T("SVX", "svx", tier=3),
       T("Heritage", tier=3, gens=("classic",)), T("Adventure", tier=3, gens=("classic",)),
       T("Autobiography", tier=3, gens=("classic",)),
       P("Works V8", "works v8", gens=("classic",), engines=(E("5.0 V8 Works", 5000, "petrol", 405),)),
       T("X", "defender x", tier=3, gens=("l663",), excludes=("x-dynamic", "x dynamic")),
       T("X-Dynamic S", "x-dynamic s", "x dynamic s", tier=4, gens=("l663",)),
       T("X-Dynamic SE", "x-dynamic se", "x dynamic se", tier=4, gens=("l663",)),
       T("X-Dynamic HSE", "x-dynamic hse", "x dynamic hse", tier=4, gens=("l663",)),
       P("V8", "defender v8", "v8", "p525", gens=("l663",), excludes=("works v8",),
         engines=(E("P525 5.0 V8", 5000, "petrol", 525, "p525"),)),
       P("Octa", "octa", perf="super", gens=("l663",), engines=(E("4.4 V8 Octa", 4395, "petrol", 635),)))
      + _lr("S", "SE", "HSE", "First Edition", "Commercial", "Urban Series"),
      ("suv", "van", "pickup"), "suv", "defender", "defender 90", "defender 110", "defender 130", "def 90", "def 110"),
    M("Discovery",
      (G("d1", "Discovery 1", (1989, 1998), "discovery 1", "disco 1", "d1", "series 1", "200tdi", "300tdi"),
       G("d2", "Discovery 2", (1998, 2004), "discovery 2", "disco 2", "d2", "series 2", "td5", fl=2002),
       G("d3", "Discovery 3 (L319)", (2004, 2009), "discovery 3", "disco 3", "d3", "l319", "lr3",
         engines=(E("2.7 TDV6", 2720, "diesel", 190, "tdv6"), E("4.4 V8", 4394, "petrol", 300))),
       G("d4", "Discovery 4 (L319)", (2009, 2017), "discovery 4", "disco 4", "d4", "l319", "lr4", fl=2014,
         engines=(E("3.0 TDV6", 2993, "diesel", 211, "tdv6"), E("3.0 SDV6", 2993, "diesel", 256, "sdv6"))),
       G("d5", "Discovery 5 (L462)", (2017, 2026), "discovery 5", "disco 5", "d5", "l462", fl=2021,
         engines=(E("2.0 Sd4", 1999, "diesel", 240, "sd4"), E("3.0 Td6", 2993, "diesel", 258, "td6"),
                  E("D300", 2997, "diesel", 300, "d300")))),
      _lr("S", "SE", "HSE", "HSE Luxury", "GS", "XS", "ES", "Landmark", "Commercial", "Kalahari", "Pursuit",
          "Metropolitan", "First Edition", "Dynamic SE", "Dynamic HSE", "R-Dynamic S", "R-Dynamic SE",
          "R-Dynamic HSE")
      + (T("Serengeti", tier=2), T("Adventure", tier=2), T("Graphite", tier=3), T("Metropolitan Edition",
                                                                                   "metropolitan edition", tier=3)),
      ("suv", "van"), "suv", "discovery", "disco", "land rover discovery",
      excludes=("discovery sport", "disco sport", "discovery-sport")),
    M("Discovery Sport",
      (G("l550", "L550", (2015, 2026), "l550", fl=2019),),
      _lr("S", "SE", "HSE", "HSE Luxury", "Pure", "Landmark", "First Edition", "Commercial", "R-Dynamic",
          "R-Dynamic S", "R-Dynamic SE", "R-Dynamic HSE", "Black", "Dynamic SE", "Dynamic HSE"),
      ("suv",), "suv", "discovery sport", "disco sport", "discovery-sport"),
    M("Freelander",
      (G("l314", "Freelander 1 (L314)", (1997, 2006), "freelander 1", "l314", "fl1", "td4", "mk1", fl=2003,
         engines=(E("2.0 Td4", 1951, "diesel", 112, "td4"), E("1.8 K-series", 1796, "petrol", 120),
                  E("2.5 V6", 2497, "petrol", 177, "kv6", "v6"))),
       G("l359", "Freelander 2 (L359)", (2006, 2014), "freelander 2", "l359", "fl2", "mk2", fl=2010,
         engines=(E("2.2 TD4", 2179, "diesel", 150, "td4"), E("2.2 SD4", 2179, "diesel", 190, "sd4"),
                  E("2.2 eD4", 2179, "diesel", 150, "ed4"), E("3.2 i6", 3192, "petrol", 233, "i6", "3.2 i6")))),
      _lr("S", "SE", "HSE", "GS", "XS", "ES", "Metropolitan", "Kalahari", "Adventurer", "Freestyle", "Sport",
          "Dynamic", "Commercial")
      + (T("Serengeti", tier=2), T("Black and White", "black and white", tier=3)),
      ("suv",), "suv", "freelander", "freelander 2", "freelander2", "freelander 1"),
    M("Range Rover",
      (G("p38", "P38 (Mk2)", (1994, 2002), "p38", "p38a", *_mk(2)),
       G("l322", "L322 (Mk3)", (2002, 2012), "l322", *_mk(3), fl=2010,
         engines=(E("3.0 Td6", 2926, "diesel", 177, "td6"), E("3.6 TDV8", 3628, "diesel", 272, "tdv8"),
                  E("4.4 TDV8", 4367, "diesel", 313, "tdv8"), E("4.4 V8", 4394, "petrol", 306),
                  E("4.2 V8 Supercharged", 4197, "petrol", 396, "supercharged"),
                  E("5.0 V8 Supercharged", 5000, "petrol", 510, "supercharged"))),
       G("l405", "L405 (Mk4)", (2013, 2022), "l405", *_mk(4), fl=2018,
         engines=(E("3.0 TDV6", 2993, "diesel", 258, "tdv6"), E("3.0 SDV6", 2993, "diesel", 292, "sdv6"),
                  E("4.4 SDV8", 4367, "diesel", 339, "sdv8"), E("5.0 V8 Supercharged", 5000, "petrol", 525,
                                                                  "supercharged"),
                  E("P400e", 1997, "plugin-hybrid", 404, "p400e"))),
       G("l460", "L460 (Mk5)", (2022, 2026), "l460", *_mk(5),
         engines=(E("D300", 2997, "diesel", 300, "d300"), E("D350", 2997, "diesel", 350, "d350"),
                  E("P440e", 2996, "plugin-hybrid", 440, "p440e"), E("P510e", 2996, "plugin-hybrid", 510, "p510e"),
                  E("P530 4.4 V8", 4395, "petrol", 530, "p530")))),
      _lr("SE", "HSE", "Autobiography", "First Edition")
      + (T("Vogue", tier=2, excludes=("vogue se",)), T("Vogue SE", "vogue se", tier=3), T("Westminster", tier=3),
         T("Westminster Black", "westminster black", tier=3), T("DSE", "dse", tier=2),
         T("County", tier=2, gens=("p38",)),
         T("SVAutobiography", "svautobiography", "sv autobiography", tier=3, excludes=("svautobiography dynamic",
                                                                                         "sv autobiography dynamic")),
         P("SVAutobiography Dynamic", "svautobiography dynamic", "sv autobiography dynamic", perf="hot",
           gens=("l405",), engines=(E("5.0 V8 Supercharged 565", 5000, "petrol", 565),)),
         T("SV", "sv", tier=3, gens=("l460",), excludes=("svautobiography", "sv autobiography", "svr")),
         T("Fifty", tier=3)),
      ("suv",), "luxury", "range rover", "range-rover", "rangerover", "range rover vogue",
      excludes=_RR_EXCLUDES_SPORT + _RR_EXCLUDES_SMALL),
    M("Range Rover Sport",
      (G("l320", "L320 (Mk1)", (2005, 2013), "l320", *_mk(1), fl=2010,
         engines=(E("2.7 TDV6", 2720, "diesel", 190, "tdv6"), E("3.0 TDV6", 2993, "diesel", 245, "tdv6"),
                  E("3.0 SDV6", 2993, "diesel", 256, "sdv6"), E("3.6 TDV8", 3628, "diesel", 272, "tdv8"),
                  E("4.2 V8 Supercharged", 4197, "petrol", 390, "supercharged"),
                  E("5.0 V8 Supercharged", 5000, "petrol", 510, "supercharged"))),
       G("l494", "L494 (Mk2)", (2013, 2022), "l494", *_mk(2), fl=2018,
         engines=(E("3.0 TDV6", 2993, "diesel", 258, "tdv6"), E("3.0 SDV6", 2993, "diesel", 306, "sdv6"),
                  E("4.4 SDV8", 4367, "diesel", 339, "sdv8"), E("P400e", 1997, "plugin-hybrid", 404, "p400e"),
                  E("5.0 V8 Supercharged", 5000, "petrol", 525, "supercharged"),
                  E("D250", 2997, "diesel", 249, "d250"), E("D300", 2997, "diesel", 300, "d300"))),
       G("l461", "L461 (Mk3)", (2022, 2026), "l461", *_mk(3),
         engines=(E("D250", 2997, "diesel", 249, "d250"), E("D300", 2997, "diesel", 300, "d300"),
                  E("P440e", 2996, "plugin-hybrid", 440, "p440e"), E("P510e", 2996, "plugin-hybrid", 510, "p510e"),
                  E("P530 4.4 V8", 4395, "petrol", 530, "p530")))),
      _lr("S", "SE", "HSE", "Autobiography Dynamic", "HSE Dynamic", "Dynamic SE", "Dynamic HSE", "First Edition",
          "Commercial")
      + (T("HST", "hst", tier=4, perf="warm"), T("Autobiography", tier=3, excludes=("autobiography dynamic",)),
         T("Stealth", tier=4), T("Black", tier=4),
         P("Supercharged", "supercharged", "4.2 supercharged", "5.0 supercharged", gens=("l320",), perf="hot",
           excludes=("svr", "autobiography dynamic"),
           engines=(E("4.2 V8 Supercharged", 4197, "petrol", 390), E("5.0 V8 Supercharged", 5000, "petrol", 510))),
         P("SVR", "svr", perf="super", gens=("l494",),
           engines=(E("5.0 V8 Supercharged SVR", 5000, "petrol", 550, years=(2015, 2017)),
                    E("5.0 V8 Supercharged SVR 575", 5000, "petrol", 575, years=(2018, 2022)))),
         P("SV", "sv", "sv edition one", "range rover sport sv", perf="super", gens=("l461",), excludes=("svr",),
           engines=(E("4.4 V8 SV", 4395, "petrol", 635),))),
      ("suv",), "suv", "range rover sport", "range-rover sport", "rangerover sport", "range-rover-sport",
      "rr sport", "rrs", excludes=_RR_EXCLUDES_SMALL),
    M("Range Rover Evoque",
      (G("l538", "L538 (Mk1)", (2011, 2018), "l538", *_mk(1), fl=2015,
         engines=(E("2.2 TD4", 2179, "diesel", 150, "td4"), E("2.2 SD4", 2179, "diesel", 190, "sd4"),
                  E("2.0 eD4", 1999, "diesel", 150, "ed4"), E("2.0 TD4", 1999, "diesel", 180, "td4 180"),
                  E("2.0 Si4", 1999, "petrol", 240, "si4"))),
       G("l551", "L551 (Mk2)", (2019, 2026), "l551", *_mk(2), fl=2023,
         engines=(E("D150", 1999, "diesel", 150, "d150"), E("D180", 1999, "diesel", 180, "d180"),
                  E("D200", 1999, "diesel", 204, "d200"), E("P250", 1997, "petrol", 249, "p250"),
                  E("P300e", 1498, "plugin-hybrid", 309, "p300e")))),
      _lr("Pure", "Prestige", "Dynamic", "Autobiography", "S", "SE", "HSE", "R-Dynamic", "R-Dynamic S",
          "R-Dynamic SE", "R-Dynamic HSE", "Landmark", "First Edition", "Black")
      + (T("Pure Tech", "pure tech", tier=1), T("Dynamic Lux", "dynamic lux", tier=4), T("Victoria Beckham",
                                                                                         "victoria beckham", tier=3),
         T("Convertible", "evoque convertible", tier=3)),
      ("suv", "coupe", "convertible"), "suv", "range rover evoque", "evoque", "range-rover evoque", "rr evoque"),
    M("Range Rover Velar",
      (G("l560", "L560", (2017, 2026), "l560", fl=2023,
         engines=(E("D180", 1999, "diesel", 180, "d180"), E("D240", 1999, "diesel", 240, "d240"),
                  E("D300", 2993, "diesel", 300, "d300"), E("P250", 1997, "petrol", 250, "p250"),
                  E("P380", 2995, "petrol", 380, "p380"), E("P400e", 1997, "plugin-hybrid", 404, "p400e"))),),
      _lr("S", "SE", "HSE", "R-Dynamic", "R-Dynamic S", "R-Dynamic SE", "R-Dynamic HSE", "First Edition",
          "Dynamic SE", "Dynamic HSE")
      + (T("Edition", tier=3),
         P("SVAutobiography Dynamic", "svautobiography dynamic", "sv autobiography dynamic", "svad",
           engines=(E("5.0 V8 Supercharged 550", 5000, "petrol", 550),))),
      ("suv",), "suv", "range rover velar", "velar", "range-rover velar", "rr velar"),
)


# ---------------------------------------------------------------------------
# Jaguar
# ---------------------------------------------------------------------------

_J = {
    "S": T("S", "s", tier=1), "SE": T("SE", tier=2), "HSE": T("HSE", tier=3),
    "Prestige": T("Prestige", tier=3), "Portfolio": T("Portfolio", tier=3),
    "Luxury": T("Luxury", tier=2, excludes=("premium luxury",)), "Premium Luxury": T("Premium Luxury",
                                                                                    "premium luxury", tier=3),
    "Sport": T("Sport", tier=2, excludes=("r-sport", "r sport", "rsport", "300 sport", "sport premium")),
    "R-Sport": T("R-Sport", *_v("r-sport"), tier=4), "R-Dynamic": _LR["R-Dynamic"],
    "R-Dynamic S": _LR["R-Dynamic S"], "R-Dynamic SE": _LR["R-Dynamic SE"], "R-Dynamic HSE": _LR["R-Dynamic HSE"],
    "R-Dynamic Black": _LR["R-Dynamic Black"],
    "300 Sport": T("300 Sport", "300 sport", tier=4), "Landmark": T("Landmark", tier=3),
    "Chequered Flag": T("Chequered Flag", "chequered flag", tier=4), "First Edition": _LR["First Edition"],
    "Classic": T("Classic", tier=1), "Sovereign": T("Sovereign", tier=3), "Executive": T("Executive", tier=2),
    "SE Business": T("SE Business", "se business", tier=2), "Black": T("Black", tier=3),
    "Autobiography": T("Autobiography", tier=3), "Noble": T("Noble", tier=3), "Edition": T("Edition", tier=2),
    "R-Sport Black": T("R-Sport Black", "r-sport black", "r sport black", tier=4),
}


def _j(*names: str) -> tuple[Trim, ...]:
    return tuple(_J[n] for n in names)


JAGUAR_MODELS = (
    M("XE", one_gen((2015, 2024), "x760", fl=2019,
                    engines=(E("2.0d 163", 1999, "diesel", 163, "ingenium"), E("2.0d 180", 1999, "diesel", 180),
                             E("2.0i 200", 1997, "petrol", 200, "p200"), E("2.0i 250", 1997, "petrol", 250, "p250"),
                             E("2.0i 300", 1997, "petrol", 300, "p300"))),
      _j("SE", "HSE", "Prestige", "Portfolio", "R-Sport", "R-Dynamic", "R-Dynamic S", "R-Dynamic SE",
         "R-Dynamic HSE", "R-Dynamic Black", "300 Sport", "Landmark", "Chequered Flag", "Edition")
      + (P("S", "xe s", "3.0 s", "v6 s", "xe 3.0 s", excludes=_NOT_R_SPORT,
           engines=(E("3.0 V6 Supercharged", 2995, "petrol", 380, "v6 supercharged"),)),
         P("SV Project 8", "project 8", "sv project 8", "project8", perf="super",
           engines=(E("5.0 V8 Supercharged", 5000, "petrol", 600),))),
      ("saloon",), "exec", "xe"),
    M("XF",
      (G("x250", "X250 (Mk1)", (2008, 2015), "x250", *_mk(1), fl=2011,
         engines=(E("2.2d", 2179, "diesel", 190, "2.2d"), E("2.7d V6", 2720, "diesel", 207),
                  E("3.0d V6", 2993, "diesel", 240), E("3.0d V6 S", 2993, "diesel", 275), E("4.2 V8", 4196, "petrol", 298))),
       G("x260", "X260 (Mk2)", (2015, 2024), "x260", *_mk(2), fl=2020,
         engines=(E("2.0d 163", 1999, "diesel", 163), E("2.0d 180", 1999, "diesel", 180),
                  E("2.0d 240", 1999, "diesel", 240), E("3.0d V6 300", 2993, "diesel", 300),
                  E("2.0i 250", 1997, "petrol", 250, "p250"), E("2.0i 300", 1997, "petrol", 300, "p300")))),
      _j("SE", "HSE", "Prestige", "Portfolio", "Luxury", "Premium Luxury", "Sport", "R-Sport", "SE Business",
         "R-Dynamic", "R-Dynamic S", "R-Dynamic SE", "R-Dynamic HSE", "R-Dynamic Black", "300 Sport",
         "Chequered Flag", "Landmark", "Edition", "R-Sport Black")
      + (T("Sportbrake", "sportbrake", "sport brake", tier=2),
         P("S", "xf s", "3.0d s", "3.0 s", "s portfolio", perf="warm", excludes=_NOT_R_SPORT,
           engines=(E("3.0d V6 S 275", 2993, "diesel", 275, years=(2009, 2015)),
                    E("3.0d V6 S 300", 2993, "diesel", 300, years=(2015, 2019)),
                    E("3.0 V6 Supercharged S", 2995, "petrol", 380, years=(2015, 2019)))),
         P("XFR", "xfr", "xf r", perf="super", excludes=_NOT_R_SPORT + ("xfr-s", "xfr s", "xf r-s"), gens=("x250",),
           engines=(E("5.0 V8 Supercharged", 5000, "petrol", 510),)),
         P("XFR-S", "xfr-s", "xfr s", "xf r-s", "xfrs", perf="super", gens=("x250",),
           engines=(E("5.0 V8 Supercharged 550", 5000, "petrol", 550),)),
         P("SV8", "sv8", "xf sv8", gens=("x250",), engines=(E("4.2 V8 Supercharged", 4196, "petrol", 420),))),
      ("saloon", "estate"), "exec", "xf", "xf sportbrake"),
    M("XJ",
      (G("x300", "X300", (1994, 1997), "x300", "x306"),
       G("x308", "X308", (1997, 2003), "x308"),
       G("x350", "X350/X358", (2003, 2009), "x350", "x358", fl=2007,
         engines=(E("2.7d V6", 2720, "diesel", 207, "2.7d"), E("3.0 V6", 2967, "petrol", 240),
                  E("4.2 V8", 4196, "petrol", 300))),
       G("x351", "X351", (2010, 2019), "x351", fl=2015,
         engines=(E("3.0d V6", 2993, "diesel", 275, "3.0d"), E("3.0d V6 300", 2993, "diesel", 300),
                  E("3.0 V6 Supercharged", 2995, "petrol", 340), E("5.0 V8", 5000, "petrol", 385)))),
      _j("Sovereign", "Executive", "Sport", "Portfolio", "Premium Luxury", "Luxury", "R-Sport", "Autobiography", "SE")
      + (T("XJ6", "xj6", tier=2), T("XJ8", "xj8", tier=2), T("Sport Premium", "sport premium", tier=3),
         T("Classic", tier=2), T("Daimler", tier=3),
         P("XJR", "xjr", "xj r", perf="hot", excludes=_NOT_R_SPORT + ("xjr575", "xjr 575"),
           engines=(E("4.0 AJ6 Supercharged", 3980, "petrol", 326, years=(1994, 1997)),
                    E("4.0 V8 Supercharged", 3996, "petrol", 370, years=(1997, 2003)),
                    E("4.2 V8 Supercharged", 4196, "petrol", 400, years=(2003, 2009)),
                    E("5.0 V8 Supercharged", 5000, "petrol", 550, years=(2014, 2017)))),
         P("XJR575", "xjr575", "xjr 575", perf="super", gens=("x351",),
           engines=(E("5.0 V8 Supercharged 575", 5000, "petrol", 575),)),
         P("Super V8", "super v8", "supersport", "super sport", perf="hot",
           engines=(E("4.2 V8 Supercharged", 4196, "petrol", 400, years=(2003, 2009)),
                    E("5.0 V8 Supercharged", 5000, "petrol", 510, years=(2010, 2012))))),
      ("saloon",), "luxury", "xj", "xj6", "xj8", "xjr", excludes=("xjs", "xj-s", "xj220")),
    M("XK",
      (G("x100", "X100 (XK8)", (1996, 2006), "x100", "xk8", fl=2002),
       G("x150", "X150", (2006, 2014), "x150", fl=2009,
         engines=(E("4.2 V8", 4196, "petrol", 300), E("5.0 V8", 5000, "petrol", 385)))),
      (T("Portfolio", tier=3), T("Signature", tier=3), T("Luxury", tier=2), T("Dynamic R", "dynamic r", tier=4),
       T("Artisan", tier=3), T("Special Edition", "special edition", tier=3),
       P("XKR", "xkr", "xk r", excludes=("xkr-s", "xkr s", "xkrs", "xkr-s gt"),
         engines=(E("4.0 V8 Supercharged", 3996, "petrol", 370, years=(1998, 2002)),
                  E("4.2 V8 Supercharged", 4196, "petrol", 400, years=(2003, 2009)),
                  E("5.0 V8 Supercharged", 5000, "petrol", 510, years=(2009, 2014)))),
       P("XKR-S", "xkr-s", "xkr s", "xkrs", perf="super", gens=("x150",), excludes=("xkr-s gt",),
         engines=(E("5.0 V8 Supercharged 550", 5000, "petrol", 550),)),
       P("XKR-S GT", "xkr-s gt", "xkrs gt", perf="super", gens=("x150",),
         engines=(E("5.0 V8 Supercharged 550", 5000, "petrol", 550),))),
      ("coupe", "convertible"), "sports", "xk", "xk8", "xkr"),
    M("F-Type",
      (G("x152", "X152", (2013, 2024), "x152", fl=2020,
         engines=(E("2.0 P300", 1997, "petrol", 300, "p300", "2.0 i4"), E("3.0 V6 340", 2995, "petrol", 340, "p340"),
                  E("3.0 V6 380", 2995, "petrol", 380, "p380"), E("3.0 V6 400 Sport", 2995, "petrol", 400))),),
      (T("R-Dynamic", *_v("r-dynamic"), tier=4), _J["First Edition"], _J["Chequered Flag"],
       T("75", "f-type 75", "75 edition", tier=3), T("British Design Edition", "british design edition", tier=3),
       T("400 Sport", "400 sport", tier=4),
       P("S", "f-type s", "ftype s", "f type s", "v6 s", "3.0 s", excludes=("v8 s",) + _NOT_R_SPORT,
         engines=(E("3.0 V6 Supercharged S", 2995, "petrol", 380),)),
       P("V8 S", "v8 s", "5.0 v8 s", perf="super", years=(2013, 2014),
         engines=(E("5.0 V8 Supercharged S", 5000, "petrol", 495),)),
       P("P450", "p450", perf="hot", years=(2020, 2024), engines=(E("5.0 V8 Supercharged P450", 5000, "petrol", 450),)),
       P("R", "f-type r", "ftype r", "f type r", "p575", excludes=_NOT_R_SPORT + ("r 75", "r-dynamic"),
         perf="super", engines=(E("5.0 V8 Supercharged R 550", 5000, "petrol", 550, years=(2014, 2019)),
                                E("5.0 V8 Supercharged R 575", 5000, "petrol", 575, years=(2020, 2024)))),
       P("R 75", "r 75", "r75", perf="super", years=(2023, 2024),
         engines=(E("5.0 V8 Supercharged R 575", 5000, "petrol", 575),)),
       P("SVR", "svr", "f-type svr", perf="super", engines=(E("5.0 V8 Supercharged SVR", 5000, "petrol", 575),)),
       P("Project 7", "project 7", "project7", perf="super", engines=(E("5.0 V8 Supercharged P7", 5000, "petrol", 575),))),
      ("coupe", "convertible"), "sports", "f-type", "f type", "ftype", "f-type coupe"),
    M("F-Pace", one_gen((2016, 2026), "x761", fl=2021,
                        engines=(E("2.0d 163", 1999, "diesel", 163), E("2.0d 180", 1999, "diesel", 180),
                                 E("2.0d 240", 1999, "diesel", 240), E("3.0d V6 300", 2993, "diesel", 300),
                                 E("P250", 1997, "petrol", 250, "p250"), E("P400e", 1997, "plugin-hybrid", 404, "p400e"),
                                 E("D200 MHEV", 1997, "diesel", 204, "d200"), E("P400", 2996, "petrol", 400, "p400"))),
      _j("Prestige", "Portfolio", "R-Sport", "First Edition", "R-Dynamic", "R-Dynamic S", "R-Dynamic SE",
         "R-Dynamic HSE", "R-Dynamic Black", "300 Sport", "Chequered Flag", "Landmark", "SE", "HSE", "S", "Black")
      + (P("SVR", "svr", "f-pace svr", perf="super",
           engines=(E("5.0 V8 Supercharged SVR", 5000, "petrol", 550, years=(2019, 2020)),
                    E("5.0 V8 Supercharged SVR 575", 5000, "petrol", 575, years=(2021, 2026)))),),
      ("suv",), "suv", "f-pace", "f pace", "fpace"),
    M("E-Pace", one_gen((2018, 2026), "x540", fl=2021,
                        engines=(E("D150", 1999, "diesel", 150, "d150"), E("D180", 1999, "diesel", 180, "d180"),
                                 E("P200", 1997, "petrol", 200, "p200"), E("P250", 1997, "petrol", 250, "p250"),
                                 E("P300", 1997, "petrol", 300, "p300"), E("P300e", 1498, "plugin-hybrid", 309, "p300e"))),
      _j("S", "SE", "HSE", "First Edition", "R-Dynamic", "R-Dynamic S", "R-Dynamic SE", "R-Dynamic HSE",
         "R-Dynamic Black", "Chequered Flag", "300 Sport", "Black"),
      ("suv",), "suv", "e-pace", "e pace", "epace"),
    M("I-Pace", one_gen((2018, 2025), "x590", fl=2024,
                        engines=(E("EV400 90kWh", None, "electric", 400, "ev400", "90kwh"),
                                 E("EV320", None, "electric", 320, "ev320"))),
      _j("S", "SE", "HSE", "First Edition", "R-Dynamic HSE", "Black", "Chequered Flag")
      + (T("400 Sport", "400 sport", tier=4),),
      ("suv",), "suv", "i-pace", "i pace", "ipace"),
    M("X-Type", one_gen((2001, 2009), "x400", fl=2008,
                        engines=(E("2.0 V6", 2099, "petrol", 157), E("2.5 V6", 2495, "petrol", 194),
                                 E("3.0 V6", 2967, "petrol", 231), E("2.0d", 1998, "diesel", 130, "2.0d"),
                                 E("2.2d", 2198, "diesel", 155, "2.2d"))),
      _j("Classic", "Sport", "SE", "S", "Sovereign", "Executive", "Luxury", "Black"),
      ("saloon", "estate"), "exec", "x-type", "x type", "xtype"),
    M("S-Type", one_gen((1999, 2007), "x200", "x202", "x204", fl=2002,
                        engines=(E("2.5 V6", 2497, "petrol", 201), E("3.0 V6", 2967, "petrol", 238),
                                 E("2.7d V6", 2720, "diesel", 207, "2.7d"), E("4.2 V8", 4196, "petrol", 298))),
      _j("SE", "Sport", "Sovereign", "Executive", "Luxury", "Classic")
      + (T("XS", tier=3),
         P("R", "s-type r", "s type r", "stype r", excludes=_NOT_R_SPORT, perf="hot",
           engines=(E("4.2 V8 Supercharged", 4196, "petrol", 400),))),
      ("saloon",), "exec", "s-type", "s type", "stype"),
    M("XJS", one_gen((1990, 1996)), (T("Celebration", tier=3), T("V12", "v12", tier=3)),
      ("coupe", "convertible"), "sports", "xjs", "xj-s", "xj s"),
)

# ---------------------------------------------------------------------------
# Tesla
# ---------------------------------------------------------------------------

_TESLA_SR = T("Standard Range", "standard range plus", "standard range", "sr+", "sr plus", "standard plus",
              "rear-wheel drive", "rear wheel drive", "rwd", "standard", tier=1, slug="standard-range")
_TESLA_LR = T("Long Range", "long range", "lr awd", "dual motor long range", "lr", tier=3,
              excludes=("performance",))

TESLA_MODELS = (
    M("Model S",
      (G("mk1", "Mk1", (2014, 2021), *_mk(1), "pre-facelift", fl=2016),
       G("refresh", "2021 refresh", (2021, 2026), "refresh", "2021 refresh", "palladium")),
      (T("60", "60d", "60 kwh", "s60", "70d", "70 kwh", "75d", "75 kwh", "s75d", tier=1, slug="60-75"),
       T("85/90", "85d", "85 kwh", "s85", "90d", "90 kwh", "s90d", tier=2, slug="85-90", excludes=("p85", "p90")),
       T("Long Range", "long range", "100d", "100 kwh", "s100d", tier=3, excludes=("p100d", "plaid")),
       P("Performance", "performance", "p85", "p85+", "p85d", "p90d", "p100d", "ludicrous", perf="super",
         gens=("mk1",), excludes=("plaid",),
         engines=(E("P85D", None, "electric", 700), E("P90D", None, "electric", 772), E("P100D", None, "electric", 772))),
       P("Plaid", "plaid", "tri motor", "tri-motor", perf="super", gens=("refresh",),
         engines=(E("Plaid Tri Motor", None, "electric", 1020),))),
      ("hatchback",), "luxury", "model s", "models", "model-s"),
    M("Model 3",
      (G("mk1", "Mk1", (2019, 2023), *_mk(1), "pre-highland"),
       G("highland", "Highland", (2023, 2026), "highland", "2024 facelift")),
      (_TESLA_SR, _TESLA_LR,
       P("Performance", "performance", "p3d", "p3d+", "dual motor performance", perf="hot",
         engines=(E("Dual Motor Performance", None, "electric", 462, years=(2019, 2023)),
                  E("Dual Motor Performance (Highland)", None, "electric", 510, years=(2024, 2026))))),
      ("saloon",), "exec", "model 3", "model3", "model-3"),
    M("Model X",
      (G("mk1", "Mk1", (2016, 2021), *_mk(1)), G("refresh", "2021 refresh", (2021, 2026), "refresh", "2021 refresh")),
      (T("75D", "75d", "s75d", "x75d", tier=1), T("90D", "90d", "x90d", tier=2),
       T("Long Range", "long range", "100d", "x100d", tier=3, excludes=("p100d", "plaid")),
       P("Performance", "performance", "p90d", "p100d", "ludicrous", perf="super", gens=("mk1",),
         excludes=("plaid",), engines=(E("P90D", None, "electric", 772), E("P100D", None, "electric", 772))),
       P("Plaid", "plaid", perf="super", gens=("refresh",), engines=(E("Plaid Tri Motor", None, "electric", 1020),))),
      ("suv",), "luxury", "model x", "modelx", "model-x"),
    M("Model Y",
      (G("mk1", "Mk1", (2022, 2025), *_mk(1), "pre-juniper"),
       G("juniper", "Juniper", (2025, 2026), "juniper", "2025 facelift")),
      (_TESLA_SR, _TESLA_LR,
       P("Performance", "performance", "dual motor performance", perf="hot",
         engines=(E("Dual Motor Performance", None, "electric", 534, years=(2022, 2025)),
                  E("Dual Motor Performance (Juniper)", None, "electric", 460, years=(2025, 2026))))),
      ("suv",), "suv", "model y", "modely", "model-y"),
    M("Roadster", one_gen((2008, 2012)), (T("Sport", "roadster sport", tier=3),), ("convertible",), "sports",
      "tesla roadster", "roadster"),
)

# ---------------------------------------------------------------------------
# Polestar
# ---------------------------------------------------------------------------

POLESTAR_MODELS = (
    M("Polestar 1", one_gen((2020, 2022), engines=(E("2.0 T8 PHEV", 1969, "plugin-hybrid", 609, "t8"),)),
      (), ("coupe",), "sports", "polestar 1", "polestar1"),
    M("Polestar 2", one_gen((2020, 2026), fl=2023,
                            engines=(E("Standard Range Single Motor", None, "electric", 224, "single motor"),
                                     E("Long Range Single Motor", None, "electric", 231),
                                     E("Long Range Dual Motor", None, "electric", 408, "dual motor"))),
      (T("Standard Range Single Motor", "standard range single motor", "standard range", tier=1),
       T("Long Range Single Motor", "long range single motor", tier=2),
       T("Long Range Dual Motor", "long range dual motor", "dual motor", tier=3),
       T("Pilot", "pilot pack", tier=3), T("Plus", "plus pack", tier=3), T("Launch Edition", "launch edition", tier=3),
       P("Performance Pack", "performance pack", "performance", excludes=("bst",),
         engines=(E("Long Range Dual Motor Performance", None, "electric", 476),)),
       P("BST Edition 270", "bst edition 270", "bst edition", "bst 270", "bst", perf="hot",
         engines=(E("Long Range Dual Motor BST", None, "electric", 476),))),
      ("hatchback",), "family", "polestar 2", "polestar2", "ps2"),
    M("Polestar 3", one_gen((2024, 2026)),
      (T("Long Range Dual Motor", "long range dual motor", "dual motor", tier=2),
       P("Performance Pack", "performance pack", "performance",
         engines=(E("Long Range Dual Motor Performance", None, "electric", 517),))),
      ("suv",), "suv", "polestar 3", "polestar3"),
    M("Polestar 4", one_gen((2024, 2026)),
      (T("Long Range Single Motor", "long range single motor", "single motor", tier=1),
       T("Long Range Dual Motor", "long range dual motor", "dual motor", tier=2)),
      ("suv",), "suv", "polestar 4", "polestar4"),
)

# ---------------------------------------------------------------------------
# Chevrolet
# ---------------------------------------------------------------------------

_CH = {n: T(n, tier=t) for n, t in (("S", 1), ("SE", 2), ("SX", 2), ("LS", 2), ("LT", 3), ("LTZ", 3), ("Plus", 1),
                                     ("CDX", 3), ("Eco", 2), ("Energy", 2), ("Diamond", 3))}
_CH["S"] = T("S", "s", tier=1)
_CH["SE+"] = T("SE+", "se+", "se plus", tier=3)


def _ch(*names: str) -> tuple[Trim, ...]:
    return tuple(_CH[n] for n in names)


CHEVROLET_MODELS = (
    M("Aveo", (G("t250", "T250", (2006, 2011), "t250", *_mk(1), fl=2008), G("t300", "T300", (2011, 2015), "t300", *_mk(2))),
      _ch("S", "LS", "LT", "LTZ", "SE"), ("hatchback", "saloon"), "supermini", "aveo"),
    M("Spark", (G("m200", "M200", (2005, 2009), "m200"), G("m300", "M300", (2010, 2015), "m300", fl=2013)),
      _ch("Plus", "LS", "LT", "LTZ", "S", "SE"), ("hatchback",), "city", "spark"),
    M("Cruze", one_gen((2009, 2015), "j300", fl=2013), _ch("S", "LS", "LT", "LTZ", "Eco"),
      ("saloon", "hatchback", "estate"), "small-family", "cruze"),
    M("Captiva", one_gen((2007, 2015), "c100", "c140", fl=2011), _ch("S", "LS", "LT", "LTZ", "Diamond"),
      ("suv",), "suv", "captiva"),
    M("Matiz", one_gen((2005, 2009), "m200"), _ch("S", "SE", "SE+", "Energy"), ("hatchback",), "city", "matiz"),
    M("Lacetti", one_gen((2005, 2009), "j200"), _ch("S", "SX", "SE", "CDX"), ("hatchback", "saloon", "estate"),
      "small-family", "lacetti"),
    M("Kalos", one_gen((2005, 2008), "t200"), _ch("S", "SE", "SX"), ("hatchback", "saloon"), "supermini", "kalos"),
    M("Tacuma", one_gen((2005, 2008)), _ch("SE", "SX", "CDX"), ("mpv",), "mpv", "tacuma"),
    M("Epica", one_gen((2007, 2010)), _ch("LS", "LT"), ("saloon",), "family", "epica"),
    M("Orlando", one_gen((2011, 2015)), _ch("LS", "LT", "LTZ"), ("mpv",), "mpv", "orlando"),
    M("Trax", one_gen((2013, 2015)), _ch("LS", "LT", "LTZ"), ("suv",), "suv", "trax"),
    M("Malibu", one_gen((2012, 2015)), _ch("LT", "LTZ"), ("saloon",), "family", "malibu"),
    M("Volt", one_gen((2012, 2015), engines=(E("1.4 E-REV", 1398, "plugin-hybrid", 150, "e-rev"),)), (),
      ("hatchback",), "small-family", "volt"),
    M("Corvette",
      (G("c5", "C5", (1997, 2004), "c5"), G("c6", "C6", (2005, 2013), "c6"), G("c7", "C7", (2014, 2019), "c7"),
       G("c8", "C8", (2020, 2026), "c8")),
      (T("Stingray", "stingray", tier=3), T("Coupe", "corvette coupe", tier=2),
       T("Convertible", "corvette convertible", tier=2), T("3LT", "3lt", tier=3), T("2LT", "2lt", tier=2),
       P("Grand Sport", "grand sport", gens=("c6", "c7"), engines=(E("6.2 V8 LS3/LT1", 6162, "petrol", 466),)),
       P("Z06", "z06", perf="super", engines=(E("5.7 LS6", 5665, "petrol", 405, "ls6", years=(2001, 2004)),
                                               E("7.0 LS7", 7011, "petrol", 512, "ls7", years=(2006, 2013)),
                                               E("6.2 LT4", 6162, "petrol", 659, "lt4", years=(2015, 2019)),
                                               E("5.5 LT6", 5463, "petrol", 680, "lt6", years=(2023, 2026)))),
       P("ZR1", "zr1", "zr-1", perf="super", engines=(E("6.2 LS9", 6162, "petrol", 647, "ls9", years=(2009, 2013)),
                                                       E("6.2 LT5", 6162, "petrol", 766, "lt5", years=(2019, 2019))))),
      ("coupe", "convertible"), "sports", "corvette", "vette"),
    M("Camaro",
      (G("5th-gen", "5th gen", (2010, 2015), *_gen_n(5)), G("6th-gen", "6th gen", (2016, 2023), *_gen_n(6))),
      (T("2.0 Turbo", "2.0 turbo", "2.0t", tier=2),
       P("SS", "camaro ss", "ss", "6.2 v8", engines=(E("6.2 V8", 6162, "petrol", 453),)),
       P("ZL1", "zl1", perf="super", engines=(E("6.2 V8 Supercharged", 6162, "petrol", 659),))),
      ("coupe", "convertible"), "sports", "camaro"),
)

# ---------------------------------------------------------------------------
# Saab
# ---------------------------------------------------------------------------

_SAAB_STD = (T("Linear", tier=1), T("Vector", tier=3, excludes=("vector sport",)), T("Vector Sport", "vector sport", tier=4),
             T("Arc", tier=3), T("Airflow", tier=3), T("Griffin", tier=3), T("Turbo Edition", "turbo edition", tier=3),
             T("SE", tier=2), T("S", "s", tier=1), T("Linear Sport", "linear sport", tier=2),
             T("Sport", tier=2, excludes=("vector sport", "linear sport", "sportwagon", "sport wagon")))
_SAAB_AERO = P("Aero", "aero", engines=(E("2.0T Aero", 1985, "petrol", 210, years=(2003, 2007)),
                                       E("2.8 V6 Turbo Aero", 2792, "petrol", 250, "v6 turbo", years=(2006, 2011)),
                                       E("2.3T Aero", 2290, "petrol", 230, years=(1998, 2003)),
                                       E("1.9 TTiD Aero", 1910, "diesel", 180, "ttid", years=(2008, 2012))))

SAAB_MODELS = (
    M("9-3",
      (G("mk1", "Mk1 (1998-2002)", (1998, 2002), *_mk(1), "og", "old generation"),
       G("mk2", "Mk2 (2002-2012)", (2002, 2012), *_mk(2), "ys3f", fl=2007,
         engines=(E("1.8t", 1998, "petrol", 150, "1.8t"), E("2.0t", 1998, "petrol", 175, "2.0t"),
                  E("1.9 TiD", 1910, "diesel", 150, "tid"), E("1.9 TTiD", 1910, "diesel", 180, "ttid"),
                  E("1.8 BioPower", 1998, "petrol", 175, "biopower")))),
      _SAAB_STD + (_SAAB_AERO,
                   P("Viggen", "viggen", gens=("mk1",), engines=(E("2.3 HOT Viggen", 2290, "petrol", 230),)),
                   P("Turbo X", "turbo x", "turbox", gens=("mk2",),
                     engines=(E("2.8 V6 Turbo XWD", 2792, "petrol", 280),)),
                   P("Hirsch", "hirsch", perf="warm", engines=(E("2.0T Hirsch", 1998, "petrol", 230),))),
      ("saloon", "estate", "convertible", "hatchback"), "exec", "9-3", "93", "9 3", "9-3 sport", "9-3x",
      excludes=("9-5", "95")),
    M("9-5",
      (G("mk1", "Mk1 (1997-2010)", (1997, 2010), *_mk(1), fl=2006),
       G("mk2", "Mk2 (2010-2012)", (2010, 2012), *_mk(2), "ng", "new generation")),
      _SAAB_STD + (_SAAB_AERO, T("Turbo4", "turbo4", tier=3), T("Turbo6", "turbo6", tier=3)),
      ("saloon", "estate"), "exec", "9-5", "95", "9 5", excludes=("9-3", "93")),
    M("900", one_gen((1994, 1998), "ng900"), (T("S", "s", tier=1), T("SE", tier=2), T("Talladega", tier=3)),
      ("hatchback", "coupe", "convertible"), "exec", "900", "saab 900"),
    M("9000", one_gen((1990, 1998)), (T("CS", "cs", tier=2), T("CSE", "cse", tier=3), T("Aero", "aero", tier=4)),
      ("hatchback", "saloon"), "exec", "9000", "saab 9000"),
)

# ---------------------------------------------------------------------------
# SsangYong / KGM
# ---------------------------------------------------------------------------

_SY = (T("SE", tier=2), T("EX", tier=3), T("ELX", tier=3), T("Ventura", tier=3), T("Ultimate", tier=3),
       T("Saracen", tier=3), T("Rebel", tier=3), T("K10", "k10", tier=1), T("K20", "k20", tier=2), T("K30", "k30", tier=3),
       T("K40", "k40", tier=3), T("K50", "k50", tier=3), T("Pioneer", tier=3), T("ES", tier=1), T("S", "s", tier=1),
       T("GX", tier=2), T("LE", tier=3), T("Sport", tier=2), T("Limited", tier=3), T("Expedition", tier=2),
       T("Elite", tier=3), T("Max", tier=3))


def _sy(*names: str) -> tuple[Trim, ...]:
    by = {t.name: t for t in _SY}
    return tuple(by[n] for n in names)


SSANGYONG_MODELS = (
    M("Rexton",
      (G("mk1", "Mk1 (Y200)", (2003, 2017), *_mk(1), "y200", "rexton w", fl=2013),
       G("mk2", "Mk2 (Y400)", (2017, 2026), *_mk(2), "y400", fl=2021)),
      _sy("SE", "EX", "ELX", "Ultimate", "Saracen", "Ventura", "Limited", "Elite", "S"),
      ("suv",), "suv", "rexton", "rexton w", excludes=("rexton sports",)),
    M("Korando",
      (G("mk1", "Mk1 (KJ)", (1997, 2006), *_mk(1), "kj"),
       G("c200", "Mk2 (C200)", (2011, 2019), *_mk(2), "c200", fl=2014),
       G("c300", "Mk3 (C300)", (2019, 2026), *_mk(3), "c300",
         engines=(E("e-Motion 61.5kWh", None, "electric", 190, "e-motion", "emotion"),))),
      _sy("S", "SE", "ES", "EX", "ELX", "Ventura", "Ultimate", "Pioneer", "Sport"),
      ("suv",), "suv", "korando", excludes=("korando sports",)),
    M("Tivoli", one_gen((2015, 2026), fl=2019),
      _sy("EX", "ELX", "SE", "Ultimate", "Ventura", "K10", "K20", "K30", "K40", "Limited"),
      ("suv",), "suv", "tivoli", excludes=("tivoli xlv", "xlv")),
    M("Tivoli XLV", one_gen((2016, 2019)), _sy("EX", "ELX", "SE"), ("suv",), "suv", "tivoli xlv", "xlv"),
    M("Musso",
      (G("mk1", "Mk1", (1996, 2005), *_mk(1)), G("q200", "Mk2 (Q200)", (2018, 2026), *_mk(2), "q200", fl=2021)),
      _sy("EX", "Rebel", "Saracen", "Ultimate", "LE", "Expedition", "GX"),
      ("pickup", "suv"), "suv", "musso"),
    M("Kyron", one_gen((2006, 2012), fl=2008), _sy("S", "SE", "GX", "EX"), ("suv",), "suv", "kyron"),
    M("Rodius", (G("mk1", "Mk1", (2005, 2013), *_mk(1)),), _sy("S", "SE", "ES", "EX", "GX"), ("mpv",), "mpv",
      "rodius"),
    M("Turismo", one_gen((2013, 2019)), _sy("S", "SE", "ES", "EX", "ELX"), ("mpv",), "mpv", "turismo"),
    M("Actyon", (G("mk1", "Mk1", (2006, 2012), *_mk(1)), G("mk2", "Mk2", (2025, 2026), *_mk(2))),
      _sy("S", "SE", "EX", "Sport", "K50"), ("suv", "pickup"), "suv", "actyon", "actyon sports"),
    M("Korando Sports", one_gen((2012, 2018)), _sy("EX", "Sport", "Limited"),
      ("pickup",), "suv", "korando sports"),
    M("Torres", one_gen((2023, 2026),
                        engines=(E("1.5 T-GDi", 1497, "petrol", 163), E("EVX 73.4kWh", None, "electric", 207, "evx"))),
      _sy("K30", "K40", "K50", "Ultimate"), ("suv",), "suv", "torres", "torres evx"),
)


# ---------------------------------------------------------------------------
# Lotus / Alpine
# ---------------------------------------------------------------------------

LOTUS_MODELS = (
    M("Elise",
      (G("s1", "S1", (1996, 2001), "s1", "series 1", *_mk(1)),
       G("s2", "S2", (2001, 2011), "s2", "series 2", *_mk(2), fl=2006),
       G("s3", "S3", (2011, 2021), "s3", "series 3", *_mk(3))),
      (T("1.8", "elise 1.8", "k series", tier=2, gens=("s1", "s2")), T("S", "elise s", tier=2, excludes=("111s", "sc")),
       T("Sport 135", "sport 135", tier=3, gens=("s1",)), T("Club Racer", "club racer", tier=3),
       P("111S", "111s", "111 s", perf="warm", gens=("s1", "s2"),
         engines=(E("1.8 VVC", 1796, "petrol", 145, "vvc", years=(1999, 2001)),
                  E("1.8 VVC 156", 1796, "petrol", 156, years=(2002, 2004)))),
       P("Sport 160", "sport 160", "160", gens=("s1",), engines=(E("1.8 VVC 160", 1796, "petrol", 160),)),
       P("111R", "111r", "111 r", gens=("s2",), engines=(E("1.8 2ZZ", 1796, "petrol", 192, "2zz"),)),
       P("R", "elise r", gens=("s2",), engines=(E("1.8 2ZZ R", 1796, "petrol", 192, "2zz"),)),
       P("SC", "elise sc", "supercharged", gens=("s2", "s3"), engines=(E("1.8 2ZZ Supercharged", 1796, "petrol", 220),)),
       P("Sport 220", "sport 220", "220 sport", gens=("s3",), engines=(E("1.8 2ZR Supercharged 220", 1798, "petrol", 220),)),
       P("Sport 240", "sport 240", "240 final edition", "final edition", gens=("s3",),
         engines=(E("1.8 2ZR Supercharged 240", 1798, "petrol", 240),)),
       P("Cup 250", "cup 250", "cup250", gens=("s3",), engines=(E("1.8 2ZR Supercharged 250", 1798, "petrol", 250),)),
       P("Cup 260", "cup 260", "cup260", gens=("s3",), engines=(E("1.8 2ZR Supercharged 260", 1798, "petrol", 250),)),
       P("Sport", "elise sport", "sport 1.6", gens=("s3",), perf="warm", excludes=("sport 220", "sport 240"),
         engines=(E("1.6 1ZR", 1598, "petrol", 136, years=(2011, 2017)), E("1.8 2ZR 136", 1798, "petrol", 136, years=(2017, 2021))))),
      ("convertible",), "sports", "elise"),
    M("Exige",
      (G("s1", "S1", (2000, 2001), "s1", "series 1"),
       G("s2", "S2", (2004, 2011), "s2", "series 2"),
       G("s3", "S3 (V6)", (2012, 2021), "s3", "series 3", "v6")),
      (T("Exige", "exige 1.8", tier=2, slug="base", gens=("s1", "s2")),
       P("S", "exige s", "exige s 240", "exige s 260", excludes=("sport 350", "sport 380", "sport 410", "cup"),
         engines=(E("1.8 2ZZ Supercharged 220", 1796, "petrol", 220, years=(2006, 2008)),
                  E("1.8 2ZZ Supercharged 240", 1796, "petrol", 240, years=(2008, 2011)),
                  E("3.5 V6 Supercharged S", 3456, "petrol", 350, years=(2012, 2016)))),
       P("Cup 260", "cup 260", gens=("s2",), engines=(E("1.8 2ZZ Supercharged 260", 1796, "petrol", 260),)),
       P("V6 Cup", "v6 cup", "cup r", gens=("s3",), engines=(E("3.5 V6 Supercharged Cup", 3456, "petrol", 365),)),
       P("Sport 350", "sport 350", gens=("s3",), engines=(E("3.5 V6 Supercharged 350", 3456, "petrol", 350),)),
       P("Sport 380", "sport 380", gens=("s3",), engines=(E("3.5 V6 Supercharged 380", 3456, "petrol", 380),)),
       P("Cup 380", "cup 380", perf="super", gens=("s3",), engines=(E("3.5 V6 Supercharged 380", 3456, "petrol", 380),)),
       P("Sport 390", "sport 390", gens=("s3",), engines=(E("3.5 V6 Supercharged 400", 3456, "petrol", 397),)),
       P("Sport 410", "sport 410", perf="super", gens=("s3",),
         engines=(E("3.5 V6 Supercharged 410", 3456, "petrol", 416),)),
       P("Cup 430", "cup 430", perf="super", gens=("s3",), engines=(E("3.5 V6 Supercharged 430", 3456, "petrol", 436),))),
      ("coupe", "convertible"), "sports", "exige"),
    M("Evora", one_gen((2009, 2021), fl=2015, engines=(E("3.5 V6", 3456, "petrol", 280),)),
      (T("Evora", "evora 3.5", tier=2, slug="base"), T("Sport Racer", "sport racer", tier=3),
       P("S", "evora s", excludes=("ips",), engines=(E("3.5 V6 Supercharged S", 3456, "petrol", 350),)),
       P("400", "evora 400", engines=(E("3.5 V6 Supercharged 400", 3456, "petrol", 406),)),
       P("Sport 410", "sport 410", "evora sport 410", perf="super",
         engines=(E("3.5 V6 Supercharged 410", 3456, "petrol", 416),)),
       P("GT410", "gt410", "gt 410", "gt410 sport", perf="super",
         engines=(E("3.5 V6 Supercharged 410", 3456, "petrol", 416),)),
       P("GT430", "gt430", "gt 430", perf="super", engines=(E("3.5 V6 Supercharged 430", 3456, "petrol", 436),))),
      ("coupe",), "sports", "evora"),
    M("Emira", one_gen((2022, 2026), engines=(E("2.0 i4 Turbo", 1991, "petrol", 365, "i4", "amg"),)),
      (T("First Edition", "first edition", tier=3), T("Turbo", "emira turbo", "i4", tier=2),
       T("Turbo SE", "turbo se", tier=3),
       P("V6", "v6", "v6 first edition", "emira v6", engines=(E("3.5 V6 Supercharged", 3456, "petrol", 405),))),
      ("coupe",), "sports", "emira"),
    M("Eletre", one_gen((2023, 2026), engines=(E("112kWh", None, "electric", 612),)),
      (T("Eletre", "eletre 600", tier=2, slug="base"), T("S", "eletre s", tier=3),
       P("R", "eletre r", perf="super", engines=(E("112kWh R", None, "electric", 918),))),
      ("suv",), "suv", "eletre"),
    M("Emeya", one_gen((2024, 2026)), (T("S", "emeya s", tier=2),), ("saloon",), "luxury", "emeya"),
    M("Esprit", one_gen((1990, 2004)),
      (T("GT3", "gt3", tier=2), T("S4", "s4", tier=2), T("Sport 300", "sport 300", tier=3),
       P("V8", "esprit v8", "v8", engines=(E("3.5 V8 Twin Turbo", 3506, "petrol", 354),))),
      ("coupe",), "sports", "esprit"),
    M("Europa S", one_gen((2006, 2010)), (T("SE", tier=3),), ("coupe",), "sports", "europa s", "europa"),
    M("Elan", one_gen((1990, 1995), "m100"), (T("SE", tier=3),), ("convertible",), "sports", "elan"),
    M("340R", one_gen((2000, 2001)), (), ("convertible",), "sports", "340r", "340 r"),
    M("2-Eleven", one_gen((2007, 2011)), (), ("convertible",), "sports", "2-eleven", "2 eleven", "211"),
)

ALPINE_MODELS = (
    M("A110", one_gen((2018, 2026), fl=2022,
                      engines=(E("1.8 Turbo 252", 1798, "petrol", 252), E("1.8 Turbo 300", 1798, "petrol", 300))),
      (T("Premiere Edition", "premiere edition", "première edition", tier=3), T("Pure", tier=2), T("Legende",
                                                                                                  "legende", "légende", tier=3),
       T("GT", "a110 gt", tier=3, excludes=("gts",)), T("Color Edition", "color edition", tier=3),
       P("S", "a110 s", engines=(E("1.8 Turbo S", 1798, "petrol", 292, years=(2019, 2021)),
                                 E("1.8 Turbo S 300", 1798, "petrol", 300, years=(2022, 2026)))),
       P("R", "a110 r", perf="super", engines=(E("1.8 Turbo R", 1798, "petrol", 300),))),
      ("coupe",), "sports", "a110", "a 110"),
    M("A290", one_gen((2025, 2026)), (T("GT", "a290 gt", tier=2), T("GT Premium", "gt premium", tier=3),
                                      P("GTS", "gts", "gt performance", engines=(E("52kWh 220", None, "electric", 220),))),
      ("hatchback",), "supermini", "a290", "a 290"),
)

# ---------------------------------------------------------------------------
# Daihatsu / Proton
# ---------------------------------------------------------------------------

_DH = (T("S", "s", tier=1), T("SE", tier=2), T("SL", tier=3), T("SX", tier=3), T("EL", tier=1), T("GL", tier=2),
       T("GXi", "gxi", tier=3), T("Sport", tier=3), T("Independent", tier=2), T("TDX", "tdx", tier=2),
       T("TDS", "tds", tier=3), T("Li", "li", tier=2))


def _dh(*names: str) -> tuple[Trim, ...]:
    by = {t.name: t for t in _DH}
    return tuple(by[n] for n in names)


DAIHATSU_MODELS = (
    M("Sirion", (G("mk1", "Mk1", (1998, 2004), *_mk(1)), G("mk2", "Mk2", (2005, 2011), *_mk(2))),
      _dh("S", "SE", "SL", "EL", "GL") + (P("Sport", "sirion sport", "1.5 sport", perf="warm", gens=("mk2",),
                                             engines=(E("1.5 Sport", 1495, "petrol", 103),)),),
      ("hatchback",), "supermini", "sirion"),
    M("Charade", (G("g200", "G200", (1993, 2000)), G("mk2", "2011 (Yaris-based)", (2011, 2013))),
      _dh("S", "SE", "GL", "GXi", "Li"), ("hatchback", "saloon"), "supermini", "charade"),
    M("Terios", (G("j100", "J100", (1997, 2005), *_mk(1)), G("j200", "J200", (2006, 2012), *_mk(2))),
      _dh("S", "SE", "SX", "EL"), ("suv",), "suv", "terios"),
    M("Cuore", one_gen((1995, 2008), "l251", "l276"), _dh("EL", "GL", "S", "SE"), ("hatchback",), "city", "cuore"),
    M("Copen", one_gen((2003, 2011), "l880"), (T("1.3", "copen 1.3", tier=2), T("660", "copen 660", "0.66", tier=1)),
      ("convertible",), "sports", "copen"),
    M("Materia", one_gen((2007, 2011)), _dh("S", "SE"), ("hatchback",), "supermini", "materia"),
    M("YRV", one_gen((2001, 2005)),
      _dh("EL", "S", "SE") + (P("Turbo", "yrv turbo", "turbo", perf="warm", engines=(E("1.3 Turbo", 1298, "petrol", 139),)),),
      ("mpv",), "supermini", "yrv"),
    M("Move", one_gen((1997, 2002)), _dh("EL", "GL"), ("mpv",), "city", "move", "grand move"),
    M("Fourtrak", one_gen((1990, 2002)), _dh("Independent", "TDX", "TDS"), ("suv",), "suv", "fourtrak"),
    M("Hijet", one_gen((1995, 2005)), (), ("van",), "van", "hijet"),
    M("Applause", one_gen((1995, 2000)), _dh("GL", "GXi"), ("hatchback",), "small-family", "applause"),
)

_PR = (T("GL", tier=1), T("GLS", tier=2), T("GSX", tier=3), T("SE", tier=2), T("LX", tier=1), T("GX", tier=2),
       T("Style", tier=2), T("Ice", tier=2), T("Street", tier=2), T("Sport", tier=3), T("Lux", tier=3),
       T("SX", tier=3))


def _pr(*names: str) -> tuple[Trim, ...]:
    by = {t.name: t for t in _PR}
    return tuple(by[n] for n in names)


PROTON_MODELS = (
    M("Persona", (G("mk1", "Mk1 (Wira)", (1996, 2007), *_mk(1)), G("mk2", "Mk2", (2008, 2015), *_mk(2))),
      _pr("GL", "GLS", "SE", "LX", "GX", "Style"), ("hatchback", "saloon", "coupe"), "small-family", "persona", "wira"),
    M("Satria",
      one_gen((1995, 2004)),
      _pr("GL", "GLS", "SE") + (P("GTi", "gti", "satria gti", engines=(E("1.8 GTi", 1834, "petrol", 140),)),),
      ("hatchback",), "supermini", "satria", "compact", excludes=("satria neo", "neo")),
    M("Satria Neo", one_gen((2007, 2015)),
      _pr("GSX", "Lux", "Sport", "Style")
      + (P("R3", "r3", "satria neo r3", perf="warm", engines=(E("1.6 R3", 1597, "petrol", 125),)),),
      ("hatchback",), "supermini", "satria neo", "neo"),
    M("Impian", one_gen((2001, 2008)), _pr("GL", "GLS", "GSX"), ("saloon",), "family", "impian"),
    M("Gen-2", one_gen((2004, 2012)), _pr("GL", "GLS", "GSX", "Ice", "Street", "Lux"), ("hatchback",), "small-family",
      "gen-2", "gen2", "gen 2"),
    M("Savvy", one_gen((2005, 2011)), _pr("Style", "Street", "SE"), ("hatchback",), "city", "savvy"),
    M("Exora", one_gen((2010, 2014)), _pr("GSX", "GX"), ("mpv",), "mpv", "exora"),
    M("Iriz", one_gen((2014, 2016)), _pr("Sport", "SE", "SX"), ("hatchback",), "supermini", "iriz"),
    M("Waja", one_gen((2001, 2006)), _pr("GL", "GLS"), ("saloon",), "family", "waja"),
    M("Arena", one_gen((2002, 2010)), _pr("GL", "GLS", "GSX"), ("pickup",), "van", "arena", "jumbuck"),
)

# ---------------------------------------------------------------------------
# Dodge / Chrysler / Cadillac
# ---------------------------------------------------------------------------

_US = {n: T(n, tier=t) for n, t in (("SE", 1), ("SXT", 2), ("Crew", 3), ("Touring", 2), ("Limited", 3),
                                     ("Classic", 1), ("Sport", 2), ("Luxury", 2), ("Elegance", 3),
                                     ("Sport Luxury", 3), ("Premium", 3), ("Platinum", 3), ("CRD", 2), ("LX", 1),
                                     ("Executive", 3), ("Stow 'n Go", 2), ("Signature", 3))}
_US["R/T"] = T("R/T", "r/t", "rt", tier=4, perf="warm")
_US["S"] = T("S", "s", tier=1)
_US["Stow 'n Go"] = T("Stow 'n Go", "stow n go", "stow 'n go", "stow and go", tier=2, slug="stow-n-go")
_US["Elegance"] = T("Elegance", tier=3)
_US["Sport Luxury"] = T("Sport Luxury", "sport luxury", tier=3)


def _us(*names: str) -> tuple[Trim, ...]:
    return tuple(_US[n] for n in names)


DODGE_MODELS = (
    M("Caliber", one_gen((2006, 2011)),
      _us("S", "SE", "SXT", "Sport") + (P("SRT4", "srt4", "srt-4", "srt 4", engines=(E("2.4 Turbo SRT4", 2360, "petrol", 250),)),),
      ("hatchback",), "small-family", "caliber"),
    M("Nitro", one_gen((2007, 2011)), _us("SE", "SXT", "R/T"), ("suv",), "suv", "nitro"),
    M("Journey", one_gen((2008, 2011)), _us("SE", "SXT", "R/T", "Crew"), ("suv", "mpv"), "mpv", "journey"),
    M("Avenger", one_gen((2007, 2010)), _us("SE", "SXT", "R/T"), ("saloon",), "family", "avenger"),
    M("Viper", (G("sr2", "SR II", (1996, 2002)), G("zb", "ZB", (2003, 2010)), G("vx", "VX", (2013, 2017))),
      (P("SRT-10", "srt-10", "srt10", "srt 10", perf="super", engines=(E("8.3 V10", 8277, "petrol", 507),)),
       P("GTS", "gts", perf="super", engines=(E("8.0 V10", 7990, "petrol", 456),)),
       P("ACR", "acr", perf="super", engines=(E("8.4 V10", 8382, "petrol", 654),))),
      ("coupe", "convertible"), "sports", "viper"),
    M("Challenger", one_gen((2008, 2023), fl=2015),
      (T("SXT", tier=2), T("GT", "challenger gt", tier=3), P("R/T", "r/t", "rt", engines=(E("5.7 HEMI", 5654, "petrol", 380, "hemi"),)),
       P("Scat Pack", "scat pack", engines=(E("6.4 HEMI", 6417, "petrol", 492, "392"),)),
       P("SRT8", "srt8", "srt-8", "srt 392", engines=(E("6.4 HEMI", 6417, "petrol", 477),)),
       P("SRT Hellcat", "hellcat", "srt hellcat", "redeye", perf="super",
         engines=(E("6.2 HEMI Supercharged", 6166, "petrol", 717),))),
      ("coupe",), "sports", "challenger"),
    M("Charger", one_gen((2006, 2023)),
      (T("SXT", tier=2), P("R/T", "r/t", "rt", engines=(E("5.7 HEMI", 5654, "petrol", 370, "hemi"),)),
       P("SRT8", "srt8", "srt-8", engines=(E("6.4 HEMI", 6417, "petrol", 477),)),
       P("SRT Hellcat", "hellcat", "srt hellcat", perf="super", engines=(E("6.2 HEMI Supercharged", 6166, "petrol", 717),))),
      ("saloon",), "exec", "charger"),
    M("Ram", one_gen((2009, 2026), "ds", "dt"),
      (T("Laramie", tier=3), T("Big Horn", "big horn", tier=2), T("Rebel", tier=3), T("Limited", tier=3),
       P("TRX", "trx", perf="super", engines=(E("6.2 HEMI Supercharged", 6166, "petrol", 712),))),
      ("pickup",), "van", "ram", "ram 1500", "dodge ram"),
    M("Durango", one_gen((2011, 2023)), _us("SXT", "R/T", "Limited"), ("suv",), "suv", "durango"),
)

CHRYSLER_MODELS = (
    M("PT Cruiser", one_gen((2000, 2010), fl=2006),
      _us("Classic", "Touring", "Limited", "Sport", "CRD") + (T("Pacific Coast Highway", "pacific coast highway", tier=3),
                                                             P("GT", "pt cruiser gt", "gt", "2.4 turbo",
                                                               engines=(E("2.4 Turbo GT", 2429, "petrol", 223),))),
      ("hatchback", "convertible"), "small-family", "pt cruiser", "ptcruiser", "pt-cruiser"),
    M("300C",
      (G("lx", "LX (2005-2010)", (2005, 2011), "lx", *_mk(1)), G("ld", "LD (2012-2015)", (2012, 2015), "ld", *_mk(2))),
      _us("CRD", "Limited", "Executive", "Luxury", "Touring")
      + (T("Heritage", tier=3),
         P("SRT8", "srt8", "srt-8", "srt 8", "srt", engines=(E("6.1 HEMI", 6059, "petrol", 431, years=(2006, 2010)),
                                                            E("6.4 HEMI", 6417, "petrol", 471, years=(2012, 2015))))),
      ("saloon", "estate"), "exec", "300c", "300 c", "300c touring"),
    M("Grand Voyager",
      (G("rg", "RG (2001-2007)", (2001, 2007), "rg"), G("rt", "RT (2008-2016)", (2008, 2016), "rt")),
      _us("SE", "LX", "Limited", "Touring", "Executive", "Stow 'n Go", "Signature"), ("mpv",), "mpv",
      "grand voyager", "voyager"),
    M("Crossfire", one_gen((2003, 2008)),
      _us("Limited") + (P("SRT-6", "srt-6", "srt6", "srt 6", engines=(E("3.2 V6 Supercharged", 3199, "petrol", 335),)),),
      ("coupe", "convertible"), "sports", "crossfire"),
    M("Sebring", one_gen((2007, 2010)), _us("Touring", "Limited", "LX"), ("saloon", "convertible"), "family", "sebring"),
    M("Neon", one_gen((1995, 2004)), _us("LX", "SE", "Sport"), ("saloon",), "small-family", "neon"),
    M("Stratus", one_gen((1995, 2001)), _us("LX", "SE"), ("saloon", "convertible"), "family", "stratus"),
    M("Delta", one_gen((2011, 2014)), _us("SE", "Limited", "Platinum"), ("hatchback",), "small-family", "delta"),
    M("Ypsilon", one_gen((2011, 2015)), _us("S", "SE", "Limited", "Platinum"), ("hatchback",), "city", "ypsilon"),
)

CADILLAC_MODELS = (
    M("CTS",
      (G("mk1", "Mk1", (2003, 2007), *_mk(1)), G("mk2", "Mk2", (2008, 2014), *_mk(2))),
      _us("Sport Luxury", "Elegance", "Luxury", "Premium")
      + (P("CTS-V", "cts-v", "cts v", "ctsv", perf="super",
           engines=(E("6.0 V8", 5967, "petrol", 406, years=(2004, 2007)),
                    E("6.2 V8 Supercharged", 6162, "petrol", 564, years=(2009, 2014)))),),
      ("saloon", "estate", "coupe"), "exec", "cts"),
    M("BLS", one_gen((2006, 2010)), _us("Sport", "Elegance", "Sport Luxury"), ("saloon", "estate"), "exec", "bls"),
    M("STS", one_gen((2005, 2011)),
      _us("Elegance", "Sport Luxury") + (P("STS-V", "sts-v", "stsv", perf="super",
                                            engines=(E("4.4 V8 Supercharged", 4371, "petrol", 476),)),),
      ("saloon",), "exec", "sts"),
    M("SRX", one_gen((2004, 2010)), _us("Sport", "Elegance", "Sport Luxury"), ("suv",), "suv", "srx"),
    M("Escalade", one_gen((2002, 2026)), _us("Sport", "Luxury", "Platinum", "Premium"), ("suv",), "luxury", "escalade"),
    M("ATS", one_gen((2013, 2015)), _us("Elegance", "Luxury", "Premium"), ("saloon", "coupe"), "exec", "ats"),
    M("XT4", one_gen((2019, 2021)), _us("Luxury", "Sport", "Premium"), ("suv",), "suv", "xt4"),
    M("Lyriq", one_gen((2025, 2026)), (T("Luxury", tier=2), T("Sport", tier=3)), ("suv",), "suv", "lyriq"),
    M("Optiq", one_gen((2025, 2026)), (T("Luxury", tier=2), T("Sport", tier=3)), ("suv",), "suv", "optiq"),
)


# ---------------------------------------------------------------------------
# Supercar and luxury makes (models are the model lines; special versions are perf trims)
# ---------------------------------------------------------------------------

LAMBORGHINI_MODELS = (
    M("Gallardo", one_gen((2003, 2013), fl=2008),
      (T("LP560-4", "lp560-4", "lp560", "lp 560", tier=3, perf="super"),
       T("LP550-2", "lp550-2", "lp550", tier=3, perf="super"),
       P("Superleggera", "superleggera", "lp570-4 superleggera", perf="super", excludes=("performante",),
         engines=(E("5.0 V10 Superleggera", 4961, "petrol", 530, years=(2007, 2008)),
                  E("5.2 V10 570", 5204, "petrol", 570, years=(2010, 2013)))),
       P("Performante", "performante", "lp570-4 performante", perf="super",
         engines=(E("5.2 V10 570", 5204, "petrol", 570),))),
      ("coupe", "convertible"), "sports", "gallardo"),
    M("Huracan", one_gen((2014, 2024), fl=2019),
      (T("LP610-4", "lp610-4", "lp610", "lp 610", tier=3, perf="super"),
       T("LP580-2", "lp580-2", "lp580", tier=3, perf="super"),
       T("EVO", "evo", tier=3, perf="super", excludes=("evo rwd",)), T("EVO RWD", "evo rwd", tier=3, perf="super"),
       P("Performante", "performante", perf="super", engines=(E("5.2 V10 640", 5204, "petrol", 640),)),
       P("STO", "sto", perf="super", engines=(E("5.2 V10 640", 5204, "petrol", 640),)),
       P("Tecnica", "tecnica", perf="super", engines=(E("5.2 V10 640", 5204, "petrol", 640),)),
       P("Sterrato", "sterrato", perf="super", engines=(E("5.2 V10 610", 5204, "petrol", 610),))),
      ("coupe", "convertible"), "sports", "huracan", "huracán"),
    M("Temerario", one_gen((2025, 2026)), (), ("coupe",), "sports", "temerario"),
    M("Murcielago", one_gen((2001, 2010), fl=2006),
      (T("LP640", "lp640", "lp 640", tier=3, perf="super"),
       P("LP670-4 SV", "lp670-4 sv", "lp670", "sv", perf="super", engines=(E("6.5 V12 670", 6496, "petrol", 670),))),
      ("coupe", "convertible"), "sports", "murcielago", "murciélago"),
    M("Aventador", one_gen((2011, 2022), fl=2016),
      (T("LP700-4", "lp700-4", "lp700", tier=3, perf="super"), T("S", "aventador s", "lp740-4", tier=3, perf="super"),
       P("SV", "aventador sv", "lp750-4", "superveloce", perf="super", excludes=("svj",),
         engines=(E("6.5 V12 750", 6498, "petrol", 750),)),
       P("SVJ", "svj", "lp770-4", perf="super", engines=(E("6.5 V12 770", 6498, "petrol", 770),)),
       P("Ultimae", "ultimae", "lp780-4", perf="super", engines=(E("6.5 V12 780", 6498, "petrol", 780),))),
      ("coupe", "convertible"), "sports", "aventador"),
    M("Revuelto", one_gen((2024, 2026)), (), ("coupe",), "sports", "revuelto"),
    M("Urus", one_gen((2018, 2026), fl=2022, engines=(E("4.0 V8 Twin Turbo", 3996, "petrol", 650),)),
      (T("S", "urus s", tier=3, perf="super"),
       P("Performante", "performante", "urus performante", perf="super", engines=(E("4.0 V8 666", 3996, "petrol", 666),)),
       P("SE", "urus se", perf="super", engines=(E("4.0 V8 PHEV", 3996, "plugin-hybrid", 800),))),
      ("suv",), "suv", "urus"),
    M("Diablo", one_gen((1990, 2001)),
      (T("VT", "vt", tier=3, perf="super"), P("SV", "diablo sv", "sv", perf="super", engines=(E("5.7 V12", 5707, "petrol", 510),)),
       P("GT", "diablo gt", perf="super", engines=(E("6.0 V12", 5992, "petrol", 575),))),
      ("coupe", "convertible"), "sports", "diablo"),
)


def _fm(name: str, years: tuple[int, int], aliases: tuple[str, ...], specials: tuple[Trim, ...] = (),
        bodies: tuple[str, ...] = ("coupe", "convertible"), segment: str = "sports", fl: int | None = None,
        excludes: tuple[str, ...] = ()) -> Model:
    return M(name, one_gen(years, fl=fl), specials, bodies, segment, *aliases, excludes=excludes)


FERRARI_MODELS = (
    _fm("F355", (1994, 1999), ("f355", "355")),
    _fm("360", (1999, 2005), ("360", "360 modena", "360 spider"),
        (P("Challenge Stradale", "challenge stradale", "cs", perf="super", engines=(E("3.6 V8 CS", 3586, "petrol", 425),)),)),
    _fm("F430", (2004, 2009), ("f430", "430", "f430 spider"),
        (P("Scuderia", "scuderia", "430 scuderia", perf="super", excludes=("16m",), engines=(E("4.3 V8 Scuderia", 4308, "petrol", 510),)),
         P("16M", "16m", "scuderia spider 16m", perf="super", engines=(E("4.3 V8 Scuderia", 4308, "petrol", 510),)))),
    _fm("458", (2010, 2015), ("458", "458 italia", "458 spider"),
        (P("Speciale", "speciale", "458 speciale", perf="super", engines=(E("4.5 V8 Speciale", 4497, "petrol", 605),)),)),
    _fm("488", (2015, 2019), ("488", "488 gtb", "488 spider"),
        (P("Pista", "pista", "488 pista", perf="super", engines=(E("3.9 V8 Pista", 3902, "petrol", 720),)),)),
    _fm("F8", (2019, 2023), ("f8", "f8 tributo", "f8 spider")),
    _fm("296", (2022, 2026), ("296", "296 gtb", "296 gts"),
        (P("Speciale", "speciale", "296 speciale", perf="super", engines=(E("3.0 V6 PHEV Speciale", 2992, "plugin-hybrid", 880),)),)),
    _fm("SF90", (2020, 2026), ("sf90", "sf90 stradale", "sf90 spider"),
        (P("XX", "sf90 xx", "xx", perf="super", engines=(E("4.0 V8 PHEV XX", 3990, "plugin-hybrid", 1030),)),)),
    _fm("550", (1996, 2001), ("550", "550 maranello", "550 barchetta")),
    _fm("575M", (2002, 2006), ("575m", "575", "575 maranello")),
    _fm("599", (2006, 2012), ("599", "599 gtb", "599 fiorano"),
        (P("GTO", "599 gto", "gto", perf="super", engines=(E("6.0 V12 GTO", 5999, "petrol", 670),)),)),
    _fm("F12", (2012, 2017), ("f12", "f12berlinetta", "f12 berlinetta"),
        (P("TdF", "tdf", "f12tdf", perf="super", engines=(E("6.3 V12 TdF", 6262, "petrol", 780),)),)),
    _fm("812", (2017, 2024), ("812", "812 superfast", "812 gts"),
        (P("Competizione", "competizione", "812 competizione", perf="super",
           engines=(E("6.5 V12 Competizione", 6496, "petrol", 830),)),)),
    _fm("12Cilindri", (2024, 2026), ("12cilindri", "12 cilindri")),
    _fm("California", (2009, 2017), ("california", "california t"), fl=2014,
        specials=(T("T", "california t", tier=3, perf="super"),
                  P("Handling Speciale", "handling speciale", perf="super", engines=(E("3.9 V8 HS", 3855, "petrol", 560),)))),
    _fm("Portofino", (2018, 2023), ("portofino", "portofino m")),
    _fm("Roma", (2020, 2026), ("roma", "roma spider")),
    _fm("FF", (2011, 2016), ("ff",), bodies=("coupe",)),
    _fm("GTC4Lusso", (2016, 2020), ("gtc4lusso", "gtc4 lusso", "gtc4lusso t"), bodies=("coupe",)),
    _fm("612 Scaglietti", (2004, 2011), ("612", "612 scaglietti", "scaglietti"), bodies=("coupe",)),
    _fm("456", (1993, 2003), ("456", "456m", "456 gt"), bodies=("coupe",)),
    _fm("Purosangue", (2023, 2026), ("purosangue",), bodies=("suv",), segment="suv"),
    _fm("Enzo", (2002, 2004), ("enzo",), bodies=("coupe",)),
    _fm("LaFerrari", (2013, 2016), ("laferrari", "la ferrari"), bodies=("coupe", "convertible")),
)

_MAS = {n: T(n, tier=t) for n, t in (("GT", 2), ("GranSport", 4), ("GranLusso", 3), ("Modena", 3), ("Sport", 3),
                                      ("Cambiocorsa", 2), ("Executive GT", 3), ("Folgore", 3), ("Ultima", 3))}
_MAS_TROFEO = P("Trofeo", "trofeo", perf="super", engines=(E("3.8 V8 Twin Turbo Trofeo", 3799, "petrol", 580),))


def _mas(*names: str) -> tuple[Trim, ...]:
    return tuple(_MAS[n] for n in names)


MASERATI_MODELS = (
    M("Ghibli", one_gen((2013, 2023), "m157", fl=2017,
                        engines=(E("3.0 V6 Diesel", 2987, "diesel", 275), E("3.0 V6 S", 2979, "petrol", 410),
                                 E("2.0 Hybrid", 1995, "hybrid", 330))),
      _mas("GT", "GranSport", "GranLusso", "Ultima")
      + (P("S", "ghibli s", "s q4", "sq4", perf="hot", excludes=("trofeo",), engines=(E("3.0 V6 S", 2979, "petrol", 410),)),
         _MAS_TROFEO),
      ("saloon",), "exec", "ghibli"),
    M("Levante", one_gen((2016, 2023), fl=2021,
                         engines=(E("3.0 V6 Diesel", 2987, "diesel", 275), E("3.0 V6 S", 2979, "petrol", 430))),
      _mas("GT", "GranSport", "GranLusso", "Ultima")
      + (P("S", "levante s", perf="hot", excludes=("trofeo", "gts"), engines=(E("3.0 V6 S", 2979, "petrol", 430),)),
         P("GTS", "gts", "levante gts", perf="super", engines=(E("3.8 V8 GTS", 3799, "petrol", 530),)), _MAS_TROFEO),
      ("suv",), "suv", "levante"),
    M("Quattroporte",
      (G("v", "Quattroporte V", (2004, 2012), "qp5", fl=2008), G("vi", "Quattroporte VI", (2013, 2023), "qp6", fl=2016)),
      _mas("GranSport", "GranLusso", "Executive GT", "Sport")
      + (P("S", "quattroporte s", perf="hot", excludes=("gts", "sport gt s"), engines=(E("4.7 V8 S", 4691, "petrol", 430),)),
         P("Sport GT S", "sport gt s", "sport gts", gens=("v",), engines=(E("4.7 V8 Sport GT S", 4691, "petrol", 440),)),
         P("GTS", "gts", "quattroporte gts", perf="super", gens=("vi",),
           engines=(E("3.8 V8 GTS", 3799, "petrol", 530),)), _MAS_TROFEO),
      ("saloon",), "luxury", "quattroporte", "qp"),
    M("GranTurismo",
      (G("mk1", "Mk1", (2007, 2019), *_mk(1), fl=2012), G("mk2", "Mk2", (2023, 2026), *_mk(2))),
      _mas("Sport", "Modena", "Folgore")
      + (P("S", "granturismo s", perf="hot", excludes=("mc stradale", "sport"), gens=("mk1",),
           engines=(E("4.7 V8 S", 4691, "petrol", 440),)),
         P("MC Stradale", "mc stradale", "mcstradale", perf="super", gens=("mk1",),
           engines=(E("4.7 V8 MC", 4691, "petrol", 460),)),
         P("Trofeo", "trofeo", perf="super", gens=("mk2",), engines=(E("3.0 V6 Nettuno", 2992, "petrol", 550),))),
      ("coupe",), "sports", "granturismo", "gran turismo", excludes=("grancabrio", "gran cabrio")),
    M("GranCabrio", (G("mk1", "Mk1", (2010, 2019), *_mk(1)), G("mk2", "Mk2", (2024, 2026), *_mk(2))),
      _mas("Sport", "Folgore") + (P("MC", "grancabrio mc", "mc", perf="super", engines=(E("4.7 V8 MC", 4691, "petrol", 460),)),),
      ("convertible",), "sports", "grancabrio", "gran cabrio"),
    M("Grecale", one_gen((2022, 2026)), _mas("GT", "Modena", "Folgore") + (
        P("Trofeo", "trofeo", perf="super", engines=(E("3.0 V6 Nettuno", 2992, "petrol", 530),)),),
      ("suv",), "suv", "grecale"),
    M("MC20", one_gen((2021, 2026)), (), ("coupe", "convertible"), "sports", "mc20", "mc20 cielo"),
    M("Coupe", one_gen((2002, 2007)), _mas("Cambiocorsa", "GT")
      + (P("GranSport", "gransport", "gran sport", engines=(E("4.2 V8 GranSport", 4244, "petrol", 400),)),),
      ("coupe", "convertible"), "sports", "4200", "4200 gt", "maserati coupe", "spyder", "coupe",
      excludes=("3200",)),
    M("3200 GT", one_gen((1998, 2002)), (), ("coupe",), "sports", "3200 gt", "3200gt", "3200"),
)

BENTLEY_MODELS = (
    M("Continental GT",
      (G("mk1", "Mk1", (2003, 2011), *_mk(1), fl=2008), G("mk2", "Mk2", (2011, 2018), *_mk(2), fl=2015),
       G("mk3", "Mk3", (2018, 2024), *_mk(3)), G("mk4", "Mk4", (2024, 2026), *_mk(4))),
      (T("W12", "w12", tier=3, perf="hot"), T("V8", "v8", tier=2, perf="hot", excludes=("v8 s",)),
       T("V8 S", "v8 s", tier=3, perf="hot"), T("Mulliner", tier=3, perf="hot"), T("Azure", tier=3, perf="hot"),
       P("Speed", "speed", perf="super", excludes=("supersports",),
         engines=(E("6.0 W12 Speed", 5998, "petrol", 610), E("6.0 W12 Speed 635", 5998, "petrol", 635),
                  E("6.0 W12 Speed 659", 5998, "petrol", 659))),
       P("Supersports", "supersports", "super sports", perf="super", engines=(E("6.0 W12 Supersports", 5998, "petrol", 710),)),
       P("GT3-R", "gt3-r", "gt3r", perf="super", engines=(E("4.0 V8 GT3-R", 3993, "petrol", 580),))),
      ("coupe", "convertible"), "luxury", "continental gt", "continental gtc", "conti gt", "gtc", "continental",
      excludes=("flying spur", "continental r", "continental t")),
    M("Flying Spur",
      (G("mk1", "Mk1 (Continental Flying Spur)", (2005, 2013), *_mk(1), fl=2009), G("mk2", "Mk2", (2013, 2019), *_mk(2)),
       G("mk3", "Mk3", (2019, 2026), *_mk(3))),
      (T("W12", "w12", tier=3), T("V8", "v8", tier=2), T("Mulliner", tier=3), T("Azure", tier=3),
       P("Speed", "speed", perf="super", engines=(E("6.0 W12 Speed", 5998, "petrol", 635),))),
      ("saloon",), "luxury", "flying spur", "continental flying spur"),
    M("Bentayga", one_gen((2016, 2026), fl=2020),
      (T("V8", "v8", tier=2), T("W12", "w12", tier=3), T("Hybrid", tier=2), T("Azure", tier=3), T("S", "bentayga s", tier=3),
       T("EWB", "ewb", tier=3), T("Mulliner", tier=3),
       P("Speed", "speed", perf="super", engines=(E("6.0 W12 Speed", 5950, "petrol", 635),))),
      ("suv",), "luxury", "bentayga"),
    M("Mulsanne", one_gen((2010, 2020), fl=2016),
      (T("Mulsanne", "mulsanne 6.75", tier=2, slug="base"), T("EWB", "ewb", tier=3),
       P("Speed", "speed", "mulsanne speed", perf="hot", engines=(E("6.75 V8 Speed", 6752, "petrol", 537),))),
      ("saloon",), "luxury", "mulsanne"),
    M("Arnage", one_gen((1998, 2009)),
      (T("Green Label", "green label", tier=2), T("Red Label", "red label", tier=2), T("R", "arnage r", tier=3),
       T("RL", "arnage rl", tier=3), P("T", "arnage t", engines=(E("6.75 V8 Twin Turbo T", 6752, "petrol", 457),))),
      ("saloon",), "luxury", "arnage"),
    M("Azure", one_gen((1995, 2010)), (T("T", "azure t", tier=3),), ("convertible",), "luxury", "azure",
      excludes=("continental",)),
    M("Brooklands", one_gen((2008, 2011)), (), ("coupe",), "luxury", "brooklands"),
    M("Continental R", one_gen((1991, 2003)), (T("T", "continental t", tier=3),), ("coupe",), "luxury",
      "continental r", "continental t"),
)

ROLLS_ROYCE_MODELS = (
    M("Phantom", (G("vii", "Phantom VII", (2003, 2017), "vii", "7", fl=2012), G("viii", "Phantom VIII", (2018, 2026), "viii", "8")),
      (T("EWB", "ewb", "extended wheelbase", tier=3), T("Drophead", "drophead", "drophead coupe", tier=3),
       T("Coupe", "phantom coupe", tier=3)),
      ("saloon", "coupe", "convertible"), "luxury", "phantom"),
    M("Ghost", (G("mk1", "Mk1", (2010, 2020), *_mk(1), fl=2014), G("mk2", "Mk2", (2021, 2026), *_mk(2))),
      (T("EWB", "ewb", tier=3), T("Series II", "series ii", "series 2", tier=3),
       P("Black Badge", "black badge", perf="super", engines=(E("6.75 V12 Black Badge", 6749, "petrol", 600),))),
      ("saloon",), "luxury", "ghost"),
    M("Wraith", one_gen((2013, 2023)),
      (P("Black Badge", "black badge", perf="super", engines=(E("6.6 V12 Black Badge", 6592, "petrol", 632),)),),
      ("coupe",), "luxury", "wraith"),
    M("Dawn", one_gen((2016, 2023)),
      (P("Black Badge", "black badge", perf="super", engines=(E("6.6 V12 Black Badge", 6592, "petrol", 600),)),),
      ("convertible",), "luxury", "dawn"),
    M("Cullinan", (G("mk1", "Mk1", (2018, 2026), *_mk(1), fl=2024),),
      (P("Black Badge", "black badge", perf="super", engines=(E("6.75 V12 Black Badge", 6749, "petrol", 600),)),),
      ("suv",), "luxury", "cullinan"),
    M("Spectre", one_gen((2023, 2026)), (), ("coupe",), "luxury", "spectre"),
    M("Silver Seraph", one_gen((1998, 2002)), (T("Park Ward", "park ward", tier=3),), ("saloon",), "luxury",
      "silver seraph", "seraph"),
    M("Corniche", one_gen((2000, 2002)), (), ("convertible",), "luxury", "corniche"),
    M("Silver Spur", one_gen((1990, 2000)), (), ("saloon",), "luxury", "silver spur", "silver spirit"),
)

ASTON_MARTIN_MODELS = (
    M("Vantage",
      (G("v8-vantage", "V8 Vantage (2005-2017)", (2005, 2018), "v8 vantage", "ay", fl=2008,
         engines=(E("4.3 V8", 4280, "petrol", 385), E("4.7 V8", 4735, "petrol", 426))),
       G("2018", "Vantage (2018+)", (2018, 2026), "new vantage", "2018 vantage",
         engines=(E("4.0 V8 Twin Turbo", 3982, "petrol", 510), E("4.0 V8 Twin Turbo 665", 3982, "petrol", 665)))),
      (T("N400", "n400", tier=3), T("N420", "n420", tier=3), T("Roadster", "vantage roadster", tier=3),
       T("AMR", "vantage amr", tier=3),
       P("S", "v8 vantage s", "vantage s", gens=("v8-vantage",), excludes=("v12",),
         engines=(E("4.7 V8 S", 4735, "petrol", 436),)),
       P("V12 Vantage", "v12 vantage", "v12", perf="super", excludes=("v12 vantage s",),
         engines=(E("5.9 V12", 5935, "petrol", 517),)),
       P("V12 Vantage S", "v12 vantage s", "v12 s", perf="super", engines=(E("5.9 V12 S", 5935, "petrol", 573),)),
       P("GT8", "gt8", perf="super", gens=("v8-vantage",), engines=(E("4.7 V8 GT8", 4735, "petrol", 446),)),
       P("GT12", "gt12", perf="super", gens=("v8-vantage",), engines=(E("5.9 V12 GT12", 5935, "petrol", 600),)),
       P("F1 Edition", "f1 edition", perf="super", gens=("2018",), engines=(E("4.0 V8 535", 3982, "petrol", 535),))),
      ("coupe", "convertible"), "sports", "vantage", "v8 vantage", "v12 vantage"),
    M("DB7", one_gen((1994, 2004)),
      (T("i6", "db7 i6", tier=2), P("Vantage", "db7 vantage", "vantage", perf="hot", excludes=("gt",),
                                    engines=(E("5.9 V12", 5935, "petrol", 420),)),
       P("GT", "db7 gt", "gta", engines=(E("5.9 V12 GT", 5935, "petrol", 435),))),
      ("coupe", "convertible"), "sports", "db7"),
    M("DB9", one_gen((2004, 2016), fl=2008),
      (T("Volante", "volante", tier=3), P("GT", "db9 gt", engines=(E("5.9 V12 GT", 5935, "petrol", 547),))),
      ("coupe", "convertible"), "sports", "db9"),
    M("DB11", one_gen((2016, 2023)),
      (T("V8", "v8", tier=2), T("V12", "v12", tier=3), T("Volante", "volante", tier=3),
       P("AMR", "amr", "db11 amr", perf="super", engines=(E("5.2 V12 AMR", 5204, "petrol", 639),))),
      ("coupe", "convertible"), "sports", "db11"),
    M("DB12", one_gen((2023, 2026)), (T("Volante", "volante", tier=3),), ("coupe", "convertible"), "sports", "db12"),
    M("DBS",
      (G("2007", "DBS (2007-2012)", (2007, 2012), "dbs v12"), G("superleggera", "DBS Superleggera", (2018, 2023),
                                                                 "superleggera", "dbs superleggera")),
      (T("Volante", "volante", tier=3), P("770 Ultimate", "770 ultimate", perf="super",
                                          engines=(E("5.2 V12 770", 5204, "petrol", 770),))),
      ("coupe", "convertible"), "sports", "dbs", "dbs superleggera"),
    M("Vanquish",
      (G("2001", "Vanquish (2001-2007)", (2001, 2007), "v12 vanquish"), G("2012", "Vanquish (2012-2018)", (2012, 2018)),
       G("2024", "Vanquish (2024+)", (2024, 2026))),
      (T("Volante", "volante", tier=3),
       P("S", "vanquish s", excludes=("s ultimate",), engines=(E("5.9 V12 S", 5935, "petrol", 520, years=(2004, 2007)),
                                                              E("5.9 V12 S 600", 5935, "petrol", 600, years=(2017, 2018))))),
      ("coupe", "convertible"), "sports", "vanquish"),
    M("Rapide", one_gen((2010, 2020), fl=2013),
      (P("S", "rapide s", engines=(E("5.9 V12 S", 5935, "petrol", 560),)),
       P("AMR", "rapide amr", "amr", perf="super", engines=(E("5.9 V12 AMR", 5935, "petrol", 603),))),
      ("hatchback", "saloon"), "luxury", "rapide"),
    M("Virage", one_gen((2011, 2012)), (T("Volante", "volante", tier=3),), ("coupe", "convertible"), "sports", "virage"),
    M("DBX", one_gen((2020, 2026), engines=(E("4.0 V8 Twin Turbo", 3982, "petrol", 550),)),
      (P("707", "dbx707", "dbx 707", "707", perf="super", engines=(E("4.0 V8 Twin Turbo 707", 3982, "petrol", 707),)),),
      ("suv",), "suv", "dbx"),
    M("Cygnet", one_gen((2011, 2013)), (), ("hatchback",), "city", "cygnet"),
)

MCLAREN_MODELS = (
    _fm("12C", (2011, 2014), ("12c", "mp4-12c", "mp4 12c", "12c spider")),
    _fm("650S", (2014, 2017), ("650s", "650s spider")),
    _fm("675LT", (2015, 2017), ("675lt", "675 lt")),
    _fm("570S", (2015, 2021), ("570s", "570s spider")),
    _fm("570GT", (2016, 2021), ("570gt", "570 gt"), bodies=("coupe",)),
    _fm("540C", (2015, 2020), ("540c",), bodies=("coupe",)),
    _fm("600LT", (2018, 2020), ("600lt", "600 lt")),
    _fm("620R", (2020, 2021), ("620r",), bodies=("coupe",)),
    _fm("GT", (2019, 2023), ("mclaren gt", "gt"), bodies=("coupe",), excludes=("570gt", "570 gt", "gts")),
    _fm("GTS", (2024, 2026), ("mclaren gts", "gts"), bodies=("coupe",)),
    _fm("720S", (2017, 2023), ("720s", "720s spider")),
    _fm("750S", (2023, 2026), ("750s", "750s spider")),
    _fm("765LT", (2020, 2022), ("765lt", "765 lt")),
    _fm("Artura", (2022, 2026), ("artura", "artura spider")),
    _fm("P1", (2013, 2015), ("p1",), bodies=("coupe",)),
    _fm("Senna", (2018, 2019), ("senna",), bodies=("coupe",)),
    _fm("Elva", (2020, 2022), ("elva",), bodies=("convertible",)),
    _fm("Speedtail", (2020, 2021), ("speedtail",), bodies=("coupe",)),
)

# ---------------------------------------------------------------------------
# Recent Chinese brands sold in the UK, LEVC
# ---------------------------------------------------------------------------

_CN = {n: T(n, tier=t) for n, t in (("Active", 1), ("Boost", 2), ("Design", 2), ("Comfort", 2), ("Excellence", 3),
                                     ("Pro", 2), ("Max", 3), ("Plus", 2), ("Premium", 3), ("Noble", 3), ("Life", 1),
                                     ("Style", 2), ("Ultra", 3), ("Long Range", 3), ("Standard Range", 1),
                                     ("Performance", 4))}
_CN["Long Range"] = T("Long Range", "long range", tier=3)
_CN["Standard Range"] = T("Standard Range", "standard range", tier=1)


def _cn(*names: str) -> tuple[Trim, ...]:
    return tuple(_CN[n] for n in names)


LEVC_MODELS = (
    M("TX", one_gen((2018, 2026), engines=(E("1.5 E-REV", 1477, "plugin-hybrid", 150, "e-rev", "erev"),)),
      (T("Vista", tier=2), T("Icon", tier=3), T("City", tier=1)), ("mpv",), "mpv", "tx", "tx eco city", "taxi"),
    M("VN5", one_gen((2020, 2024), engines=(E("1.5 E-REV", 1477, "plugin-hybrid", 150, "e-rev"),)), (),
      ("van",), "van", "vn5"),
)

BYD_MODELS = (
    M("Atto 3", one_gen((2023, 2026), engines=(E("60.5kWh", None, "electric", 204),)), _cn("Active", "Design", "Comfort"),
      ("suv",), "suv", "atto 3", "atto3"),
    M("Atto 2", one_gen((2025, 2026)), _cn("Active", "Boost", "Comfort"), ("suv",), "suv", "atto 2", "atto2"),
    M("Dolphin", one_gen((2023, 2026)), _cn("Active", "Boost", "Comfort", "Design"), ("hatchback",), "small-family",
      "dolphin", excludes=("dolphin surf",)),
    M("Dolphin Surf", one_gen((2025, 2026)), _cn("Active", "Boost", "Comfort"), ("hatchback",), "city", "dolphin surf"),
    M("Seal", one_gen((2023, 2026)), _cn("Design", "Excellence"), ("saloon",), "exec", "seal",
      excludes=("seal u", "seal 6", "sealion")),
    M("Seal U", one_gen((2024, 2026)), _cn("Comfort", "Design", "Boost") + (T("DM-i", "dm-i", "dmi", tier=2),),
      ("suv",), "suv", "seal u", "seal u dm-i"),
    M("Seal 6", one_gen((2025, 2026)), _cn("Comfort", "Design", "Boost"), ("saloon", "estate"), "family", "seal 6",
      "seal 6 dm-i"),
    M("Sealion 7", one_gen((2025, 2026)), _cn("Comfort", "Design", "Excellence"), ("suv",), "suv", "sealion 7"),
    M("Tang", one_gen((2024, 2026)), (), ("suv",), "suv", "tang"),
)

OMODA_MODELS = (
    M("Omoda 5", one_gen((2024, 2026), engines=(E("1.6 T-GDi", 1598, "petrol", 186),
                                                E("E5 61kWh", None, "electric", 204, "e5"))),
      _cn("Comfort", "Noble"), ("suv",), "suv", "omoda 5", "omoda5", "omoda e5", "e5"),
    M("Omoda 9", one_gen((2025, 2026)), _cn("Noble"), ("suv",), "suv", "omoda 9", "omoda9"),
    M("Omoda 3", one_gen((2025, 2026)), _cn("Comfort", "Noble"), ("suv",), "suv", "omoda 3", "omoda3"),
)

JAECOO_MODELS = (
    M("Jaecoo 7", one_gen((2024, 2026), engines=(E("1.6 T-GDi", 1598, "petrol", 147),
                                                 E("1.5 SHS PHEV", 1499, "plugin-hybrid", 204, "shs", "phev"))),
      (T("Pure", tier=1), T("Luxury", tier=3)), ("suv",), "suv", "jaecoo 7", "jaecoo7", "j7"),
    M("Jaecoo 5", one_gen((2025, 2026)), (T("Pure", tier=1), T("Luxury", tier=3)), ("suv",), "suv", "jaecoo 5", "jaecoo5", "j5"),
)

LEAPMOTOR_MODELS = (
    M("T03", one_gen((2024, 2026), engines=(E("37.3kWh", None, "electric", 95),)), (), ("hatchback",), "city", "t03"),
    M("C10", one_gen((2024, 2026)), (T("Design", tier=2), T("REEV", "reev", tier=2)), ("suv",), "suv", "c10"),
    M("B10", one_gen((2025, 2026)), (T("Design", tier=2),), ("suv",), "suv", "b10"),
)

ORA_MODELS = (
    M("03", one_gen((2022, 2026), engines=(E("48kWh", None, "electric", 171), E("63kWh", None, "electric", 171))),
      (T("Pure", tier=1), T("Pure+", "pure+", "pure plus", tier=2), T("Pro", tier=2), T("Ultra", tier=3),
       P("GT", "ora 03 gt", "gt", perf="warm", engines=(E("63kWh GT", None, "electric", 171),))),
      ("hatchback",), "small-family", "ora 03", "03", "funky cat", "funkycat"),
)

XPENG_MODELS = (
    M("G6", one_gen((2024, 2026)), _cn("Standard Range", "Long Range", "Performance"), ("suv",), "suv", "g6"),
    M("G9", one_gen((2024, 2026)), _cn("Standard Range", "Long Range", "Performance"), ("suv",), "suv", "g9"),
    M("P7", one_gen((2025, 2026)), _cn("Long Range", "Performance"), ("saloon",), "exec", "p7"),
)

# ---------------------------------------------------------------------------
# Light commercial: Isuzu, Iveco, LDV
# ---------------------------------------------------------------------------

_ISUZU = (T("Utah", tier=3), T("Yukon", tier=2), T("Eiger", tier=1), T("Blade", tier=3), T("V-Cross", *_v("v-cross"), tier=3),
          T("DL20", "dl20", tier=2), T("DL40", "dl40", tier=3), T("Fury", tier=3), T("Huntsman", tier=3),
          T("Workman", tier=1), T("Arctic Trucks AT35", "arctic trucks", "at35", "at 35", tier=3, slug="at35"),
          T("Denver", tier=2), T("Denver Max", "denver max", tier=3), T("Vantage", tier=3))

ISUZU_MODELS = (
    M("D-Max",
      (G("mk1", "Mk1", (2012, 2020), *_mk(1), fl=2017,
         engines=(E("2.5 TD", 2499, "diesel", 163), E("1.9 TD", 1898, "diesel", 164))),
       G("mk2", "Mk2", (2020, 2026), *_mk(2), engines=(E("1.9 TD", 1898, "diesel", 164),
                                                         E("D-Max EV", None, "electric", 190, "ev")))),
      _ISUZU, ("pickup",), "van", "d-max", "dmax", "d max"),
    M("Rodeo", one_gen((2003, 2012)), (T("Denver", tier=2), T("Denver Max", "denver max", tier=3), T("Fury", tier=3),
                                       T("Huntsman", tier=3), T("Dalesman", tier=2), T("Workman", tier=1)),
      ("pickup",), "van", "rodeo"),
    M("Trooper", one_gen((1992, 2004)), (T("Duty", tier=1), T("Citation", tier=3)), ("suv",), "suv", "trooper"),
)

IVECO_MODELS = (
    M("Daily",
      (G("mk3", "Mk3 (1999-2006)", (1999, 2006), *_mk(3)), G("mk4", "Mk4 (2006-2014)", (2006, 2014), *_mk(4), fl=2011),
       G("mk6", "Mk6 (2014+)", (2014, 2026), *_mk(6), fl=2019,
         engines=(E("2.3 HPI", 2287, "diesel", 136, "2.3"), E("3.0 HPI", 2998, "diesel", 180, "3.0"),
                  E("eDaily", None, "electric", 140, "edaily")))),
      (T("35S", "35s", tier=1), T("35C", "35c", tier=2), T("50C", "50c", tier=2), T("70C", "70c", tier=3),
       T("Hi-Matic", *_v("hi-matic"), tier=3), T("Business", tier=2), T("Hi-Roof", "hi roof", "high roof", tier=2)),
      ("van", "pickup"), "van", "daily"),
)

LDV_MODELS = (
    M("Convoy", one_gen((1996, 2006)), (), ("van",), "van", "convoy"),
    M("Pilot", one_gen((1996, 2005)), (), ("van",), "van", "pilot"),
    M("Maxus", one_gen((2005, 2009)), (), ("van",), "van", "maxus"),
    M("V80", one_gen((2015, 2020)), (), ("van",), "van", "v80"),
    M("Deliver 9", one_gen((2020, 2026)), (), ("van",), "van", "deliver 9", "deliver9", "edeliver 9"),
    M("eDeliver 3", one_gen((2020, 2026)), (), ("van",), "van", "edeliver 3", "e deliver 3", "edeliver3"),
    M("eDeliver 7", one_gen((2023, 2026)), (), ("van",), "van", "edeliver 7", "e deliver 7", "edeliver7"),
    M("T60", one_gen((2017, 2026), fl=2021),
      (T("Pro", tier=1), T("Luxe", tier=2), T("Max", "t60 max", tier=3), T("Max Plus", "max plus", tier=3)),
      ("pickup",), "van", "t60", "t60 max"),
    M("Mifa 9", one_gen((2022, 2026)), (), ("mpv",), "mpv", "mifa 9", "mifa9"),
)

# ---------------------------------------------------------------------------
# Makes
# ---------------------------------------------------------------------------

MAKES: list[Make] = [
    Make("Hyundai", "hyundai", ("hyundai", "hyundia", "hundai"), HYUNDAI_MODELS),
    Make("Kia", "kia", ("kia",), KIA_MODELS),
    Make("Genesis", "genesis", ("genesis",), GENESIS_MODELS),
    Make("MG", "mg", ("mg", "mg motor", "mg rover", "m.g."), MG_MODELS),
    Make("Rover", "rover", ("rover",), ROVER_MODELS),
    Make("Land Rover", "land-rover", ("land rover", "landrover", "land-rover", "lr"), LAND_ROVER_MODELS),
    Make("Jaguar", "jaguar", ("jaguar", "jag"), JAGUAR_MODELS),
    Make("Tesla", "tesla", ("tesla",), TESLA_MODELS),
    Make("Polestar", "polestar", ("polestar",), POLESTAR_MODELS),
    Make("Chevrolet", "chevrolet", ("chevrolet", "chevy", "chev"), CHEVROLET_MODELS),
    Make("Saab", "saab", ("saab",), SAAB_MODELS),
    Make("SsangYong", "ssangyong", ("ssangyong", "ssang yong", "ssang-yong", "kgm", "kgm ssangyong"), SSANGYONG_MODELS),
    Make("Lotus", "lotus", ("lotus",), LOTUS_MODELS),
    Make("Alpine", "alpine", ("alpine",), ALPINE_MODELS),
    Make("Daihatsu", "daihatsu", ("daihatsu",), DAIHATSU_MODELS),
    Make("Proton", "proton", ("proton",), PROTON_MODELS),
    Make("Dodge", "dodge", ("dodge",), DODGE_MODELS),
    Make("Chrysler", "chrysler", ("chrysler",), CHRYSLER_MODELS),
    Make("Cadillac", "cadillac", ("cadillac",), CADILLAC_MODELS),
    Make("Lamborghini", "lamborghini", ("lamborghini", "lambo"), LAMBORGHINI_MODELS),
    Make("Ferrari", "ferrari", ("ferrari",), FERRARI_MODELS),
    Make("Maserati", "maserati", ("maserati",), MASERATI_MODELS),
    Make("Bentley", "bentley", ("bentley",), BENTLEY_MODELS),
    Make("Rolls-Royce", "rolls-royce", ("rolls-royce", "rolls royce", "rollsroyce", "rolls"), ROLLS_ROYCE_MODELS),
    Make("Aston Martin", "aston-martin", ("aston martin", "aston-martin", "astonmartin", "aston"), ASTON_MARTIN_MODELS),
    Make("McLaren", "mclaren", ("mclaren", "mc laren"), MCLAREN_MODELS),
    Make("LEVC", "levc", ("levc", "london taxi", "london ev company"), LEVC_MODELS),
    Make("BYD", "byd", ("byd",), BYD_MODELS),
    Make("Omoda", "omoda", ("omoda",), OMODA_MODELS),
    Make("Jaecoo", "jaecoo", ("jaecoo",), JAECOO_MODELS),
    Make("Leapmotor", "leapmotor", ("leapmotor", "leap motor"), LEAPMOTOR_MODELS),
    Make("Ora", "ora", ("ora", "gwm ora", "great wall ora", "gwm"), ORA_MODELS),
    Make("Xpeng", "xpeng", ("xpeng", "x peng"), XPENG_MODELS),
    Make("Isuzu", "isuzu", ("isuzu",), ISUZU_MODELS),
    Make("Iveco", "iveco", ("iveco",), IVECO_MODELS),
    Make("LDV", "ldv", ("ldv", "maxus"), LDV_MODELS),
]
