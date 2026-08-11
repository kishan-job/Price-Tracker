"""Platform API routes: status, health, token management."""
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from platforms.registry import get_platforms
from utils.constants import CANCEL_WINDOWS
from utils.helpers import load_json, save_json

router = APIRouter(prefix="/api/platforms", tags=["platforms"])


class TokenUpdate(BaseModel):
    token: str
    expires_in_days: int = 7


class TokenRefresh(BaseModel):
    expires_in_days: int = Field(default=7, ge=1, le=365)


def _relative_time(iso_str: Optional[str]) -> str:
    """Convert an ISO timestamp to a short relative-time string."""
    if not iso_str:
        return ""
    try:
        ts = datetime.fromisoformat(iso_str)
    except (ValueError, TypeError):
        return ""
    seconds = int((datetime.utcnow() - ts).total_seconds())
    if seconds < 0:
        seconds = 0
    if seconds < 60:
        return "just now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    days = hours // 24
    return f"{days} day{'s' if days != 1 else ''} ago"


def _last_order_for(platform_name: str) -> Optional[str]:
    """Return the ISO timestamp of the most recent order for a platform, or None."""
    orders = load_json("data/orders.json", [])
    best = None
    for order in orders:
        if order.get("platform") == platform_name:
            ts = order.get("timestamp")
            if ts and (best is None or ts > best):
                best = ts
    return best


@router.get("")
async def list_platforms():
    platforms = get_platforms()
    return {
        "platforms": [{
            "name": name,
            "enabled": bool(p.config.get("enabled", True)),
            "sim_mode": p._is_demo(),
            "base_url": p.base_url,
            "cancel_window_minutes": CANCEL_WINDOWS.get(name, 10),
        } for name, p in platforms.items()]
    }


@router.get("/health")
async def platform_health():
    """Account health monitor: token validity, rate limits, status color."""
    platforms = get_platforms()
    tokens = load_json("data/tokens.json", {})
    result = []

    for name, platform in platforms.items():
        token_data = tokens.get(name, {})
        token = token_data.get("token", "")
        expires_at = token_data.get("expires_at", "")

        # Token expiry (naive local timestamps, consistent with PUT/POST storage)
        if not token:
            expired = True
            days = 0
        else:
            try:
                days = (datetime.fromisoformat(expires_at) - datetime.now()).days if expires_at else 7
            except (ValueError, TypeError):
                days = 7
            expired = days <= 0

        # Rate-limit utilization (read-only: does NOT consume a token-bucket slot)
        rate = await platform.get_rate_limit_status()
        rate_limit_percent = rate["percent_used"]
        rate_limit_state = rate["state"]
        rate_limit_max = rate["max_per_minute"]

        # Status color (blueprint Feature 2)
        if expired:
            status, color = "expired", "🔴"
        elif days < 3:
            status, color = "warning", "🟡"
        elif rate_limit_percent > 80:
            status, color = "warning", "🟡"
        else:
            status, color = "active", "🟢"

        expires_display = None
        if expires_at:
            try:
                expires_display = datetime.fromisoformat(expires_at).strftime("%b %d, %Y")
            except (ValueError, TypeError):
                expires_display = None

        last_order = _last_order_for(name)
        last_order_display = _relative_time(last_order) if last_order else "No orders yet"

        result.append({
            "platform": name,
            "status": status,
            "color": color,
            "token_configured": bool(token),
            "days_until_expiry": max(days, 0),
            "sim_mode": platform._is_demo(),
            "cancel_window_minutes": CANCEL_WINDOWS.get(name, 10),
            "last_check": datetime.utcnow().isoformat(),
            "expires_at": expires_at or None,
            "expires_display": expires_display,
            "rate_limit_percent": rate_limit_percent,
            "rate_limit_state": rate_limit_state,
            "rate_limit_max": rate_limit_max,
            "last_order": last_order,
            "last_order_display": last_order_display,
            "auto_buy_blocked": bool(expired),
        })

    return {"health": result}


@router.put("/{platform_name}/token")
async def update_token(platform_name: str, update: TokenUpdate):
    platforms = get_platforms()
    if platform_name not in platforms:
        raise HTTPException(status_code=404, detail=f"Platform {platform_name} not found")

    tokens = load_json("data/tokens.json", {})
    expires_at = (datetime.now() + timedelta(days=update.expires_in_days)).isoformat()
    tokens[platform_name] = {"token": update.token, "expires_at": expires_at}
    save_json("data/tokens.json", tokens)
    return {"success": True, "platform": platform_name, "expires_at": expires_at}


@router.delete("/{platform_name}/token")
async def clear_token(platform_name: str):
    tokens = load_json("data/tokens.json", {})
    tokens.pop(platform_name, None)
    save_json("data/tokens.json", tokens)
    return {"success": True}


@router.post("/{platform_name}/token/refresh")
async def refresh_token(platform_name: str, refresh: TokenRefresh):
    platforms = get_platforms()
    if platform_name not in platforms:
        raise HTTPException(status_code=404, detail=f"Platform {platform_name} not found")

    tokens = load_json("data/tokens.json", {})
    token_data = tokens.get(platform_name, {})
    if not token_data.get("token"):
        raise HTTPException(status_code=404, detail="No token configured — use Configure to add one first")

    expires_at = (datetime.now() + timedelta(days=refresh.expires_in_days)).isoformat()
    tokens[platform_name] = {"token": token_data["token"], "expires_at": expires_at}
    save_json("data/tokens.json", tokens)
    return {
        "success": True,
        "platform": platform_name,
        "expires_at": expires_at,
        "days_until_expiry": refresh.expires_in_days,
    }


@router.get("/{platform_name}/offers/{product_id}")
async def platform_offers(platform_name: str, product_id: str):
    platforms = get_platforms()
    platform = platforms.get(platform_name)
    if not platform:
        raise HTTPException(status_code=404, detail="Platform not found")
    offers = await platform.get_applicable_offers(product_id)
    return {"offers": offers}


@router.get("/{platform_name}/delivery/{product_id}")
async def check_delivery(platform_name: str, product_id: str, pin: str):
    platforms = get_platforms()
    platform = platforms.get(platform_name)
    if not platform:
        raise HTTPException(status_code=404, detail="Platform not found")
    return await platform.check_delivery(product_id, pin)
