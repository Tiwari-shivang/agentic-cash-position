def to_fraction(percent_value: float) -> float:
    """
    Converts DB percentage (e.g. 20.00, 100.00)
    into fraction (0.20, 1.00)
    """
    if percent_value is None:
        return 0.0
    return float(percent_value) / 100.0