"""
keyword_detector.py

Deterministic fault detection from listing text: the fallback when the AI call
is unavailable (no credit, outage, refusal). Returns the same dict shape as
ai_service.detect_problems_ai, so problem_detector stores it the same way —
with source="keyword" on every fault and listings.fault_detection="keyword",
so POST /api/v1/redetect-keyword can redo those listings with the AI later.

Rules, in order of how often they decide the answer:
- A fault needs a component AND a fault state ("clutch slipping", "needs a
  clutch", "mayo under the cap"). A bare mention ("clutch", "turbo") is nothing.
- Negated mentions are dropped: "no rust", "never had head gasket issues",
  "no warning lights". "apart from" / "except" / "but" end a negation, so
  "nothing wrong apart from the clutch slipping" is still a clutch fault.
- Completed work is recent_work, not a fault: "cambelt done at 80k",
  "new clutch fitted". "needs a new clutch" stays a fault.
- Anything the canonical list does not cover (engine light, misfire) comes back
  as other:<name>: unpriced, so the scorer does not stand behind a profit.

Precision over recall: a missed fault is caught by the price check on a
too-good profit, a made-up fault is not caught anywhere (it did happen: the
stub's timing-chain fault on every listing while the AI had no credit).

No DB access, no network.
"""
import re
from datetime import datetime, timezone

from app.services.fault_taxonomy import _ENGINE_REPLACEMENT, _NON_START

DETECTION_METHOD = "keyword"
OVERALL_CONFIDENCE = 0.4  # below the AI's typical 0.7–0.9: text rules see less
STATE_CONFIDENCE = 0.7    # "clutch slipping": the seller states the fault
NEED_CONFIDENCE = 0.6     # "needs a clutch": stated, cause/extent less clear

# Components → canonical fault type. Specific names first: the first component
# that matches a span claims it ("water pump" before "pump", "back box" before "box").
_COMPONENTS: list[tuple[str, str]] = [
    (r"head ?gaskets?|hg", "head_gasket_failure"),
    (r"cam ?belts?|timing belts?", "timing_belt_failure"),
    (r"timing chains?|cam chains?", "timing_chain_failure"),
    (r"mechatronics?(?: unit)?", "dsg_mechatronic_failure"),
    (r"dual ?mass(?: flywheel)?|dmf|flywheel", "dmf_failure"),
    (r"clutch(?: and flywheel)?", "clutch_failure"),
    (r"(?:auto(?:matic)?|dsg|cvt|tiptronic|s ?tronic|steptronic) ?(?:gear ?box|box|transmission)", "auto_gearbox_fault"),
    (r"gear ?box|(?<!back )(?<!glove )(?<!rear )\bbox|transmission|gear ?selector|selector", "gearbox_failure"),
    (r"turbo(?:charger)?s?", "turbo_failure"),
    (r"injectors?", "injector_failure"),
    (r"dpf|particulate filter", "dpf_fault"),
    (r"egr(?: valve)?", "egr_fault"),
    (r"(?:high pressure )?fuel pump|hpfp", "fuel_pump_failure"),
    (r"water pump", "water_pump_failure"),
    (r"radiator|rad", "radiator_failure"),
    (r"alternator", "alternator_failure"),
    (r"starter(?: motor)?", "starter_motor_failure"),
    (r"battery", "battery_failure"),
    (r"abs(?: pump| module| sensor| unit)?|wheel speed sensor", "abs_fault"),
    (r"air suspension|air bags?|air springs?|air ride|suspension compressor", "air_suspension_fault"),
    (r"brakes?|brake pads|pads|discs?|calipers?|callipers?|handbrake", "brake_fault"),
    (r"shocks?|shock absorbers?|coil springs?|springs?|struts?|drop links?|bushe?s|wishbones?|control arms?|suspension|track rod ends?|ball joints?", "suspension_failure"),
    (r"catalytic converter|cat converter|catalyst", "cat_fault"),
    (r"exhaust|back ?box|rear box|silencer|centre section|flexi(?: pipe)?", "exhaust_fault"),
    (r"air ?con|a/?c|air conditioning|climate control", "ac_fault"),
    (r"airbags?|srs", "airbag_srs_fault"),
    (r"ecu|bcm|immobili[sz]er", "ecu_failure"),
    (r"wiring(?: loom)?|loom|electrics?|electrical", "wiring_fault"),
    (r"coolant|antifreeze", "coolant_leak"),
]

# A state word after the component ("clutch slipping"), up to three words later
_STATE_AFTER = (
    r"gone|going|failed|failing|faulty|fault|broken|broke|snapped|seized|seizing|slipping|slips|"
    r"worn|knackered|noisy|noise|rattles?|rattling|whine|whining|whistles?|whistling|"
    r"leaks?|leaking|blowing|blown|dead|u/?s|not working|doesn ?t work|does not work|not charging|"
    r"playing up|issues?|problems?|judder|juddering|sticking|sticks|stuck|jammed|jams|cracked|split|"
    r"binding|grinding|knocking|clunking|clicks|on its way out|on the way out|tired|weak|blocked|"
    r"clogged|crunch(?:es|ing)?|jumps out|light (?:is )?on|light comes on|warning|deployed|"
    r"not cold|blows warm|blowing warm|smoking|stretched|stretch|jumped|slipped"
)
# A state word before the component ("slipping clutch")
_STATE_BEFORE = (
    r"faulty|failed|failing|broken|snapped|seized|slipping|worn|noisy|dead|leaking|blown|knackered|"
    r"dodgy|cracked|split|blocked|clogged|sticking|stuck|rattly|rattling|stretched|blowing|holed"
)
# "needs a clutch", "will need a new cambelt", "requires turbo"
_NEED_BEFORE = (
    r"needs?|needing|requires?|required|will need|in need of|could do with|will want|"
    r"due (?:a |an )?(?:new )?|overdue (?:a |an )?"
)
# "cambelt needs doing", "brakes need replacing", "cambelt overdue"
_NEED_AFTER = (
    r"needs?(?: to be)? (?:doing|done|replacing|replaced|changing|changed|renewing|attention|work|looking at|sorting|fixing|a new one|replacement|re-?gas)|"
    r"needed|required|requires|overdue|is overdue|(?:is |now )?due(?! (?:at|in|by|for)\b)"
)

_FILLER = r"(?:\s+(?:a|an|the|new|replacement|some|its|it ?s|is|was|has|been|now|totally|completely|slightly|bit|a bit|very|really|badly|also|recon|reconditioned|second ?hand|used|front|rear|both|left|right|nearside|offside|ns|os|nsf|osf|nsr|osr|n/s|o/s)){0,3}"

# Symptom phrases that name the fault without a component+state pair
_SYMPTOMS: list[tuple[str, str, str]] = [
    (r"\bmayo(?:nnaise)?\b|coolant in (?:the )?oil|water in (?:the )?oil|oil in (?:the )?(?:water|coolant)|"
     r"pressuri[sz]ing (?:the )?(?:coolant|cooling system)|(?:lots of|constant|plumes of|chucking out|bellowing|pouring|thick|clouds of) white smoke", "head_gasket_failure", "high"),
    (r"\bchain rattle\b|\brattle on (?:cold )?start", "timing_chain_failure", "high"),
    (r"\bflashing (?:gear|pr?nds|d)\b|gear (?:display|indicator) flashing|pr?nds flashing", "dsg_mechatronic_failure", "high"),
    (r"\bjumps out of (?:\w+ )?gear\b|\bno reverse\b|\bstuck in (?:\w+ )?gear\b|\bwon ?t go into (?:\w+ )?gear\b|"
     r"\bcrunch(?:es|ing)? (?:into|in|going into) (?:\w+ )?gear", "gearbox_failure", "high"),
    (r"\bno boost\b|\bnot boosting\b|\bturbo (?:whine|whistle)\b", "turbo_failure", "high"),
    (r"\boverheat(?:s|ing|ed)?\b|temp(?:erature)? gauge (?:rises|rising|goes up|climbs)", "overheating", "high"),
    (r"\blosing (?:coolant|water)\b|\b(?:coolant|water) loss\b", "coolant_leak", "medium"),
    (r"\bbattery light\b", "alternator_failure", "medium"),
    (r"\bjust clicks\b|\bclicks but (?:won ?t|doesn ?t|does not) (?:start|turn)", "starter_motor_failure", "medium"),
    (r"\b(?:flat|dead) battery\b|\bbattery (?:goes |is )?(?:flat|dead)\b|\bbattery drain", "battery_failure", "low"),
    (r"\btraction (?:control )?light\b|\besp light\b", "abs_fault", "medium"),
    (r"\bclunk(?:s|ing)? over bumps\b|\bknock(?:s|ing)? over bumps\b|\bsuspension knock", "suspension_failure", "medium"),
    (r"\b(?:suspension (?:is )?sagging|drops overnight|sits low on|on the bump ?stops|air suspension (?:light|warning))\b", "air_suspension_fault", "medium"),
    (r"\bcat(?:alytic converter)? (?:has been |was |got )?(?:stolen|removed|missing)\b", "cat_fault", "medium"),
    (r"\bneeds? (?:a )?re-?gas\b|\bair ?con (?:needs (?:a )?)?re-?gas\b", "ac_fault", "low"),
    (r"\b(?:electrical )?gremlins\b", "wiring_fault", "medium"),
]

# Rust: needs a rust word that is not negated. Sills/chassis/floor make it structural.
_RUST = re.compile(
    r"\b(?:rust|rusty|rusted|rusting|corrosion|corroded|rot|rotten|rotting|holed|needs welding|welding required|mot welding)\b"
)
_RUST_STRUCTURAL = re.compile(r"\b(?:sills?|chassis|floor ?(?:pan)?|subframe|jacking points?|inner arch|structural|welding)\b")
_RUST_COSMETIC = re.compile(r"\b(?:surface|light|minor|slight|bit of|little|touch of|bubbling|cosmetic)\b")

_ACCIDENT = re.compile(
    r"\b(?:accident damage(?:d)?|front end damage|rear end damage|side damage|been hit|was hit|got hit|"
    r"collision|crash(?:ed)?(?: damage)?|smashed|shunt(?:ed)?|impact damage|hit (?:a|the) (?:kerb|curb|wall|post|deer))\b"
)
_PANEL = re.compile(
    r"\b(?:dents?|dented|scrapes?|scraped|scuffs?|scuffed|scratches|scratched|scratch|cracked bumper|"
    r"bumper (?:damage|cracked|hanging)|panel damage|damaged (?:bumper|wing|door|panel|bonnet|tailgate)|"
    r"(?:bumper|wing|door|panel|bonnet|tailgate|quarter) (?:is |has )?(?:damaged|dented|smashed))\b"
)
_PANEL_MINOR = re.compile(r"\b(?:scuffs?|scuffed|scratches|scratched|scratch|light|minor|small|age related|usual)\b")
_FLOOD = re.compile(r"\b(?:flood(?:ed)?(?: damage(?:d)?)?|water damage(?:d)?|submerged|water ingress)\b")
_FIRE = re.compile(r"\b(?:fire damage(?:d)?|burnt out|burned out|engine fire)\b")
_MOT = re.compile(
    r"\b(?:no mot|mot (?:has )?(?:expired|ran out|run out|failed|fail)|failed (?:its |the |it ?s )?mot|"
    r"needs? (?:an |a |new )?mot|without (?:an |a )?mot|mot (?:is )?(?:due|overdue)(?! (?:in|at|by)\b))\b"
)
# Engine warning light / misfire: real, but no canonical cost — "other:", unpriced
_OTHER: list[tuple[str, str]] = [
    (r"\b(?:engine (?:management )?light|eml|check engine light|engine warning light)\b(?:\s+(?:is |stays |comes )?on)?",
     "engine_warning_light"),
    (r"\bmisfir(?:e|es|ing)\b|\brunning on (?:\d|three|two) cylinders\b|\blumpy idle\b|\brough(?:ly)? (?:idle|running)\b",
     "misfire"),
    (r"\blimp (?:home )?mode\b", "limp_mode"),
    (r"\b(?:power steering|steering rack) (?:fault|failed|leak(?:ing)?|heavy|whine|not working|pump)\b", "power_steering_fault"),
    (r"\b(?:blue smoke|burning oil|smokes? on start ?up|chucking out smoke|smoking badly)\b", "oil_burning_smoke"),
    (r"\boil leak(?:s|ing)?\b|\bleaking oil\b|\bleaks? oil\b", "oil_leak"),
]

_SEVERITY = {
    "engine_failure": "critical", "flood_damage": "critical",
    "head_gasket_failure": "high", "timing_belt_failure": "high", "timing_chain_failure": "high",
    "gearbox_failure": "high", "auto_gearbox_fault": "high", "dsg_mechatronic_failure": "high",
    "turbo_failure": "high", "overheating": "high", "ecu_failure": "high", "accident_damage": "high",
    "non_start_unknown": "high",
    "clutch_failure": "medium", "dmf_failure": "medium", "injector_failure": "medium", "dpf_fault": "medium",
    "egr_fault": "medium", "fuel_pump_failure": "medium", "coolant_leak": "medium",
    "water_pump_failure": "medium", "radiator_failure": "medium", "alternator_failure": "medium",
    "starter_motor_failure": "medium", "abs_fault": "medium", "suspension_failure": "medium",
    "air_suspension_fault": "medium", "wiring_fault": "medium", "cat_fault": "medium",
    "airbag_srs_fault": "medium", "rust": "medium", "mot_failure": "medium",
    "battery_failure": "low", "brake_fault": "low", "exhaust_fault": "low", "ac_fault": "low",
    "panel_damage": "low",
}

_EXPLANATION = {
    "engine_failure": "Seller says the engine has failed and needs replacing.",
    "head_gasket_failure": "Signs of a failed head gasket: coolant and oil mixing or white smoke.",
    "timing_belt_failure": "The cambelt has failed or is due — expensive engine damage if it snaps.",
    "timing_chain_failure": "The timing chain is rattling or stretched and needs replacing.",
    "dsg_mechatronic_failure": "The automatic gearbox's control unit is failing.",
    "clutch_failure": "The clutch is slipping or worn and needs replacing.",
    "dmf_failure": "The flywheel behind the clutch is worn or noisy.",
    "auto_gearbox_fault": "The automatic gearbox is not changing gear properly.",
    "gearbox_failure": "The gearbox is faulty — noisy, jumping out of gear or failed.",
    "turbo_failure": "The turbo is failing, so the engine is down on power.",
    "injector_failure": "One or more fuel injectors are faulty.",
    "dpf_fault": "The diesel particulate filter is blocked or faulty.",
    "egr_fault": "The EGR valve is blocked or faulty.",
    "fuel_pump_failure": "The fuel pump is faulty.",
    "water_pump_failure": "The water pump is leaking or failing.",
    "radiator_failure": "The radiator is leaking or damaged.",
    "alternator_failure": "The alternator is not charging the battery.",
    "starter_motor_failure": "The starter motor is faulty, so the engine won't turn over reliably.",
    "battery_failure": "The battery is flat or dead.",
    "abs_fault": "There is an ABS or traction control fault.",
    "air_suspension_fault": "The air suspension is leaking or faulty.",
    "brake_fault": "The brakes are worn or sticking and need work.",
    "suspension_failure": "Suspension parts are worn or broken.",
    "cat_fault": "The catalytic converter is faulty, missing or stolen.",
    "exhaust_fault": "The exhaust is blowing or damaged.",
    "ac_fault": "The air conditioning doesn't blow cold.",
    "airbag_srs_fault": "There is an airbag warning or airbag fault.",
    "ecu_failure": "The engine's computer or immobiliser is faulty.",
    "wiring_fault": "There are electrical or wiring faults.",
    "coolant_leak": "The car is losing coolant.",
    "overheating": "The engine is overheating.",
    "non_start_unknown": "The car doesn't start or run and the seller doesn't say why.",
    "rust": "The car has rust that needs repairing.",
    "accident_damage": "The car has accident damage.",
    "flood_damage": "The car has been flood or water damaged.",
    "panel_damage": "There is damage to the bodywork.",
    "mot_failure": "The car has no MOT or failed its MOT.",
}

# Negation in the few words before a match
_NEGATION = re.compile(
    r"\b(?:no|not|never|without|zero|none|nothing|free (?:of|from)|isn ?t|aren ?t|doesn ?t|didn ?t|"
    r"hasn ?t|haven ?t|hasnt|havent|no sign(?:s)? of|no issues? with|no problems? with|has had no|"
    r"never had|nor)\b"
)
# These end a negation's reach: "nothing wrong apart from the clutch slipping"
_NEGATION_BREAK = re.compile(r"\b(?:apart from|except|other than|but|however|although|only (?:thing|issue|fault|problem))\b")
_COMPLETED = re.compile(
    r"\b(?:replaced|renewed|done|changed|fitted|fixed|repaired|sorted|rebuilt|refurbished|reconditioned|"
    r"upgraded|serviced|had (?:a )?new|has had|just had|recently had|new|brand new|recently replaced|"
    r"regassed|re-?gassed|welded)\b"
)
_STILL_NEEDED = re.compile(r"\b(?:needs?|needing|needed|requires?|required|due|overdue|will need|in need)\b")

_DRIVEABLE_NO = re.compile(
    r"\b(?:not driveable|undriveable|non driveable|not drivable|needs (?:a )?trailer|on a trailer|"
    r"trailer (?:job|needed|required)|needs (?:to be )?(?:recovered|collected on a trailer)|recovery needed)\b"
)
_DRIVEABLE_YES = re.compile(
    r"\b(?:drives (?:well|fine|perfect(?:ly)?|great|lovely|really well|as it should|spot on|nicely)|"
    r"runs and drives|runs & drives|daily driven|driven daily|my daily|used daily)\b"
)
_VAGUE = [
    "sold as seen", "spares or repair", "spares/repair", "spares & repair", "spares and repair",
    "needs tlc", "needs some tlc", "ran when parked", "project", "barn find", "been sitting",
    "stood for", "unknown history", "untested", "not tested", "unable to test", "may need",
    "trade sale", "no time wasters",
]
_PARTS_ONLY = re.compile(
    r"\b(?:breaking|for parts only|parts only|spares only|engine only|gearbox only|wheels? only|"
    r"shell only|body shell|v5 only|logbook only)\b"
)

_YEAR = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")
_PLATE = re.compile(r"\b(0[2-9]|[1-4]\d|5[1-9]|[6-9]\d)\s*(?:plate|reg)\b")
_MILES_NUMBER = r"(?P<n>\d{1,3}(?:,\d{3})+|\d{1,6}(?:\.\d)?)\s*(?P<k>k|,?000)?"
_MILEAGE = re.compile(rf"\b{_MILES_NUMBER}\s*(?:miles|mileage|mls|mi)\b")
# In a description "80k miles" is as often a service interval: only a labelled mileage counts there
_MILEAGE_LABELLED = re.compile(rf"\b(?:mileage|odometer|miles on the clock|showing)[:\s]+{_MILES_NUMBER}\b")


def _norm(text: str) -> str:
    text = (text or "").lower().replace("’", "'").replace("'", " ")
    text = re.sub(r"[^a-z0-9,./&:\- \n]", " ", text)
    return re.sub(r"[ \t]+", " ", text)


def _clauses(text: str) -> list[str]:
    """Sentences / lines / bullet items: a negation or 'done' only reaches within its clause."""
    parts = re.split(r"[.!?;\n]+|\s-\s|,\s*(?=(?:and |but |however |also )?[a-z]+ (?:is|are|was|has|needs?|have)\b)", text)
    return [p.strip(" ,-") for p in parts if p and p.strip(" ,-")]


def _negated(clause: str, start: int) -> bool:
    before = clause[:start]
    breaks = list(_NEGATION_BREAK.finditer(before))
    if breaks:
        before = before[breaks[-1].end():]
    window = " ".join(before.split()[-6:])
    return bool(_NEGATION.search(window))


def _completed(clause: str, span: tuple[int, int]) -> bool:
    """'cambelt done at 80k', 'new clutch fitted' — unless still needed ('needs a new clutch')."""
    return bool(_COMPLETED.search(clause)) and not _STILL_NEEDED.search(clause)


def _compile_component_patterns() -> list[tuple[re.Pattern, str, float]]:
    out = []
    for comp, fault_type in _COMPONENTS:
        c = rf"(?:{comp})"
        out.append((re.compile(rf"\b{c}\b{_FILLER}\s*(?:{_STATE_AFTER})\b"), fault_type, STATE_CONFIDENCE))
        out.append((re.compile(rf"\b(?:{_STATE_BEFORE})\b{_FILLER}\s*\b{c}\b"), fault_type, STATE_CONFIDENCE))
        out.append((re.compile(rf"\b(?:{_NEED_BEFORE})\b{_FILLER}\s*\b{c}\b"), fault_type, NEED_CONFIDENCE))
        out.append((re.compile(rf"\b{c}\b{_FILLER}\s*\b(?:{_NEED_AFTER})"), fault_type, NEED_CONFIDENCE))
    return out


_COMPONENT_PATTERNS = _compile_component_patterns()
_SYMPTOM_PATTERNS = [(re.compile(p), t, s) for p, t, s in _SYMPTOMS]
_OTHER_PATTERNS = [(re.compile(p), name) for p, name in _OTHER]
_COMPONENT_ONLY = [(re.compile(rf"\b(?:{comp})\b"), t) for comp, t in _COMPONENTS]
_AUTO_HINT = re.compile(r"\b(?:auto|automatic|dsg|cvt|tiptronic|s ?tronic|steptronic|powershift|easytronic|semi auto)\b")
_NO_START_ISSUES = re.compile(r"\bno (?:start(?:ing)?|starting) (?:issues?|problems?)\b")
_RUST_NOT = re.compile(r"^(?:\s|-)*(?:free|proof(?:ed|ing)?|protect(?:ed|ion)|treat(?:ed|ment)|inhibitor|converter)\b")
_DSG_HINT = re.compile(r"\b(?:dsg|s ?tronic|powershift|dual clutch|dct)\b")


# ---------- write-off status from listing text ----------
# Was substring matching ("cat a" in "cat and", "fire" in "misfire", "write off" in
# "not a write off"): 262 of 424 listings were excluded as write-offs on 14 Dec 2026.
# Now: word-bounded patterns, negation within the clause ("not cat N or S", "never
# been a write off", "HPI clear, no cat"), priority most severe first.
_CAT_LETTER_NOT_WORD = r"(?!\s+(?:few|month|week|year|while|bit|couple|long|new|good|great|lot|little|day)\b)"
_WRITEOFF_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("cat_a", re.compile(rf"\b(?:cat(?:egory)?)\s*[-:/]?\s*a\b{_CAT_LETTER_NOT_WORD}")),
    ("cat_b", re.compile(rf"\b(?:cat(?:egory)?)\s*[-:/]?\s*b\b{_CAT_LETTER_NOT_WORD}")),
    ("cat_s", re.compile(
        r"\b(?:cat(?:egory)?)\s*[-:/]?\s*[sc]\b(?!\s*(?:class|line|tronic)\b)"
        r"|\bstructural(?:ly)? damage(?:d)?\b|\bchassis damage(?:d)?\b|\bbent chassis\b")),
    ("flood", re.compile(
        r"\bflood(?:ed)?(?! ?lights?\b)(?: damage(?:d)?)?\b|\bwater damage(?:d)?\b|\bsubmerged\b|\btide ?mark\b"
        r"|\bbeen in (?:a |the )?flood\b")),
    ("fire", re.compile(
        r"\bfire damage(?:d)?\b|\bburnt out\b|\bburned out\b|\bengine fire\b|\bcaught (?:on )?fire\b"
        r"|\bbeen (?:in|on) (?:a )?fire\b|\bfire in the engine bay\b")),
    ("cat_n", re.compile(
        r"\b(?:cat(?:egory)?)\s*[-:/]?\s*[nd]\b(?!\s*(?:class|line)\b)"
        r"|\b(?:insurance )?write ?-?off\b|\bwritten ?-?off\b|\bsalvage(?:d)?\b(?! ?(?:yard|parts)\b)"
        r"|\binsurance loss\b|\btotal loss\b")),
]
_WRITEOFF_NEGATION = re.compile(
    r"\b(?:no|not|never|non|without|isn ?t|wasn ?t|hasn ?t|has never|have never|zero|none|nor|hpi clear|"
    r"no record of|not recorded|never recorded|clear of|free of)\b"
)


_WRITEOFF_FILLER = {
    "a", "an", "the", "been", "be", "ever", "is", "it", "its", "s", "this", "car", "has", "have", "was",
    "recorded", "registered", "marked", "declared", "listed", "shown", "showing", "as", "on", "hpi",
    "insurance", "any", "previously", "being", "ever", "or", "and", "/", "-", "&", "of", "record", "history",
}


def _writeoff_negated(clause: str, start: int) -> bool:
    """'not cat a, b, s or n' is negated (the list follows the match); 'but' / 'however' end it."""
    # Only words since the last comma: "No MOT, Cat S" is a Cat S. A missed write-off
    # surfaces a car we must never show, so a negation has to sit right before the match.
    before = clause[:start].rsplit(",", 1)[-1]
    breaks = list(_NEGATION_BREAK.finditer(before))
    if breaks:
        before = before[breaks[-1].end():]
    negations = list(_WRITEOFF_NEGATION.finditer(before))
    if not negations:
        return False
    # Every word between the negation and the match must be filler: "never been an
    # insurance write off" is negated, "no keys cat n" is not.
    gap = before[negations[-1].end():].split()
    return len(gap) <= 6 and all(word in _WRITEOFF_FILLER for word in gap)


def detect_writeoff(title: str, description: str) -> str:
    """
    Write-off status stated in the listing text: cat_a, cat_b, cat_s, flood, fire,
    cat_n or clean (priority in that order). Old Cat C → cat_s, Cat D → cat_n.
    """
    found: set[str] = set()
    for clause in _clauses(_norm(f"{title}\n{description or ''}")):
        for category, pattern in _WRITEOFF_PATTERNS:
            for m in pattern.finditer(clause):
                if not _writeoff_negated(clause, m.start()):
                    found.add(category)
                    break
    for category, _ in _WRITEOFF_PATTERNS:
        if category in found:
            return category
    return "clean"


def _fault(fault_type: str, evidence: str, confidence: float, severity: str | None = None) -> dict:
    return {
        "fault_type": fault_type,
        "severity": severity or _SEVERITY.get(fault_type, "medium"),
        "evidence": evidence[:200],
        "explanation": _EXPLANATION.get(fault_type, "The seller mentions a fault we can't price automatically."),
        "confidence": confidence,
    }


def _add(found: dict[str, dict], fault: dict) -> None:
    existing = found.get(fault["fault_type"])
    if existing is None or fault["confidence"] > existing["confidence"]:
        found[fault["fault_type"]] = fault


def detect_faults(title: str, description: str, transmission: str | None = None) -> tuple[list[dict], list[dict]]:
    """Returns (mechanical_faults, recent_work) in the AI schema."""
    text = _norm(f"{title}\n{description or ''}")
    automatic = bool(_AUTO_HINT.search(text)) or (transmission or "").lower().startswith("auto")
    dual_clutch = bool(_DSG_HINT.search(text))
    found: dict[str, dict] = {}
    recent: dict[str, dict] = {}

    for clause in _clauses(text):
        claimed: list[tuple[int, int]] = []

        def free(span):
            return all(span[1] <= a or span[0] >= b for a, b in claimed)

        if (m := _ENGINE_REPLACEMENT.search(clause)) and not _negated(clause, m.start()) and not _completed(clause, m.span()):
            _add(found, _fault("engine_failure", clause, STATE_CONFIDENCE))
            claimed.append(m.span())
        if (m := _NON_START.search(clause)) and not _negated(clause, m.start()) \
                and not _NO_START_ISSUES.search(clause):
            _add(found, _fault("non_start_unknown", clause, STATE_CONFIDENCE))

        for pattern, fault_type, severity in _SYMPTOM_PATTERNS:
            m = pattern.search(clause)
            if m and free(m.span()) and not _negated(clause, m.start()):
                if fault_type == "gearbox_failure" and automatic:
                    fault_type = "dsg_mechatronic_failure" if dual_clutch and "flash" in clause else "auto_gearbox_fault"
                _add(found, _fault(fault_type, clause, STATE_CONFIDENCE, severity))
                claimed.append(m.span())

        for pattern, fault_type, confidence in _COMPONENT_PATTERNS:
            m = pattern.search(clause)
            if not m or not free(m.span()) or _negated(clause, m.start()):
                continue
            if confidence == NEED_CONFIDENCE and _completed(clause, m.span()):
                continue
            if fault_type == "gearbox_failure" and automatic:
                fault_type = "auto_gearbox_fault"
            if fault_type in ("timing_belt_failure",) and re.search(r"\b(?:snapped|broke|broken|jumped|slipped)\b", m.group(0)):
                _add(found, _fault(fault_type, clause, STATE_CONFIDENCE, "critical"))
            else:
                _add(found, _fault(fault_type, clause, confidence))
            claimed.append(m.span())

        for pattern, name in _OTHER_PATTERNS:
            m = pattern.search(clause)
            if m and free(m.span()) and not _negated(clause, m.start()) and not _completed(clause, m.span()):
                _add(found, _fault(f"other:{name}", clause, NEED_CONFIDENCE, "medium"))

        if (m := _MOT.search(clause)) and not _negated(clause, m.start()):
            _add(found, _fault("mot_failure", clause, NEED_CONFIDENCE))

        # Completed work: a component in a clause that says it was done, and no fault found for it
        if _completed(clause, (0, len(clause))):
            for pattern, fault_type in _COMPONENT_ONLY:
                if pattern.search(clause) and fault_type not in found and clause[:200] not in recent:
                    recent[clause[:200]] = {"description": clause[:200], "confidence": STATE_CONFIDENCE}

    return list(found.values()), list(recent.values())


def assess_exterior(text: str) -> tuple[dict, list[dict]]:
    """Exterior condition block + body faults (rust, accident, panel, flood)."""
    rust = panel = "none"
    rust_notes = panel_notes = ""
    faults: list[dict] = []
    flood = fire = False
    rank = {"none": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}

    for clause in _clauses(text):
        m = _RUST.search(clause)
        if m and not _negated(clause, m.start()) and not _RUST_NOT.search(clause[m.end():]) and not (
            _completed(clause, m.span()) and re.search(r"weld|treated|repaired|sorted", clause)
        ) and not re.search(r"\b(?:exhaust|back ?box|silencer)\b", clause):
            sev = "high" if _RUST_STRUCTURAL.search(clause) else "low" if _RUST_COSMETIC.search(clause) else "medium"
            if rank[sev] > rank[rust]:
                rust, rust_notes = sev, clause[:200]
            faults.append(_fault("rust", clause, STATE_CONFIDENCE, sev))
        m = _ACCIDENT.search(clause)
        if m and not _negated(clause, m.start()) and not _completed(clause, m.span()):
            if rank["high"] > rank[panel]:
                panel, panel_notes = "high", clause[:200]
            faults.append(_fault("accident_damage", clause, STATE_CONFIDENCE))
        else:
            m = _PANEL.search(clause)
            if m and not _negated(clause, m.start()):
                sev = "low" if _PANEL_MINOR.search(clause) else "medium"
                if rank[sev] > rank[panel]:
                    panel, panel_notes = sev, clause[:200]
                faults.append(_fault("panel_damage", clause, STATE_CONFIDENCE, sev))
        m = _FLOOD.search(clause)
        if m and not _negated(clause, m.start()):
            flood = True
            faults.append(_fault("flood_damage", clause, STATE_CONFIDENCE))
        m = _FIRE.search(clause)
        if m and not _negated(clause, m.start()):
            fire = True

    overall = max([rust, panel, "critical" if flood or fire else "none"], key=lambda s: rank[s])
    exterior = {
        "panel_damage_severity": panel, "panel_damage_notes": panel_notes,
        "rust_severity": rust, "rust_notes": rust_notes,
        "paint_severity": "none", "glass_severity": "none", "interior_severity": "none",
        "flood_damage": flood, "fire_damage": fire, "overall_severity": overall,
    }
    return exterior, faults


def infer_year(title: str, description: str) -> int | None:
    max_year = datetime.now(timezone.utc).year + 1
    for m in _YEAR.finditer((title or "").lower()):
        year = int(m.group(1))
        if 1980 <= year <= max_year:
            return year
    # A 4-digit year in the description is as often a service date ("cambelt done 2019")
    for text in (title or "", description or ""):
        if m := _PLATE.search(text.lower()):
            n = int(m.group(1))
            year = 2000 + n if n < 50 else 2000 + n - 50
            if year <= max_year:
                return year
    return None


def infer_mileage(title: str, description: str) -> int | None:
    for text, pattern in ((title or "", _MILEAGE), (title or "", _MILEAGE_LABELLED),
                          (description or "", _MILEAGE_LABELLED)):
        for m in pattern.finditer(text.lower()):
            groups = {k: v for k, v in m.groupdict().items() if v}
            raw = (groups.get("n") or "").replace(",", "")
            try:
                value = float(raw)
            except ValueError:
                continue
            if groups.get("k"):
                value *= 1000
            miles = int(value)
            if 100 <= miles <= 500000:
                return miles
    return None


def detect_problems_keywords(
    title: str,
    description: str,
    missing_fields: list[str] | None = None,
    transmission: str | None = None,
) -> dict:
    """
    Same dict shape as ai_service.detect_problems_ai, from listing text alone.
    Only fields in missing_fields are filled under "vehicle" (as the AI's are).
    """
    from app.services.equivalents import catalogue_names
    from app.services.vehicle_identity import decode

    text = _norm(f"{title}\n{description or ''}")
    faults, recent_work = detect_faults(title, description, transmission)
    exterior, body_faults = assess_exterior(text)
    by_type = {f["fault_type"]: f for f in faults}
    for f in body_faults:
        if f["fault_type"] not in by_type or f["confidence"] > by_type[f["fault_type"]]["confidence"]:
            by_type[f["fault_type"]] = f
    faults = list(by_type.values())
    types = set(by_type)

    snapped_belt = by_type.get("timing_belt_failure", {}).get("severity") == "critical"
    if _DRIVEABLE_NO.search(text) or types & {"engine_failure", "non_start_unknown"} or snapped_belt:
        driveable = False
    elif _DRIVEABLE_YES.search(text):
        driveable = True
    else:
        driveable = None

    missing = set(missing_fields or [])
    ident = decode(title or "")
    make, model = catalogue_names(ident)
    vehicle = {
        "make": make if "make" in missing else None,
        "model": model if "model" in missing else None,
        "year": (infer_year(title, description) or ident.year) if "year" in missing else None,
        "mileage": infer_mileage(title, description) if "mileage" in missing else None,
        "fuel_type": (ident.fuel.capitalize() if ident.fuel else None) if "fuel_type" in missing else None,
        "transmission": (ident.transmission.capitalize() if ident.transmission else None)
        if "transmission" in missing else None,
        "body_type": (ident.body_type.capitalize() if ident.body_type else None) if "body_type" in missing else None,
    }
    trim = ident.trim.replace("-", " ").upper() if ident.trim and len(ident.trim) <= 4 else (
        ident.trim.replace("-", " ").title() if ident.trim else None)

    return {
        "write_off_category": "clean",  # problem_detector's own keyword check decides the category
        "mechanical_faults": faults,
        "recent_work": recent_work,
        "exterior": exterior,
        "driveable": driveable,
        "vagueness_signals": [p for p in _VAGUE if p in text],
        "overall_confidence": OVERALL_CONFIDENCE,
        "trim": trim,
        "listing_type": "parts_only" if _PARTS_ONLY.search(_norm(title)) else "unclear",
        "vehicle": vehicle,
        "detection_method": DETECTION_METHOD,
    }
