"""Wishlist API routes (WP-23): list, add, remove wishlisted products."""
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from platforms.registry import get_platforms
from services.storage import storage
from utils.logger import logger

router = APIRouter(prefix="/api/wishlist", tags=["wishlist"])


class WishlistAdd(BaseModel):
    platform: str
    product_id: str


@router.get("")
async def list_wishlist():
    wishlist = storage.get_wishlist()
    return {"wishlist": wishlist, "count": len(wishlist)}


@router.post("")
async def add_wishlist(req: WishlistAdd):
    """Add a product to the wishlist.

    The product is resolved server-side from the platform catalog so the
    wishlist always holds the latest price/image (fresh data, no client trust).
    """
    platforms = get_platforms()
    platform = platforms.get(req.platform)
    if not platform:
        raise HTTPException(status_code=404, detail=f"Platform {req.platform} not found")

    detail = await platform.get_product_detail(req.product_id)
    if not detail or detail.get("error"):
        raise HTTPException(status_code=404, detail="Product not found")

    # Decorate with the exact fields the card grid renders.
    product = {
        "id": detail.get("id") or req.product_id,
        "title": detail.get("title", req.product_id),
        "platform": req.platform,
        "url": detail.get("url", ""),
        "image_url": detail.get("image_url", ""),
        "current_price": detail.get("current_price"),
        "original_price": detail.get("original_price"),
        "discount_percent": detail.get("discount_percent"),
        "brand": detail.get("brand"),
        "category": detail.get("category"),
        "size_variant": detail.get("size_variant"),
        "inventory_status": detail.get("inventory_status"),
        "in_stock": detail.get("in_stock", True),
        "wishlisted_at": __import__("utils.helpers", fromlist=["now_iso"]).now_iso(),
    }
    item = await storage.add_to_wishlist(product)
    return {"success": True, "wishlist_item": item}


@router.delete("/{platform}/{product_id}")
async def remove_wishlist(platform: str, product_id: str):
    removed = await storage.remove_from_wishlist(product_id, platform)
    return {"success": removed}
