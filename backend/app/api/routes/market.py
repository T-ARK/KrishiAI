"""Agricultural Market Intelligence routes backed by live AGMARKNET and exchange INR benchmarks."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import User
from app.schemas.schemas import MarketPriceOut, MarketPricesResponse, sanitize_clean_text
from app.services.market_service import EXCHANGE_COMMODITY_SPECS, fetch_market_prices

router = APIRouter(prefix="/api/market", tags=["Market Intelligence"])


@router.get("/prices", response_model=MarketPricesResponse)
async def get_market_prices(
    state: Optional[str] = Query(default=None, min_length=1, max_length=100),
    district: Optional[str] = Query(default=None, min_length=1, max_length=100),
    commodity: Optional[str] = Query(default=None, min_length=1, max_length=100),
    market: Optional[str] = Query(default=None, min_length=1, max_length=120),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        clean_state = sanitize_clean_text(state, field_name="state", max_len=100, allow_empty=True) or None if state is not None else None
        clean_district = sanitize_clean_text(district, field_name="district", max_len=100, allow_empty=True) or None if district is not None else None
        clean_commodity = sanitize_clean_text(commodity, field_name="commodity", max_len=100, allow_empty=True) or None if commodity is not None else None
        clean_market = sanitize_clean_text(market, field_name="market", max_len=120, allow_empty=True) or None if market is not None else None
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    data = await fetch_market_prices(
        db=db,
        state=clean_state,
        district=clean_district,
        commodity=clean_commodity,
        market=clean_market,
    )
    return MarketPricesResponse(
        items=[MarketPriceOut.model_validate(item) for item in data["items"]],
        total=data["total"],
        is_demo_data=data["is_demo_data"],
        source_label=data["source_label"],
        last_updated=data["last_updated"],
        notice=data["notice"],
    )


@router.get("/commodities")
async def list_commodities(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = await fetch_market_prices(db=db)
    items = data.get("items") or []
    if items:
        commodities = sorted({(r["commodity"] if isinstance(r, dict) else r.commodity) for r in items})
        states = sorted({(r["state"] if isinstance(r, dict) else r.state) for r in items})
        markets = sorted({(r["market"] if isinstance(r, dict) else r.market) for r in items})
    else:
        commodities = sorted({spec[1] for spec in EXCHANGE_COMMODITY_SPECS})
        states = sorted({spec[5] for spec in EXCHANGE_COMMODITY_SPECS})
        markets = sorted({spec[3] for spec in EXCHANGE_COMMODITY_SPECS})
    return {
        "commodities": commodities,
        "states": states,
        "markets": markets,
    }
