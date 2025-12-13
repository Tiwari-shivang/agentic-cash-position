from typing import Dict, List, Any

from app.config import settings


def compute_drift(
    target_fraction_by_security: Dict[int, float],
    actual_fraction_by_security: Dict[int, float],
    threshold: float = 0.02,
) -> List[Dict[str, Any]]:

    drifted_positions = []

    for security_id, target_fraction in target_fraction_by_security.items():
        actual_fraction = actual_fraction_by_security.get(security_id, 0.0)
        drift = actual_fraction - target_fraction

        # Skip zero-noise
        if target_fraction == 0.0 and actual_fraction == 0.0:
            continue

        direction = "IN_LINE"
        if drift > 0:
            direction = "OVERWEIGHT"
        elif drift < 0:
            direction = "UNDERWEIGHT"

        breaches = abs(drift) > threshold

        drifted_positions.append(
            {
                "security_id": security_id,
                "target_fraction": target_fraction,
                "actual_fraction": actual_fraction,
                "drift_fraction": drift,
                "direction": direction,
                "breachesTolerance": breaches,
            }
        )

    return drifted_positions
