from typing import Dict

from app.db import repositories


def pending_orders_summary(account_id: int) -> Dict[str, float]:
    return repositories.fetch_pending_orders_summary(account_id)
