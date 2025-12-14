from typing import Dict


def compute_cash_block(
    account_row: Dict[str, float], account_details: Dict[str, float], reason: str = ""
) -> Dict[str, float]:
    total_mv = float(account_row.get("account_total_market_value") or 0.0)
    cash_balance = float(account_row.get("CashBalance") or account_row.get("cash_balance") or 0.0)
    available_cash = float(account_row.get("CashBalance") or 0.0)
    effective_cash = float(account_row.get("AvailableCash") or 0.0)
    target_cash_percentage = float(account_details.get("cashRequiredPercentage") or 0.0)

    actual_cash_percent = (cash_balance / total_mv) if total_mv else 0.0
    target_cash_value = target_cash_percentage * total_mv
    drift_percent_cash = actual_cash_percent - target_cash_percentage

    return {
        "available_cash": available_cash,
        "effective_cash": effective_cash,
        "target_cash_percentage": target_cash_percentage,
        "actual_cash_percent": actual_cash_percent,
        "target_cash_value": target_cash_value,
        "recent_deposits": 0.0,  # placeholder until cash_transactions window is defined
        "lastDriftsCash": account_details.get("lastDriftsCash"),
        "drift_percent_cash": drift_percent_cash,
        "reason": reason,
    }
