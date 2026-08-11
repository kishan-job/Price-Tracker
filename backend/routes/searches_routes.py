"""Saved search & alert API routes (additive).

Persists named searches in `data/searches.json`. A saved search is a store
filter (query + platform + price/discount thresholds) the user can re-run on
demand (`POST /api/searches/{id}/run`). When a run discovers matches beyond
what the previous run saw, a `SEARCH_ALERT` is broadcast over the WebSocket
so the dashboard can toast "New match for saved search <name>".

Purely additive — it introduces a new storage file and never touches existing
endpoints.
"""
import asyncio
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from platforms.registry import get_platforms
from services.websocket import manager
from utils.helpers import generate_id, load_json, now_iso, save_json
from utils.logger import logger

router = APIRouter(prefix="/api/searches", tags=["searches"])

SEARCHES_FILE = "data/searches.json"


def _load() -> List[dict]:
    return load_json(SEARCHES_FILE, [])


def _save(searches: List[dict]) -> None:
    save_json(SEARCHES_FILE, searches)


class SearchCreate(BaseModel):
    name: str
    query: str = ""
    platform: Optional[str] = None  # None / "all" = every enabled platform
    max_price: Optional[float] = None
    min_discount_percent: Optional[float] = None
    notify: bool = True


class SearchUpdate(BaseModel):
    notify: Optional[bool] = None
    name: Optional[str] = None


async def _run_search(entry: dict) -> List[dict]:
    """Execute a saved search across its platform(s) and return fresh matches."""
    platforms = get_platforms().values()
    if entry.get("platform") and entry["platform"] != "all":
        platforms = [p for p in platforms if p.name == entry["platform"]]

    results: List[dict] = []
    for p in platforms:
        if not p.config.get("enabled", True):
            continue
        try:
            items = await p.search_products(entry.get("query", ""))
        except Exception as e:
            logger.warning(f"search run {entry.get('id')} on {p.name} failed: {e}")
            continue
        max_price = entry.get("max_price")
        min_discount = entry.get("min_discount_percent")
        for it in items:
            price = it.get("current_price")
            discount = it.get("discount_percent") or 0
            if max_price is not None and price is not None and price > max_price:
                continue
            if min_discount and discount < min_discount:
                continue
            results.append(it)
    return results


@router.get("")
async def list_searches():
    return {"searches": _load()}


@router.post("")
async def create_search(req: SearchCreate):
    searches = _load()
    entry = {
        "id": generate_id("SRCH"),
        "name": req.name or req.query or "Untitled search",
        "query": req.query or "",
        "platform": req.platform,
        "max_price": req.max_price,
        "min_discount_percent": req.min_discount_percent,
        "notify": req.notify,
        "last_run_at": None,
        "last_match_count": 0,
        "created_at": now_iso(),
    }
    searches.insert(0, entry)
    _save(searches)
    return {"success": True, "search": entry}


@router.delete("/{search_id}")
async def delete_search(search_id: str):
    searches = _load()
    remaining = [s for s in searches if s.get("id") != search_id]
    if len(remaining) == len(searches):
        raise HTTPException(status_code=404, detail="Search not found")
    _save(remaining)
    return {"success": True}


@router.patch("/{search_id}")
async def update_search(search_id: str, req: SearchUpdate):
    searches = _load()
    for s in searches:
        if s.get("id") == search_id:
            if req.notify is not None:
                s["notify"] = req.notify
            if req.name is not None:
                s["name"] = req.name
            _save(searches)
            return {"success": True, "search": s}
    raise HTTPException(status_code=404, detail="Search not found")


@router.post("/{search_id}/run")
async def run_search(search_id: str):
    searches = _load()
    entry = next((s for s in searches if s.get("id") == search_id), None)
    if not entry:
        raise HTTPException(status_code=404, detail="Search not found")

    prev_count = int(entry.get("last_match_count") or 0)
    results = await _run_search(entry)
    now = now_iso()
    new_count = max(0, len(results) - prev_count)
    entry["last_run_at"] = now
    entry["last_match_count"] = len(results)
    _save(searches)

    if entry.get("notify") and new_count > 0:
        await manager.broadcast("SEARCH_ALERT", {
            "search_id": search_id,
            "name": entry.get("name"),
            "new_matches": new_count,
            "total_matches": len(results),
            "query": entry.get("query", ""),
        })

    return {
        "success": True,
        "search": entry,
        "results": results,
        "count": len(results),
        "new_matches": new_count,
    }


async def poll_saved_searches(interval_seconds: float = 300.0) -> None:
    """Background loop: periodically re-run notify-enabled saved searches.

    Started from the server lifespan; best-effort and self-healing (each cycle
    wraps its work in try/except). Emits SEARCH_ALERT when new matches appear.
    """
    while True:
        try:
            for entry in _load():
                if not entry.get("notify"):
                    continue
                await run_search(entry.get("id"))
        except Exception as e:
            logger.warning(f"saved-search poll error: {e}")
        await asyncio.sleep(max(10.0, interval_seconds))
