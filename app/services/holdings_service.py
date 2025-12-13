from typing import Dict
from app.db import repositories

def build_actual_holdings(
    account_id: int,
    account_total_market_value: float
) -> Dict[int, float]:

    total_mv = float(account_total_market_value or 0.0)
    if total_mv <= 0:
        return {}

    taxlot_rows = repositories.fetch_taxlot_net_quantities(account_id)
    if not taxlot_rows:
        return {}

    security_ids = {row["SecurityId"] for row in taxlot_rows}
    prices = repositories.fetch_security_prices(list(security_ids))

    # 1️⃣ Aggregate market value per security
    market_value_by_security: Dict[int, float] = {}

    for row in taxlot_rows:
        security_id = row["SecurityId"]
        net_qty = float(row["net_qty"] or 0.0)

        if net_qty <= 0:
            continue

        price = prices.get(security_id)
        if price is None:
            # Missing price → skip or log (do NOT assume zero)
            continue

        market_value = net_qty * float(price)
        market_value_by_security[security_id] = (
            market_value_by_security.get(security_id, 0.0) + market_value
        )

    # 2️⃣ Convert to fraction of portfolio
    actual_fraction_by_security: Dict[int, float] = {
        security_id: mv / total_mv
        for security_id, mv in market_value_by_security.items()
    }

    return actual_fraction_by_security
