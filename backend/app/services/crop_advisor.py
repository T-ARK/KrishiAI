"""Deterministic agronomic rule + Scikit-learn similarity crop recommendation engine."""

from typing import Optional

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from app.data.crop_dataset import CROP_AGRONOMY_DATASET


IRRIGATION_SCORES = {
    "rainfed": 0.35,
    "low": 0.35,
    "minimal": 0.35,
    "moderate": 0.65,
    "canal": 0.80,
    "borewell": 0.85,
    "drip": 0.90,
    "sprinkler": 0.80,
    "abundant": 1.0,
    "high": 1.0,
}


def _water_demand_value(water_text: str) -> float:
    low = water_text.lower()
    if "very high" in low:
        return 0.95
    if "high" in low:
        return 0.80
    if "moderate" in low:
        return 0.55
    return 0.30


def _range_fit(value: Optional[float], low: float, high: float, margin: float) -> float:
    if value is None:
        return 0.72
    if low <= value <= high:
        return 1.0
    dist = (low - value) if value < low else (value - high)
    return max(0.0, 1.0 - (dist / margin))


def _format_explanation(
    language: str,
    crop_name: str,
    district: str,
    state: str,
    farm_size_acres: float,
    soil_type: str,
    season: str,
    soil_ph: Optional[float],
    ph_min: float,
    ph_max: float,
    soil_score: float,
    season_score: float,
    state_bonus: float,
    water_score: float,
    ph_score: float,
    notes: str,
) -> str:
    lang = language if language in ("en", "hi", "ml") else "en"
    if lang == "hi":
        reasons = []
        if soil_score >= 0.85:
            reasons.append(f"{soil_type} मिट्टी के अनुकूल")
        if season_score >= 0.95:
            reasons.append(f"{season} ऋतु के लिए उपयुक्त")
        if state_bonus > 0:
            reasons.append(f"{state} के कृषि-जलवायु क्षेत्र के अनुरूप")
        if water_score >= 0.75:
            reasons.append("सिंचाई व वर्षा उपलब्धता के अनुकूल")
        if ph_score >= 0.85 and soil_ph is not None:
            reasons.append(f"मिट्टी का pH ({soil_ph}) आदर्श सीमा ({ph_min}–{ph_max}) में")
        joined = ", ".join(reasons) if reasons else "आपके खेत की स्थितियों में मध्यम अनुकूलता"
        return f"{district}, {state} ({farm_size_acres} एकड़) के लिए {crop_name} अनुशंसित: {joined}।"

    if lang == "ml":
        reasons = []
        if soil_score >= 0.85:
            reasons.append(f"{soil_type} മണ്ണിന് അനുയോജ്യം")
        if season_score >= 0.95:
            reasons.append(f"{season} സീസണിന് യോജിച്ചത്")
        if state_bonus > 0:
            reasons.append(f"{state} കാലാവസ്ഥാ മേഖലയ്ക്ക് അനുയോജ്യം")
        if water_score >= 0.75:
            reasons.append("ലഭ്യമായ ജലസേചനത്തിനും മഴയ്ക്കും അനുയോജ്യം")
        if ph_score >= 0.85 and soil_ph is not None:
            reasons.append(f"മണ്ണിന്റെ pH ({soil_ph}) അനുയോജ്യ പരിധിയിൽ ({ph_min}–{ph_max})")
        joined = ", ".join(reasons) if reasons else "നൽകിയ വിവരങ്ങൾക്കനുസരിച്ച് മിതമായ അനുയോജ്യത"
        return f"{district}, {state} ({farm_size_acres} ഏക്കർ) പ്രദേശത്തിന് {crop_name} നിർദ്ദേശിക്കുന്നു: {joined}."

    reasons = []
    if soil_score >= 0.85:
        reasons.append(f"matches {soil_type} soil")
    if season_score >= 0.95:
        reasons.append(f"suited to {season} season")
    if state_bonus > 0:
        reasons.append(f"established agro-climatic belt in {state}")
    if water_score >= 0.75:
        reasons.append("water demand aligns with your irrigation/rainfall profile")
    if ph_score >= 0.85 and soil_ph is not None:
        reasons.append(f"soil pH {soil_ph} fits ideal range ({ph_min}–{ph_max})")

    return (
        f"Recommended for {district}, {state} ({farm_size_acres} acres) because it "
        + (", ".join(reasons) if reasons else "provides moderate adaptability under your inputs")
        + f". {notes}"
    )


def recommend_crops(
    state: str,
    district: str,
    soil_type: str,
    season: str,
    irrigation_availability: str,
    farm_size_acres: float,
    soil_ph: Optional[float] = None,
    temperature_c: Optional[float] = None,
    rainfall_mm: Optional[float] = None,
    language: str = "en",
    top_k: int = 5,
) -> list[dict]:
    """Compute strictly deterministic suitability scores (0–100) without LLM score fabrication."""
    soil_norm = soil_type.strip().lower()
    season_norm = season.strip().lower()
    irr_key = irrigation_availability.strip().lower()
    irr_cap = next((v for k, v in IRRIGATION_SCORES.items() if k in irr_key), 0.65)
    state_norm = state.strip().lower()

    user_temp = temperature_c if temperature_c is not None else 26.0
    user_rain = rainfall_mm if rainfall_mm is not None else 900.0
    user_ph = soil_ph if soil_ph is not None else 6.6
    user_vec = np.array([[user_temp / 45.0, min(user_rain / 3500.0, 1.0), user_ph / 9.0, irr_cap]])

    results = []
    for crop in CROP_AGRONOMY_DATASET:
        crop_soils = [s.lower() for s in crop["soil_types"]]
        if any(soil_norm in cs or cs in soil_norm for cs in crop_soils):
            soil_score = 1.0
        elif "loam" in soil_norm and any("loam" in cs for cs in crop_soils):
            soil_score = 0.85
        else:
            soil_score = 0.35

        crop_seasons = [s.lower() for s in crop["seasons"]]
        if season_norm in ("all", "whole year", "annual", "year-round"):
            season_score = 1.0 if ("perennial" in crop_seasons or len(crop_seasons) >= 2) else 0.85
        elif season_norm in crop_seasons or "perennial" in crop_seasons:
            season_score = 1.0
        elif season_norm == "perennial":
            season_score = 0.65 if len(crop_seasons) >= 3 else 0.15
        else:
            season_score = 0.15

        temp_score = _range_fit(temperature_c, crop["temp_min_c"], crop["temp_max_c"], margin=12.0)

        rain_fit = _range_fit(rainfall_mm, crop["rain_min_mm"], crop["rain_max_mm"], margin=1200.0)
        demand = _water_demand_value(crop["water_requirement"])
        irr_fit = 1.0 if irr_cap >= demand else max(0.25, 1.0 - (demand - irr_cap) * 1.4)
        water_score = (rain_fit * 0.55) + (irr_fit * 0.45)

        ph_score = _range_fit(soil_ph, crop["ph_min"], crop["ph_max"], margin=1.8)

        ideal_states = [s.lower() for s in crop["ideal_states"]]
        state_bonus = 4.0 if any(state_norm == s for s in ideal_states) else 0.0

        crop_mid_temp = (crop["temp_min_c"] + crop["temp_max_c"]) / 2.0
        crop_mid_rain = (crop["rain_min_mm"] + crop["rain_max_mm"]) / 2.0
        crop_mid_ph = (crop["ph_min"] + crop["ph_max"]) / 2.0
        crop_vec = np.array([[crop_mid_temp / 45.0, min(crop_mid_rain / 3500.0, 1.0), crop_mid_ph / 9.0, demand]])
        sim_score = float(cosine_similarity(user_vec, crop_vec)[0][0])

        weighted = (
            soil_score * 25.0
            + season_score * 25.0
            + temp_score * 18.0
            + water_score * 18.0
            + ph_score * 10.0
            + state_bonus
        )
        final_score = round(min(max(weighted * 0.96 + sim_score * 3.0, 10.0), 98.0), 1)

        explanation = _format_explanation(
            language=language,
            crop_name=crop["crop_name"],
            district=district,
            state=state,
            farm_size_acres=farm_size_acres,
            soil_type=soil_type,
            season=season,
            soil_ph=soil_ph,
            ph_min=crop["ph_min"],
            ph_max=crop["ph_max"],
            soil_score=soil_score,
            season_score=season_score,
            state_bonus=state_bonus,
            water_score=water_score,
            ph_score=ph_score,
            notes=crop["notes"],
        )

        results.append(
            {
                "crop_name": crop["crop_name"],
                "suitability_score": final_score,
                "growing_season": ", ".join(crop["seasons"]),
                "water_requirements": crop["water_requirement"],
                "soil_requirements": ", ".join(crop["soil_types"]),
                "ideal_ph_range": f"{crop['ph_min']} – {crop['ph_max']}",
                "ideal_temp_range_c": f"{crop['temp_min_c']}°C – {crop['temp_max_c']}°C",
                "explanation": explanation,
                "score_breakdown": {
                    "soil_match": round(soil_score * 100, 1),
                    "season_match": round(season_score * 100, 1),
                    "temperature_fit": round(temp_score * 100, 1),
                    "water_fit": round(water_score * 100, 1),
                    "ph_fit": round(ph_score * 100, 1),
                },
            }
        )

    results.sort(key=lambda item: item["suitability_score"], reverse=True)
    top_items = results[:top_k]

    from app.services.translation_service import normalize_language_code, translate_list_from_english

    norm_lang = normalize_language_code(language)
    if norm_lang not in ("en", "hi", "ml") and top_items:
        translated = translate_list_from_english([r["explanation"] for r in top_items], norm_lang)
        for item, expl in zip(top_items, translated):
            item["explanation"] = expl
    return top_items
