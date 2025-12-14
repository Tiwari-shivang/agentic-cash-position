from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import repositories
from app.schemas.evaluation_schema import EvaluationResponse
from app.services.evaluation_service import evaluate_all_accounts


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
        parsed = []
        for row in rows:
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
                    position=row.get("position_json"),
                    cash=row.get("cash_json"),
                )
            )
        return parsed

    @app.get("/schedular-mimic")
    def run_scheduler_once():
        # Synchronously run the evaluation job and return per-account statuses
        return evaluate_all_accounts()

    return app
