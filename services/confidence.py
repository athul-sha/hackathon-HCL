def score(has_conflict: bool, injection: bool, unverified_citations: int) -> float:
    """Policy score from the starter-kit README (0.95 clean, 0.80 otherwise).
    Not a calibrated probability."""
    return 0.80 if (has_conflict or injection or unverified_citations) else 0.95