"""Multilingual AI Farming Assistant grounded in RAG, live weather/soil telemetry, CV screening, and agronomy rules."""

from functools import lru_cache
import json
import logging
import re
from typing import Any, Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.data.crop_dataset import CROP_AGRONOMY_DATASET
from app.models.models import FarmerProfile, User, WeatherRecord
from app.schemas.schemas import StructuredAIResponse, strip_unsafe_markup
from app.services.i18n_service import get_language_display_name
from app.services.rag_service import retrieve_relevant_knowledge
from app.services.translation_service import (
    normalize_language_code,
    translate_from_english,
    translate_list_from_english,
)

logger = logging.getLogger(__name__)

COMMON_CROP_KEYWORDS = {
    "pepper": "Black Pepper",
    "chilli": "Chilli / Pepper",
    "chili": "Chilli / Pepper",
    "rice": "Rice (Paddy)",
    "paddy": "Rice (Paddy)",
    "wheat": "Wheat",
    "tomato": "Tomato",
    "banana": "Banana",
    "coconut": "Coconut",
    "cotton": "Cotton",
    "potato": "Potato",
    "onion": "Onion",
    "soybean": "Soybean",
    "groundnut": "Groundnut",
    "peanut": "Groundnut",
    "sugarcane": "Sugarcane",
    "maize": "Maize",
    "corn": "Maize",
    "mustard": "Mustard",
    "chickpea": "Chickpea (Gram)",
    "gram": "Chickpea (Gram)",
    "tur": "Pigeonpea (Arhar)",
    "arhar": "Pigeonpea (Arhar)",
    "cardamom": "Cardamom",
    "ragi": "Finger Millet (Ragi)",
    "millet": "Millets (Ragi/Bajra/Jowar)",
    "mango": "Mango",
    "turmeric": "Turmeric",
    "ginger": "Ginger",
    "मिर्च": "Chilli / Pepper",
    "काली मिर्च": "Black Pepper",
    "धान": "Rice (Paddy)",
    "गेहूं": "Wheat",
    "टमाटर": "Tomato",
    "केला": "Banana",
    "नारियल": "Coconut",
    "आलू": "Potato",
    "प्याज": "Onion",
    "गन्ना": "Sugarcane",
    "मक्का": "Maize",
    "कपास": "Cotton",
    "सोयाबीन": "Soybean",
    "मूंगफली": "Groundnut",
    "चना": "Chickpea (Gram)",
    "കുരുമുളക്": "Black Pepper",
    "മുളക്": "Chilli / Pepper",
    "നെല്ല്": "Rice (Paddy)",
    "തക്കാളി": "Tomato",
    "വാഴ": "Banana",
    "തെങ്ങ്": "Coconut",
}


def _detect_crop(text: str, hint: Optional[str] = None) -> str:
    lowered = text.lower()
    for kw, label in COMMON_CROP_KEYWORDS.items():
        if kw in lowered:
            return label
    if hint and hint.lower() not in ("crop leaf", "general", "unspecified"):
        return hint
    return "General / Multiple Crops"


def _find_crop_profile(crop_label: str) -> Optional[dict[str, Any]]:
    lower = crop_label.lower()
    for entry in CROP_AGRONOMY_DATASET:
        name = entry["crop_name"].lower()
        if name in lower or any(part in name for part in re.findall(r"[a-z]+", lower) if len(part) > 3):
            return entry
    return None


@lru_cache(maxsize=64)
def _fetch_live_wikipedia_summary(topic: str) -> Optional[tuple[str, str]]:
    """Fetch brief grounded summary from Wikipedia REST API for agricultural pests/diseases/crops."""
    clean_topic = re.sub(r"[^a-zA-Z0-9 _-]", "", topic).strip().replace(" ", "_")
    if not clean_topic:
        return None
    try:
        resp = httpx.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{clean_topic}",
            headers={"User-Agent": "KrishiAI-AgriAssistant/1.0 (+https://krishiai.app)"},
            timeout=3.0,
            follow_redirects=True,
        )
        if resp.status_code == 200:
            data = resp.json()
            extract = (data.get("extract") or "").strip()
            title = (data.get("title") or clean_topic).strip()
            if extract and data.get("type") == "standard":
                return title, extract[:420]
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Optional Wikipedia reference lookup failed for %s: %s", topic, exc)
    return None


def _build_farmer_context_text(db: Session, user: User) -> str:
    from app.services.supabase_rest import is_supabase_user, sb_select_one, sb_user_context

    if is_supabase_user(user):
        token, auth_uid, _ = sb_user_context(user)
        p_row = sb_select_one("farmer_profiles", token, {"auth_user_id": f"eq.{auth_uid}"})
        w_row = sb_select_one(
            "weather_records",
            token,
            {"auth_user_id": f"eq.{auth_uid}", "order": "fetched_at.desc"},
        )
        parts = [f"Farmer location: {user.district}, {user.state}."]
        if p_row:
            parts.append(
                f"Farm size: {p_row.get('farm_size_acres')} acres, Soil: {p_row.get('soil_type')}, "
                f"Irrigation: {p_row.get('irrigation_type')}, Main crops: {', '.join(p_row.get('main_crops') or [])}."
            )
        if w_row:
            parts.append(
                f"Latest weather ({w_row.get('source')}): {w_row.get('temperature_c')}°C, "
                f"Humidity {w_row.get('humidity_pct')}%, Rain probability {w_row.get('rain_probability_pct')}%, "
                f"Condition: {w_row.get('condition')}."
            )
        return " ".join(parts)

    profile = db.query(FarmerProfile).filter(FarmerProfile.user_id == user.id).first()
    latest_weather = (
        db.query(WeatherRecord)
        .filter(WeatherRecord.user_id == user.id)
        .order_by(WeatherRecord.fetched_at.desc())
        .first()
    )
    parts = [f"Farmer location: {user.district}, {user.state}."]
    if profile:
        parts.append(
            f"Farm size: {profile.farm_size_acres} acres, Soil: {profile.soil_type}, "
            f"Irrigation: {profile.irrigation_type}, Main crops: {', '.join(profile.main_crops or [])}."
        )
    if latest_weather:
        parts.append(
            f"Latest weather ({latest_weather.source}): {latest_weather.temperature_c}°C, "
            f"Humidity {latest_weather.humidity_pct}%, Rain probability {latest_weather.rain_probability_pct}%, "
            f"Condition: {latest_weather.condition}."
        )
    return " ".join(parts)


def _system_prompt(language_code: str) -> str:
    lang_label = get_language_display_name(language_code)
    return f"""You are KrishiAI, an evidence-grounded Indian agricultural advisory assistant.
Respond strictly in {lang_label} for all user-facing values inside the JSON object (keeping JSON keys exact and keeping confidence strictly one of: "low", "medium", "high").

STRICT SAFETY & HONESTY RULES:
1. Never invent scientific facts, fake statistics, or fake citations.
2. Do NOT prescribe chemical pesticide dosages or arbitrary synthetic sprays without verified field diagnosis or a Soil Health Card test.
3. Always ask practical follow-up questions in `observations_needed`.
4. Set `expert_consultation_required` to true whenever symptoms suggest disease, rot, pest outbreak, or chemical intervention decisions.
5. Ground answers strictly in the retrieved ICAR/KVK/IMD/Soil Health Card context and attached CV metrics when provided.

Return ONLY valid JSON:
{{
  "crop": "string",
  "problem": "string",
  "possible_causes": ["string"],
  "observations_needed": ["string"],
  "recommendations": ["string"],
  "prevention": ["string"],
  "confidence": "low" | "medium" | "high",
  "expert_consultation_required": true | false,
  "sources": ["string"]
}}"""


def _parse_json_response(raw_text: str) -> Optional[dict]:
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


DOSAGE_RECOMMENDATION_RE = re.compile(
    r"(?:apply|spray|use|dose|mix)\s+(?:about\s+)?\d+(?:\.\d+)?"
    r"\s*(?:ml|l|litre|litres|liter|liters|g|gram|grams|kg|ppm)"
    r"(?:\s*(?:per|/)\s*(?:lit(?:re|er)|acre|hectare|plant|bigha|ha))?",
    flags=re.IGNORECASE,
)


def _contains_unsupported_dosage(text: str) -> bool:
    return bool(DOSAGE_RECOMMENDATION_RE.search(text))


def _grounded_sources(
    parsed_sources: list[str],
    rag_chunks: list[dict],
    crop_profile: Optional[dict[str, Any]],
) -> list[str]:
    allowed = [f"{c['title']} ({c['source_name']})" for c in rag_chunks]
    if crop_profile:
        allowed.append(f"KrishiAI ICAR Crop Agronomy Reference ({crop_profile['crop_name']})")

    selected: list[str] = []
    for source in parsed_sources:
        clean = strip_unsafe_markup(source)
        if not clean:
            continue
        if any(
            clean.lower() in allowed_source.lower() or allowed_source.lower() in clean.lower()
            for allowed_source in allowed
        ):
            selected.append(clean)
    return selected[:5] or allowed[:5]


async def _call_groq_structured(
    system_prompt: str,
    user_prompt: str,
    settings: Any,
) -> tuple[Optional[dict], Optional[str]]:
    """Invoke Groq OpenAI-compatible API with fast flagship + fallback model cascade."""
    if not settings.GROQ_API_KEY:
        return None, None
    models = []
    for m in (settings.GROQ_MODEL, settings.GROQ_FALLBACK_MODEL):
        if m and m not in models:
            models.append(m)

    headers = {
        "Authorization": f"Bearer {settings.GROQ_API_KEY}",
        "Content-Type": "application/json",
        "User-Agent": "KrishiAI-AgriAssistant/1.0",
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        for model_name in models:
            try:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers=headers,
                    json={
                        "model": model_name,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.2,
                        "max_tokens": 1100,
                        "response_format": {"type": "json_object"},
                    },
                )
            except httpx.RequestError as exc:
                logger.warning("Groq request failed for model %s: %s", model_name, exc)
                continue
            if resp.status_code != 200:
                logger.warning(
                    "Groq model %s returned HTTP %s: %s",
                    model_name,
                    resp.status_code,
                    resp.text[:300],
                )
                continue
            try:
                content = (resp.json().get("choices") or [{}])[0].get("message", {}).get("content", "")
                parsed = _parse_json_response(content)
                if parsed:
                    return parsed, f"groq:{model_name}"
            except (ValueError, IndexError, AttributeError) as exc:
                logger.warning("Groq returned an invalid response for model %s: %s", model_name, exc)
                continue
    return None, None


def _top_relevant_sentences(query: str, chunks: list[dict], max_sentences: int = 4) -> list[str]:
    q_words = set(re.findall(r"[a-z0-9]{3,}", query.lower()))
    scored: list[tuple[float, str]] = []
    seen: set[str] = set()
    for rank_idx, chunk in enumerate(chunks):
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", chunk.get("content", "")) if len(s.strip()) > 25]
        for s in sentences:
            norm_s = s.lower()
            if norm_s in seen:
                continue
            seen.add(norm_s)
            s_words = set(re.findall(r"[a-z0-9]{3,}", norm_s))
            overlap = len(q_words & s_words) / max(len(q_words), 1)
            score = overlap + (0.3 / (rank_idx + 1))
            scored.append((score, s))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [s for _, s in scored[:max_sentences]]


def _grounded_agronomy_synthesis(
    question: str,
    crop: str,
    language: str,
    rag_chunks: list[dict],
    farmer_context: str,
    cv_diagnosis: Optional[dict] = None,
    wiki_ref: Optional[tuple[str, str]] = None,
) -> tuple[StructuredAIResponse, str]:
    """Synthesize question-specific structured guidance from RAG chunks, CV analysis, crop dataset & farmer context."""
    q_lower = question.lower()
    req_lang = normalize_language_code(language)
    crop_profile = _find_crop_profile(crop)

    sources = [f"{c['title']} ({c['source_name']})" for c in rag_chunks]
    if crop_profile:
        sources.append(f"KrishiAI ICAR Crop Agronomy Reference ({crop_profile['crop_name']})")
    if wiki_ref:
        sources.append(f"Wikipedia Agronomy Reference: {wiki_ref[0]}")
    if not sources:
        sources = ["ICAR & Krishi Vigyan Kendra (KVK) Integrated Crop Management Principles"]

    causes: list[str] = []
    observations: list[str] = []
    recommendations: list[str] = []
    prevention: list[str] = []
    expert_req = False
    confidence = "medium"

    if cv_diagnosis:
        problem = f"{crop}: {cv_diagnosis.get('possible_condition', 'Visual Foliage Screening')}"
        causes.extend(cv_diagnosis.get("possible_causes") or [])
        observations.extend(cv_diagnosis.get("detected_symptoms") or [])
        recommendations.extend(cv_diagnosis.get("recommended_next_steps") or [])
        prevention.extend(cv_diagnosis.get("prevention_guidance") or [])
        expert_req = True
    elif any(w in q_lower for w in ["yellow", "chlorosis", "pale", "पील", "മഞ്ഞ", "மஞ்சள்", "పసుపు"]):
        problem = f"Possible leaf yellowing (chlorosis) or root/nutrient stress in {crop}"
        causes = [
            "Nitrogen, magnesium, or micronutrient (iron/zinc) deficiency depending on whether older or new leaves turn yellow first.",
            "Excess moisture, poor soil drainage, or root/collar rot reducing root nutrient absorption.",
            "Sucking pests (whiteflies, thrips, mites) or viral mosaic infection.",
        ]
        observations = [
            "Does yellowing begin on older lower leaves or young top shoots?",
            "Check soil drainage after recent rainfall and inspect the stem base/roots for darkening or galls.",
            "Inspect leaf undersides with a hand lens for tiny mites, whiteflies, or stippling.",
        ]
        expert_req = True
    elif any(w in q_lower for w in ["spot", "blight", "lesion", "rust", "wilt", "fung", "rot", "curl", "धब्ब", "झुलस", "പുള്ളി", "വാട്ട"]):
        problem = f"Suspected foliar disease, lesion, or wilt symptoms in {crop}"
        causes = [
            "Fungal leaf spot, blight, rust, or downy/powdery mildew favored by high humidity and leaf wetness.",
            "Bacterial streak/blight or soil-borne vascular wilt (e.g., Fusarium / Phytophthora).",
        ]
        observations = [
            "Do spots have concentric rings, yellow halos, powdery rust pustules, or water-soaked margins?",
            "Check if plants recover at night or show vascular browning inside split lower stems.",
        ]
        expert_req = True
    elif any(w in q_lower for w in ["rain", "irrigate", "water", "spray", "weather", "heat", "drip", "बारिश", "सिंचाई", "മഴ", "നന"]):
        problem = f"Weather-responsive irrigation and field management for {crop}"
        causes = [
            "Applying irrigation or foliar sprays just ahead of heavy rain causes nutrient leaching and chemical wash-off.",
            "High evapotranspiration and surface heat can dry shallow feeder roots rapidly.",
        ]
        observations = [
            "Check your district 5-day rain probability, topsoil moisture, and drainage bund clearance.",
            "Confirm current growth stage (flowering/pod-filling stages are most moisture-sensitive).",
        ]
        prevention = [
            "Delay irrigation and foliar spraying when rain probability >= 60% or >= 20 mm rain is expected within 48 hours.",
            "Schedule morning/evening drip irrigation and retain crop-residue mulch to lower soil moisture loss.",
        ]
    elif any(w in q_lower for w in ["soil", "fertilizer", "urea", "npk", "ph", "compost", "manure", "मिट्टी", "खाद", "മണ്ണ്", "വളം"]):
        problem = f"Soil fertility and nutrient planning for {crop}"
        causes = [
            "Unbalanced urea/nitrogen application without matching phosphorus, potassium, and organic carbon lowers efficiency.",
            "Extreme soil pH (<5.5 acidic or >8.5 sodic) locks out phosphorus and micronutrients.",
        ]
        observations = [
            "Do you have recent Soil Health Card values for pH, organic carbon %, N, P, and K (kg/ha)?",
            "Note whether the soil is red/laterite, black cotton clay, or alluvial loam.",
        ]
        recommendations.append(
            "Avoid arbitrary synthetic fertilizer doses without soil test results; integrate FYM/vermicompost and biofertilizers per Soil Health Card guidelines."
        )
    elif any(w in q_lower for w in ["pest", "worm", "borer", "insect", "whitefly", "aphid", "mite", "कीट", "कीड"]):
        problem = f"Pest scouting and Integrated Pest Management (IPM) for {crop}"
        causes = [
            "Early buildup of sucking insects (whiteflies, aphids, jassids) or chewing borers/caterpillars.",
            "Early broad-spectrum sprays can eliminate beneficial ladybird beetles and parasitic wasps.",
        ]
        observations = [
            "Check leaf undersides, flower buds, and young whorls for feeding damage, frass, or honeydew.",
            "Count pest incidence across 10 random plants before intervention decisions.",
        ]
        expert_req = True
    else:
        problem = f"Agronomic care & field guidance for {crop}"
        causes = [
            "Optimal performance depends on matching soil pH, moisture timing, and cultivar suitability to local conditions.",
        ]
        observations = [
            f"What growth stage is your {crop} crop currently in (nursery, vegetative, flowering, fruiting, or harvest)?",
            "Are you seeing any specific leaf discoloration, waterlogging, or soil-test imbalances?",
        ]

    # Add tailored sentence-level findings retrieved directly from RAG & crop database
    best_sentences = _top_relevant_sentences(f"{crop} {question}", rag_chunks, max_sentences=3)
    for sent in best_sentences:
        if sent not in recommendations:
            recommendations.append(sent)

    if crop_profile:
        recommendations.append(
            f"Ideal profile for {crop_profile['crop_name']}: {', '.join(crop_profile['soil_types'])} soil, "
            f"pH {crop_profile['ph_min']}-{crop_profile['ph_max']}, temp {crop_profile['temp_min_c']}-{crop_profile['temp_max_c']}°C, "
            f"water requirement: {crop_profile['water_requirement']}."
        )
        prevention.append(crop_profile["notes"])

    if wiki_ref and wiki_ref[1] not in " ".join(recommendations):
        recommendations.append(f"Reference overview ({wiki_ref[0]}): {wiki_ref[1]}")

    recommendations.append(f"Local farm context considered: {farmer_context}")
    if expert_req:
        recommendations.append(
            "Verify severe symptoms with your district Krishi Vigyan Kendra (KVK) specialist before applying chemical pesticides or fungicides."
        )
    if not prevention:
        prevention = [
            "Scout fields weekly, keep field bunds weed-free, ensure surface drainage during rains, and use organic compost/Trichoderma biocontrol."
        ]

    if req_lang != "en":
        crop = translate_from_english(crop, req_lang)
        problem = translate_from_english(problem, req_lang)
        causes = translate_list_from_english(causes, req_lang)
        observations = translate_list_from_english(observations, req_lang)
        recommendations = translate_list_from_english(recommendations, req_lang)
        prevention = translate_list_from_english(prevention, req_lang)

    summary = f"{problem}. {recommendations[0]}" if recommendations else problem
    structured = StructuredAIResponse(
        crop=crop,
        problem=problem,
        possible_causes=causes[:4],
        observations_needed=observations[:4],
        recommendations=recommendations[:5],
        prevention=prevention[:4],
        confidence=confidence,
        expert_consultation_required=expert_req,
        sources=sources[:5],
    )
    return structured, summary


async def run_ai_assistant(
    db: Session,
    user: User,
    question: str,
    language: str,
    crop_hint: Optional[str] = None,
    history: Optional[list[dict]] = None,
    cv_diagnosis: Optional[dict] = None,
) -> tuple[StructuredAIResponse, str, str]:
    """Run RAG + Gemini/OpenAI + adaptive agronomy synthesizer returning structured JSON in all 10 languages."""
    settings = get_settings()
    req_lang = normalize_language_code(language)
    detected_crop = _detect_crop(question, crop_hint)
    rag_chunks = retrieve_relevant_knowledge(
        db,
        question,
        crop_hint=detected_crop,
        limit=4,
        supabase_token=getattr(user, "_supabase_token", None),
    )
    farmer_context = _build_farmer_context_text(db, user)
    crop_profile = _find_crop_profile(detected_crop)

    kb_context = "\n\n".join(
        f"[{idx + 1}] {c['title']} (Source: {c['source_name']}):\n{c['content']}"
        for idx, c in enumerate(rag_chunks)
    )
    crop_ref_block = ""
    if crop_profile:
        crop_ref_block = (
            f"\nCROP REFERENCE ({crop_profile['crop_name']}):\n"
            f"- Growing seasons: {', '.join(crop_profile['seasons'])}\n"
            f"- Suitable soils: {', '.join(crop_profile['soil_types'])} (pH {crop_profile['ph_min']}–{crop_profile['ph_max']})\n"
            f"- Temperature range: {crop_profile['temp_min_c']}–{crop_profile['temp_max_c']}°C, "
            f"Rainfall: {crop_profile['rain_min_mm']}–{crop_profile['rain_max_mm']} mm\n"
            f"- Water profile: {crop_profile['water_requirement']}\n"
            f"- Agronomic note: {crop_profile['notes']}\n"
        )
    cv_block = ""
    if cv_diagnosis:
        vm = cv_diagnosis.get("visual_metrics") or {}
        cv_block = (
            f"\nATTACHED LEAF PHOTO CV SCREENING:\n"
            f"- Condition signal: {cv_diagnosis.get('possible_condition')} "
            f"(confidence={cv_diagnosis.get('confidence_level')})\n"
            f"- HSV visual metrics: green={vm.get('green_chlorophyll_pct')}%, yellow={vm.get('yellow_chlorosis_pct')}%, "
            f"brown_lesion={vm.get('brown_lesion_pct')}%, white_surface={vm.get('white_surface_pct')}%, "
            f"spot_clusters={vm.get('detected_spot_clusters')}\n"
        )

    history_text = ""
    if history:
        recent = history[-6:]
        history_text = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in recent)

    user_prompt = f"""FARMER CONTEXT:
{farmer_context}
{crop_ref_block}{cv_block}
RETRIEVED AGRONOMIC KNOWLEDGE:
{kb_context}

RECENT CONVERSATION:
{history_text or 'None'}

FARMER QUESTION (Respond in {get_language_display_name(req_lang)}):
{question}
"""

    provider_used = "grounded-rag-synthesizer-v2"
    parsed: Optional[dict] = None

    if settings.AI_PROVIDER in ("auto", "groq") and settings.GROQ_API_KEY:
        parsed, groq_mode = await _call_groq_structured(_system_prompt(req_lang), user_prompt, settings)
        if parsed and groq_mode:
            provider_used = groq_mode

    if parsed is None and settings.AI_PROVIDER in ("auto", "gemini") and settings.GEMINI_API_KEY:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=_system_prompt(req_lang),
                    response_mime_type="application/json",
                    temperature=0.2,
                ),
            )
            parsed = _parse_json_response(response.text or "")
            if parsed:
                provider_used = f"gemini:{settings.GEMINI_MODEL}"
        except Exception:
            logger.exception("Gemini request or response parsing failed.")
            parsed = None

    if parsed is None and settings.AI_PROVIDER in ("auto", "openai") and settings.OPENAI_API_KEY:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=settings.OPENAI_API_KEY)
            completion = client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                response_format={"type": "json_object"},
                temperature=0.2,
                messages=[
                    {"role": "system", "content": _system_prompt(req_lang)},
                    {"role": "user", "content": user_prompt},
                ],
            )
            parsed = _parse_json_response(completion.choices[0].message.content or "")
            if parsed:
                provider_used = f"openai:{settings.OPENAI_MODEL}"
        except Exception:
            logger.exception("OpenAI request or response parsing failed.")
            parsed = None

    if parsed:
        try:
            structured = StructuredAIResponse.model_validate(parsed)
            if detected_crop != "General / Multiple Crops":
                structured = StructuredAIResponse(
                    **structured.model_dump(
                        exclude={"crop"},
                    ),
                    crop=detected_crop,
                )
            structured = StructuredAIResponse(
                crop=strip_unsafe_markup(structured.crop),
                problem=strip_unsafe_markup(structured.problem),
                possible_causes=[strip_unsafe_markup(x) for x in structured.possible_causes if strip_unsafe_markup(x)],
                observations_needed=[strip_unsafe_markup(x) for x in structured.observations_needed if strip_unsafe_markup(x)],
                recommendations=[strip_unsafe_markup(x) for x in structured.recommendations if strip_unsafe_markup(x)],
                prevention=[strip_unsafe_markup(x) for x in structured.prevention if strip_unsafe_markup(x)],
                confidence=structured.confidence,
                expert_consultation_required=structured.expert_consultation_required,
                sources=[strip_unsafe_markup(x) for x in structured.sources if strip_unsafe_markup(x)],
            )
            dosage_text = " ".join([
                *structured.possible_causes,
                *structured.recommendations,
                *structured.prevention,
            ])
            if _contains_unsupported_dosage(dosage_text):
                logger.warning("Discarded provider response containing unsupported chemical dosage.")
                parsed = None
            else:
                structured.sources = _grounded_sources(structured.sources, rag_chunks, crop_profile)
                if cv_diagnosis and cv_diagnosis.get("confidence_level") == "low":
                    structured.confidence = "low"
                elif not rag_chunks:
                    structured.confidence = "low"
                elif cv_diagnosis:
                    structured.confidence = "medium"
                summary = f"{structured.problem}. " + (
                    structured.recommendations[0] if structured.recommendations else ""
                )
                return structured, strip_unsafe_markup(summary), provider_used
        except Exception:
            logger.exception("AI provider returned a response that failed schema validation.")

    wiki_ref = None
    if detected_crop and detected_crop != "General / Multiple Crops":
        wiki_ref = _fetch_live_wikipedia_summary(detected_crop.split("/")[0].strip())

    structured, summary = _grounded_agronomy_synthesis(
        question=question,
        crop=detected_crop,
        language=req_lang,
        rag_chunks=rag_chunks,
        farmer_context=farmer_context,
        cv_diagnosis=cv_diagnosis,
        wiki_ref=wiki_ref,
    )
    return structured, summary, provider_used
