"""Lightning deals API: prioritized deal list endpoint."""
from typing import List

from fastapi import APIRouter

from platforms.registry import get_platforms
from services.deals import calculate_deal_priority
from utils.helpers import load_json

router = APIRouter(prefix="/api/deals", tags=["deals"])


@router.get("")
async def get_deals() -> dict:
    """Get prioritized lightning deals across all enabled platforms.

    Aggregates products with lightning_deal=true from platform catalogs,
    computes priority_score per blueprint formula, sorts descending,
    and marks high_priority when claim_percent > 75.

    Returns JSON array sorted by priority_score descending:
    [
      {
        "product_id": str,
        "title": str,
        "platform": str,
        "current_price": float,
        "original_price": float,
        "discount_percent": float,
        "claim_percent": float,
        "time_remaining": int (seconds),
        "total_time": int (seconds),
        "priority_score": float,
        "high_priority": bool
      },
      ...
    ]
    """
    platforms = get_platforms()
    config = load_json("config.json", {})
    deals: List[dict] = []

    for platform_name, platform in platforms.items():
        if not platform.config.get("enabled", True):
            continue

        # Iterate platform's simulated catalog (lightning deals have claim_percent in seed)
        for product in platform._catalog:
            detail = await platform.get_product_detail(product.get("id"))
            if not detail or not detail.get("lightning_deal"):
                continue

            deals.append({
                "product_id": product.get("id"),
                "title": product.get("title"),
                "platform": platform_name,
                "current_price": detail.get("current_price") or product.get("base_price"),
                "original_price": detail.get("original_price") or product.get("base_price"),
                "discount_percent": detail.get("discount_percent", 0),
                "claim_percent": detail.get("claim_percent", 0),
                "time_remaining": detail.get("time_remaining", 0),
                "total_time": detail.get("total_time", 7200),
            })

    prioritized = calculate_deal_priority(deals)

    return {"deals": prioritized, "count": len(prioritized)}
