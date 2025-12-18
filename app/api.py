from typing import Any, List
import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.db import repositories
from app.schemas.evaluation_schema import EvaluationResponse
from app.services.evaluation_service import evaluate_all_accounts
from app.services.llmService import LlmService
from app.services.prompts import cash_follow_up_prompt, position_follow_up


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

    class PositionDriftedItem(BaseModel):
        security_id: int
        target_fraction: float
        actual_fraction: float
        drift_fraction: float
        breachesTolerance: bool
        direction: str
        securityName: str
        securityPrice: float
        errors: Any | None = None

    class PositionsPayload(BaseModel):
        totalDriftedPositions: int
        drifted_positions: List[PositionDriftedItem]
        lastDriftsPoistion: str | None = None
        reason: str | None = None
        errors: Any | None = None

    class PositionAccount(BaseModel):
        account_id: int
        account_short_name: str
        account_total_market_value: float
        pending_sell_orders: int
        pending_buy_orders: int
        pending_buy_amount: float
        pending_sell_amount: float
        isTaxable: bool
        positions: PositionsPayload

    class PositionFollowUpRequest(BaseModel):
        question: str = Field(..., min_length=1)
        accounts: List[PositionAccount] = Field(default_factory=list)

    class ReminderCreate(BaseModel):
        type: str = Field(..., max_length=100)
        priority: int
        recommendation: str
        reminderFor: str
        time: str = Field(..., alias="Time", max_length=50)
        isViewed: bool = Field(default=False)

        class Config:
            allow_population_by_field_name = True

    # Single-user in-memory state for intent routing
    state = {"last_question": None, "last_llm_response": None}

    @app.post("/follow-up-cash")
    def follow_up_cash(body: FollowUpRequest):
        llm = LlmService()
        intent = llm.classify_intent(body.question)

        def handle_reminder(message: str):
            if not state["last_question"] or not state["last_llm_response"]:
                return {
                    "response": {
                        "message": "No prior analysis available to set a reminder. Please run a cash analysis first."
                    }
                }
            reminder_for = llm.generate_reminder_title(state["last_question"])
            time_str = llm.extract_time(message)
            recommendations = state["last_llm_response"].get("recommendations") or []
            return {
                "reminder": {
                    "reminderFor": reminder_for,
                    "isViewed": 0,
                    "Time": time_str,
                    "recommendation": recommendations,
                    "priority": 0,
                    "type": "Cash reminder",
                }
            }

        if intent == "REMINDER":
            return handle_reminder(body.question)

        payload = {
            "question": body.question,
            "portfolios": [p.dict() for p in body.portfolios],
        }
        response = llm.cash_summarise(cash_follow_up_prompt, payload, max_tokens=800)
        try:
            parsed = json.loads(response)
            if isinstance(parsed, dict):
                state["last_question"] = body.question
                state["last_llm_response"] = parsed
                safe_response = parsed
            else:
                safe_response = response
        except Exception:
            safe_response = response
        return {"response": safe_response}

    @app.post("/follow-up-position")
    def follow_up_position(body: PositionFollowUpRequest):
        llm = LlmService()
        payload = {
            "question": body.question,
            "accounts": [p.dict() for p in body.accounts],
        }
        response = llm.position_follow_up(position_follow_up, payload)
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
