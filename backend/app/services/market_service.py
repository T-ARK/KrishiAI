"""Real-time agricultural market intelligence service (Official data.gov.in AGMARKNET + live CBOT/ICE INR FX)."""

import asyncio
from datetime import date, datetime, timezone
import time
from typing import Any, Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import MarketPrice

# (symbol, commodity, variety, market, district, state, unit_kg, price_divisor_to_usd)
EXCHANGE_COMMODITY_SPECS = [
    ("ZW=F", "Wheat", "Exchange Grade Benchmark", "Khanna", "Ludhiana", "Punjab", 27.2155, 100.0),
    ("ZR=F", "Rice (Paddy)", "Rough Rice Benchmark", "Amritsar", "Amritsar", "Punjab", 45.3592, 1.0),
    ("ZC=F", "Maize", "Yellow Dent Benchmark", "Davangere", "Davangere", "Karnataka", 25.4012, 100.0),
    ("ZS=F", "Soybean", "Yellow Benchmark", "Indore", "Indore", "Madhya Pradesh", 27.2155, 100.0),
    ("CT=F", "Cotton", "Upland Lint Benchmark", "Nagpur", "Nagpur", "Maharashtra", 0.453592, 100.0),
    ("KC=F", "Coffee", "Arabica Benchmark", "Chikmagalur", "Chikmagalur", "Karnataka", 0.453592, 100.0),
    ("SB=F", "Sugarcane / Raw Sugar", "Raw Cane Benchmark", "Kolhapur", "Kolhapur", "Maharashtra", 0.453592, 100.0),
]

_LIVE_BENCHMARK_CACHE: dict[str, Any] = {"expires_at": 0.0, "items": []}
_CACHE_TTL_SECONDS = 900.0


def _to_inr_per_quintal(raw_price: float, unit_kg: float, divisor_to_usd: float, usd_inr: float) -> float:
    usd_per_unit = raw_price / divisor_to_usd
    usd_per_quintal = usd_per_unit * (100.0 / unit_kg)
    return round(usd_per_quintal * usd_inr, 2)


async def _fetch_live_exchange_benchmarks() -> list[dict[str, Any]]:
    """Fetch live commodity quotes from CBOT/ICE and convert to INR/Quintal using live USD/INR FX."""
    now_mono = time.monotonic()
    if _LIVE_BENCHMARK_CACHE["expires_at"] > now_mono and _LIVE_BENCHMARK_CACHE["items"]:
        return list(_LIVE_BENCHMARK_CACHE["items"])

    headers = {"User-Agent": "KrishiAI-Market/1.0 (+https://krishiai.app)"}
    async with httpx.AsyncClient(timeout=8.0, headers=headers) as client:
        fx_resp = await client.get("https://open.er-api.com/v6/latest/USD")
        fx_resp.raise_for_status()
        usd_inr = float((fx_resp.json().get("rates") or {}).get("INR") or 0.0)
        if usd_inr <= 0:
            return []

        async def _one(idx: int, spec: tuple[str, str, str, str, str, str, float, float]) -> Optional[dict[str, Any]]:
            sym, commodity, variety, market, district, state, unit_kg, divisor = spec
            try:
                resp = await client.get(
                    f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}",
                    params={"range": "5d", "interval": "1d"},
                )
                if resp.status_code != 200:
                    return None
                result = ((resp.json().get("chart") or {}).get("result") or [None])[0]
                if not result:
                    return None
                meta = result.get("meta") or {}
                quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
                lows = [float(x) for x in (quote.get("low") or []) if x is not None]
                highs = [float(x) for x in (quote.get("high") or []) if x is not None]
                modal_raw = float(meta.get("regularMarketPrice") or 0.0)
                if modal_raw <= 0:
                    return None
                min_raw = float(meta.get("regularMarketDayLow") or (lows[-1] if lows else modal_raw))
                max_raw = float(meta.get("regularMarketDayHigh") or (highs[-1] if highs else modal_raw))
                ts = meta.get("regularMarketTime")
                p_date = (
                    datetime.fromtimestamp(int(ts), tz=timezone.utc).date()
                    if ts
                    else date.today()
                )
                return {
                    "id": idx + 1,
                    "commodity": commodity,
                    "variety": variety,
                    "market": market,
                    "district": district,
                    "state": state,
                    "min_price": _to_inr_per_quintal(min_raw, unit_kg, divisor, usd_inr),
                    "max_price": _to_inr_per_quintal(max_raw, unit_kg, divisor, usd_inr),
                    "modal_price": _to_inr_per_quintal(modal_raw, unit_kg, divisor, usd_inr),
                    "unit": "INR/Quintal",
                    "price_date": p_date,
                    "source": "Live Exchange INR Benchmark (CBOT/ICE + Open ER FX)",
                    "is_demo_data": False,
                    "fetched_at": datetime.now(timezone.utc),
                }
            except Exception:
                return None

        fetched = await asyncio.gather(*(_one(i, spec) for i, spec in enumerate(EXCHANGE_COMMODITY_SPECS)))
        items = [r for r in fetched if r is not None]
        if items:
            _LIVE_BENCHMARK_CACHE["items"] = items
            _LIVE_BENCHMARK_CACHE["expires_at"] = now_mono + _CACHE_TTL_SECONDS
        return items


def _filter_records(
    rows: list[dict[str, Any]],
    state: Optional[str],
    district: Optional[str],
    commodity: Optional[str],
    market: Optional[str],
) -> list[dict[str, Any]]:
    out = rows
    if state:
        s_low = state.strip().lower()
        out = [r for r in out if s_low in str(r.get("state", "")).lower()]
    if district:
        d_low = district.strip().lower()
        out = [r for r in out if d_low in str(r.get("district", "")).lower()]
    if commodity:
        c_low = commodity.strip().lower()
        out = [r for r in out if c_low in str(r.get("commodity", "")).lower()]
    if market:
        m_low = market.strip().lower()
        out = [r for r in out if m_low in str(r.get("market", "")).lower()]
    return out


def upsert_market_price_records(
    db: Session,
    records: list[dict[str, Any]],
    now: Optional[datetime] = None,
) -> list[MarketPrice]:
    """Deduplicate and upsert market price rows against uq_market_prices_entry."""
    fetched_at = now or datetime.now(timezone.utc)
    source_label = "AGMARKNET via data.gov.in Official API"
    parsed_entries: dict[tuple[str, str, str, str, date, str], dict[str, Any]] = {}

    for rec in records:
        try:
            p_date_raw = rec.get("arrival_date", "")
            try:
                p_date = datetime.strptime(p_date_raw, "%d/%m/%Y").date()
            except Exception:
                p_date = date.today()
            commodity_val = str(rec.get("commodity") or "Unknown").strip()[:120] or "Unknown"
            market_val = str(rec.get("market") or "Unknown").strip()[:120] or "Unknown"
            district_val = str(rec.get("district") or "Unknown").strip()[:100] or "Unknown"
            state_val = str(rec.get("state") or "Unknown").strip()[:100] or "Unknown"
            min_p = max(0.0, float(rec.get("min_price", 0)))
            max_p = max(min_p, float(rec.get("max_price", 0)))
            modal_p = max(0.0, float(rec.get("modal_price", 0)))
            key = (commodity_val, market_val, district_val, state_val, p_date, source_label)
            parsed_entries[key] = {
                "commodity": commodity_val,
                "variety": rec.get("variety"),
                "market": market_val,
                "district": district_val,
                "state": state_val,
                "min_price": min_p,
                "max_price": max_p,
                "modal_price": modal_p,
                "unit": "INR/Quintal",
                "price_date": p_date,
                "source": source_label,
                "is_demo_data": False,
                "fetched_at": fetched_at,
            }
        except Exception:
            continue

    if not parsed_entries:
        return []

    dates = {k[4] for k in parsed_entries}
    existing_rows = (
        db.query(MarketPrice)
        .filter(MarketPrice.source == source_label, MarketPrice.price_date.in_(dates))
        .all()
    )
    existing_by_key = {
        (r.commodity, r.market, r.district, r.state, r.price_date, r.source): r
        for r in existing_rows
    }

    saved_items: list[MarketPrice] = []
    for key, entry in parsed_entries.items():
        row = existing_by_key.get(key)
        if row is None:
            row = MarketPrice(**entry)
            db.add(row)
        else:
            row.variety = entry["variety"]
            row.min_price = entry["min_price"]
            row.max_price = entry["max_price"]
            row.modal_price = entry["modal_price"]
            row.unit = entry["unit"]
            row.is_demo_data = entry["is_demo_data"]
            row.fetched_at = entry["fetched_at"]
        saved_items.append(row)

    db.commit()
    for item in saved_items:
        db.refresh(item)
    return saved_items


async def fetch_market_prices(
    db: Session,
    state: Optional[str] = None,
    district: Optional[str] = None,
    commodity: Optional[str] = None,
    market: Optional[str] = None,
) -> dict:
    """Fetch live AGMARKNET mandi rates (if DATA_GOV_API_KEY is set) or live CBOT/ICE INR commodity benchmarks."""
    settings = get_settings()
    live_items: list[Any] = []

    if settings.DATA_GOV_API_KEY:
        try:
            params: dict[str, str | int] = {
                "api-key": settings.DATA_GOV_API_KEY,
                "format": "json",
                "limit": 50,
            }
            if state:
                params["filters[state]"] = state
            if district:
                params["filters[district]"] = district
            if commodity:
                params["filters[commodity]"] = commodity
            if market:
                params["filters[market]"] = market

            async with httpx.AsyncClient(timeout=7.0) as client:
                url = f"https://api.data.gov.in/resource/{settings.DATA_GOV_RESOURCE_ID}"
                resp = await client.get(url, params=params)
                if resp.status_code == 200:
                    records = resp.json().get("records") or []
                    live_items = upsert_market_price_records(db, records)
                    if live_items:
                        return {
                            "items": live_items,
                            "total": len(live_items),
                            "is_demo_data": False,
                            "source_label": "AGMARKNET via data.gov.in Official API",
                            "last_updated": live_items[0].fetched_at,
                            "notice": "Live official Indian mandi arrival prices retrieved from AGMARKNET (data.gov.in).",
                        }
        except Exception:
            pass

    try:
        benchmark_rows = await _fetch_live_exchange_benchmarks()
        filtered = _filter_records(benchmark_rows, state, district, commodity, market)
        return {
            "items": filtered,
            "total": len(filtered),
            "is_demo_data": False,
            "source_label": "Live Commodity Exchange INR Benchmark (CBOT/ICE + Open ER FX)",
            "last_updated": (
                benchmark_rows[0]["fetched_at"] if benchmark_rows else datetime.now(timezone.utc)
            ),
            "notice": (
                "Live commodity exchange futures converted to INR/Quintal using real-time USD/INR rates. "
                "Add DATA_GOV_API_KEY for state-level AGMARKNET mandi arrival quotes."
            ),
        }
    except Exception as exc:
        return {
            "items": [],
            "total": 0,
            "is_demo_data": False,
            "source_label": "Live Market Feed",
            "last_updated": datetime.now(timezone.utc),
            "notice": f"Live market data temporarily unavailable ({type(exc).__name__}). No fabricated fallback prices shown.",
        }
