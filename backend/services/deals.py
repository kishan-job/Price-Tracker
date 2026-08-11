"""Lightning deal priority calculation and aggregation."""
from typing import Dict, List


def calculate_deal_priority(deals: List[Dict]) -> List[Dict]:
    """
    Blueprint formula (lines 967-982):
    priority_score = claim_percent * 0.5 + (1 - time_remaining/total_time) * 0.3 + discount_percent * 0.2

    Sorts descending by priority_score.
    Adds 'high_priority' flag when claim_percent > 75.

    Input: List of deal dicts, each containing:
      - claim_percent: float (0-100)
      - time_remaining: float (seconds)
      - total_time: float (seconds)
      - discount_percent: float (0-100)

    Output: Same list with added keys:
      - priority_score: float
      - high_priority: bool
    """
    for deal in deals:
        claim_weight = deal.get("claim_percent", 0) * 0.5

        time_remaining = deal.get("time_remaining", 0)
        total_time = deal.get("total_time", 7200)  # default 2h window
        time_factor = (1 - (time_remaining / total_time)) if total_time > 0 else 0
        time_weight = time_factor * 0.3

        discount_weight = deal.get("discount_percent", 0) * 0.2

        deal["priority_score"] = round(claim_weight + time_weight + discount_weight, 2)
        deal["high_priority"] = deal.get("claim_percent", 0) > 75

    return sorted(deals, key=lambda x: x.get("priority_score", 0), reverse=True)
