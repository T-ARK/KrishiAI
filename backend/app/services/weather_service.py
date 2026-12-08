"""Real live weather integration via Open-Meteo (no hardcoded fake weather)."""

from datetime import datetime, timedelta, timezone
import logging
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.data.indian_locations import lookup_district_coords
from app.models.models import FarmingAlert, User, WeatherRecord

logger = logging.getLogger(__name__)

WMO_WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Foggy",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snow",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Severe thunderstorm with hail",
}

ADVISORY_TRANSLATIONS = {
    "rain": {
        "en": "Rain is expected in your area. Consider postponing scheduled irrigation and chemical spraying, and verify field drainage channels.",
        "hi": "आपके क्षेत्र में बारिश की संभावना है। निर्धारित सिंचाई और छिड़काव स्थगित करें तथा खेत की जल निकासी की जांच करें।",
        "ml": "നിങ്ങളുടെ പ്രദേശത്ത് മഴയ്ക്ക് സാധ്യതയുണ്ട്. നിശ്ചയിച്ചിട്ടുള്ള നനയ്ക്കലും മരുന്ന് തളിക്കലും മാറ്റിവയ്ക്കുകയും കൃഷിയിടത്തിലെ നീർവാർച്ച പരിശോധിക്കുകയും ചെയ്യുക.",
    },
    "heat": {
        "en": "High daytime heat detected. Irrigate during early morning or evening and apply organic mulch to reduce root-zone moisture loss.",
        "hi": "दिन में उच्च तापमान दर्ज किया गया है। सुबह या शाम को सिंचाई करें और मिट्टी की नमी बचाने के लिए जैविक मल्चिंग करें।",
        "ml": "പകൽ താപനില ഉയർന്ന നിലയിലാണ്. രാവിലെയോ വൈകുന്നേരമോ മാത്രം നനയ്ക്കുകയും ഈർപ്പം നിലനിർത്താൻ പുതയിടുകയും ചെയ്യുക.",
    },
    "humidity": {
        "en": "High relative humidity increases foliar fungal risk (blight/mildew/blast). Inspect lower leaves closely and avoid excess nitrogen top-dressing.",
        "hi": "उच्च आर्द्रता से पत्तियों में फफूंद रोग (झुलसा/ब्लास्ट) का जोखिम बढ़ता है। निचली पत्तियों की जांच करें और अतिरिक्त यूरिया न डालें।",
        "ml": "ഉയർന്ന ആർദ്രത ഇലകളിൽ ഫംഗസ് രോഗസാധ്യത വർദ്ധിപ്പിക്കുന്നു. താഴെയുള്ള ഇലകൾ പരിശോധിക്കുകയും അമിത നൈട്രജൻ വളം ഒഴിവാക്കുകയും ചെയ്യുക.",
    },
    "wind": {
        "en": "Elevated wind speeds observed. Avoid foliar spraying to prevent drift and inspect tall crops (e.g., banana/maize) for staking support.",
        "hi": "तेज हवा की गति दर्ज की गई है। छिड़काव से बचें और केले/मक्के जैसी ऊंची फसलों के सहारे (staking) की जांच करें।",
        "ml": "ശക്തമായ കാറ്റ് രേഖപ്പെടുത്തിയിട്ടുണ്ട്. മരുന്ന് തളിക്കുന്നത് ഒഴിവാക്കുകയും വാഴ പോലുള്ള വിളകൾക്ക് താങ്ങ് ഉറപ്പാക്കുകയും ചെയ്യുക.",
    },
    "favorable": {
        "en": "Weather conditions are generally favorable for routine field monitoring, weeding, and soil moisture inspection.",
        "hi": "नियमित खेत निरीक्षण, निराई-गुड़ाई और मिट्टी की नमी जांच के लिए मौसम सामान्यतः अनुकूल है।",
        "ml": "കൃഷിയിട പരിശോധന, കളപറിക്കൽ, മണ്ണിലെ ഈർപ്പം പരിശോധിക്കൽ എന്നിവയ്ക്ക് കാലാവസ്ഥ പൊതുവേ അനുകൂലമാണ്.",
    },
}


def generate_weather_advisories(
    temp_c: float,
    humidity_pct: float,
    rain_prob_pct: float,
    precip_mm: float,
    wind_kmh: float,
    forecast_days: list[dict],
    language: str = "en",
) -> list[str]:
    """Generate actionable, grounded farming advisories from live forecast values in all 10 languages."""
    from app.services.translation_service import normalize_language_code, translate_list_from_english

    lang = normalize_language_code(language)
    dict_lang = lang if lang in ("en", "hi", "ml") else "en"
    notes: list[str] = []
    upcoming_rain_probs = [d.get("rain_probability_pct", 0.0) for d in forecast_days[:2]]
    upcoming_precip = sum(d.get("precipitation_mm", 0.0) for d in forecast_days[:2])

    if rain_prob_pct >= 60 or precip_mm >= 10 or any(p >= 65 for p in upcoming_rain_probs) or upcoming_precip >= 20:
        notes.append(ADVISORY_TRANSLATIONS["rain"][dict_lang])
    if temp_c >= 36:
        notes.append(ADVISORY_TRANSLATIONS["heat"][dict_lang])
    if humidity_pct >= 80:
        notes.append(ADVISORY_TRANSLATIONS["humidity"][dict_lang])
    if wind_kmh >= 25:
        notes.append(ADVISORY_TRANSLATIONS["wind"][dict_lang])
    if not notes:
        notes.append(ADVISORY_TRANSLATIONS["favorable"][dict_lang])
    return translate_list_from_english(notes, lang) if lang not in ("en", "hi", "ml") else notes


async def _resolve_coordinates(state: str, district: str) -> tuple[float, float] | None:
    """Resolve coordinates via live Open-Meteo Geocoding API, falling back to verified Indian gazetteer."""
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": district, "count": 5, "language": "en", "format": "json"},
            )
            resp.raise_for_status()
            results = resp.json().get("results") or []
            for item in results:
                if item.get("country_code") == "IN":
                    admin1 = (item.get("admin1") or "").strip().lower()
                    if admin1 and (state.lower() in admin1 or admin1 in state.lower()):
                        return float(item["latitude"]), float(item["longitude"])
    except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
        logger.warning("District geocoding failed (%s).", type(exc).__name__)
    return lookup_district_coords(state, district)


async def fetch_live_weather(
    db: Session,
    user: User,
    state: Optional[str] = None,
    district: Optional[str] = None,
    language: Optional[str] = None,
) -> dict:
    """Fetch real live weather from Open-Meteo or OpenWeatherMap; never invent fallback readings."""
    target_state = (state or user.state or "").strip()
    target_district = (district or user.district or "").strip()
    lang = language or user.preferred_language or "en"
    settings = get_settings()
    provider_name = (
        "OpenWeatherMap Weather API"
        if settings.WEATHER_PROVIDER == "openweathermap" and settings.OPENWEATHER_API_KEY
        else "Open-Meteo Weather API"
    )

    coords = await _resolve_coordinates(target_state, target_district)
    if not coords:
        return {
            "available": False,
            "state": target_state,
            "district": target_district,
            "source": provider_name,
            "advisory_notes": [],
            "forecast": [],
            "error_message": f"Unable to resolve coordinates for {target_district}, {target_state}.",
        }

    lat, lon = coords
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            soil_temp_c: Optional[float] = None
            soil_moisture: Optional[float] = None
            et0_mm: Optional[float] = None

            if settings.WEATHER_PROVIDER == "openweathermap" and settings.OPENWEATHER_API_KEY:
                cur_res = await client.get(
                    "https://api.openweathermap.org/data/2.5/weather",
                    params={"lat": lat, "lon": lon, "appid": settings.OPENWEATHER_API_KEY, "units": "metric"},
                )
                fc_res = await client.get(
                    "https://api.openweathermap.org/data/2.5/forecast",
                    params={"lat": lat, "lon": lon, "appid": settings.OPENWEATHER_API_KEY, "units": "metric"},
                )
                cur_res.raise_for_status()
                fc_res.raise_for_status()
                cur_data = cur_res.json()
                fc_data = fc_res.json()
                temp_c = float(cur_data["main"]["temp"])
                humidity_pct = float(cur_data["main"]["humidity"])
                wind_kmh = round(float(cur_data["wind"]["speed"]) * 3.6, 1)
                condition = str(cur_data["weather"][0]["description"]).title()
                precip_mm = float(cur_data.get("rain", {}).get("1h", 0.0))
                rain_prob_pct = float(fc_data["list"][0].get("pop", 0.0) * 100) if fc_data.get("list") else 0.0

                days_map: dict[str, list[dict]] = {}
                for slot in fc_data.get("list", []):
                    d_str = slot["dt_txt"].split(" ")[0]
                    days_map.setdefault(d_str, []).append(slot)
                forecast = []
                for d_str in sorted(days_map.keys())[:5]:
                    slots = days_map[d_str]
                    forecast.append(
                        {
                            "date": d_str,
                            "temp_min_c": round(min(s["main"]["temp_min"] for s in slots), 1),
                            "temp_max_c": round(max(s["main"]["temp_max"] for s in slots), 1),
                            "rain_probability_pct": round(max(s.get("pop", 0.0) * 100 for s in slots), 0),
                            "precipitation_mm": round(sum(s.get("rain", {}).get("3h", 0.0) for s in slots), 1),
                            "wind_speed_max_kmh": round(max(s["wind"]["speed"] * 3.6 for s in slots), 1),
                            "condition": str(slots[len(slots) // 2]["weather"][0]["description"]).title(),
                        }
                    )
                source_name = "OpenWeatherMap Live API"
            else:
                resp = await client.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params={
                        "latitude": lat,
                        "longitude": lon,
                        "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m",
                        "hourly": "soil_temperature_0cm,soil_moisture_0_to_1cm",
                        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,wind_speed_10m_max,et0_fao_evapotranspiration",
                        "timezone": "Asia/Kolkata",
                        "forecast_days": 5,
                    },
                )
                resp.raise_for_status()
                payload = resp.json()
                cur = payload["current"]
                daily = payload["daily"]
                hourly = payload.get("hourly") or {}

                temp_c = float(cur["temperature_2m"])
                humidity_pct = float(cur["relative_humidity_2m"])
                precip_mm = float(cur.get("precipitation", 0.0))
                wind_kmh = float(cur["wind_speed_10m"])
                wmo_code = int(cur.get("weather_code", 0))
                condition = WMO_WEATHER_CODES.get(wmo_code, "Variable conditions")

                soil_temps = [v for v in (hourly.get("soil_temperature_0cm") or []) if v is not None]
                soil_moists = [v for v in (hourly.get("soil_moisture_0_to_1cm") or []) if v is not None]
                et0_vals = daily.get("et0_fao_evapotranspiration") or []
                if soil_temps:
                    soil_temp_c = round(float(soil_temps[0]), 1)
                if soil_moists:
                    soil_moisture = round(float(soil_moists[0]), 3)
                if et0_vals and et0_vals[0] is not None:
                    et0_mm = round(float(et0_vals[0]), 2)

                probs = daily.get("precipitation_probability_max") or [0]
                rain_prob_pct = float(probs[0] if probs and probs[0] is not None else 0.0)

                forecast = []
                dates = daily.get("time", [])
                for i in range(min(5, len(dates))):
                    code_i = int((daily.get("weather_code") or [0])[i] or 0)
                    prob_i = (daily.get("precipitation_probability_max") or [0])[i]
                    forecast.append(
                        {
                            "date": dates[i],
                            "temp_min_c": round(float(daily["temperature_2m_min"][i]), 1),
                            "temp_max_c": round(float(daily["temperature_2m_max"][i]), 1),
                            "rain_probability_pct": round(float(prob_i if prob_i is not None else 0.0), 0),
                            "precipitation_mm": round(float((daily.get("precipitation_sum") or [0])[i] or 0.0), 1),
                            "wind_speed_max_kmh": round(float((daily.get("wind_speed_10m_max") or [0])[i] or 0.0), 1),
                            "condition": WMO_WEATHER_CODES.get(code_i, "Clear"),
                        }
                    )
                source_name = "Open-Meteo Live Weather & Soil API"

        advisories = generate_weather_advisories(
            temp_c=temp_c,
            humidity_pct=humidity_pct,
            rain_prob_pct=rain_prob_pct,
            precip_mm=precip_mm,
            wind_kmh=wind_kmh,
            forecast_days=forecast,
            language=lang,
        )
        fetched_at = datetime.now(timezone.utc)

        from app.services.supabase_rest import is_supabase_user, sb_insert, sb_select, sb_user_context

        candidate_alerts = _build_weather_alert_specs(
            district=target_district,
            temp_c=temp_c,
            rain_prob_pct=rain_prob_pct,
            forecast=forecast,
            wind_kmh=wind_kmh,
            source_name=source_name,
            now=fetched_at,
        )

        if is_supabase_user(user):
            token, auth_uid, sb_uid = sb_user_context(user)
            sb_insert(
                "weather_records",
                token,
                {
                    "user_id": sb_uid,
                    "auth_user_id": auth_uid,
                    "state": target_state,
                    "district": target_district,
                    "latitude": lat,
                    "longitude": lon,
                    "temperature_c": temp_c,
                    "humidity_pct": humidity_pct,
                    "rain_probability_pct": rain_prob_pct,
                    "precipitation_mm": precip_mm,
                    "wind_speed_kmh": wind_kmh,
                    "condition": condition,
                    "forecast_json": forecast,
                    "advisory_notes": advisories,
                    "source": source_name,
                    "fetched_at": fetched_at,
                },
            )
            if candidate_alerts:
                cutoff_iso = (fetched_at - timedelta(hours=12)).isoformat()
                recent = sb_select(
                    "farming_alerts",
                    token,
                    {"auth_user_id": f"eq.{auth_uid}", "created_at": f"gte.{cutoff_iso}", "select": "title"},
                )
                existing_titles = {r["title"] for r in recent if r.get("title")}
                for spec in candidate_alerts:
                    if spec["title"] not in existing_titles:
                        sb_insert(
                            "farming_alerts",
                            token,
                            {"user_id": sb_uid, "auth_user_id": auth_uid, **spec},
                        )
        else:
            record = WeatherRecord(
                user_id=user.id,
                state=target_state,
                district=target_district,
                latitude=lat,
                longitude=lon,
                temperature_c=temp_c,
                humidity_pct=humidity_pct,
                rain_probability_pct=rain_prob_pct,
                precipitation_mm=precip_mm,
                wind_speed_kmh=wind_kmh,
                condition=condition,
                forecast_json=forecast,
                advisory_notes=advisories,
                source=source_name,
                fetched_at=fetched_at,
            )
            db.add(record)
            recent_cutoff = fetched_at - timedelta(hours=12)
            existing_titles = {
                a.title
                for a in db.query(FarmingAlert)
                .filter(FarmingAlert.user_id == user.id, FarmingAlert.created_at >= recent_cutoff)
                .all()
            }
            for spec in candidate_alerts:
                if spec["title"] not in existing_titles:
                    db.add(FarmingAlert(user_id=user.id, **spec))
            db.commit()

        return {
            "available": True,
            "state": target_state,
            "district": target_district,
            "latitude": lat,
            "longitude": lon,
            "temperature_c": round(temp_c, 1),
            "humidity_pct": round(humidity_pct, 0),
            "rain_probability_pct": round(rain_prob_pct, 0),
            "precipitation_mm": round(precip_mm, 1),
            "wind_speed_kmh": round(wind_kmh, 1),
            "soil_temperature_c": soil_temp_c,
            "soil_moisture_m3_m3": soil_moisture,
            "evapotranspiration_mm": et0_mm,
            "condition": condition,
            "advisory_notes": advisories,
            "forecast": forecast,
            "source": source_name,
            "fetched_at": fetched_at,
            "error_message": None,
        }
    except httpx.HTTPStatusError as exc:
        logger.error("Weather provider returned HTTP %s.", exc.response.status_code)
        error_message = f"Weather provider returned HTTP {exc.response.status_code}. Please retry later."
    except httpx.TimeoutException:
        logger.error("Weather provider request timed out.")
        error_message = "Weather provider timed out. Please retry in a moment."
    except httpx.RequestError as exc:
        logger.error("Weather provider request failed (%s).", type(exc).__name__)
        error_message = "Could not connect to the weather provider. Please retry in a moment."
    except (KeyError, TypeError, ValueError) as exc:
        logger.error("Weather provider returned invalid data (%s).", type(exc).__name__)
        error_message = "Weather provider returned invalid data. No synthetic weather was generated."
    except Exception:
        logger.exception("Unexpected error while fetching and saving weather data.")
        raise
    return {
        "available": False,
        "state": target_state,
        "district": target_district,
        "latitude": lat,
        "longitude": lon,
        "source": provider_name,
        "advisory_notes": [],
        "forecast": [],
        "error_message": error_message,
    }


def _build_weather_alert_specs(
    district: str,
    temp_c: float,
    rain_prob_pct: float,
    forecast: list[dict],
    wind_kmh: float,
    source_name: str,
    now: datetime,
) -> list[dict]:
    """Build alert payloads ONLY when live API readings cross concrete thresholds."""
    max_48h_precip = sum(d.get("precipitation_mm", 0.0) for d in forecast[:2])
    max_48h_prob = max((d.get("rain_probability_pct", 0.0) for d in forecast[:2]), default=rain_prob_pct)

    specs: list[dict] = []
    if max_48h_precip >= 20 or max_48h_prob >= 75:
        specs.append(
            {
                "alert_type": "weather",
                "severity": "high" if max_48h_precip >= 40 else "warning",
                "title": f"Heavy Rainfall Alert — {district}",
                "message": (
                    f"Live forecast indicates up to {round(max_48h_prob)}% rain probability "
                    f"({round(max_48h_precip, 1)} mm projected over 48h). Postpone irrigation and check field drainage."
                ),
                "source": source_name,
                "verified": True,
                "expires_at": now + timedelta(days=2),
            }
        )
    if temp_c >= 40.0 or any(d.get("temp_max_c", 0.0) >= 40.0 for d in forecast[:2]):
        specs.append(
            {
                "alert_type": "weather",
                "severity": "high",
                "title": f"Extreme Heat Advisory — {district}",
                "message": "Forecast temperatures reach >= 40°C. Schedule irrigation during cool morning/evening hours and protect young seedlings.",
                "source": source_name,
                "verified": True,
                "expires_at": now + timedelta(days=2),
            }
        )
    if wind_kmh >= 35.0:
        specs.append(
            {
                "alert_type": "weather",
                "severity": "warning",
                "title": f"High Wind Warning — {district}",
                "message": f"Wind speed reached {round(wind_kmh, 1)} km/h. Avoid foliar sprays and inspect tall crops.",
                "source": source_name,
                "verified": True,
                "expires_at": now + timedelta(days=1),
            }
        )
    return specs
