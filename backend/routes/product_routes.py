"""Products API routes: add/remove/list tracked products and search."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Any, Dict, List, Optional

from platforms.registry import get_platforms
from services.storage import storage
from utils.helpers import generate_id, load_json
from utils.logger import logger

router = APIRouter(prefix="/api/products", tags=["products"])


class ProductCreate(BaseModel):
    url: Optional[str] = None
    platform: str
    product_id: Optional[str] = None
    title: Optional[str] = None
    max_price: Optional[float] = None
    min_discount_percent: Optional[float] = None
    size_variant: Optional[str] = None
    watch_for_restock: Optional[bool] = False


class SearchRequest(BaseModel):
    platform: str
    query: str
    max_price: Optional[float] = None
    min_discount_percent: Optional[float] = None


@router.get("")
async def list_products():
    products = storage.get_products()
    return {"products": products, "count": len(products)}


@router.post("")
async def add_product(product: ProductCreate):
    platforms = get_platforms()
    platform = platforms.get(product.platform)
    if not platform:
        raise HTTPException(status_code=404, detail=f"Platform {product.platform} not found")

    detail: Dict = {}
    try:
        if product.product_id:
            detail = await platform.get_product_detail(product.product_id)
            if detail and not detail.get("error"):
                pid = detail["id"]
                title = detail.get("title") or product.title or pid
                price = detail.get("current_price")
                original = detail.get("original_price")
            else:
                pid = product.product_id
                title = product.title or pid
                price = None
                original = None
        elif product.url:
            pid = product.url.rstrip("/").split("/")[-1].split("?")[0]
            title = product.title or pid
            price = None
            original = None
        else:
            raise HTTPException(status_code=400, detail="Provide product_id or url")

        # Check duplicates
        existing = [p for p in storage.get_products() if p.get("id") == pid and p.get("platform") == product.platform]
        if existing:
            return {"success": False, "message": "Product already tracked", "product": existing[0]}

        config = load_json("config.json", {})
        max_items = config.get("tracking", {}).get("max_items", 50)
        if len(storage.get_products()) >= max_items:
            raise HTTPException(status_code=400, detail=f"Max items ({max_items}) reached")

        record = {
            "id": pid,
            "platform": product.platform,
            "title": title,
            "url": product.url,
            "max_price": product.max_price,
            "min_discount_percent": product.min_discount_percent,
            "size_variant": product.size_variant,
            "current_price": price,
            "original_price": original,
            "claim_percent": (detail or {}).get("claim_percent") or 0,
            "lightning_deal": bool((detail or {}).get("lightning_deal")),
            "watch_for_restock": product.watch_for_restock,
            "added_at": __import__("utils.helpers", fromlist=["now_iso"]).now_iso(),
        }
        await storage.add_product(record)

        # Register restock watcher if requested
        if product.watch_for_restock:
            from services.monitor import monitor
            if monitor and not monitor.restock_watcher.items():
                pass  # watcher polls tracked products in scan loop

        return {"success": True, "product": record}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Add product failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{product_id}")
async def remove_product(product_id: str, platform: str = "flipkart"):
    # Remove by matching id + platform
    products = storage.get_products()
    for p in products:
        if p.get("id") == product_id and p.get("platform") == platform:
            removed = await storage.remove_product(p.get("id"))
            return {"success": removed}
    return {"success": False, "message": "Product not found"}


@router.post("/search")
async def search_products(req: SearchRequest):
    platforms = get_platforms()
    platform = platforms.get(req.platform)
    if not platform:
        raise HTTPException(status_code=404, detail=f"Platform {req.platform} not found")
    results = await platform.search_products(req.query)

    # WP-23: optional price/discount filters so a browse (empty query = whole
    # catalog) or a category search can list ONLY products under a max price
    # and/or at/above a min discount. Semantics match the purchase gates (AND):
    # every threshold that is set must pass.
    if req.max_price is not None or req.min_discount_percent:
        filtered = []
        for p in results:
            price = p.get("current_price")
            discount = p.get("discount_percent") or 0
            if req.max_price is not None and price is not None and price > req.max_price:
                continue
            if req.min_discount_percent and discount < req.min_discount_percent:
                continue
            filtered.append(p)
        results = filtered

    return {"results": results, "count": len(results), "filters": {
        "max_price": req.max_price,
        "min_discount_percent": req.min_discount_percent,
    }}


@router.get("/{product_id}/history")
async def get_history(product_id: str, days: int = 30):
    history = storage.get_price_history(product_id, days)
    return {"product_id": product_id, "history": history}


@router.post("/{product_id}/watch-restock")
async def watch_restock(product_id: str):
    product = await storage.get_product(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    await storage.update_product(product_id, {"watch_for_restock": True})
    return {"success": True}


@router.get("/{platform}/{product_id}")
async def get_product_detail(platform: str, product_id: str):
    """Live product detail + price history (additive, for the detail page)."""
    from platforms.registry import get_platforms

    platform_obj = get_platforms().get(platform)
    if not platform_obj:
        raise HTTPException(status_code=404, detail=f"Platform {platform} not found")

    detail = await platform_obj.get_product_detail(product_id)
    if not detail or detail.get("error"):
        raise HTTPException(status_code=404, detail="Product not found")

    history = storage.get_price_history(product_id, 30)
    return {"product": detail, "history": history}
