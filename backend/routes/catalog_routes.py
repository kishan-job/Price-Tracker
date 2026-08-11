"""Catalog & Compare API routes (additive).

`/api/catalog`           — browse/search the whole catalog across all enabled
                            platforms in ONE call (Store page avoids firing 4
                            per-platform searches on first load).
`/api/catalog/compare`   — search all platforms for a query, group same/similar
                            products (normalized title), and tag the best price.
Both are purely additive — they never modify existing endpoints or storage.
"""
import re
from typing import Dict, List, Optional

from fastapi import APIRouter, HTTPException

from platforms.registry import get_platforms
from utils.logger import logger

router = APIRouter(prefix="/api/catalog", tags=["catalog"])

# Tokens that add noise when grouping the same product across platforms.
_STOPWORDS = {
    "the", "and", "with", "for", "running", "shoes", "shoe", "online", "best",
    "price", "men", "women", "kids", "new", "official", "original", "genuine",
    "buy", "india", "free", "delivery", "black", "white", "grey", "graphite",
    "phantom",
}


def _title_key(title: str) -> str:
    """Normalize a product title into a grouping key.

    Strips parentheticals (colors/sizes/variants), punctuation, and noise words,
    then keeps the first 3 significant tokens — so "Samsung Galaxy S23 5G
    (Phantom Black, 128 GB)" and "Samsung Galaxy S23" group together.
    """
    text = re.sub(r"\(.*?\)", " ", (title or "").lower())
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    tokens = [w for w in text.split() if w not in _STOPWORDS and len(w) > 1]
    return " ".join(tokens[:3])


def _enabled_platforms() -> List:
    return [p for p in get_platforms().values() if p.config.get("enabled", True)]


def _filter(items: List[Dict], query: str = "", max_price: Optional[float] = None,
            min_discount: Optional[float] = None) -> List[Dict]:
    q = (query or "").strip().lower()
    out = []
    for it in items:
        if q and q not in (it.get("title") or "").lower():
            continue
        price = it.get("current_price")
        discount = it.get("discount_percent") or 0
        if max_price is not None and price is not None and price > max_price:
            continue
        if min_discount is not None and discount < min_discount:
            continue
        out.append(it)
    return out


@router.get("")
async def browse_catalog(query: str = "", platform: Optional[str] = None,
                         max_price: Optional[float] = None,
                         min_discount_percent: Optional[float] = None):
    """Browse/search every enabled platform in one call."""
    platforms = _enabled_platforms()
    if platform:
        platforms = [p for p in platforms if p.name == platform]
        if not platforms:
            raise HTTPException(status_code=404, detail=f"Platform {platform} not found")

    results: List[Dict] = []
    for p in platforms:
        try:
            results.extend(await p.search_products(query))
        except Exception as e:
            logger.warning(f"catalog: {p.name} search failed: {e}")

    results = _filter(results, query, max_price, min_discount_percent)
    return {"results": results, "count": len(results), "platforms": [p.name for p in platforms]}


@router.get("/compare")
async def compare(query: str, max_price: Optional[float] = None,
                  min_discount_percent: Optional[float] = None):
    """Search all platforms and group same/similar products side-by-side."""
    if not (query or "").strip():
        return {"query": query, "groups": [], "count": 0}

    items: List[Dict] = []
    for p in _enabled_platforms():
        try:
            items.extend(await p.search_products(query))
        except Exception as e:
            logger.warning(f"catalog/compare: {p.name} search failed: {e}")

    items = _filter(items, query, max_price, min_discount_percent)

    groups: Dict[str, Dict] = {}
    for it in items:
        key = _title_key(it.get("title", ""))
        if not key:
            continue
        g = groups.setdefault(key, {"key": key, "items": []})
        # Keep the first (best) entry per platform so a group shows each platform once.
        seen = {i.get("platform") for i in g["items"]}
        if it.get("platform") not in seen:
            g["items"].append(it)

    out = []
    for g in groups.values():
        best = min(g["items"], key=lambda i: i.get("current_price") or float("inf"))
        out.append({
            "key": g["key"],
            "items": g["items"],
            "best": {
                "platform": best.get("platform"),
                "price": best.get("current_price"),
                "discount_percent": best.get("discount_percent"),
            } if best.get("current_price") is not None else None,
        })

    out.sort(key=lambda g: (g["best"] or {}).get("price") or float("inf"))
    return {"query": query, "groups": out, "count": len(out)}
