"""End-to-end backend tests for KrishiAI API, ML, security, and scientific safety."""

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

    headers_a, user_a = _register_and_headers(client, "farmer_a@example.com")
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
