"""Agricultural Market Intelligence routes backed by live AGMARKNET and exchange INR benchmarks."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import User
from app.schemas.schemas import MarketPriceOut, MarketPricesResponse
from app.services.market_service import EXCHANGE_COMMODITY_SPECS, fetch_market_prices

router = APIRouter(prefix="/api/market", tags=["Market Intelligence"])


@router.get("/prices", response_model=MarketPricesResponse)
async def get_market_prices(
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    commodity: Optional[str] = Query(default=None),
    market: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = await fetch_market_prices(
        db=db,
        state=state,
        district=district,
        commodity=commodity,
        market=market,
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
