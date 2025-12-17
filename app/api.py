from typing import List
import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.db import repositories
from app.schemas.evaluation_schema import EvaluationResponse
from app.services.evaluation_service import evaluate_all_accounts
from app.services.llmService import LlmService
from app.services.prompts import cash_follow_up_prompt


def create_app() -> FastAPI:
    app = FastAPI(title="Cash & Portfolio Drift Agent", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/cash-portfolio-analysis", response_model=list[EvaluationResponse])
    def get_latest_evaluations():
        rows = repositories.fetch_latest_evaluations_all_accounts()
        # Enrich drift items with security metadata if missing
        all_security_ids = set()
        position_payloads = []
        for row in rows:
            position_raw = row.get("position_json")
            if isinstance(position_raw, str):
                try:
                    position_data = json.loads(position_raw)
                except Exception:
                    position_data = {}
            else:
                position_data = position_raw or {}

            drifted_positions = position_data.get("drifted_positions") or []
            for item in drifted_positions:
                if item.get("securityName") is None or item.get("securityPrice") is None:
                    sid = item.get("security_id")
                    if sid is not None:
                        all_security_ids.add(int(sid))
            position_payloads.append(position_data)

        security_info = repositories.fetch_security_info(list(all_security_ids)) if all_security_ids else {}

        parsed = []
        for row, position_data in zip(rows, position_payloads):
            drifted_positions = position_data.get("drifted_positions") or []
            enriched_positions = []
            for item in drifted_positions:
                sid = item.get("security_id")
                info = security_info.get(int(sid)) if sid is not None else None
                if info:
                    item.setdefault("securityName", info.get("symbol"))
                    item.setdefault("securityPrice", info.get("price"))
                enriched_positions.append(item)
            position_payload = {**position_data, "drifted_positions": enriched_positions}
            position_payload["drifted_positions_json"] = json.dumps(enriched_positions)

            parsed.append(
                EvaluationResponse(
                    account_id=row["account_id"],
                    account_short_name=row["account_short_name"],
                    account_total_market_value=row["account_total_market_value"],
                    pending_sell_orders=row["pending_sell_orders"],
                    pending_buy_orders=row["pending_buy_orders"],
                    pending_buy_amount=row["pending_buy_amount"],
                    pending_sell_amount=row["pending_sell_amount"],
                    isTaxable=row.get("isTaxable"),
                    position=position_payload,
                    cash=row.get("cash_json"),
                )
            )
        return parsed

    @app.get("/schedular-mimic")
    def run_scheduler_once():
        # Synchronously run the evaluation job and return per-account statuses
        return evaluate_all_accounts()

    class CashPayload(BaseModel):
        available_cash: float
        effective_cash: float
        target_cash_percentage: float
        actual_cash_percent: float
        target_cash_value: float
        recent_deposits: float
        lastDriftsCash: str
        drift_percent_cash: float

    class Portfolio(BaseModel):
        account_id: int
        account_short_name: str
        account_total_market_value: float
        pending_sell_orders: int
        pending_buy_orders: int
        pending_buy_amount: float
        pending_sell_amount: float
        isTaxable: bool
        cash: CashPayload

    class FollowUpRequest(BaseModel):
        question: str = Field(..., min_length=1)
        portfolios: List[Portfolio] = Field(default_factory=list)

    class ReminderCreate(BaseModel):
        type: str = Field(..., max_length=100)
        priority: int
        recommendation: str
        time: str = Field(..., alias="Time", max_length=50)
        isViewed: bool = Field(default=False)

        class Config:
            allow_population_by_field_name = True

    @app.post("/follow-up-cash")
    def follow_up_cash(body: FollowUpRequest):
        llm = LlmService()
        payload = {
            "question": body.question,
            "portfolios": [p.dict() for p in body.portfolios],
        }
        response = llm.cash_summarise(cash_follow_up_prompt, payload, max_tokens=800)
        try:
            parsed = json.loads(response)
            safe_response = json.dumps(parsed)
        except Exception:
            safe_response = response
        return {"response": safe_response}

    @app.post("/follow-up-position")
    def follow_up_position(body: FollowUpRequest):
        llm = LlmService()
        payload = {
            "question": body.question,
            "portfolios": [p.dict() for p in body.portfolios],
        }
        response = llm.cash_follow_up(cash_follow_up_prompt, payload)
        try:
            parsed = json.loads(response)
            safe_response = json.dumps(parsed)
        except Exception:
            safe_response = response
        return {"response": safe_response}
    
    @app.post("/reminder")
    def create_reminder(reminder: ReminderCreate):
        reminder_data = reminder.dict(by_alias=True)
        reminder_id = repositories.insert_reminder(reminder_data)
        return {"reminder_id": reminder_id, "reminder": reminder_data}

    @app.get("/get-reminders")
    def get_reminders():
        return repositories.fetch_reminders()
    


    return app
