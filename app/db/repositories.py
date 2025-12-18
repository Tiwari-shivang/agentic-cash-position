from typing import Any, Dict, Iterable, List, Tuple

from app.db.connection import db_connection
from app.logging.audit_logger import get_logger


logger = get_logger(__name__)


def _rows_to_dicts(cursor, rows) -> List[Dict[str, Any]]:
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in rows]


def fetch_active_accounts() -> List[Dict[str, Any]]:
    query = """
    SELECT Id AS account_id,
           short_name AS account_short_name,
           TotalMarketValue AS account_total_market_value,
           model_id,
           AvailableCash,
           TotalCashAvailable,
           CashBalance,
           tax_status
    FROM accounts
    WHERE IsDeleted = 0;
    """
    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query)
        return _rows_to_dicts(cursor, cursor.fetchall())


def fetch_account_details(account_id: int) -> Dict[str, Any]:
    query = """
    SELECT accId AS account_id,
           isTaxable,
           cashRequiredPercentage,
           lastDriftsCash,
           lastDriftPosition
    FROM accountDetails
    WHERE accId = %s;
    """
    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (account_id,))
        row = cursor.fetchone()
        return dict(zip([col[0] for col in cursor.description], row)) if row else {}


def fetch_model_sleeves(model_id: int) -> List[Dict[str, Any]]:
    query = """
    SELECT Id AS sleeve_id,
           ModelId,
           AllocationPercentage
    FROM ModelSleeves
    WHERE ModelId = %s AND IsDeleted = 0;
    """
    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (model_id,))
        return _rows_to_dicts(cursor, cursor.fetchall())


def fetch_sleeve_securities(sleeve_ids: Iterable[int]) -> List[Dict[str, Any]]:
    sleeve_ids = list(sleeve_ids)
    if not sleeve_ids:
        return []

    placeholders = ", ".join(["%s"] * len(sleeve_ids))
    query = f"""
    SELECT SleeveId,
           SecurityId,
           AllocationPercentage
    FROM SleeveSecurities
    WHERE SleeveId IN ({placeholders}) AND IsDeleted = 0;
    """

    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, tuple(sleeve_ids))
        return _rows_to_dicts(cursor, cursor.fetchall())


def fetch_taxlot_net_quantities(account_id: int) -> List[Dict[str, Any]]:
    query = """
    SELECT SecurityId,
           SUM(Quantity) - SUM(SoldQuantity) - SUM(ReservedQuantity) AS net_qty
    FROM TaxLots
    WHERE AccountId = %s AND IsDeleted = 0
    GROUP BY SecurityId;
    """
    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, (account_id,))
        return _rows_to_dicts(cursor, cursor.fetchall())


def fetch_security_prices(security_ids: Iterable[int]) -> Dict[int, float]:
    security_ids = list(security_ids)
    if not security_ids:
        return {}

    placeholders = ", ".join(["%s"] * len(security_ids))
    query = f"""
    SELECT Id AS security_id,
           Price
    FROM Securities
    WHERE Id IN ({placeholders}) AND IsDeleted = 0;
    """

    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, tuple(security_ids))
        rows = cursor.fetchall()
        return {row[0]: float(row[1]) for row in rows}


def fetch_security_info(security_ids: Iterable[int]) -> Dict[int, Dict[str, Any]]:
    security_ids = list(security_ids)
    if not security_ids:
        return {}

    placeholders = ", ".join(["%s"] * len(security_ids))
    query = f"""
    SELECT Id AS security_id,
           Symbol,
           Price
    FROM Securities
    WHERE Id IN ({placeholders}) AND IsDeleted = 0;
    """

    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, tuple(security_ids))
        rows = cursor.fetchall()
        result: Dict[int, Dict[str, Any]] = {}
        for security_id, symbol, price in rows:
            result[int(security_id)] = {
                "symbol": symbol,
                "price": float(price) if price is not None else None,
            }
        return result


def fetch_pending_orders_summary(account_id: int) -> Dict[str, Any]:
    # State is stored as int enum; pending = 8
    query = """
    SELECT [Tran] AS tran_side,
           COUNT(*) AS cnt,
           SUM(EstCost) AS total_cost
    FROM Orders
    WHERE AccountId = %s
      AND IsDeleted = 0
      AND State IN (%s)
    GROUP BY [Tran];
    """
    params = (account_id, 8)
    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        buy_count = sell_count = 0
        buy_amount = sell_amount = 0.0

        for tran_side, cnt, total_cost in cursor.fetchall():
            # Tran is int: 0 = Buy, 1 = Sell
            if tran_side == 0:
                buy_count += cnt
                buy_amount += float(total_cost or 0.0)
            elif tran_side == 1:
                sell_count += cnt
                sell_amount += float(total_cost or 0.0)

        return {
            "pending_buy_orders": buy_count,
            "pending_sell_orders": sell_count,
            "pending_buy_amount": buy_amount,
            "pending_sell_amount": sell_amount,
        }


def insert_model_evaluation_row(record: Dict[str, Any]) -> None:
    query = """
    INSERT INTO model_evaluation_data (
        account_id,
        account_short_name,
        isTaxable,
        account_total_market_value,
        pending_buy_orders,
        pending_sell_orders,
        pending_buy_amount,
        pending_sell_amount,
        position_json,
        cash_json
    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
    """

    values: Tuple[Any, ...] = (
        record.get("account_id"),
        record.get("account_short_name"),
        record.get("isTaxable"),
        record.get("account_total_market_value"),
        record.get("pending_buy_orders"),
        record.get("pending_sell_orders"),
        record.get("pending_buy_amount"),
        record.get("pending_sell_amount"),
        record.get("position_json"),
        record.get("cash_json"),
    )

    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, values)


def fetch_latest_evaluations_all_accounts() -> List[Dict[str, Any]]:
    query = """
    WITH ranked AS (
        SELECT
            *,
            ROW_NUMBER() OVER (PARTITION BY account_id ORDER BY created_at DESC) AS rn
        FROM model_evaluation_data
    )
    SELECT *
    FROM ranked
    WHERE rn = 1
    ORDER BY account_total_market_value DESC;
    """
    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query)
        return _rows_to_dicts(cursor, cursor.fetchall())


def insert_reminder(record: Dict[str, Any]) -> int:
    query = """
    INSERT INTO reminder ([type], priority, recommendation, [Time], isViewed, reminderFor)
    OUTPUT INSERTED.reminder_id
    VALUES (%s, %s, %s, %s, %s, %s);
    """

    values: Tuple[Any, ...] = (
        record.get("type"),
        record.get("priority"),
        record.get("recommendation"),
        record.get("Time"),
        record.get("isViewed", 0),
        record.get("reminderFor")
    )

    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, values)
        row = cursor.fetchone()
        return int(row[0]) if row and row[0] is not None else 0


def fetch_reminders() -> List[Dict[str, Any]]:
    query = """
    SELECT
        reminder_id,
        [type] AS type,
        priority,
        recommendation,
        [Time],
        isViewed,
        reminderFor
    FROM reminder
    ORDER BY reminder_id DESC;
    """
    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query)
        return _rows_to_dicts(cursor, cursor.fetchall())
