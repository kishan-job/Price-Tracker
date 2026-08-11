"""Configuration API routes."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Any, Dict, List, Optional

from utils.helpers import get_default_address, load_json, save_json

router = APIRouter(prefix="/api/config", tags=["config"])

# Platforms that support per-platform delivery-address defaults (WP-10).
PLATFORMS = ("flipkart", "amazon", "myntra", "ajio")


def _reload_runtime() -> None:
    """Push saved config.json into the running singletons.

    The monitor, group manager, notification service, and checkout engines all
    cache config in memory at startup. Without this, dashboard settings changes
    wouldn't take effect until the server restarted.
    """
    from services.checkout import checkout_engines
    from services.group_manager import group_manager
    from services.monitor import monitor
    from services.notifications import notifications
    if monitor:
        monitor.reload_config()
    if group_manager:
        group_manager.reload_config()
    notifications.reload_config()
    for engine in checkout_engines.values():
        engine.reload_config()


class TrackingUpdate(BaseModel):
    categories: Optional[List[str]] = None
    brands: Optional[List[str]] = None
    size_matrix: Optional[Dict] = None
    price_thresholds: Optional[Dict] = None
    max_items: Optional[int] = None


class AddressUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pin_code: Optional[str] = None
    phone: Optional[str] = None
    is_default: Optional[bool] = None


class PlatformDefaultUpdate(BaseModel):
    address_index: int


class PipelineUpdate(BaseModel):
    mode: Optional[str] = None


class NotificationsUpdate(BaseModel):
    sound_enabled: Optional[bool] = None
    sound_volume: Optional[int] = None
    desktop_enabled: Optional[bool] = None
    desktop_show_details: Optional[bool] = None
    desktop_show_history: Optional[bool] = None
    event_toggles: Optional[Dict] = None
    telegram_enabled: Optional[bool] = None
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    whatsapp_enabled: Optional[bool] = None
    whatsapp_webhook_url: Optional[str] = None
    webhook_url: Optional[str] = None
    webhook_enabled: Optional[bool] = None
    threshold_alerts: Optional[Dict] = None


@router.get("")
async def get_config():
    return load_json("config.json", {})


def _enforce_default_rule(addresses: List[Dict]) -> None:
    """Enforce is_default exclusivity: at most one flagged, non-empty lists keep one.

    Legacy addresses carry no is_default flag, so a list with zero flags promotes
    addresses[0] to default (the pre-existing first-address-is-default behavior).
    """
    if not addresses:
        return
    default_indices = [i for i, addr in enumerate(addresses) if addr.get("is_default")]
    if not default_indices:
        addresses[0]["is_default"] = True
    elif len(default_indices) > 1:
        for i in default_indices[1:]:
            addresses[i]["is_default"] = False


def _sync_pin_code(config: Dict) -> None:
    """Mirror the default address pin_code into the legacy delivery.pin_code."""
    delivery = config.setdefault("delivery", {})
    delivery["pin_code"] = get_default_address(config).get("pin_code", "")


def _renormalize_platform_defaults(delivery: Dict, removed_index: int) -> None:
    """Fix platform_defaults indices after one address has been removed.

    Platform overrides pointing at the removed slot lose their mapping (that
    address is gone); overrides pointing past it shift down by one so they keep
    referencing the same address. Stale entries (non-int or out-of-range after
    the shift) are dropped defensively so no platform ever resolves to the wrong
    address.
    """
    addresses = delivery.get("addresses") or []
    platform_defaults = delivery.get("platform_defaults")
    if not isinstance(platform_defaults, dict):
        return
    for platform, stored in list(platform_defaults.items()):
        if not isinstance(stored, int):
            platform_defaults.pop(platform, None)
        elif stored == removed_index:
            platform_defaults.pop(platform, None)
        elif stored > removed_index:
            new_index = stored - 1
            if new_index < len(addresses):
                platform_defaults[platform] = new_index
            else:
                platform_defaults.pop(platform, None)


@router.get("/addresses")
async def get_addresses():
    config = load_json("config.json", {})
    addresses = config.get("delivery", {}).get("addresses", [])
    return {
        "success": True,
        "addresses": addresses,
        "default_address": get_default_address(config),
    }


@router.post("/addresses", status_code=201)
async def add_address(update: AddressUpdate):
    data = update.model_dump(exclude_none=True)
    if not data.get("name") or not data.get("pin_code"):
        raise HTTPException(status_code=400, detail="name and pin_code are required")
    for key in ("address", "city", "state"):
        data.setdefault(key, "")
    data.setdefault("phone", "")
    data.setdefault("is_default", False)

    config = load_json("config.json", {})
    delivery = config.get("delivery") or {}
    addresses = delivery.get("addresses")
    if not isinstance(addresses, list):
        addresses = []

    # Newly-flagged default wins over any existing default.
    if data.get("is_default"):
        for addr in addresses:
            addr["is_default"] = False
    addresses.append(data)
    _enforce_default_rule(addresses)

    delivery["addresses"] = addresses
    config["delivery"] = delivery
    _sync_pin_code(config)
    save_json("config.json", config)
    _reload_runtime()
    return {"success": True, "address": data, "addresses": addresses}


@router.put("/addresses/{index}")
async def update_address(index: int, update: AddressUpdate):
    config = load_json("config.json", {})
    delivery = config.get("delivery") or {}
    addresses = delivery.get("addresses")
    if not isinstance(addresses, list) or index < 0 or index >= len(addresses):
        raise HTTPException(status_code=404, detail="Address not found")

    data = update.model_dump(exclude_none=True)
    # Explicitly-flagged default wins over any other default.
    if data.get("is_default"):
        for i, addr in enumerate(addresses):
            if i != index:
                addr["is_default"] = False
    addresses[index] = {**addresses[index], **data}
    _enforce_default_rule(addresses)

    delivery["addresses"] = addresses
    config["delivery"] = delivery
    _sync_pin_code(config)
    save_json("config.json", config)
    _reload_runtime()
    return {"success": True, "address": addresses[index], "addresses": addresses}


@router.delete("/addresses/{index}")
async def delete_address(index: int):
    config = load_json("config.json", {})
    delivery = config.get("delivery") or {}
    addresses = delivery.get("addresses")
    if not isinstance(addresses, list) or index < 0 or index >= len(addresses):
        raise HTTPException(status_code=404, detail="Address not found")

    addresses.pop(index)
    _renormalize_platform_defaults(delivery, index)
    _enforce_default_rule(addresses)

    delivery["addresses"] = addresses
    config["delivery"] = delivery
    _sync_pin_code(config)
    save_json("config.json", config)
    _reload_runtime()
    return {"success": True, "addresses": addresses}


@router.get("/addresses/platform-defaults")
async def get_platform_defaults():
    """Return the stored per-platform default address indices.

    Values are raw indices into delivery.addresses; the frontend resolves them
    against its own address list so it can render names/pins.
    """
    config = load_json("config.json", {})
    delivery = config.get("delivery") or {}
    platform_defaults = delivery.get("platform_defaults") or {}
    return {"success": True, "platform_defaults": platform_defaults}


@router.put("/addresses/platform-defaults/{platform}")
async def set_platform_default(platform: str, update: PlatformDefaultUpdate):
    """Point a platform at one of the saved addresses (by index)."""
    if platform not in PLATFORMS:
        raise HTTPException(status_code=404, detail=f"Unknown platform '{platform}'")
    config = load_json("config.json", {})
    delivery = config.setdefault("delivery", {})
    addresses = delivery.get("addresses")
    if (not isinstance(addresses, list)
            or update.address_index < 0 or update.address_index >= len(addresses)):
        raise HTTPException(status_code=400, detail="Invalid address index")
    platform_defaults = delivery.setdefault("platform_defaults", {})
    platform_defaults[platform] = update.address_index
    save_json("config.json", config)
    _reload_runtime()
    return {"success": True, "platform_defaults": platform_defaults}


@router.delete("/addresses/platform-defaults/{platform}")
async def delete_platform_default(platform: str):
    """Clear a platform's per-platform default (falls back to global default)."""
    if platform not in PLATFORMS:
        raise HTTPException(status_code=404, detail=f"Unknown platform '{platform}'")
    config = load_json("config.json", {})
    delivery = config.get("delivery") or {}
    platform_defaults = delivery.get("platform_defaults") or {}
    platform_defaults.pop(platform, None)
    delivery["platform_defaults"] = platform_defaults
    config["delivery"] = delivery
    save_json("config.json", config)
    _reload_runtime()
    return {"success": True, "platform_defaults": platform_defaults}


@router.put("/tracking")
async def update_tracking(update: TrackingUpdate):
    config = load_json("config.json", {})
    tracking = config.get("tracking", {})
    data = update.model_dump(exclude_none=True)
    for key, value in data.items():
        tracking[key] = value
    config["tracking"] = tracking
    save_json("config.json", config)
    _reload_runtime()
    return {"success": True, "tracking": tracking}


@router.put("/pipeline")
async def update_pipeline(update: PipelineUpdate):
    config = load_json("config.json", {})
    pipeline = config.get("pipeline", {})
    if update.mode:
        pipeline["mode"] = update.mode
    config["pipeline"] = pipeline
    save_json("config.json", config)
    _reload_runtime()
    return {"success": True, "pipeline": pipeline}


@router.put("/notifications")
async def update_notifications(update: NotificationsUpdate):
    config = load_json("config.json", {})
    notifications_cfg = config.get("notifications", {})
    data = update.model_dump(exclude_none=True)
    for key, value in data.items():
        notifications_cfg[key] = value
    config["notifications"] = notifications_cfg
    save_json("config.json", config)
    _reload_runtime()
    return {"success": True, "notifications": notifications_cfg}


@router.put("/full")
async def update_full_config(config: Dict):
    save_json("config.json", config)
    _reload_runtime()
    return {"success": True, "config": config}
