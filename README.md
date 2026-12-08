# KrishiAI — AI-Powered Smart Farming Assistant for Indian Farmers

**KrishiAI** is a full-stack agricultural decision-support platform built with React, TypeScript, Vite, Tailwind CSS, FastAPI, SQLAlchemy, PostgreSQL + `pgvector`, Supabase (Auth, PostgREST, Storage), OpenCV, Scikit-learn, and hosted AI inference (Groq / Gemini / OpenAI) with evidence-first agricultural guardrails.

---

## Core Architecture & Features

- **Modern 12-Column Bento Grid UI**: Responsive Apple/Linear-inspired light and dark modes with fluid typography and full Indic script font support (`Noto Sans` family across Devanagari, Malayalam, Tamil, Telugu, Kannada, Bengali, Gujarati, and Gurmukhi).
- **Complete 10-Language Support (`locales/`)**: Full end-to-end UI, AI, Weather, Plant Doctor, Crop Advisor, and Soil Advisor translations for **English, Hindi, Malayalam, Tamil, Telugu, Kannada, Marathi, Bengali, Punjabi, and Gujarati** — persisted across browser navigation and synced to `/api/auth/language`.
- **Voice Assistant**: Browser-native Speech-to-Text (`SpeechRecognition` mapped to Indian BCP-47 locales) and Text-to-Speech playback.
- **AI Farming Assistant (RAG + Live Context + Vision CV)**:
  - Retrieves grounded ICAR / KAU / IIHR / IMD / Soil Health Card knowledge chunks (`18` domain chunks) via `pgvector` cosine distance (PostgreSQL) or NumPy vector + lexical scoring (SQLite).
  - Enriches answers with India-focused agronomy summaries and runs OpenCV + Scikit-learn foliar screening on `/api/ai/chat/with-image`.
  - Supports Groq (`GROQ_API_KEY`), Gemini (`GEMINI_API_KEY`), OpenAI (`OPENAI_API_KEY`), and grounded multilingual synthesis fallback.
  - Groq provides hosted inference; it does not train a custom model. Keep provider keys in environment secrets and rotate any key that has been shared.
- **AI Plant Doctor**:
  - Validates uploaded plant photos via Pillow and runs OpenCV HSV chlorosis/necrosis/fungal spot segmentation + calibrated Scikit-learn pathology classification (`ml/leaf_pathology_clf.joblib`), paired with optional Vision LLM refinement and KVK safety advisories.
- **Live Weather & Soil Telemetry**:
  - Fetches live district conditions, 5-day forecasts, surface soil temperature (`0 cm`), topsoil volumetric moisture (`0-1 cm`), and FAO reference evapotranspiration (`ET₀`) from **Open-Meteo** (no API key required) or OpenWeatherMap.
- **Smart Crop Recommendation & Fertilizer / Soil Advisor**:
  - Computes deterministic agronomic suitability rankings with persisted recommendation history (`/api/crops/history`) and evaluates N, P, K, pH, and Organic Carbon against Indian Soil Health Card thresholds.
- **Real-Time Agricultural Market Intelligence**:
  - Integrates official AGMARKNET (`data.gov.in`) mandi quotes when `DATA_GOV_API_KEY` is configured and live CBOT/ICE commodity futures converted into INR/Quintal using live USD/INR FX rates (`open.er-api.com`) when AGMARKNET credentials are omitted.

---

## Local Development Setup

### 1. Environment Configuration
```bash
cp .env.example .env
```
Configure `SECRET_KEY`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, and optionally `GROQ_API_KEY` / `GEMINI_API_KEY` / `OPENAI_API_KEY` / `DATA_GOV_API_KEY` in `.env` and matching `VITE_*` variables in `frontend/.env`. The exposed Groq credential must be revoked; only use a newly generated key in your local environment or Render secrets.

The Groq integration calls hosted inference; it does not train or fine-tune models. The local disease classifier is a separate Scikit-learn model.

> **Supabase Auth & Email Rate Limit Note**: Free-tier Supabase Auth projects limit outbound confirmation/reset emails (`429 over_email_send_rate_limit`). KrishiAI automatically falls back to direct FastAPI `bcrypt` + JWT registration/login/reset routes when Supabase hits email quota limits, and you can connect Custom SMTP (Resend/Postmark/SES) in Supabase Auth Settings for unlimited confirmation emails.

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
# Backend integration, ML, security, RAG, weather, market & user-isolation tests
cd backend && .venv/bin/pytest -v

# Frontend TypeScript & production bundle build check
cd frontend && npm run build
```

---

## Render Deployment (Unified Container)

The root [`render.yaml`](render.yaml) Blueprint deploys the Dockerized frontend and FastAPI API together, provisions PostgreSQL, persists uploaded files, and uses `/health` for service checks.

1. Revoke any Groq key that has been pasted into a chat, source file, or other public location. Create a replacement Groq key.
2. Push this repository to GitHub without `.env` files.
3. In Render, choose **New → Blueprint**, connect the repository, and apply `render.yaml`.
4. When prompted, set `GROQ_API_KEY` to the replacement key in Render's environment settings. Do not add it to GitHub or the Docker build.
5. After deployment, check the service's `/health` endpoint and confirm `database_dialect` is `postgresql` and `groq_configured` is `true`.

The Blueprint uses Render Starter web/database plans and a 1 GB persistent disk; these are paid resources. Review current Render pricing before applying it. Configure automated database backups and monitor disk usage before production use.

Render's PostgreSQL URL is normalized to the installed `psycopg` driver at startup. The generated `SECRET_KEY` must remain private and stable across deploys. `CORS_ORIGINS` can be set to additional trusted frontend origins if the frontend is hosted separately.

### District and growing-season data

State and district names are served from a bundled government-sourced catalog and can also be entered manually, allowing newly renamed or missing districts. Weather uses state-checked geocoding and does not substitute coordinates from another district. Local centroid coordinates are retained only for a small verified set; other districts require the geocoder to resolve a location. Crop season labels are broad Indian crop-season categories, not district-specific sowing dates; verify local planting windows with the district Krishi Vigyan Kendra (KVK).

The district-name catalog is redistributed from [KTBsomen/Indian-state-district-json](https://github.com/KTBsomen/Indian-state-district-json), which attributes its source to the Government of India's [IGOD district portal](https://igod.gov.in/sg/district/states). The upstream MIT license is included in `backend/app/data/INDIA_DISTRICTS_LICENSE.txt`.

## Google Cloud Run Deployment (Unified Container)

KrishiAI packages both the FastAPI API and the compiled React SPA into a single multi-stage [`Dockerfile`](Dockerfile) configured for Google Cloud Run (`PORT=8080`, `.gcloudignore` excludes local build caches/venvs).

```bash
# Authenticate & set target GCP project
gcloud auth login
gcloud config set project YOUR_GCP_PROJECT_ID

# Build & deploy to Google Cloud Run (Mumbai region example)
gcloud run deploy krishiai \
  --source . \
  --region asia-south1 \
  --allow-unauthenticated \
  --set-env-vars "APP_ENV=production,AI_PROVIDER=auto,SUPABASE_URL=YOUR_SUPABASE_URL,SUPABASE_PUBLISHABLE_KEY=YOUR_SUPABASE_KEY" \
  --set-secrets "SECRET_KEY=krishiai-secret-key:latest,GEMINI_API_KEY=krishiai-gemini-key:latest"
```

Pass `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` via Cloud Build args (`--build-env-vars` / `Dockerfile` `ARG`s) when bundling Supabase Auth into the frontend. All secrets must stay in Cloud Secret Manager or environment variables — never committed to git.
