"""Error/Failed Purchase Log API routes."""
from collections import Counter
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel

from services.checkout import checkout_engines
from services.storage import storage
from utils.helpers import get_address_for_platform, load_json

router = APIRouter(prefix="/api/errors", tags=["errors"])

RETRYABLE_REASONS = {"OUT_OF_STOCK", "RATE_LIMIT", "TIMEOUT", "PIN_CODE_NOT_SERVICEABLE"}


def _is_retryable(reason: str) -> bool:
    return reason in RETRYABLE_REASONS


def _augment(errors):
    """Add `retryable` bool to each error record for client consumption."""
    return [{**e, "retryable": _is_retryable(e.get("reason", ""))} for e in errors]


# --- Endpoints (order matters for FastAPI routing) ---

@router.get("/summary")
async def error_summary(days: int = 7):
    """Summary stats: total attempts, success rate, failure reasons."""
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
    errors = storage.get_errors(days)
    all_orders = storage.get_orders()
    orders = [o for o in all_orders if o.get("timestamp", "") > cutoff]
    total = len(errors) + len(orders)
    successful = len(orders)
    failed = len(errors)
    success_rate = round(successful / total * 100, 1) if total > 0 else 0.0
    by_reason = [
        {"reason": r, "count": c}
        for r, c in Counter(e.get("reason", "UNKNOWN") for e in errors).most_common()
    ]
    return {
        "summary": {
            "total_attempts": total,
            "successful": successful,
            "failed": failed,
            "success_rate": success_rate,
            "by_reason": by_reason,
            "retryable_count": sum(1 for e in errors if _is_retryable(e.get("reason", ""))),
            "window_days": days,
        }
    }


@router.get("")
async def list_errors(days: int = 7):
    """List failed attempts with retryable flag."""
    errors = storage.get_errors(days)
    return {"errors": _augment(errors)}


@router.delete("/{error_id}")
async def delete_single_error(error_id: str = Path(...)):
    """Remove a single error by ID."""
    errors = load_json("data/errors.json", [])
    idx = next((i for i, e in enumerate(errors) if e.get("id") == error_id), None)
    if idx is None:
        raise HTTPException(status_code=404, detail=f"Error {error_id} not found")
    errors.pop(idx)
    from utils.helpers import save_json
    save_json("data/errors.json", errors)
    storage._errors = errors
    return {"success": True, "deleted": error_id}


@router.delete("")
async def clear_all_errors():
    """Clear all failed purchase logs."""
    await storage.clear_errors()
    return {"success": True}


class RetryRequest(BaseModel):
    """Optional overrides for a retry (WP-18 address switch)."""
    address_index: Optional[int] = None  # index into config.delivery.addresses


@router.post("/{error_id}/retry")
async def retry_error(error_id: str = Path(...), payload: Optional[RetryRequest] = None):
    """Re-attempt a failed purchase for a given error record.

    By default retries with the global default address. Pass `address_index`
    (from the Change-Address picker) to retry with a different saved address —
    this is how a PIN_CODE_NOT_SERVICEABLE failure is retried.
    """
    errors = load_json("data/errors.json", [])
    error = next((e for e in errors if e.get("id") == error_id), None)
    if not error:
        raise HTTPException(status_code=404, detail=f"Error {error_id} not found")

    product = await storage.get_product(error.get("product_id", ""))
    if not product:
        raise HTTPException(status_code=404, detail="Product not found — cannot retry")

    platform_name = error.get("platform", "")
    if platform_name not in checkout_engines:
        raise HTTPException(status_code=404, detail=f"No checkout engine for {platform_name}")

    config = load_json("config.json", {})
    # WP-21 integration: a plain retry uses the platform's per-platform default
    # (falling back to the global default). An explicit address_index overrides.
    address = get_address_for_platform(config, platform_name)
    if payload and payload.address_index is not None:
        addresses = (config.get("delivery") or {}).get("addresses") or []
        if not isinstance(addresses, list) or not (0 <= payload.address_index < len(addresses)):
            raise HTTPException(status_code=400, detail="Invalid address_index — address not found")
        address = addresses[payload.address_index]
    payment = config.get("payment", {"method": "COD"})
    size = error.get("details", {}).get("size")

    try:
        result = await checkout_engines[platform_name].buy_single(
            product, address, payment, size=size
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Retry failed: {exc}")

    address_index = payload.address_index if payload else None
    if result.get("success"):
        # Remove the original error on success
        errors = load_json("data/errors.json", [])
        errors = [e for e in errors if e.get("id") != error_id]
        from utils.helpers import save_json
        save_json("data/errors.json", errors)
        storage._errors = errors
        return {"success": True, "message": "Retry succeeded — order placed",
                "order": result.get("order"), "address_index": address_index}
    else:
        return {
            "success": False,
            "reason": result.get("reason"),
            "stage": result.get("stage"),
            "message": "Retry failed — new failure logged",
            "address_index": address_index,
            "still_unserviceable": result.get("reason") == "PIN_CODE_NOT_SERVICEABLE",
        }
