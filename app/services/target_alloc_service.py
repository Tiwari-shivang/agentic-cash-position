from typing import Dict, Iterable, Tuple

from app.db import repositories
from app.logging.audit_logger import get_logger
from app.services.fractionnalPercentage import to_fraction


logger = get_logger(__name__)


def build_target_allocation(model_id: int) -> Dict[int, float]:
    sleeves = repositories.fetch_model_sleeves(model_id)
    sleeve_ids = [row["sleeve_id"] for row in sleeves]
    securities = repositories.fetch_sleeve_securities(sleeve_ids)

    # Convert sleeve allocation % → fraction
    sleeve_alloc_map = {
        row["sleeve_id"]: to_fraction(row["AllocationPercentage"])
        for row in sleeves
    }

    target_fraction_by_security: Dict[int, float] = {}

    for sec in securities:
        sleeve_id = sec["SleeveId"]
        security_id = sec["SecurityId"]

        sleeve_fraction = sleeve_alloc_map.get(sleeve_id, 0.0)
        security_fraction = to_fraction(sec["AllocationPercentage"])

        target_fraction_by_security[security_id] = (
            sleeve_fraction * security_fraction
        )

    return target_fraction_by_security


def _normalize_fraction(value: float) -> float:
    # Treat both 10 and 0.10 as valid; convert to fraction in [0,1]
    return float(value) / 100.0 if value and value > 1 else float(value or 0.0)
