import json
from typing import Any, List, Optional

from pydantic import BaseModel, validator


class PositionDriftItem(BaseModel):
    security_id: int
    target_fraction: float
    actual_fraction: float
    drift_fraction: float
    direction: str
    breachesTolerance: bool
    securityName: Optional[str] = None
    securityPrice: Optional[float] = None


class PositionPayload(BaseModel):
    totalDriftedPositions: int
    drifted_positions: List[PositionDriftItem]
    lastDriftsPoistion: Optional[Any] = None
    drifted_positions_json: Optional[str] = None
    reason: Optional[str] = None
    errors: List[str] = []


class CashPayload(BaseModel):
    available_cash: float
    effective_cash: float
    target_cash_percentage: float
    actual_cash_percent: float
    target_cash_value: float
    recent_deposits: float
    lastDriftsCash: Optional[Any] = None
    drift_percent_cash: float
    errors: List[str] = []
    reason: Optional[str] = None


class EvaluationResponse(BaseModel):
    account_id: int
    account_short_name: str
    account_total_market_value: float
    pending_sell_orders: int
    pending_buy_orders: int
    pending_buy_amount: float
    pending_sell_amount: float
    isTaxable: Optional[bool] = None
    position: PositionPayload
    cash: CashPayload

    @validator("position", pre=True)
    def parse_position(cls, value):
        if isinstance(value, str):
            return json.loads(value)
        return value

    @validator("cash", pre=True)
    def parse_cash(cls, value):
        if isinstance(value, str):
            return json.loads(value)
        return value
