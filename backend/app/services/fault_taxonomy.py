"""
fault_taxonomy.py

The canonical fault taxonomy and the pure functions around it (TASK_042 W2).

- CANONICAL_FAULT_TYPES: the fault types in seed data (common_problems). The AI
  prompt lists them and must pick one per fault; a genuinely new fault comes
  back as "other:<short_snake_case>".
- canonicalise_fault_type / canonicalise_faults: deterministic safety net that
  maps free-form AI names ("engine_not_running", "needs_new_engine", ...) onto
  the canonical list, and turns anything still unknown into "other:<name>".
- expected_non_start_cost: prices a non-runner whose cause is unknown as the
  probability-weighted cost of its likely causes (NON_START_PRIORS).

No DB access, no network. A fault that is not canonical is never given a cost
here — the estimator marks it unpriced and logs a [TAXONOMY GAP].
"""
import logging
import re
from dataclasses import dataclass
from typing import Mapping

from app.core.seed_data import (
    COMMON_PROBLEMS_SEED,
    LABOUR_DAYS_DEFAULTS,
    NON_START_CAUSE_LABELS,
    NON_START_DIAGNOSIS_DAYS,
    NON_START_PRIORS,
)

logger = logging.getLogger(__name__)

OTHER_PREFIX = "other:"
NON_START_UNKNOWN = "non_start_unknown"
ENGINE_FAILURE = "engine_failure"

CANONICAL_FAULT_TYPES: frozenset[str] = frozenset(p["fault_type"] for p in COMMON_PROBLEMS_SEED)


def canonical_fault_list_text() -> str:
    """One line per canonical fault type, for the AI prompt: '- type: description'."""
    return "\n".join(f"- {p['fault_type']}: {p['description']}" for p in COMMON_PROBLEMS_SEED)


def normalise_fault_name(name: str) -> str:
    """Lower snake_case, [a-z0-9_] only, max 90 chars (room for the 'other:' prefix)."""
    if not name:
        return "unknown_fault"
    normalised = name.lower().strip()
    normalised = re.sub(r"[\s\-/]+", "_", normalised)
    normalised = re.sub(r"[^a-z0-9_]", "", normalised)
    normalised = re.sub(r"_+", "_", normalised).strip("_")
    return normalised[:90] or "unknown_fault"


# Exact free-form names seen from the AI (or obvious variants) → canonical type
_ALIASES: dict[str, str] = {
    "head_gasket": "head_gasket_failure",
    "head_gasket_blown": "head_gasket_failure",
    "blown_head_gasket": "head_gasket_failure",
    "cambelt": "timing_belt_failure",
    "cambelt_failure": "timing_belt_failure",
    "timing_belt": "timing_belt_failure",
    "timing_chain": "timing_chain_failure",
    "timing_chain_rattle": "timing_chain_failure",
    "clutch": "clutch_failure",
    "clutch_slipping": "clutch_failure",
    "dual_mass_flywheel": "dmf_failure",
    "gearbox": "gearbox_failure",
    "manual_gearbox_failure": "gearbox_failure",
    "automatic_gearbox_failure": "auto_gearbox_fault",
    "dsg_failure": "auto_gearbox_fault",
    "turbo": "turbo_failure",
    "dpf": "dpf_fault",
    "egr": "egr_fault",
    "flat_battery": "battery_failure",
    "dead_battery": "battery_failure",
    "mot_fail": "mot_failure",
    "failed_mot": "mot_failure",
    "no_mot": "mot_failure",
}

# Phrases that mean the engine itself needs replacing. Matched on the fault
# name plus the seller's evidence/explanation text.
_ENGINE_REPLACEMENT = re.compile(
    r"\b("
    r"(new|replacement|recon(ditioned)?|another|different|used) (engine|lump)"
    r"|needs? (a )?(engine|lump)"
    r"|engine (has |is )?(seized|blown|gone|failed|died|dead|scrap|knackered|let go)"
    r"|(seized|blown|dead|failed|scrap) (engine|lump)"
    r"|engine replacement|engine failure|hole in (the )?block|thrown a rod"
    r"|spun (a )?bearing|big end (gone|knock)|dropped a valve|no compression"
    r")\b"
)

# Non-runner / won't start, cause not stated
_NON_START = re.compile(
    r"\b("
    r"non ?runn?er|non ?starter|non ?running|not running|not runn?ing"
    r"|won ?t (start|run)|wont (start|run)|will not (start|run)"
    r"|doesn ?t (start|run)|does not (start|run)|not start(ing)?|no start"
    r"|fails? to start|cranks? but|turns? over but"
    r")\b"
)

# Keyword in the fault NAME → canonical type. Order matters: specific first.
_NAME_KEYWORDS: list[tuple[re.Pattern, str]] = [
    (re.compile(p), t) for p, t in [
        (r"\bhead gasket\b", "head_gasket_failure"),
        (r"\b(cambelt|timing belt)\b", "timing_belt_failure"),
        (r"\btiming chain\b", "timing_chain_failure"),
        (r"\bmechatronic", "dsg_mechatronic_failure"),
        (r"\b(dual mass|flywheel|dmf)\b", "dmf_failure"),
        (r"\bclutch\b", "clutch_failure"),
        (r"\b(dsg|automatic|auto gearbox|auto box|cvt)\b", "auto_gearbox_fault"),
        (r"\b(gearbox|transmission)\b", "gearbox_failure"),
        (r"\bturbo", "turbo_failure"),
        (r"\bdpf\b", "dpf_fault"),
        (r"\begr\b", "egr_fault"),
        (r"\binjector", "injector_failure"),
        (r"\bfuel pump\b", "fuel_pump_failure"),
        (r"\balternator\b", "alternator_failure"),
        (r"(?<!non )\bstarter\b", "starter_motor_failure"),
        (r"\bbattery\b", "battery_failure"),
        (r"\bwater pump\b", "water_pump_failure"),
        (r"\bradiator\b", "radiator_failure"),
        (r"\bcoolant\b", "coolant_leak"),
        (r"\boverheat", "overheating"),
        (r"\babs\b", "abs_fault"),
        (r"\b(brake|brakes|caliper)\b", "brake_fault"),
        (r"\b(catalytic|cat converter)\b", "cat_fault"),
        (r"\b(exhaust|silencer)\b", "exhaust_fault"),
        (r"\b(air con|aircon|air conditioning|ac)\b", "ac_fault"),
        (r"\b(airbag|srs)\b", "airbag_srs_fault"),
        (r"\bmot\b", "mot_failure"),
        (r"\b(rust|rusty|corrosion|sill|sills)\b", "rust"),
        (r"\bair suspension\b", "air_suspension_fault"),
        (r"\b(suspension|shock|shocks|spring|strut|control arm)\b", "suspension_failure"),
        (r"\b(ecu|immobiliser|immobilizer)\b", "ecu_failure"),
        (r"\b(wiring|loom|electrical)\b", "wiring_fault"),
        (r"\b(dent|dents|panel|bumper|bodywork|scrape|scratches)\b", "panel_damage"),
    ]
]


def canonicalise_fault_type(raw: str, evidence: str = "", explanation: str = "") -> str:
    """
    Maps one AI fault_type onto the canonical taxonomy.

    1. Already canonical → unchanged.
    2. Known alias → canonical.
    3. Engine-replacement language in the name → engine_failure.
    4. A keyword in the name → that canonical type.
    4b. Engine-replacement language in the evidence → engine_failure
        (after the name, so "recon engine fitted 20k ago, clutch slipping" stays a clutch).
    5. Non-runner / won't-start language, cause unknown → non_start_unknown.
    6. Anything else → "other:<snake_case_name>" (a taxonomy gap, unpriced).
    """
    raw = (raw or "").strip()
    if raw.lower().startswith(OTHER_PREFIX):
        raw = raw[len(OTHER_PREFIX):]
    name = normalise_fault_name(raw)

    if name in CANONICAL_FAULT_TYPES:
        return name
    if name in _ALIASES:
        return _ALIASES[name]

    name_text = name.replace("_", " ")
    text = re.sub(r"[^a-z0-9 ]", " ", f"{name_text} {evidence or ''} {explanation or ''}".lower())
    text = re.sub(r"\s+", " ", text)

    if _ENGINE_REPLACEMENT.search(name_text):
        return ENGINE_FAILURE
    for pattern, fault_type in _NAME_KEYWORDS:
        if pattern.search(name_text):
            return fault_type
    if _ENGINE_REPLACEMENT.search(text):
        return ENGINE_FAILURE
    if _NON_START.search(text):
        return NON_START_UNKNOWN
    return f"{OTHER_PREFIX}{name}"


def is_other_fault(fault_type: str) -> bool:
    """True for a fault outside the canonical taxonomy."""
    return fault_type not in CANONICAL_FAULT_TYPES


def canonicalise_faults(faults: list[dict]) -> list[dict]:
    """
    Canonicalises the AI's mechanical_faults list.

    Returns new dicts with canonical `fault_type` (and the AI's original name in
    `raw_fault_type`), one entry per fault type (highest confidence kept).
    non_start_unknown is dropped when a known cause of non-starting is also
    listed (e.g. engine_failure) — the cause is then known, not unknown.
    """
    by_type: dict[str, dict] = {}
    for fault in faults or []:
        raw = fault.get("fault_type") or "unknown"
        canonical = canonicalise_fault_type(raw, fault.get("evidence") or "", fault.get("explanation") or "")
        if canonical != raw:
            logger.info("[TAXONOMY] AI fault %r mapped to %r", raw, canonical)
        if canonical.startswith(OTHER_PREFIX):
            logger.warning("[TAXONOMY] Novel fault %r (AI said %r) — not in canonical taxonomy", canonical, raw)
        entry = {**fault, "fault_type": canonical, "raw_fault_type": raw}
        existing = by_type.get(canonical)
        if existing is None or (entry.get("confidence") or 0) > (existing.get("confidence") or 0):
            by_type[canonical] = entry

    if NON_START_UNKNOWN in by_type and any(t in NON_START_PRIORS for t in by_type):
        logger.info("[TAXONOMY] Dropping non_start_unknown — a cause is listed: %s",
                    sorted(t for t in by_type if t in NON_START_PRIORS))
        del by_type[NON_START_UNKNOWN]
    return list(by_type.values())


@dataclass(frozen=True)
class NonStartEstimate:
    """Expected repair for an unknown-cause non-runner. Pence and days."""
    parts_min_pence: int
    parts_max_pence: int
    man_days: float
    explanation: str


def expected_non_start_cost(
    cause_costs: Mapping[str, tuple[int, int] | None],
    priors: Mapping[str, float] = NON_START_PRIORS,
    labour_days: Mapping[str, float | None] = LABOUR_DAYS_DEFAULTS,
    diagnosis_days: float = NON_START_DIAGNOSIS_DAYS,
    labels: Mapping[str, str] = NON_START_CAUSE_LABELS,
) -> NonStartEstimate | None:
    """
    Probability-weighted repair cost of a non-runner whose cause is unknown.

    cause_costs maps each cause in `priors` to its (min, max) parts cost in
    pence. Returns None when any cause has no cost or no labour days — the
    fault is then unpriced, never guessed. Probabilities are normalised.
    """
    total_p = sum(priors.values())
    if total_p <= 0:
        return None
    missing = [c for c in priors if cause_costs.get(c) is None or labour_days.get(c) is None]
    if missing:
        logger.warning("[TAXONOMY GAP] non_start_unknown — causes without a cost or labour: %s", missing)
        return None

    exp_min = 0.0
    exp_max = 0.0
    exp_days = 0.0
    for cause, p in priors.items():
        weight = p / total_p
        lo, hi = cause_costs[cause]
        exp_min += weight * lo
        exp_max += weight * hi
        exp_days += weight * labour_days[cause]

    parts_min = int(round(exp_min))
    parts_max = int(round(exp_max))
    man_days = round(diagnosis_days + exp_days, 2)

    ranked = sorted(priors, key=lambda c: priors[c], reverse=True)
    first, second = (labels.get(c, c.replace("_", " ")) for c in ranked[:2])
    allowed_pounds = (parts_min + parts_max) // 2 // 100
    explanation = (
        f"Seller doesn't say why it won't run. Most non-starting cars need a {first} "
        f"or {second}; we've allowed £{allowed_pounds:,} in parts and {man_days:g} days "
        f"for the likely causes"
    )
    if ENGINE_FAILURE in priors:
        engine_pct = round(100 * priors[ENGINE_FAILURE] / total_p)
        explanation += f", including a {engine_pct}% chance it needs a replacement engine"
    explanation += "."
    return NonStartEstimate(parts_min, parts_max, man_days, explanation)
