from typing import Dict

from app.db import repositories


def build_actual_holdings(account_id: int, account_total_market_value: float) -> Dict[int, float]:
    account_total_market_value = float(account_total_market_value or 0.0)
    if account_total_market_value <= 0:
        return {}
    taxlot_rows = repositories.fetch_taxlot_net_quantities(account_id)
    security_ids = [row["SecurityId"] for row in taxlot_rows]
    prices = repositories.fetch_security_prices(security_ids)

    actual_fraction_by_security: Dict[int, float] = {}
    for row in taxlot_rows:
        security_id = row["SecurityId"]
        net_qty = float(row["net_qty"] or 0.0)
        price = float(prices.get(security_id, 0.0))
        market_value = net_qty * price
        actual_fraction = market_value / account_total_market_value if account_total_market_value else 0.0
        actual_fraction_by_security[security_id] = actual_fraction
    return actual_fraction_by_security
