from typing import Dict, List

from app.config import settings


def compute_drift(target: Dict[int, float], actual: Dict[int, float]) -> List[Dict[str, float]]:
    drifted_positions: List[Dict[str, float]] = []
    all_security_ids = set(target.keys()) | set(actual.keys())

    for security_id in all_security_ids:
        target_fraction = float(target.get(security_id, 0.0))
        actual_fraction = float(actual.get(security_id, 0.0))
        drift_fraction = actual_fraction - target_fraction
        breaches_tolerance = abs(drift_fraction) > settings.drift.drift_threshold_fraction
        direction = "OVERWEIGHT" if drift_fraction > 0 else "UNDERWEIGHT" if drift_fraction < 0 else "IN_LINE"

        drifted_positions.append(
            {
                "security_id": security_id,
                "target_fraction": target_fraction,
                "actual_fraction": actual_fraction,
                "drift_fraction": drift_fraction,
                "direction": direction,
                "breachesTolerance": breaches_tolerance,
            }
        )
    return drifted_positions
