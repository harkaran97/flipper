"""
ai_service.py

ALL Anthropic API calls go through this module. No exceptions.
Enforces cost controls: model selection, token limits, caching.
"""
import json
import logging

from app.services.fault_taxonomy import canonical_fault_list_text
from config import settings

logger = logging.getLogger(__name__)

PROBLEM_DETECTION_PROMPT = """You are an expert UK vehicle mechanic and car flipper analyst.

VEHICLE DETAILS (from eBay structured data):
Make: {make}
Model: {model}
Year: {year}
Engine: {engine_display}
Transmission: {transmission}
Mileage: {mileage_display}
Body type: {body_type}

LISTING:
Title: {title}
Price: \u00a3{price_display}
Description: {description}

FIELDS REQUIRING AI INFERENCE (not available from eBay structured data):
{missing_fields_display}

Your tasks:
0. Decide whether this listing sells a complete car or only a part/panel
1. Infer any missing vehicle fields listed above from the title and description
2. Identify ALL mechanical faults that need fixing — things that are broken,
   worn, or faulty RIGHT NOW
3. Identify recent work — maintenance or repairs the seller states have ALREADY
   BEEN COMPLETED (e.g. "timing belt just replaced", "new clutch fitted",
   "head gasket done"). These are positive signals, not faults.
4. Assess write-off status
5. Assess driveability
6. Extract trim level if identifiable

IMPORTANT: Do not put completed maintenance work in mechanical_faults.
A recently replaced timing belt is NOT a fault — it reduces buyer cost.

CANONICAL FAULT TYPES — every mechanical fault's fault_type MUST be exactly one of:
{canonical_fault_types}

Choosing the fault_type:
- Pick the single closest canonical type for each fault. Do not invent names
  such as "engine_not_running" or "unknown_engine_fault".
- Engine needs replacing, seized, blown, "needs a new engine/lump", "not worth
  fitting a new engine" -> engine_failure.
- Non-runner / won't start / not running and the seller does not say why ->
  non_start_unknown. If the cause IS stated (flat battery, starter, cambelt
  snapped...), use that cause's type instead.
- Only if no canonical type fits, use "other:<short_snake_case>" (e.g.
  "other:sunroof_leak"). These are logged as gaps in our taxonomy.

Common UK terms to recognise:
- "mayo/mayonnaise under cap" = coolant in oil = head gasket failure
- "lump" = engine
- "box knackered/gone" = gearbox failure
- "cambelt" = timing belt
- "lumpy/hunting idle" = rough running, possible injector/misfire
- "chucking out smoke" = excessive exhaust smoke
- "blowing" = exhaust leak or head gasket
- "needs a lump" = needs a replacement engine
- "nearside" = left (driver's side UK), "offside" = right (passenger side UK)
- "NSF/NSR/OSF/OSR" = nearside/offside front/rear panels
- "sills" = panels below doors, rust here is serious
- "arches" = wheel arches, common rust location
- "fettling" = minor repair work needed
- "ran when parked" = unknown current condition
- "barn find/been sitting" = unknown condition after storage
- "sold as seen" = seller disclaiming responsibility

Assess across ALL these dimensions:

1. WRITE-OFF STATUS: Is there any mention of Cat A, B, S, N, C, D, write-off,
   salvage, insurance claim, flood, fire? Map old Cat C \u2192 cat_s, Cat D \u2192 cat_n.

2. MECHANICAL FAULTS: For each subsystem, identify any mentioned or implied faults:
   powertrain, transmission, cooling, electrical, brakes, suspension/steering,
   AC/climate, exhaust, fuel system, hydraulics.

3. EXTERIOR CONDITION: Panel damage, rust (note: sill/arch/floor rust is serious),
   paint issues, glass damage, accident damage indicators.

4. INTERIOR CONDITION: Seat condition, dashboard warnings, odour, water damage signs.

5. VAGUENESS SIGNALS: Does the listing use phrases like "sold as seen", "needs TLC",
   "ran when parked", "project car" without specifying what's wrong?

6. TRIM LEVEL: Extract the vehicle trim level from the title and description.
   Common UK trim examples (not exhaustive -- use judgment):
   - VW/Audi/Skoda/SEAT: GTI, GTD, GTE, R, R-Line, S-Line, TDI, TSI, TFSI, Quattro, 4Motion
   - BMW: M Sport, SE, Sport, Luxury, xDrive, sDrive, M3, M4, M5, M140i, M240i
   - Mercedes: AMG, AMG-Line, Avantgarde, Elegance, SE, Sport, BlueTEC, CDI
   - Ford: ST, RS, ST-Line, Titanium, Zetec, EcoBoost, EcoBlue, Vignale, Active
   - Vauxhall: VXR, SRi, GSi, Elite, Design, Tech Line, CDTi
   - Nissan/Toyota/Honda: Tekna, Acenta, N-Tec, Excel, Icon, GR Sport, SR, SR+
   - General: Sport, SE, SR, Limited, Executive, Premium, Elite, Active, Plus, Pro
   If the trim is embedded in the model name (e.g. "320d", "A3 TDI"), extract just the trim suffix.
   Return null if no trim is identifiable.

Fields already provided as VEHICLE DETAILS above were obtained from eBay structured
data and should be treated as facts -- do not second-guess them.
Only infer fields explicitly listed under FIELDS REQUIRING AI INFERENCE.

If the listing description is empty or missing, base your analysis solely on the title text provided. Always return valid JSON -- never refuse or ask for more information.

Return ONLY valid JSON, no other text:
{{
  "write_off_category": "clean|cat_n|cat_s|cat_a|cat_b|flood|fire|unknown_writeoff",
  "mechanical_faults": [
    {{
      "fault_type": "<one canonical fault type, or other:<short_snake_case>>",
      "severity": "critical|high|medium|low",
      "evidence": "<exact phrase from listing that indicates this fault>",
      "explanation": "<one plain-English sentence a non-mechanic understands, max 20 words>",
      "confidence": 0.0-1.0
    }}
  ],
  "recent_work": [
    {{
      "description": "<what was done>",
      "confidence": 0.0-1.0
    }}
  ],
  "exterior": {{
    "panel_damage_severity": "critical|high|medium|low|none",
    "panel_damage_notes": "<description>",
    "rust_severity": "critical|high|medium|low|none",
    "rust_notes": "<description>",
    "paint_severity": "critical|high|medium|low|none",
    "glass_severity": "critical|high|medium|low|none",
    "interior_severity": "critical|high|medium|low|none",
    "flood_damage": true|false,
    "fire_damage": true|false,
    "overall_severity": "critical|high|medium|low|none"
  }},
  "driveable": true|false|null,
  "vagueness_signals": ["<phrase_1>", "<phrase_2>"],
  "overall_confidence": 0.0-1.0,
  "trim": "<trim_level or null>",
  "listing_type": "whole_vehicle|parts_only|unclear",
  "vehicle": {{
    "make": "<string or null>",
    "model": "<string or null>",
    "year": <integer or null>,
    "mileage": <integer or null>,
    "fuel_type": "<string or null>",
    "transmission": "<string or null>",
    "body_type": "<string or null>"
  }}
}}

Rules:
- Never guess fault_type -- only include faults with evidence from the listing
- listing_type: "parts_only" = the listing sells a component or panel (e.g. a wing,
  a bumper, an engine), not a complete car. "unclear" only if you genuinely cannot tell.
- vehicle: fill ONLY the fields listed under FIELDS REQUIRING AI INFERENCE. Use null
  for every other field, and null when the listing does not say. Never guess.
- explanation: describe what is wrong with THIS car in everyday words, based on the
  seller's evidence. No jargon, no part numbers.
- fault_type comes from CANONICAL FAULT TYPES above; "other:<short_snake_case>" only
  when none fits
- overall_confidence reflects how much useful signal the listing contains,
  not how good an opportunity it is (that is determined later in TASK_006)
"""

# The one model the pipeline calls (CLAUDE.md: Haiku only, never Sonnet without approval).
# Haiku 5.5 runs adaptive thinking by default; effort sets how much it thinks.
AI_MODEL_ID = "claude-haiku-5-5"
AI_EFFORT = "medium"
AI_MAX_TOKENS = 16000


class AIUnavailableError(Exception):
    """
    A live AI call failed (no credit, network, bad response). Never answer with
    STUB_AI_RESPONSE when a key is configured: its made-up timing-chain fault was
    stored as a real finding on every listing while the account was out of credit.
    """


# Stub response for development/testing when no Anthropic API key is set
STUB_AI_RESPONSE = {
    "write_off_category": "clean",
    "mechanical_faults": [
        {
            "fault_type": "timing_chain_failure",
            "severity": "high",
            "evidence": "timing chain rattle on cold start",
            "explanation": "The engine rattles for a few seconds when started cold.",
            "confidence": 0.85,
        }
    ],
    "recent_work": [],
    "exterior": {
        "panel_damage_severity": "low",
        "panel_damage_notes": "Minor scuff on rear bumper",
        "rust_severity": "none",
        "rust_notes": "",
        "paint_severity": "low",
        "glass_severity": "none",
        "interior_severity": "none",
        "flood_damage": False,
        "fire_damage": False,
        "overall_severity": "low",
    },
    "driveable": True,
    "vagueness_signals": [],
    "overall_confidence": 0.8,
    "trim": None,
    "listing_type": "whole_vehicle",
    "vehicle": {
        "make": None,
        "model": None,
        "year": None,
        "mileage": None,
        "fuel_type": None,
        "transmission": None,
        "body_type": None,
    },
}


def build_problem_detection_prompt(
    make: str,
    model: str,
    year: int,
    fuel_type: str | None,
    engine_code: str | None,
    title: str,
    description: str,
    transmission: str | None = None,
    mileage: int | None = None,
    body_type: str | None = None,
    price_pence: int = 0,
    missing_fields: list[str] | None = None,
) -> str:
    """Fills PROBLEM_DETECTION_PROMPT, including the canonical fault type list."""
    # Build engine display: "{engine_cc}cc {fuel_type}" or "Unknown"
    if engine_code and str(engine_code).lstrip("-").isdigit():
        engine_display = f"{engine_code}cc {fuel_type or ''}".strip()
    else:
        engine_display = f"{engine_code or 'Unknown'} {fuel_type or ''}".strip()

    mileage_display = f"{mileage:,}" if mileage else "Unknown"
    price_display = f"{price_pence / 100:.0f}" if price_pence else "Unknown"

    missing = missing_fields or []
    missing_fields_display = (
        ", ".join(missing) if missing
        else "none — all fields obtained from eBay structured data"
    )

    return PROBLEM_DETECTION_PROMPT.format(
        make=make,
        model=model,
        year=year or "Unknown",
        engine_display=engine_display,
        transmission=transmission or "Unknown",
        mileage_display=mileage_display,
        body_type=body_type or "Unknown",
        title=title,
        price_display=price_display,
        description=description or "No description provided.",
        missing_fields_display=missing_fields_display,
        canonical_fault_types=canonical_fault_list_text(),
    )


async def detect_problems_ai(
    make: str,
    model: str,
    year: int,
    fuel_type: str | None,
    engine_code: str | None,
    title: str,
    description: str,
    known_fault_count: int = 0,
    has_unknown_faults: bool = False,
    transmission: str | None = None,
    mileage: int | None = None,
    body_type: str | None = None,
    price_pence: int = 0,
    missing_fields: list[str] | None = None,
) -> dict:
    """
    Calls the AI to detect problems from a listing.
    Returns parsed JSON dict matching the PROBLEM_DETECTION_PROMPT schema.

    In stub mode (no API key), returns a realistic hardcoded response.
    """
    # Verify and log API key configuration
    api_key = settings.anthropic_api_key
    if api_key:
        logger.info(
            "[AI_SERVICE] ANTHROPIC_API_KEY is set (prefix=%s...)",
            api_key[:10] if len(api_key) > 10 else "<short>",
        )
    else:
        logger.warning(
            "[AI_SERVICE] ANTHROPIC_API_KEY is NOT set — "
            "check config.py reads env var ANTHROPIC_API_KEY correctly. "
            "Running in stub mode."
        )

    # Stub mode — return hardcoded response when no API key
    if not api_key:
        logger.info("[AI_SERVICE] Returning STUB_AI_RESPONSE (no API key configured)")
        return STUB_AI_RESPONSE

    model_id = AI_MODEL_ID

    prompt = build_problem_detection_prompt(
        make=make,
        model=model,
        year=year,
        fuel_type=fuel_type,
        engine_code=engine_code,
        title=title,
        description=description,
        transmission=transmission,
        mileage=mileage,
        body_type=body_type,
        price_pence=price_pence,
        missing_fields=missing_fields,
    )

    logger.info(
        "[AI_SERVICE] Calling Anthropic API — model=%s make=%s model_name=%s year=%d prompt_len=%d",
        model_id, make, model, year, len(prompt),
    )

    try:
        import anthropic
        client = anthropic.AsyncAnthropic(api_key=api_key)
        message = await client.messages.create(
            model=model_id,
            # Haiku 5.5 thinks by default and thinking counts toward max_tokens:
            # 2048 (sized for Haiku 4.5's answer alone) could end mid-thought.
            max_tokens=AI_MAX_TOKENS,
            output_config={"effort": AI_EFFORT},
            messages=[{"role": "user", "content": prompt}],
        )
        if message.stop_reason in ("refusal", "max_tokens"):
            raise AIUnavailableError(f"AI stopped early: stop_reason={message.stop_reason}")
        # A reply can begin with thinking blocks — the answer is the text block(s)
        response_text = "".join(b.text for b in message.content if getattr(b, "type", None) == "text")
        logger.info(
            "[AI_SERVICE] Anthropic API call succeeded — response_len=%d input_tokens=%s output_tokens=%s",
            len(response_text),
            getattr(message.usage, "input_tokens", "?"),
            getattr(message.usage, "output_tokens", "?"),
        )
        response_text = response_text.strip().removeprefix('```json').removeprefix('```').removesuffix('```').strip()
        start = response_text.find('{')
        end = response_text.rfind('}')
        if start != -1 and end != -1:
            response_text = response_text[start:end + 1]
        parsed = json.loads(response_text)
        logger.info(
            "[AI_SERVICE] JSON parsed OK — mechanical_faults=%d recent_work=%d write_off=%s",
            len(parsed.get("mechanical_faults", [])),
            len(parsed.get("recent_work", [])),
            parsed.get("write_off_category"),
        )
        return parsed
    except json.JSONDecodeError:
        logger.error(
            "[AI_SERVICE] Failed to parse JSON from AI response: %r",
            response_text[:500] if "response_text" in dir() else "<no response>",
            exc_info=True,
        )
        raise AIUnavailableError("unparseable AI response")
    except AIUnavailableError:
        raise
    except Exception as e:
        if hasattr(e, 'response') and getattr(e.response, 'status_code', None) == 400:
            logger.error('Anthropic 400 response body: %s', e.response.text, exc_info=True)
        else:
            logger.error("[AI_SERVICE] Anthropic API call failed", exc_info=True)
        raise AIUnavailableError(str(e)) from e
