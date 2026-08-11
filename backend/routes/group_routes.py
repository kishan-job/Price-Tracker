"""Grouped purchases API routes."""
from typing import Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

import services.group_manager as gm
from services.storage import storage

router = APIRouter(prefix="/api/groups", tags=["groups"])


class GroupItemAdd(BaseModel):
    product_id: str
    platform: str
    current_price: Optional[float] = None
    title: Optional[str] = None
    category: Optional[str] = None
    size_variant: Optional[str] = None


class GroupApproval(BaseModel):
    approved: bool


def _gm():
    """Lazy-access the group manager singleton."""
    if gm.group_manager is None:
        from services.group_manager import GroupedPurchaseManager
        from platforms.registry import get_platforms
        from utils.helpers import load_json
        gm.init_group_manager(get_platforms(), load_json("config.json", {}))
    return gm.group_manager


@router.get("/status")
async def group_status():
    return {
        "enabled": _gm().enabled,
        "mode": _gm().mode,
        "pool": _gm().get_pool_status(),
        "pending_groups": _gm().get_pending_groups(),
        "matching_items": _gm().get_matching_items(),
    }


@router.post("/pool/add")
async def add_to_pool(item: GroupItemAdd):
    product = {
        "id": item.product_id,
        "platform": item.platform,
        "title": item.title or item.product_id,
        "category": item.category,
        "size_variant": item.size_variant,
        "current_price": item.current_price,
    }
    result = await _gm().add_item_to_pool(product, item.platform)
    return result


@router.post("/{group_id}/approve")
async def approve_group(group_id: str, approval: GroupApproval):
    result = await _gm().approve_group(group_id, approval.approved)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result)
    return result


@router.post("/{group_id}/decline")
async def decline_group(group_id: str):
    result = await _gm().approve_group(group_id, False)
    if not result.get("success") and result.get("error") not in ("Group not found",):
        raise HTTPException(status_code=400, detail=result)
    return result


@router.delete("/pool")
async def clear_pool():
    await _gm().clear_pool()
    return {"success": True}


@router.post("/clear")
async def clear_group_pool():
    await _gm().clear_pool()
    return {"success": True, "pool": _gm().get_pool_status()}
