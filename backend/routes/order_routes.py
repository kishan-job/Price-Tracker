"""Orders API routes: list, cancel, export, summary."""
import json
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from services.storage import storage
from utils.helpers import format_inr

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.get("")
async def list_orders(status: Optional[str] = None):
    orders = storage.get_orders(status=status)
    return {"orders": orders, "count": len(orders)}


@router.get("/summary")
async def order_summary():
    orders = storage.get_orders()
    placed = [o for o in orders if o.get("status") == "PLACED"]
    cancelled = [o for o in orders if o.get("status") == "CANCELLED"]
    total_spent = sum(o.get("purchase_price") or 0 for o in placed)
    total_original = sum(o.get("original_price") or 0 for o in placed)
    total_saved = max(total_original - total_spent, 0)

    # Breakdown by platform
    by_platform = {}
    for o in placed:
        by_platform.setdefault(o.get("platform", "unknown"), {
            "count": 0, "spent": 0.0
        })
        by_platform[o["platform"]]["count"] += 1
        by_platform[o["platform"]]["spent"] += o.get("purchase_price") or 0

    return {
        "total_orders": len(orders),
        "placed": len(placed),
        "cancelled": len(cancelled),
        "failed": len([o for o in orders if o.get("status") == "FAILED"]),
        "total_spent": total_spent,
        "total_saved": total_saved,
        "average_discount": round(total_saved / total_original * 100, 1) if total_original else 0,
        "by_platform": by_platform,
    }


@router.get("/export")
async def export_orders():
    orders = storage.get_orders()
    csv_lines = ["order_id,platform,product_name,original_price,purchase_price,status,timestamp"]
    for o in orders:
        csv_lines.append(
            f"{o.get('order_id','')},{o.get('platform','')},"
            f"\"{o.get('product_name','').replace(chr(34),chr(34)*2)}\","
            f"{o.get('original_price','')},{o.get('purchase_price','')},"
            f"{o.get('status','')},{o.get('timestamp','')}"
        )
    return Response(
        content="\n".join(csv_lines),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=orders.csv"},
    )


@router.post("/cancel/{order_id}")
async def cancel_order(order_id: str):
    from services.checkout import get_engine_for_order

    engine = await get_engine_for_order(order_id)
    if not engine:
        raise HTTPException(status_code=404, detail="Order not found / engine unavailable")
    result = await engine.cancel(order_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Cancellation failed"))
    return result


@router.get("/{order_id}")
async def get_order(order_id: str):
    """Single-order detail (additive) — order, engine, image, refund fields."""
    from services.checkout import get_engine_for_order

    order = await storage.get_order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    engine = await get_engine_for_order(order_id)
    platform = engine.platform if engine else None

    if order.get("status") == "CANCELLED":
        order["refund_amount"] = None if order.get("payment_method") == "COD" else order.get("purchase_price")
        order["refund_note"] = "No refund (COD)" if order.get("payment_method") == "COD" else "Refund initiated"

    return {
        "order": order,
        "platform_name": order.get("platform"),
        "cancellable": order.get("cancellable", False),
        "cancel_window_minutes": order.get("cancellation_window_minutes")
                            or (platform.cancel_window_minutes if platform else None),
    }
