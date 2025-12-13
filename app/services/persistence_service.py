import json
from typing import Any, Dict

from app.db import repositories


def persist_evaluation(record: Dict[str, Any]) -> None:
    record_to_store = {
        **record,
        "position_json": json.dumps(record.get("position", {})),
        "cash_json": json.dumps(record.get("cash", {})),
    }
    repositories.insert_model_evaluation_row(record_to_store)
