# KrishiAI — AI-Powered Smart Farming Assistant for Indian Farmers

**KrishiAI** is a full-stack agricultural decision-support platform built with React, TypeScript, Vite, Tailwind CSS, FastAPI, SQLAlchemy, PostgreSQL + `pgvector`, Supabase (Auth, PostgREST, Storage), OpenCV, Scikit-learn, and Generative AI (**Groq** `openai/gpt-oss-120b`, Gemini, OpenAI) with evidence-first agricultural guardrails.

---

## Core Architecture & Features

- **Modern 12-Column Bento Grid UI**: Responsive Apple/Linear-inspired light and dark modes with fluid typography, full Indic script font support (`Noto Sans`), React `ErrorBoundary`, and non-clipping accessible form controls.
- **Complete All-India Location Directory (`36 States/UTs · 779 Districts`)**: Full dropdown coverage across all 28 Indian States and 8 Union Territories in [`locales/indian_states_districts.json`](locales/indian_states_districts.json), backed by Open-Meteo Geocoding + coordinate fallback.
- **Complete 10-Language Support (`locales/`)**: Full end-to-end UI, AI, Weather, Plant Doctor, Crop Advisor, and Soil Advisor translations for **English, Hindi, Malayalam, Tamil, Telugu, Kannada, Marathi, Bengali, Punjabi, and Gujarati** — persisted cleanly across navigation and synced via `PUT /api/auth/language`.
- **AI Farming Assistant (Groq + ICAR RAG + Crop Dataset + Vision CV)**:
  - Uses ultra-fast Groq inference (`openai/gpt-oss-120b` with `openai/gpt-oss-20b` / `qwen/qwen3.8-27b` fallback) or Gemini/OpenAI, plus a grounded ICAR RAG synthesizer fallback when keys are absent.
  - Retrieves grounded ICAR / NRRI / IISS / IIMR / CPRI / IISR / IIPR / CIPHET / KVK knowledge chunks (`24` domain chunks) via `pgvector` cosine distance or NumPy vector scoring.
  - Enriches answers with farmer soil/crops, live Open-Meteo telemetry, ICAR crop dataset parameters, and OpenCV + Scikit-learn foliar screening on `/api/ai/chat/with-image`.
- **AI Plant Doctor**:
  - Validates uploaded plant photos via Pillow, runs OpenCV HSV chlorosis/necrosis/fungal segmentation + calibrated Scikit-learn classifier (`ml/leaf_pathology_clf.joblib`), refines findings cleanly with Groq/Gemini when enabled, and enforces KVK safety advisories.
- **Live Weather & Soil Telemetry**:
  - Fetches live district conditions, 5-day forecasts, surface soil temperature (`0 cm`), topsoil volumetric moisture (`0–1 cm`), and FAO reference evapotranspiration (`ET₀`) from **Open-Meteo** (no API key required).
- **Accurate Indian Growing Seasons & Soil Advisor**:
  - Automatic Indian seasonal detection (`Kharif`: Jun–Oct, `Rabi`: Nov–Mar, `Zaid`: Apr–May), `26` calibrated Indian crops across `Kharif`, `Rabi`, `Zaid`, `Perennial`, and `Whole Year`, persisted crop advisor history (`/api/crops/history`), and Indian Soil Health Card NPK/pH/OC diagnostics.
- **Real-Time Agricultural Market Intelligence**:
  - Integrates official AGMARKNET (`data.gov.in`) mandi quotes when `DATA_GOV_API_KEY` is provided and live CBOT/ICE commodity futures converted into INR/Quintal using live USD/INR FX rates (`open.er-api.com`).

---

## Local Development Setup

### 1. Environment Configuration
```bash
cp .env.example .env
```
Populate `SECRET_KEY`, `GROQ_API_KEY`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, and optionally `GEMINI_API_KEY` / `OPENAI_API_KEY` / `DATA_GOV_API_KEY` in `.env` (never commit `.env` to git!).

> **Supabase Auth & Email Rate Limit Note**: Free-tier Supabase Auth projects limit outbound confirmation/reset emails (`429 over_email_send_rate_limit`). KrishiAI falls back cleanly to FastAPI `bcrypt` + JWT registration/login/reset routes when Supabase hits email quota limits, or you can configure Custom SMTP (Resend/Postmark/SES) in Supabase Auth Settings.

### 2. Backend Setup (FastAPI + ML)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python ml/train_disease_classifier.py
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup (React + TypeScript + Vite)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Running Tests & Verification

```bash
# Backend integration, ML, security, RAG, Groq, error handling & user-isolation tests
cd backend && .venv/bin/pytest -v

# Frontend TypeScript & production bundle build check
cd frontend && npm run build
```

---

## Deployment Configuration

### Option 1: Render (`render.yaml` Blueprint / Web Service)
KrishiAI includes [`render.yaml`](render.yaml) pointing to the multi-stage [`Dockerfile`](Dockerfile), bundling both the compiled React SPA and FastAPI backend in one origin (avoiding cross-origin CORS issues).

1. Connect your GitHub repository in **Render Dashboard → New → Blueprint** (or **New Web Service → Docker**).
2. Render automatically uses `Dockerfile`, sets `$PORT`, and checks `/health`.
3. Add secret environment variables in Render (`GROQ_API_KEY`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, optional `DATABASE_URL` / `GEMINI_API_KEY` / `DATA_GOV_API_KEY`). FastAPI automatically injects public runtime Supabase config into the served SPA HTML so Auth works even on runtime-configured Docker builds.

### Option 2: Google Cloud Run
```bash
gcloud run deploy krishiai \
  --source . \
  --region asia-south1 \
  --allow-unauthenticated \
  --set-env-vars "APP_ENV=production,AI_PROVIDER=auto,SUPABASE_URL=YOUR_SUPABASE_URL,SUPABASE_PUBLISHABLE_KEY=YOUR_SUPABASE_KEY" \
  --set-secrets "SECRET_KEY=krishiai-secret-key:latest,GROQ_API_KEY=krishiai-groq-key:latest"
```
