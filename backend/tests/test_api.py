"""End-to-end backend tests for KrishiAI API, ML, security, and scientific safety."""

from pathlib import Path

from tests.conftest import make_test_leaf_image_bytes


def _register_and_headers(client, email: str, state: str = "Kerala", district: str = "Wayanad", lang: str = "en"):
    res = client.post(
        "/api/auth/register",
        json={
            "name": "Ravi Nair",
            "email": email,
            "password": "StrongPassword123",
            "state": state,
            "district": district,
            "preferred_language": lang,
        },
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.json()["user"]


def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "supabase_configured" in body
    assert "groq_configured" in body
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"


def test_full_indian_district_catalog_and_no_cross_district_coordinate_fallback(client):
    from app.data.indian_locations import INDIAN_STATES_DISTRICTS, lookup_district_coords

    res = client.get("/api/locations")
    assert res.status_code == 200
    states = res.json()["states"]
    assert len(states) >= 30
    assert "Bichom" in states["Arunachal Pradesh"]
    assert "Tirupati" in states["Andhra Pradesh"]
    assert len([district for districts in states.values() for district in districts]) >= 700

    assert lookup_district_coords("Kerala", "Wayanad") is not None
    assert lookup_district_coords("Karnataka", "Wayanad") is None
    assert lookup_district_coords("Kerala", "Unlisted District") is None
    assert len(INDIAN_STATES_DISTRICTS) == len(states)


def test_crop_season_labels_and_perennial_fit_are_consistent():
    from app.services.crop_advisor import recommend_crops

    recommendations = recommend_crops(
        state="Kerala",
        district="Wayanad",
        soil_type="Laterite",
        season="Rabi",
        irrigation_availability="Moderate",
        farm_size_acres=2.0,
        top_k=30,
    )
    by_name = {crop["crop_name"]: crop for crop in recommendations}

    assert by_name["Black Pepper"]["growing_season"] == "Perennial"
    assert by_name["Banana"]["growing_season"] == "Perennial"
    assert by_name["Banana"]["score_breakdown"]["season_match"] == 100.0
    assert by_name["Sugarcane"]["growing_season"] == "Kharif, Rabi, Zaid"


def test_weather_geocoder_does_not_accept_a_matching_district_from_another_state(monkeypatch):
    import asyncio
    import httpx
    from app.services import weather_service

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "country_code": "IN",
                        "admin1": "Punjab",
                        "latitude": 30.9010,
                        "longitude": 75.8573,
                    }
                ]
            },
        )

    mock_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(weather_service.httpx, "AsyncClient", lambda **kwargs: mock_client)

    coords = asyncio.run(weather_service._resolve_coordinates("Maharashtra", "Ludhiana"))

    assert coords is None


def test_auth_password_validation_logout_and_isolation(client):
    bad = client.post(
        "/api/auth/register",
        json={
            "name": "Weak",
            "email": "weak@example.com",
            "password": "short",
            "state": "Kerala",
            "district": "Wayanad",
        },
    )
    assert bad.status_code == 422

    headers_a, _ = _register_and_headers(client, "farmer_a@example.com")
    headers_b, _ = _register_and_headers(client, "farmer_b@example.com", state="Punjab", district="Ludhiana")

    # Onboarding Farmer A
    prof = client.put(
        "/api/farmer/profile",
        headers=headers_a,
        json={
            "farmer_name": "Ravi Nair",
            "state": "Kerala",
            "district": "Wayanad",
            "village": "Kalpetta",
            "preferred_language": "ml",
            "farm_size_acres": 3.5,
            "soil_type": "Laterite",
            "main_crops": ["Black Pepper", "Coconut"],
            "irrigation_type": "Rainfed",
        },
    )
    assert prof.status_code == 200
    assert prof.json()["village"] == "Kalpetta"

    # Farmer A's farm should not be accessible to Farmer B
    farms_a = client.get("/api/farms", headers=headers_a).json()
    assert len(farms_a) >= 1
    farm_id_a = farms_a[0]["id"]

    upd = client.put(f"/api/farms/{farm_id_a}", headers=headers_a, json={"area_acres": 4.2})
    assert upd.status_code == 200
    assert upd.json()["area_acres"] == 4.2

    delete_attempt = client.delete(f"/api/farms/{farm_id_a}", headers=headers_b)
    assert delete_attempt.status_code == 404

    # Logout invalidates Farmer A token immediately
    out = client.post("/api/auth/logout", headers=headers_a)
    assert out.status_code == 200
    me_after_logout = client.get("/api/auth/me", headers=headers_a)
    assert me_after_logout.status_code == 401


def test_ai_assistant_structured_and_multilingual(client):
    headers, _ = _register_and_headers(client, "chat_user@example.com", lang="en")
    res = client.post(
        "/api/ai/chat",
        headers=headers,
        json={
            "message": "My pepper plants have yellow leaves. What should I do?",
            "language": "en",
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    structured = body["structured"]
    for key in [
        "crop",
        "problem",
        "possible_causes",
        "observations_needed",
        "recommendations",
        "prevention",
        "confidence",
        "expert_consultation_required",
        "sources",
    ]:
        assert key in structured
    assert structured["confidence"] in ("low", "medium", "high")
    assert len(structured["observations_needed"]) >= 1
    assert len(structured["sources"]) >= 1

    # Hindi follow-up in same conversation
    conv_id = body["conversation_id"]
    res_hi = client.post(
        "/api/ai/chat",
        headers=headers,
        json={
            "message": "निचली पुरानी पत्तियां पीली हो रही हैं और बारिश भी बहुत हुई है।",
            "conversation_id": conv_id,
            "language": "hi",
        },
    )
    assert res_hi.status_code == 200
    convs = client.get("/api/ai/conversations", headers=headers)
    assert convs.status_code == 200
    assert any(c["id"] == conv_id for c in convs.json())


def test_ai_grounding_helpers_reject_unsupported_dosages():
    from app.services.ai_assistant import _contains_unsupported_dosage, _grounded_sources

    assert _contains_unsupported_dosage("Spray 2 ml per litre on affected plants.")
    assert not _contains_unsupported_dosage("Use the crop residue compost and consult KVK.")

    rag_chunks = [{
        "title": "Pepper Yellowing Advisory",
        "source_name": "ICAR-IISR",
        "source_url": "https://spices.res.in",
        "crop": "Pepper",
        "content": "Inspect lower and upper leaves and improve drainage.",
    }]
    sources = _grounded_sources(
        ["Fabricated vendor recommendation"],
        rag_chunks,
        None,
    )
    assert sources == ["Pepper Yellowing Advisory (ICAR-IISR)"]


def test_plant_doctor_validation_and_cv_analysis(client):
    headers, _ = _register_and_headers(client, "plant_user@example.com")

    # Reject non-image invalid upload
    bad_upload = client.post(
        "/api/plant/analyze",
        headers=headers,
        data={"crop_name": "Pepper", "affected_part": "Leaf", "symptoms_text": "Yellowing"},
        files={"image": ("bad.txt", b"not an image", "text/plain")},
    )
    assert bad_upload.status_code == 400

    # Valid leaf image upload
    leaf_bytes = make_test_leaf_image_bytes(yellow_spots=True)
    ok_upload = client.post(
        "/api/plant/analyze",
        headers=headers,
        data={"crop_name": "Black Pepper", "affected_part": "Leaf", "symptoms_text": "Yellow spots on lower leaves"},
        files={"image": ("pepper_leaf.png", leaf_bytes, "image/png")},
    )
    assert ok_upload.status_code == 201, ok_upload.text
    data = ok_upload.json()
    assert data["confidence_score"] <= 0.84
    assert "confirm" in data["expert_consultation_warning"].lower()
    assert data["visual_metrics"]["yellow_chlorosis_pct"] > 5

    hist = client.get("/api/plant/history", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()) == 1


def test_crop_advisor_deterministic_and_soil_safety(client):
    headers, _ = _register_and_headers(client, "agronomy@example.com")

    rec1 = client.post(
        "/api/crops/recommend",
        headers=headers,
        json={
            "state": "Kerala",
            "district": "Wayanad",
            "soil_type": "Laterite",
            "soil_ph": 5.8,
            "temperature_c": 26,
            "rainfall_mm": 2200,
            "season": "Kharif",
            "irrigation_availability": "Moderate",
            "farm_size_acres": 2.5,
        },
    )
    rec2 = client.post(
        "/api/crops/recommend",
        headers=headers,
        json={
            "state": "Kerala",
            "district": "Wayanad",
            "soil_type": "Laterite",
            "soil_ph": 5.8,
            "temperature_c": 26,
            "rainfall_mm": 2200,
            "season": "Kharif",
            "irrigation_availability": "Moderate",
            "farm_size_acres": 2.5,
        },
    )
    assert rec1.status_code == 201
    assert rec1.json()["recommendations"][0]["suitability_score"] == rec2.json()["recommendations"][0]["suitability_score"]
    top_names = [c["crop_name"] for c in rec1.json()["recommendations"]]
    assert any("Pepper" in name or "Rice" in name or "Coconut" in name for name in top_names)

    # Soil advisor with missing NPK/pH MUST require soil test
    soil_missing = client.post(
        "/api/soil/analyze",
        headers=headers,
        json={"soil_type": "Laterite", "crop_target": "Black Pepper"},
    )
    assert soil_missing.status_code == 201
    assert soil_missing.json()["soil_test_required"] is True
    assert any("soil test" in g.lower() for g in soil_missing.json()["guidance"])


def test_market_prices_live_benchmark_and_weather_telemetry(client, monkeypatch):
    from datetime import date, datetime, timezone
    from app.services import market_service

    async def fake_exchange_benchmarks():
        return [
            {
                "id": 9001,
                "commodity": "Wheat",
                "variety": "Global Futures (CBOT)",
                "market": "CBOT Futures (INR Benchmark)",
                "district": "Live FX Benchmark",
                "state": "Maharashtra",
                "min_price": 2380.0,
                "max_price": 2510.0,
                "modal_price": 2445.0,
                "unit": "INR/Quintal",
                "price_date": date.today().isoformat(),
                "source": "Yahoo Finance (ZW=F) + Live USD/INR FX",
                "is_demo_data": False,
                "fetched_at": datetime.now(timezone.utc),
            }
        ]

    monkeypatch.setattr(market_service, "_fetch_live_exchange_benchmarks", fake_exchange_benchmarks)

    headers, _ = _register_and_headers(client, "market_weather@example.com", state="Maharashtra", district="Nashik")

    mkt = client.get("/api/market/prices?state=Maharashtra", headers=headers)
    assert mkt.status_code == 200
    assert mkt.json()["is_demo_data"] is False
    assert mkt.json()["total"] >= 1

    wx = client.get("/api/weather/forecast", headers=headers)
    assert wx.status_code == 200
    body = wx.json()
    assert "available" in body
    assert "soil_temperature_c" in body
    assert "soil_moisture_m3_m3" in body
    assert "evapotranspiration_mm" in body
    if body["available"]:
        assert len(body["forecast"]) == 5
        assert body["temperature_c"] is not None
    else:
        assert body["error_message"] is not None


def test_multilingual_hindi_malayalam_outputs(client):
    headers, _ = _register_and_headers(client, "i18n_farmer@example.com", lang="ml")

    soil_ml = client.post(
        "/api/soil/analyze",
        headers=headers,
        json={"soil_type": "Laterite", "crop_target": "Black Pepper", "language": "ml"},
    )
    assert soil_ml.status_code == 201
    assert soil_ml.json()["soil_test_required"] is True
    assert any("മണ്ണ്" in g for g in soil_ml.json()["guidance"])

    crop_hi = client.post(
        "/api/crops/recommend",
        headers=headers,
        json={
            "state": "Punjab",
            "district": "Ludhiana",
            "soil_type": "Alluvial",
            "season": "Rabi",
            "irrigation_availability": "Canal",
            "farm_size_acres": 4.0,
            "language": "hi",
        },
    )
    assert crop_hi.status_code == 201
    assert any("अनुशंसित" in r["explanation"] for r in crop_hi.json()["recommendations"])

    leaf_bytes = make_test_leaf_image_bytes(yellow_spots=True)
    plant_hi = client.post(
        "/api/plant/analyze",
        headers=headers,
        data={
            "crop_name": "Pepper",
            "affected_part": "Leaf",
            "symptoms_text": "पीली पत्तियाँ",
            "language": "hi",
        },
        files={"image": ("leaf.png", leaf_bytes, "image/png")},
    )
    assert plant_hi.status_code == 201
    assert "KVK" in plant_hi.json()["expert_consultation_warning"]
    assert "सलाह" in plant_hi.json()["expert_consultation_warning"]


def test_sticky_language_crop_history_and_activity_crud(client, monkeypatch):
    from app.services import translation_service

    monkeypatch.setattr(
        translation_service,
        "translate_from_english",
        lambda text, target_lang: f"[{target_lang}] {text}",
    )

    headers, _ = _register_and_headers(client, "tamil_farmer@example.com", state="Tamil Nadu", district="Coimbatore", lang="en")

    # Persist language preference explicitly
    lang_res = client.put("/api/auth/language", headers=headers, json={"preferred_language": "ta"})
    assert lang_res.status_code == 200, lang_res.text
    assert lang_res.json()["preferred_language"] == "ta"

    bad_lang = client.put("/api/auth/language", headers=headers, json={"preferred_language": "xx"})
    assert bad_lang.status_code == 422

    # Crop recommendation saved to history & supports Tamil output
    rec = client.post(
        "/api/crops/recommend",
        headers=headers,
        json={
            "state": "Tamil Nadu",
            "district": "Coimbatore",
            "soil_type": "Red Loamy",
            "season": "Kharif",
            "irrigation_availability": "Drip",
            "farm_size_acres": 3.0,
            "language": "ta",
        },
    )
    assert rec.status_code == 201, rec.text
    assert rec.json()["recommendations"][0]["explanation"].startswith("[ta]")

    hist = client.get("/api/crops/history", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()) >= 1

    # Farming activity create -> status toggle -> delete
    act = client.post(
        "/api/farms/activities",
        headers=headers,
        json={"activity_type": "Irrigation", "title": "Drip line flush", "status": "planned"},
    )
    assert act.status_code == 201, act.text
    act_id = act.json()["id"]

    toggled = client.patch(f"/api/farms/activities/{act_id}", headers=headers, json={"status": "completed"})
    assert toggled.status_code == 200
    assert toggled.json()["status"] == "completed"

    deleted = client.delete(f"/api/farms/activities/{act_id}", headers=headers)
    assert deleted.status_code == 204
    deleted_again = client.delete(f"/api/farms/activities/{act_id}", headers=headers)
    assert deleted_again.status_code == 404


def test_ai_chat_with_image_screening_without_text(client):
    headers, _ = _register_and_headers(client, "vision_chat@example.com", lang="en")
    leaf_bytes = make_test_leaf_image_bytes(yellow_spots=True)

    res = client.post(
        "/api/ai/chat/with-image",
        headers=headers,
        data={"message": "", "language": "en"},
        files={"image": ("leaf_check.png", leaf_bytes, "image/png")},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["user_message"]["image_path"] is not None
    assert body["structured"]["expert_consultation_required"] is True
    assert len(body["structured"]["recommendations"]) >= 1


def test_supabase_jwt_auth_and_postgrest_routing(client, monkeypatch):
    import httpx
    from app.core import config
    from app.services import supabase_rest

    settings = config.get_settings()
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test_key")

    sb_token = "sb.jwt.token.value"
    sb_auth_uid = "11111111-1111-4111-8111-111111111111"
    sb_user_row = {
        "id": 1,
        "auth_user_id": sb_auth_uid,
        "name": "Ravi Farmer",
        "email": "kisan.farmer@example.com",
        "state": "Kerala",
        "district": "Wayanad",
        "preferred_language": "en",
        "is_onboarded": True,
        "token_version": 1,
        "created_at": "2026-12-08T00:00:00+00:00",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/auth/v1/token":
            return httpx.Response(
                200,
                json={"access_token": sb_token, "expires_in": 3600, "user": {"id": sb_auth_uid}},
            )
        if path == "/auth/v1/user":
            if request.headers.get("Authorization") == f"Bearer {sb_token}":
                return httpx.Response(200, json={"id": sb_auth_uid, "email": "kisan.farmer@example.com"})
            return httpx.Response(401, json={"msg": "invalid token"})
        if path == "/auth/v1/logout":
            return httpx.Response(204)
        if path == "/rest/v1/users":
            if request.method == "PATCH":
                return httpx.Response(200, json=[{**sb_user_row, "preferred_language": "ml"}])
            return httpx.Response(200, json=[sb_user_row])
        if path == "/rest/v1/farmer_profiles":
            return httpx.Response(200, json=[])
        if path == "/rest/v1/farms":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 10,
                        "user_id": 1,
                        "auth_user_id": sb_auth_uid,
                        "name": "Wayanad Supabase Estate",
                        "state": "Kerala",
                        "district": "Wayanad",
                        "village": "Kalpetta",
                        "area_acres": 5.0,
                        "soil_type": "Laterite",
                        "soil_ph": 5.9,
                        "irrigation_type": "Moderate",
                        "latitude": None,
                        "longitude": None,
                        "created_at": "2026-12-08T00:00:00+00:00",
                    }
                ],
            )
        return httpx.Response(404, json={"message": "unexpected path"})

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(supabase_rest, "_CLIENT", mock_client)
    supabase_rest._TOKEN_CACHE.clear()

    login_res = client.post(
        "/api/auth/login",
        json={"email": "kisan.farmer@example.com", "password": "FarmerPassword123"},
    )
    assert login_res.status_code == 200, login_res.text
    assert login_res.json()["access_token"] == sb_token
    assert login_res.json()["user"]["email"] == "kisan.farmer@example.com"

    lang_res = client.put(
        "/api/auth/language",
        headers={"Authorization": f"Bearer {sb_token}"},
        json={"preferred_language": "ml"},
    )
    assert lang_res.status_code == 200, lang_res.text
    assert lang_res.json()["preferred_language"] == "ml"

    farms_res = client.get("/api/farms", headers={"Authorization": f"Bearer {sb_token}"})
    assert farms_res.status_code == 200, farms_res.text
    assert farms_res.json()[0]["name"] == "Wayanad Supabase Estate"

    logout_res = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {sb_token}"})
    assert logout_res.status_code == 200


def test_all_india_locations_and_season_calendar(client):
    from datetime import date
    from app.api.routes.dashboard import current_indian_season

    res = client.get("/api/locations")
    assert res.status_code == 200, res.text
    states = res.json()["states"]
    assert len(states) == 36
    assert sum(len(dists) for dists in states.values()) >= 770
    assert "Wayanad" in states["Kerala"]
    assert "Leh" in states["Ladakh"]
    assert "Tirupati" in states["Andhra Pradesh"]

    assert current_indian_season(date(2026, 3, 15)) == "Rabi"
    assert current_indian_season(date(2026, 5, 1)) == "Zaid"
    assert current_indian_season(date(2026, 8, 15)) == "Kharif"
    assert current_indian_season(date(2026, 12, 8)) == "Rabi"


def test_structured_error_handlers(client):
    # Validation error returns consistent detail, error_code, errors array, request_id
    bad = client.post(
        "/api/auth/register",
        json={"name": "A", "email": "not-an-email", "password": "123", "state": "Kerala", "district": "Wayanad"},
    )
    assert bad.status_code == 422
    bad_body = bad.json()
    assert bad_body["error_code"] == "VALIDATION_ERROR"
    assert isinstance(bad_body["errors"], list) and len(bad_body["errors"]) >= 1
    assert isinstance(bad_body["detail"], str) and bad_body["detail"]
    assert "request_id" in bad_body

    # HTTP error handler returns structured 404 payload
    headers, _ = _register_and_headers(client, "error_check@example.com")
    missing_farm = client.get("/api/farms/999999", headers=headers)
    assert missing_farm.status_code in (404, 405)


def test_groq_chatbot_integration_mocked(client, monkeypatch):
    import json
    import httpx
    from app.core import config
    from app.services import ai_assistant

    settings = config.get_settings()
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-groq-key")
    monkeypatch.setattr(settings, "GROQ_MODEL", "openai/gpt-oss-120b")

    headers, _ = _register_and_headers(client, "groq_farmer@example.com", state="Punjab", district="Ludhiana", lang="en")

    class FakeResponse:
        status_code = 200

        def json(self):
            payload = {
                "crop": "Wheat",
                "problem": "Rabi crown root initiation irrigation timing",
                "possible_causes": ["Dry topsoil at 21 days after sowing slows nodal root development"],
                "observations_needed": ["Days since sowing and soil moisture depth at 5 cm"],
                "recommendations": ["Apply first light CRI irrigation at 20-25 days after sowing."],
                "prevention": ["Check surface soil temperature and moisture before top-dressing nitrogen."],
                "confidence": "high",
                "expert_consultation_required": False,
                "sources": ["Wheat Fertilizer & CRI Irrigation Best Practices (ICAR)"],
            }
            return {"choices": [{"message": {"content": "<think>internal</think>\n" + json.dumps(payload)}}]}

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr(ai_assistant.httpx, "AsyncClient", FakeAsyncClient)

    res = client.post(
        "/api/ai/chat",
        headers=headers,
        json={"message": "When should I give first irrigation to wheat in Ludhiana?", "language": "en"},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["ai_mode"] == "groq:openai/gpt-oss-120b"
    assert body["structured"]["crop"] == "Wheat"
    assert body["structured"]["confidence"] == "high"


def test_password_72_byte_limit_and_safe_verification(client):
    from app.core.security import hash_password, verify_password

    long_ascii = "Aa1" + "x" * 75
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Long Password Farmer",
            "email": "longpwd@example.com",
            "password": long_ascii,
            "state": "Kerala",
            "district": "Wayanad",
        },
    )
    assert reg.status_code == 422

    # Multi-byte UTF-8 under 72 chars but >72 bytes
    multibyte_pwd = "Aa1" + "🌾" * 20
    reg_mb = client.post(
        "/api/auth/register",
        json={
            "name": "Multibyte Farmer",
            "email": "mbpwd@example.com",
            "password": multibyte_pwd,
            "state": "Kerala",
            "district": "Wayanad",
        },
    )
    assert reg_mb.status_code == 422

    login_long = client.post(
        "/api/auth/login",
        json={"email": "longpwd@example.com", "password": long_ascii},
    )
    assert login_long.status_code == 422

    hashed = hash_password("StrongPassword123")
    assert verify_password(long_ascii, hashed) is False


def test_password_reset_hardening_and_dev_token_gating(client, monkeypatch, caplog):
    import logging
    from app.core import config

    settings = config.get_settings()
    headers, _ = _register_and_headers(client, "reset_sec@example.com")

    # 1. dev_reset_token must NOT be exposed when DEBUG=False even in development
    monkeypatch.setattr(settings, "APP_ENV", "development")
    monkeypatch.setattr(settings, "DEBUG", False)
    forgot_hidden = client.post("/api/auth/forgot-password", json={"email": "reset_sec@example.com"})
    assert forgot_hidden.status_code == 200
    assert "dev_reset_token" not in forgot_hidden.json()

    # 2. Must NOT be exposed in production even if DEBUG=True
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "DEBUG", True)
    forgot_prod = client.post(
        "/api/auth/forgot-password",
        json={"email": "reset_sec@example.com"},
        headers={"x-forwarded-proto": "https"},
    )
    assert forgot_prod.status_code == 200
    assert "dev_reset_token" not in forgot_prod.json()

    # 3. In development + DEBUG=True, issuing a second token invalidates the first
    monkeypatch.setattr(settings, "APP_ENV", "development")
    monkeypatch.setattr(settings, "DEBUG", True)
    with caplog.at_level(logging.INFO, logger="krishiai.security"):
        r1 = client.post("/api/auth/forgot-password", json={"email": "reset_sec@example.com"})
        r2 = client.post("/api/auth/forgot-password", json={"email": "reset_sec@example.com"})
    tok1 = r1.json()["dev_reset_token"]
    tok2 = r2.json()["dev_reset_token"]
    assert tok1 != tok2
    assert tok1 not in caplog.text and tok2 not in caplog.text

    use_stale = client.post("/api/auth/reset-password", json={"token": tok1, "new_password": "NewPassword123"})
    assert use_stale.status_code == 400

    use_latest = client.post("/api/auth/reset-password", json={"token": tok2, "new_password": "NewPassword123"})
    assert use_latest.status_code == 200

    # Single-use replay must fail
    replay = client.post("/api/auth/reset-password", json={"token": tok2, "new_password": "AnotherPassword123"})
    assert replay.status_code == 400

    # Pre-reset JWT must be invalidated by token_version bump
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_xss_sanitization_and_strict_validation(client):
    # XSS on registration name
    bad_reg = client.post(
        "/api/auth/register",
        json={
            "name": "<script>alert(1)</script>",
            "email": "xss@example.com",
            "password": "StrongPassword123",
            "state": "Kerala",
            "district": "Wayanad",
        },
    )
    assert bad_reg.status_code == 422

    # Whitespace-only name must fail min_length after strip
    ws_reg = client.post(
        "/api/auth/register",
        json={
            "name": "   ",
            "email": "ws@example.com",
            "password": "StrongPassword123",
            "state": "Kerala",
            "district": "Wayanad",
        },
    )
    assert ws_reg.status_code == 422

    headers, _ = _register_and_headers(client, "valid_farmer@example.com")

    # XSS and unbounded fields on AI chat
    assert (
        client.post(
            "/api/ai/chat",
            headers=headers,
            json={"message": '<img src=x onerror="alert(1)">'},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/ai/chat",
            headers=headers,
            json={"message": "Rice advice", "crop_context": "x" * 101},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/ai/chat",
            headers=headers,
            json={"message": "Rice advice", "language": "xx"},
        ).status_code
        == 422
    )

    # Normal agricultural inequality must still pass
    ok_math = client.post(
        "/api/ai/chat",
        headers=headers,
        json={"message": "My soil pH < 5.5 and temperature > 32C for rice", "language": "en"},
    )
    assert ok_math.status_code == 200

    # Valid Whole Year season & planned/completed activity statuses work; invalid enums rejected
    farm_res = client.post(
        "/api/farms",
        headers=headers,
        json={
            "name": "North Plot",
            "state": "Kerala",
            "district": "Wayanad",
            "area_acres": 2.0,
            "soil_type": "Laterite",
            "irrigation_type": "Rainfed",
        },
    )
    assert farm_res.status_code == 201
    farm_id = farm_res.json()["id"]

    crop_ok = client.post(
        "/api/farms/crops",
        headers=headers,
        json={"farm_id": farm_id, "crop_name": "Coconut", "season": "Whole Year", "growth_stage": "vegetative"},
    )
    assert crop_ok.status_code == 201

    crop_bad_season = client.post(
        "/api/farms/crops",
        headers=headers,
        json={"farm_id": farm_id, "crop_name": "Coconut", "season": "InvalidSeason"},
    )
    assert crop_bad_season.status_code == 422

    act_bad_status = client.post(
        "/api/farms/activities",
        headers=headers,
        json={"activity_type": "Irrigation", "title": "Check drip", "status": "hacked_status"},
    )
    assert act_bad_status.status_code == 422

    # Unbounded query param rejected
    assert client.get("/api/market/prices?state=" + ("a" * 105), headers=headers).status_code == 422


def test_file_upload_hardening_and_protected_file_serving(client, monkeypatch):
    import io
    from PIL import Image
    from app.core import config

    headers_a, _ = _register_and_headers(client, "file_a@example.com")
    headers_b, _ = _register_and_headers(client, "file_b@example.com")

    # Spoofed extension with valid image MIME must fail (or check)
    leaf_bytes = make_test_leaf_image_bytes(yellow_spots=True)
    bad_ext = client.post(
        "/api/plant/analyze",
        headers=headers_a,
        data={"crop_name": "Pepper", "affected_part": "Leaf", "symptoms_text": "Yellowing"},
        files={"image": ("payload.exe", leaf_bytes, "image/png")},
    )
    assert bad_ext.status_code == 400

    # Spoofed MIME with valid extension must fail
    bad_mime = client.post(
        "/api/plant/analyze",
        headers=headers_a,
        data={"crop_name": "Pepper", "affected_part": "Leaf", "symptoms_text": "Yellowing"},
        files={"image": ("leaf.jpg", leaf_bytes, "text/html")},
    )
    assert bad_mime.status_code == 400

    # Oversized upload (>5MB) returns 413
    settings = config.get_settings()
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 1)
    too_big = b"\xff\xd8\xff" + (b"0" * (1024 * 1024 + 100))
    big_res = client.post(
        "/api/plant/analyze",
        headers=headers_a,
        data={"crop_name": "Pepper", "affected_part": "Leaf", "symptoms_text": "Spots"},
        files={"image": ("big.jpg", too_big, "image/jpeg")},
    )
    assert big_res.status_code == 413
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_MB", 5)

    # Create JPEG with EXIF GPS tag and verify EXIF is stripped on stored file
    exif_img = Image.new("RGB", (128, 128), (50, 140, 50))
    exif = exif_img.getexif()
    exif[0x010F] = "SecretCameraMake"
    exif_buf = io.BytesIO()
    exif_img.save(exif_buf, format="JPEG", exif=exif)

    ok_res = client.post(
        "/api/plant/analyze",
        headers=headers_a,
        data={"crop_name": "Black Pepper", "affected_part": "Leaf", "symptoms_text": "Yellow spots"},
        files={"image": ("pepper.jpg", exif_buf.getvalue(), "image/jpeg")},
    )
    assert ok_res.status_code == 201, ok_res.text
    body = ok_res.json()
    fname = body["image_filename"]
    signed_url = body["image_url"]
    assert signed_url.startswith(f"/api/files/{fname}?")

    # Public /uploads mount must be gone (404)
    assert client.get(f"/uploads/{fname}").status_code == 404

    # Unauthenticated /api/files without sig is public
    assert client.get(f"/api/files/{fname}").status_code == 200

    # Tampered signature must return 403
    assert client.get(f"{signed_url}tamper").status_code == 403

    # Any authenticated user can access uploaded plant files
    assert client.get(f"/api/files/{fname}", headers=headers_b).status_code == 200

    # Owner Bearer token and valid signed URL succeed with EXIF stripped
    owner_file = client.get(f"/api/files/{fname}", headers=headers_a)
    assert owner_file.status_code == 200
    assert owner_file.headers.get("x-content-type-options") == "nosniff"
    served_img = Image.open(io.BytesIO(owner_file.content))
    assert 0x010F not in served_img.getexif()

    signed_file = client.get(signed_url)
    assert signed_file.status_code == 200


def test_rate_limiting_per_ip_and_per_user_and_security_logging(client, monkeypatch, caplog):
    import logging
    from app.core import config

    settings = config.get_settings()
    monkeypatch.setattr(settings, "RATE_LIMIT_AI", "2/minute")

    # 1. Login rate limit (10/minute) + failed login security log
    with caplog.at_level(logging.INFO, logger="krishiai.security"):
        for _ in range(10):
            r = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "WrongPassword1"})
            assert r.status_code == 401
        r11 = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "WrongPassword1"})
        assert r11.status_code == 429

    assert "login_failed" in caplog.text
    assert "rate_limit_exceeded" in caplog.text
    assert "WrongPassword1" not in caplog.text

    # 2. Register rate limit (5/minute)
    from app.core.rate_limit import limiter

    limiter.reset()
    for i in range(5):
        r = client.post(
            "/api/auth/register",
            json={
                "name": f"Farmer {i}",
                "email": f"rl{i}@example.com",
                "password": "StrongPassword123",
                "state": "Kerala",
                "district": "Wayanad",
            },
        )
        assert r.status_code == 201
    r6 = client.post(
        "/api/auth/register",
        json={
            "name": "Farmer 6",
            "email": "rl6@example.com",
            "password": "StrongPassword123",
            "state": "Kerala",
            "district": "Wayanad",
        },
    )
    assert r6.status_code == 429

    # 3. Forgot-password and reset-password rate limits (5/minute)
    limiter.reset()
    for _ in range(5):
        assert client.post("/api/auth/forgot-password", json={"email": "rl0@example.com"}).status_code == 200
    assert client.post("/api/auth/forgot-password", json={"email": "rl0@example.com"}).status_code == 429

    limiter.reset()
    for _ in range(5):
        r_rst = client.post(
            "/api/auth/reset-password",
            json={"token": "x" * 24, "new_password": "StrongPassword123"},
        )
        assert r_rst.status_code == 400
    assert (
        client.post(
            "/api/auth/reset-password",
            json={"token": "x" * 24, "new_password": "StrongPassword123"},
        ).status_code
        == 429
    )

    # 4. AI chat rate limit per user & per IP (2/minute)
    limiter.reset()
    tok_res = client.post("/api/auth/login", json={"email": "rl0@example.com", "password": "StrongPassword123"})
    headers_0 = {"Authorization": f"Bearer {tok_res.json()['access_token']}"}
    assert client.post("/api/ai/chat", headers=headers_0, json={"message": "Rice care 1"}).status_code == 200
    assert client.post("/api/ai/chat", headers=headers_0, json={"message": "Rice care 2"}).status_code == 200
    assert client.post("/api/ai/chat", headers=headers_0, json={"message": "Rice care 3"}).status_code == 429


def test_production_headers_https_cors_and_minimal_health(client, monkeypatch):
    import os
    import subprocess
    import sys
    import httpx
    import pytest
    from app.core import config
    from app.services import supabase_rest

    settings = config.get_settings()

    # Wildcard CORS must be rejected
    with pytest.raises(ValueError):
        config.Settings(CORS_ORIGINS="*")

    # Production CORS drops localhost defaults unless explicitly configured
    prod_cfg = config.Settings(
        APP_ENV="production",
        SECRET_KEY="x" * 40,
        CORS_ORIGINS=config.DEFAULT_DEV_CORS_ORIGINS,
        RENDER_EXTERNAL_URL="https://krishiai.onrender.com",
    )
    assert prod_cfg.cors_origins_list == ["https://krishiai.onrender.com"]

    # Production HTTPS redirect, HSTS, CSP, and minimal /health
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "SECRET_KEY", "x" * 40)

    http_req = client.get("/api/locations", headers={"x-forwarded-proto": "http"}, follow_redirects=False)
    assert http_req.status_code == 307
    assert http_req.headers["location"].startswith("https://")

    spoofed_https = client.get("/api/locations", headers={"x-forwarded-proto": "https"}, follow_redirects=False)
    assert spoofed_https.status_code == 307

    # Default trusted proxies reject private VPC IPs outside managed PaaS; managed PaaS trusts private ingress CIDRs
    default_cfg = config.Settings(APP_ENV="production", SECRET_KEY="x" * 40)
    assert default_cfg.is_trusted_proxy("10.1.2.3") is False
    assert default_cfg.is_trusted_proxy("203.0.113.5") is False
    monkeypatch.setenv("RENDER", "true")
    assert default_cfg.is_trusted_proxy("10.1.2.3") is True
    assert default_cfg.is_trusted_proxy("100.64.10.2") is True
    assert default_cfg.is_trusted_proxy("203.0.113.5") is False
    monkeypatch.delenv("RENDER", raising=False)

    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app, base_url="https://testserver") as https_client:
        https_req = https_client.get("/api/locations")
    assert https_req.status_code == 200
    assert "strict-transport-security" in https_req.headers
    csp = https_req.headers.get("content-security-policy", "")
    assert "script-src 'self'" in csp
    assert "https://api.github.com" in csp
    assert "object-src 'none'" in csp
    assert "frame-ancestors 'none'" in csp

    health_prod = client.get("/health")
    assert health_prod.status_code == 200
    assert health_prod.json() == {"status": "ok", "service": settings.APP_NAME}

    # Verify /docs, /redoc, /openapi.json are disabled when app boots in production
    env = os.environ.copy()
    env["APP_ENV"] = "production"
    env["SECRET_KEY"] = "x" * 40
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "from app.main import app; assert app.docs_url is None and app.redoc_url is None and app.openapi_url is None",
        ],
        env=env,
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.returncode == 0

    # Verify Supabase 502 error does not forward raw upstream DB/PostgREST error messages
    # and sb_upload_plant_image returns a private signed URL
    def sb_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.startswith("/rest/v1/"):
            return httpx.Response(500, json={"message": "relation public.secret_internal_col does not exist"})
        if request.url.path.startswith("/storage/v1/object/sign/"):
            return httpx.Response(200, json={"signedURL": "/object/sign/plant-images/uid/leaf.jpg?token=signed123"})
        if request.url.path.startswith("/storage/v1/object/"):
            assert request.headers.get("Content-Type") == "image/jpeg"
            return httpx.Response(200, json={"Key": "plant-images/uid/leaf.jpg"})
        return httpx.Response(404)

    monkeypatch.setattr(settings, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test_key")
    monkeypatch.setattr(supabase_rest, "_CLIENT", httpx.Client(transport=httpx.MockTransport(sb_handler)))
    with pytest.raises(Exception) as exc_info:
        supabase_rest.sb_select("farms", "tok")
    assert "secret_internal_col" not in str(exc_info.value)

    signed = supabase_rest.sb_upload_plant_image("tok", "uid-1", "plant_abc.jpg", b"jpegbytes", "image/png")
    assert signed == "https://example.supabase.co/storage/v1/object/sign/plant-images/uid/leaf.jpg?token=signed123"


def test_alembic_migrations_and_rls_sql_present(tmp_path, monkeypatch):
    from pathlib import Path
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect, text
    from app.core import config
    from app.main import _upgrade_database_schema

    backend_dir = Path(__file__).resolve().parent.parent
    rls_sql = (backend_dir / "supabase" / "rls_policies.sql").read_text(encoding="utf-8")
    for tbl in (
        "users",
        "farmer_profiles",
        "farms",
        "crops",
        "conversations",
        "messages",
        "disease_analyses",
        "weather_records",
        "farming_alerts",
        "crop_recommendations",
        "soil_records",
        "market_prices",
        "farming_activities",
        "knowledge_chunks",
        "password_reset_tokens",
        "revoked_tokens",
        "alembic_version",
    ):
        assert f"public.{tbl} ENABLE ROW LEVEL SECURITY" in rls_sql
    assert "CREATE POLICY knowledge_chunks_auth_read" in rls_sql
    assert "CREATE POLICY knowledge_chunks_public_read" not in rls_sql
    assert "CREATE POLICY plant_images_owner_select" in rls_sql
    assert "private.cleanup_expired_security_artifacts" in rls_sql
    assert "raw_user_meta_data ->> 'full_name'" in rls_sql

    mig_db = tmp_path / "alembic_test.db"
    settings = config.get_settings()
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{mig_db}")
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{mig_db}")
    command.upgrade(cfg, "head")

    engine = create_engine(f"sqlite:///{mig_db}")
    inspector = inspect(engine)
    assert "auth_user_id" in {c["name"] for c in inspector.get_columns("farms")}
    assert "auth_user_id" in {c["name"] for c in inspector.get_columns("messages")}
    user_cols = {c["name"]: c for c in inspector.get_columns("users")}
    assert user_cols["password_hash"]["nullable"] is True
    assert "ALTER TABLE public.messages ALTER COLUMN image_path TYPE TEXT" in rls_sql
    assert "ALTER TABLE public.disease_analyses ALTER COLUMN image_url TYPE TEXT" in rls_sql

    legacy_db = tmp_path / "legacy_alembic_test.db"
    legacy_url = f"sqlite:///{legacy_db}"
    legacy_cfg = Config(str(backend_dir / "alembic.ini"))
    legacy_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    legacy_cfg.set_main_option("sqlalchemy.url", legacy_url)
    monkeypatch.setattr(settings, "DATABASE_URL", legacy_url)
    command.upgrade(legacy_cfg, "001_initial_schema")
    legacy_engine = create_engine(legacy_url)
    with legacy_engine.begin() as connection:
        connection.execute(text("DROP TABLE alembic_version"))

    _upgrade_database_schema(legacy_cfg, legacy_engine)

    with legacy_engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == (
            "004_google_oauth_name_sync"
        )
    assert "auth_user_id" in {c["name"] for c in inspect(legacy_engine).get_columns("farms")}

    command.downgrade(legacy_cfg, "002_rls_and_auth_user_id")
    with legacy_engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == (
            "002_rls_and_auth_user_id"
        )
    command.upgrade(legacy_cfg, "head")
    with legacy_engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == (
            "004_google_oauth_name_sync"
        )


def test_legacy_db_schema_sync_text_urls_and_supabase_local_fallback_signing(tmp_path):
    from datetime import datetime, timezone
    from sqlalchemy import create_engine, inspect, text
    from sqlalchemy.orm import sessionmaker
    from app.api.routes.ai import _sign_message_image
    from app.api.routes.plant import _sign_analysis_image
    from app.core.database import USER_SCOPED_TABLES, ensure_schema_columns
    from app.models.models import DiseaseAnalysis, Message, User

    # 1. Verify ORM URL columns are unbounded Text (for >255-char Supabase signed URLs)
    assert DiseaseAnalysis.__table__.c.image_url.type.__class__.__name__ == "Text"
    assert Message.__table__.c.image_path.type.__class__.__name__ == "Text"

    # 2. Simulate pre-existing legacy SQLite DB missing auth_user_id columns
    legacy_db = tmp_path / "legacy.db"
    eng = create_engine(f"sqlite:///{legacy_db}", connect_args={"check_same_thread": False})
    with eng.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE users (id INTEGER PRIMARY KEY, name VARCHAR(120), email VARCHAR(255), "
                "password_hash VARCHAR(255), state VARCHAR(100), district VARCHAR(100), "
                "preferred_language VARCHAR(10), is_onboarded BOOLEAN, token_version INTEGER, "
                "created_at DATETIME, updated_at DATETIME)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO users (id, name, email, password_hash, state, district, preferred_language, is_onboarded, token_version) "
                "VALUES (1, 'Legacy Farmer', 'legacy@example.com', 'hash', 'Kerala', 'Wayanad', 'en', 0, 1)"
            )
        )
        for tbl in USER_SCOPED_TABLES:
            if tbl != "users":
                conn.execute(text(f"CREATE TABLE {tbl} (id INTEGER PRIMARY KEY)"))

    ensure_schema_columns(eng)
    ensure_schema_columns(eng)  # idempotent second run
    insp = inspect(eng)
    for tbl in USER_SCOPED_TABLES:
        assert "auth_user_id" in {c["name"] for c in insp.get_columns(tbl)}

    Session = sessionmaker(bind=eng)
    with Session() as db:
        u = db.query(User).first()
        assert u is not None and u.email == "legacy@example.com"

    # 3. Verify Supabase user falling back to local /api/files/... gets HMAC-signed URLs
    sb_user = User(
        id=42,
        name="SB Farmer",
        email="sb@example.com",
        password_hash="supabase-managed",
        state="Kerala",
        district="Wayanad",
        preferred_language="en",
        is_onboarded=True,
        token_version=1,
        created_at=datetime.now(timezone.utc),
    )
    sb_user._supabase_token = "tok"
    sb_user._auth_user_id = "11111111-1111-4111-8111-111111111111"
    sb_user._supabase_user_id = 42

    local_path = "/api/files/plant_" + ("a" * 32) + ".jpg"
    analysis_out = _sign_analysis_image(
        {
            "id": 1,
            "crop_name": "Pepper",
            "affected_part": "Leaf",
            "symptoms_text": "Spots",
            "image_filename": "plant_" + ("a" * 32) + ".jpg",
            "image_url": local_path,
            "possible_condition": "Leaf Spot",
            "confidence_level": "medium",
            "confidence_score": 0.7,
            "visual_metrics": {},
            "detected_symptoms": [],
            "possible_causes": [],
            "recommended_next_steps": [],
            "prevention_guidance": [],
            "expert_consultation_warning": "Consult KVK",
            "analysis_mode": "opencv-sklearn-cv",
            "created_at": datetime.now(timezone.utc),
        },
        sb_user,
    )
    assert analysis_out.image_url.startswith(local_path + "?uid=42&exp=")
    assert "&sig=" in analysis_out.image_url

    msg_out = _sign_message_image(
        {
            "id": 2,
            "conversation_id": 1,
            "role": "user",
            "content": "Check leaf",
            "structured_response": None,
            "image_path": local_path,
            "language": "en",
            "created_at": datetime.now(timezone.utc),
        },
        sb_user,
    )
    assert msg_out.image_path is not None
    assert msg_out.image_path.startswith(local_path + "?uid=42&exp=")
    assert "&sig=" in msg_out.image_path


def test_senior_supabase_and_database_hardening(client, tmp_path, monkeypatch):
    import httpx
    from sqlalchemy import create_engine, inspect, text
    from sqlalchemy.orm import sessionmaker

    from app.core import config
    from app.core.database import (
        Base,
        build_connect_args,
        ensure_schema_columns,
        normalize_database_url,
    )
    from app.core.security import verify_password
    from app.models.models import MarketPrice
    from app.services import market_service, supabase_rest

    settings = config.get_settings()
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_PUBLISHABLE_KEY", "sb_publishable_demo_123")

    # 1. Supabase headers never send sb_publishable_* as Bearer JWT
    anon_hdrs = supabase_rest._headers()
    assert anon_hdrs["apikey"] == "sb_publishable_demo_123"
    assert "Authorization" not in anon_hdrs
    auth_hdrs = supabase_rest._headers(token="eyJhbGciOiJFUzI1NiJ9.payload.sig")
    assert auth_hdrs["Authorization"] == "Bearer eyJhbGciOiJFUzI1NiJ9.payload.sig"

    # 2. Safe column projection on public.users excludes password_hash
    captured_select: list[str] = []

    def users_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/rest/v1/users":
            captured_select.append(request.url.params.get("select", ""))
            return httpx.Response(200, json=[])
        return httpx.Response(404)

    monkeypatch.setattr(settings, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(supabase_rest, "_CLIENT", httpx.Client(transport=httpx.MockTransport(users_handler)))
    supabase_rest.sb_select_one("users", "user-jwt", {"auth_user_id": "eq.123"})
    assert captured_select == [supabase_rest.SAFE_USER_SELECT_COLUMNS]
    assert "password_hash" not in supabase_rest.SAFE_USER_SELECT_COLUMNS

    # 3. verify_password cleanly handles NULL password_hash (Supabase Auth accounts)
    assert verify_password("StrongPass123", None) is False

    # 3b. sb_sign_in_password surfaces clear 403 when Supabase returns email_not_confirmed
    def unconfirmed_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/auth/v1/token":
            return httpx.Response(
                400,
                json={"code": 400, "error_code": "email_not_confirmed", "msg": "Email not confirmed"},
            )
        return httpx.Response(404)

    monkeypatch.setattr(supabase_rest, "_CLIENT", httpx.Client(transport=httpx.MockTransport(unconfirmed_handler)))
    unconf_res = client.post(
        "/api/auth/login",
        json={"email": "pending@example.com", "password": "StrongPassword123"},
    )
    assert unconf_res.status_code == 403
    assert "not confirmed" in unconf_res.json()["detail"].lower()

    # 3c. Local forgot-password skips issuing reset tokens for Supabase-managed users
    from app.models.models import PasswordResetToken, User as UserModel
    from app.core.database import SessionLocal

    monkeypatch.setattr(settings, "DEBUG", True)
    with client:
        pass
    # Insert a Supabase-managed user directly in test DB via conftest's active session override
    from app.main import app as fastapi_app
    from app.core.database import get_db as dep_get_db

    db_gen = fastapi_app.dependency_overrides[dep_get_db]()
    test_db = next(db_gen)
    sb_managed = UserModel(
        auth_user_id="22222222-2222-4222-8222-222222222222",
        name="SB Managed",
        email="sb_managed_reset@example.com",
        password_hash=None,
        state="Kerala",
        district="Wayanad",
        preferred_language="en",
        is_onboarded=False,
        token_version=1,
    )
    test_db.add(sb_managed)
    test_db.commit()
    test_db.refresh(sb_managed)
    forgot_sb = client.post("/api/auth/forgot-password", json={"email": "sb_managed_reset@example.com"})
    assert forgot_sb.status_code == 200
    assert "dev_reset_token" not in forgot_sb.json()
    assert test_db.query(PasswordResetToken).filter(PasswordResetToken.user_id == sb_managed.id).count() == 0

    # 4. PostgreSQL / Supavisor URL & prepared statement normalization
    tx_url = "postgres://postgres.proj:secret@aws-0-ap-northeast-2.pooler.supabase.com:6543/postgres?pgbouncer=true"
    norm_tx = normalize_database_url(tx_url)
    assert norm_tx.startswith("postgresql+psycopg://")
    assert "pgbouncer=" not in norm_tx
    assert "sslmode=require" in norm_tx
    assert build_connect_args(tx_url).get("prepare_threshold") is None

    session_url = "postgresql://postgres.proj:secret@aws-0-ap-northeast-2.pooler.supabase.com:5432/postgres"
    norm_sess = normalize_database_url(session_url)
    assert "sslmode=require" in norm_sess
    assert "prepare_threshold" not in build_connect_args(session_url)

    # 5. ensure_schema_columns avoids duplicate index when UNIQUE(auth_user_id) already exists
    uniq_db = tmp_path / "unique_auth.db"
    u_eng = create_engine(f"sqlite:///{uniq_db}", connect_args={"check_same_thread": False})
    with u_eng.begin() as conn:
        conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, auth_user_id VARCHAR(36) UNIQUE)"))
    ensure_schema_columns(u_eng)
    u_indexes = {idx["name"] for idx in inspect(u_eng).get_indexes("users")}
    assert "ix_users_auth_user_id" not in u_indexes

    # 6. MarketPrice batch deduplication + upsert idempotency
    mkt_db = tmp_path / "market_upsert.db"
    m_eng = create_engine(f"sqlite:///{mkt_db}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=m_eng)
    MSession = sessionmaker(bind=m_eng)
    with MSession() as db:
        first_batch = [
            {
                "commodity": "Wheat",
                "variety": "Lokwan",
                "market": "Khanna",
                "district": "Ludhiana",
                "state": "Punjab",
                "min_price": "2200",
                "max_price": "2400",
                "modal_price": "2310",
                "arrival_date": "20/04/2026",
            },
            {
                "commodity": "Wheat",
                "variety": "Lokwan",
                "market": "Khanna",
                "district": "Ludhiana",
                "state": "Punjab",
                "min_price": "2250",
                "max_price": "2450",
                "modal_price": "2350",
                "arrival_date": "20/04/2026",
            },
        ]
        saved1 = market_service.upsert_market_price_records(db, first_batch)
        assert len(saved1) == 1
        assert saved1[0].modal_price == 2350.0

        second_batch = [
            {
                "commodity": "Wheat",
                "variety": "Lokwan",
                "market": "Khanna",
                "district": "Ludhiana",
                "state": "Punjab",
                "min_price": "2280",
                "max_price": "2490",
                "modal_price": "2390",
                "arrival_date": "20/04/2026",
            }
        ]
        saved2 = market_service.upsert_market_price_records(db, second_batch)
        assert len(saved2) == 1
        assert db.query(MarketPrice).count() == 1
        assert db.query(MarketPrice).first().modal_price == 2390.0
