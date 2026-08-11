"""Restock watchlist API routes: add/list/update/remove items the monitor
will poll for restock notifications and (optionally) auto-buy."""
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from platforms.registry import get_platforms
from utils.logger import logger

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


class WatchlistAdd(BaseModel):
    product_id: str
    platform: str
    title: Optional[str] = None
    expected_price: Optional[float] = None
    size_variant: Optional[str] = None
    auto_buy_on_restock: Optional[bool] = False
    notify: Optional[bool] = True


class WatchlistUpdate(BaseModel):
    notify: Optional[bool] = None
    auto_buy_on_restock: Optional[bool] = None


def _expected_price(product: Dict[str, Any]) -> Optional[float]:
    """Pick the most relevant target price from a product dict."""
    return (
        product.get("expected_price")
        or product.get("max_price")
        or product.get("base_price")
    )


def _serialize(product_id: str, entry: Dict[str, Any]) -> Dict[str, Any]:
    """Convert a RestockWatcher entry into the JSON shape returned to clients."""
    product = entry.get("product") or {}
    return {
        "product_id": product_id,
        "title": product.get("title"),
        "platform": product.get("platform"),
        "expected_price": _expected_price(product),
        "size_variant": product.get("size_variant"),
        "status": entry.get("status", "WATCHING"),
        "auto_buy_on_restock": bool(entry.get("auto_buy", False)),
        "notify": bool(entry.get("notify", True)),
        "last_checked": entry.get("last_checked"),
        "added_at": entry.get("added_at"),
    }


@router.get("")
async def list_watchlist():
    """List all products currently on the restock watchlist."""
    from services.monitor import monitor

    if not monitor:
        return {"items": [], "count": 0}

    watcher = monitor.restock_watcher
    items: List[Dict[str, Any]] = []
    for product_id, entry in watcher._watchlist.items():
        items.append(_serialize(product_id, entry))
    return {"items": items, "count": len(items)}


@router.post("")
async def add_to_watchlist(payload: WatchlistAdd):
    """Add a product to the restock watchlist."""
    from services.monitor import monitor

    if not monitor:
        raise HTTPException(status_code=503, detail="Monitor not initialized")

    platforms = get_platforms()
    platform = platforms.get(payload.platform)
    if not platform:
        raise HTTPException(
            status_code=404,
            detail=f"Platform {payload.platform} not found",
        )

    product: Dict[str, Any] = {
        "id": payload.product_id,
        "title": payload.title or payload.product_id,
        "size_variant": payload.size_variant,
        "expected_price": payload.expected_price,
        "max_price": payload.expected_price,
        "base_price": payload.expected_price,
        "platform": payload.platform,
    }

    settings: Dict[str, Any] = {
        "auto_buy_on_restock": bool(payload.auto_buy_on_restock),
        "notify": bool(payload.notify),
    }

    try:
        monitor.restock_watcher.add(product, platform, settings)
    except Exception as e:
        logger.error(f"Failed to add to watchlist: {e}")
        raise HTTPException(status_code=500, detail=str(e))

    entry = monitor.restock_watcher._watchlist.get(payload.product_id, {})
    return {"success": True, "item": _serialize(payload.product_id, entry)}


@router.delete("/{product_id}")
async def remove_from_watchlist(product_id: str):
    """Remove a product from the restock watchlist."""
    from services.monitor import monitor

    if not monitor:
        raise HTTPException(status_code=503, detail="Monitor not initialized")

    removed = monitor.restock_watcher.remove(product_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Product not on watchlist")

    return {"success": True, "product_id": product_id}


@router.patch("/{product_id}")
async def update_watchlist_item(product_id: str, payload: WatchlistUpdate):
    """Update notify / auto_buy flags for an existing watchlist entry."""
    from services.monitor import monitor

    if not monitor:
        raise HTTPException(status_code=503, detail="Monitor not initialized")

    watcher = monitor.restock_watcher
    entry = watcher._watchlist.get(product_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Product not on watchlist")

    data = payload.model_dump(exclude_none=True)
    if "notify" in data:
        entry["notify"] = bool(data["notify"])
    if "auto_buy_on_restock" in data:
        entry["auto_buy"] = bool(data["auto_buy_on_restock"])

    return {"success": True, "item": _serialize(product_id, entry)}
