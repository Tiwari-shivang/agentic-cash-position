import json
import uuid
from typing import Dict, List

from app.config import settings
from app.db import repositories
from app.logging.audit_logger import get_logger
from app.services import (
    cash_service,
    drift_service,
    holdings_service,
    llmService,
    orders_service,
    persistence_service,
    target_alloc_service,
)


logger = get_logger(__name__)


def evaluate_all_accounts() -> List[Dict[str, str]]:
    run_id = str(uuid.uuid4())
    accounts = repositories.fetch_active_accounts()
    accounts = sorted(
        accounts,
        key=lambda row: float(row.get("account_total_market_value") or 0.0),
        reverse=True,
    )
    results: List[Dict[str, str]] = []
    llm_client = llmService.LlmService()

    for account in accounts:
        account_id = account["account_id"]
        try:
            evaluate_account(account, run_id, llm_client)
            results.append({"account_id": account_id, "status": "ok"})
        except Exception as exc:  # pragma: no cover - defensive catch
            logger.exception("Account evaluation failed", extra={"run_id": run_id, "account_id": account_id})
            _persist_failure(account, run_id, str(exc))
            results.append({"account_id": account_id, "status": "error"})
    return results


def evaluate_account(account_row: Dict, run_id: str, llm_client: llmService.LlmService) -> None:
    account_id = account_row["account_id"]
    account_details = repositories.fetch_account_details(account_id)

    target_fraction_by_security = target_alloc_service.build_target_allocation(account_row["model_id"])
    actual_fraction_by_security = holdings_service.build_actual_holdings(
        account_id, account_row["account_total_market_value"]
    )
    drifted_positions = drift_service.compute_drift(target_fraction_by_security, actual_fraction_by_security)
    if drifted_positions:
        security_ids = [item["security_id"] for item in drifted_positions]
        security_info = repositories.fetch_security_info(security_ids)
        for item in drifted_positions:
            info = security_info.get(item["security_id"], {})
            item["securityName"] = info.get("symbol")
            item["securityPrice"] = info.get("price")

    def _positions_as_percent(items: List[Dict[str, float]]) -> List[Dict[str, float]]:
        percent_list: List[Dict[str, float]] = []
        for item in items:
            converted = dict(item)
            for key in ("actual_fraction", "target_fraction", "drift_fraction"):
                if key in converted and converted[key] is not None:
                    converted[key] = float(converted[key]) * 100
            percent_list.append(converted)
        return percent_list

    drifted_positions_percent = _positions_as_percent(drifted_positions)
    position_reason_payload = {
        "account_id": account_id,
        "account_short_name": account_row["account_short_name"],
        "account_total_market_value": float(account_row["account_total_market_value"] or 0.0),
        "isTaxable": bool(account_details.get("isTaxable")) if account_details else False,
        "position": {
            "totalDriftedPositions": len(drifted_positions),
            "drifted_positions": drifted_positions_percent,
            "lastDriftsPoistion": account_details.get("lastDriftPosition"),
        },
    }
    position_reason = llm_client.position_summarise("", position_reason_payload)
    position_payload = {
        "totalDriftedPositions": len(drifted_positions),
        "drifted_positions": drifted_positions,
        "lastDriftsPoistion": account_details.get("lastDriftPosition"),
        "drifted_positions_json": json.dumps(drifted_positions),
        "reason": position_reason,
    }

    orders_summary = orders_service.pending_orders_summary(account_id)
    llm_payload = {
        "account_id": account_id,
        "account_short_name": account_row["account_short_name"],
        "account_total_market_value": float(account_row["account_total_market_value"] or 0.0),
        **orders_summary,
        "isTaxable": bool(account_details.get("isTaxable")) if account_details else False,
        "available_cash": float(account_row.get("AvailableCash") or 0.0),
        "effective_cash": float(account_row.get("TotalCashAvailable") or 0.0),
        "target_cash_percentage": float(account_details.get("cashRequiredPercentage") or 0.0) * 100,
        "actual_cash_percent": (
            float(account_row.get("CashBalance") or account_row.get("cash_balance") or 0.0)
            / float(account_row["account_total_market_value"] or 1)
        ) * 100,
        "target_cash_value": float(account_details.get("cashRequiredPercentage") or 0.0)
        * float(account_row["account_total_market_value"] or 0.0) * 100,
        "recent_deposits": 0.0,
        "lastDriftsCash": account_details.get("lastDriftsCash"),
        "drift_percent_cash": (
            float(account_row.get("CashBalance") or account_row.get("cash_balance") or 0.0)
            / float(account_row["account_total_market_value"] or 1)
            - float(account_details.get("cashRequiredPercentage") or 0.0)
        ) * 100,
    }
    reason = llm_client.cash_summarise("", llm_payload)
    cash_payload = cash_service.compute_cash_block(account_row, account_details, reason=reason)

    record = {
        "account_id": account_id,
        "account_short_name": account_row["account_short_name"],
        "isTaxable": bool(account_details.get("isTaxable")) if account_details else False,
        "account_total_market_value": account_row["account_total_market_value"],
        **orders_summary,
        "position": position_payload,
        "cash": cash_payload,
        "run_id": run_id,
    }
    persistence_service.persist_evaluation(record)
    logger.info("Account evaluated", extra={"run_id": run_id, "account_id": account_id})


def _persist_failure(account_row: Dict, run_id: str, message: str) -> None:
    placeholder = {
        "account_id": account_row.get("account_id"),
        "account_short_name": account_row.get("account_short_name"),
        "isTaxable": False,
        "account_total_market_value": account_row.get("account_total_market_value"),
        "pending_buy_orders": 0,
        "pending_sell_orders": 0,
        "pending_buy_amount": 0.0,
        "pending_sell_amount": 0.0,
        "position": {"totalDriftedPositions": 0, "drifted_positions": [], "errors": [message]},
        "cash": {"errors": [message], "reason": message},
        "run_id": run_id,
    }
    persistence_service.persist_evaluation(placeholder)
