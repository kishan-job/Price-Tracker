"""EcomPriceTracker - FastAPI backend server.

Launches the REST API, WebSocket broadcast channel, and the background
monitoring service for the e-commerce price tracking dashboard.
"""
import asyncio
import os
from contextlib import asynccontextmanager
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from platforms.registry import close_platforms, get_platforms
from routes import accounts_routes, catalog_routes, config_routes, coupon_routes, deal_routes, error_routes, group_routes, order_routes, payment_routes, platform_routes, product_routes, searches_routes, watchlist_routes, wishlist_routes
from services.checkout import CheckoutEngine, checkout_engines
from services.cod_guard import cod_guard, resolve_payment
from services.group_manager import init_group_manager
from services.monitor import init_monitor
from services.websocket import manager
from utils.constants import STATIC_DIR
from utils.helpers import load_json
from utils.logger import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: create platform adapters, engines, monitor. Shutdown: cleanup."""
    config = load_json("config.json", {})
    platforms = get_platforms()

    # WP-19: re-seed COD velocity from PLACED COD orders so the guard survives
    # restarts (in-memory state by design).
    from services.storage import storage
    cod_guard.reset()
    cod_window = float(config.get("payment", {}).get("cod_velocity", {}).get("window_minutes", 180))
    cod_guard.load_from_orders(storage.get_orders(), cod_window)

    # Build checkout engines per platform
    for name, platform in platforms.items():
        checkout_engines[name] = CheckoutEngine(platform, config)

    # Init monitor + group manager singletons
    monitor = init_monitor(platforms, checkout_engines)
    group_manager = init_group_manager(platforms, config)

    # Start monitoring if enabled
    if config.get("monitoring", {}).get("enabled", True):
        asyncio.create_task(monitor.start())

    # Saved-search polling (additive): re-run notify-enabled searches and
    # broadcast SEARCH_ALERT when new matches appear.
    if config.get("monitoring", {}).get("enabled", True):
        poll_interval = float(config.get("monitoring", {}).get("searches_poll_seconds", 300))
        asyncio.create_task(searches_routes.poll_saved_searches(poll_interval))

    logger.info(f"Server ready. Platforms: {list(platforms.keys())}")
    yield

    # Shutdown
    if monitor and monitor.is_running:
        await monitor.stop()
    await close_platforms()
    logger.info("Server shutdown complete")


app = FastAPI(
    title="EcomPriceTracker",
    description="E-Commerce Price Tracking & Auto-Purchase System",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS for local dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routes
app.include_router(config_routes.router)
app.include_router(coupon_routes.router)
app.include_router(product_routes.router)
app.include_router(order_routes.router)
app.include_router(platform_routes.router)
app.include_router(error_routes.router)
app.include_router(group_routes.router)
app.include_router(deal_routes.router)
app.include_router(watchlist_routes.router)
app.include_router(payment_routes.router)
app.include_router(wishlist_routes.router)
app.include_router(catalog_routes.router)
app.include_router(searches_routes.router)
app.include_router(accounts_routes.router)


@app.get("/")
async def root():
    return {
        "app": "EcomPriceTracker",
        "version": "1.0.0",
        "status": "running",
        "dashboard": "/dashboard",
        "docs": "/docs",
    }


@app.get("/api/health")
async def health():
    from services.monitor import monitor
    return {
        "status": "ok",
        "monitor_running": bool(monitor and monitor.is_running),
        "monitor_paused": bool(monitor and monitor.is_paused),
        "tracked_products": len(__import__("services.storage", fromlist=["storage"]).storage.get_products()),
    }


# ---------- Monitor control ----------
@app.post("/api/monitor/pause")
async def pause_monitor():
    from services.monitor import monitor
    if monitor:
        monitor.set_paused(True)
        return {"success": True, "paused": True}
    return {"success": False, "error": "Monitor not initialized"}


@app.post("/api/monitor/resume")
async def resume_monitor():
    from services.monitor import monitor
    if monitor:
        monitor.set_paused(False)
        return {"success": True, "paused": False}
    return {"success": False, "error": "Monitor not initialized"}


@app.post("/api/monitor/emergency-stop")
async def emergency_stop():
    """Emergency stop: switch AUTO_BUY -> LIST_ONLY immediately."""
    from services.monitor import monitor
    if monitor:
        monitor.emergency_stop_autobuy()
        return {"success": True, "message": "AUTO_BUY disabled (switched to LIST_ONLY)"}
    return {"success": False, "error": "Monitor not initialized"}


# ---------- Quick Actions (WP-8) ----------
class TestCheckoutRequest(BaseModel):
    """Optional request body for the simulated test checkout."""
    product_id: Optional[str] = None
    platform: Optional[str] = None
    quantity: int = 1


@app.post("/api/monitor/test-checkout")
async def test_checkout(payload: Optional[TestCheckoutRequest] = None):
    """Run a simulated test checkout — no real purchase, no order recorded.

    Walks the same pre-purchase gates as a live buy (child-variant inventory,
    pin-code delivery, price verification, cart + gatekeeper, bank offers) and
    then executes the platform's simulated checkout. The resulting order is
    discarded: it is never written to storage and no NEW_ORDER alert fires.
    """
    from services.storage import storage
    from services.validators import (
        check_bank_offer,
        check_size_availability,
        validate_cart_total,
        validate_delivery_pin,
        verify_price,
    )
    from services.websocket import manager
    from utils.helpers import get_address_for_platform, get_default_address

    body = payload or TestCheckoutRequest()
    config = load_json("config.json", {})

    # Resolve the product under test (explicit id wins, else first tracked).
    if body.product_id:
        product = await storage.get_product(body.product_id)
    else:
        products = storage.get_products(body.platform or None)
        product = products[0] if products else None
    if not product:
        raise HTTPException(status_code=404, detail="No tracked product to test — add a product first")

    platform_name = product.get("platform")
    engine = checkout_engines.get(platform_name)
    if not engine:
        raise HTTPException(status_code=404, detail=f"No checkout engine for platform '{platform_name}'")
    platform = engine.platform

    address = get_address_for_platform(config, platform_name)
    payment = config.get("payment", {"method": "COD"})
    size = product.get("size_variant")
    thresholds = config.get("tracking", {}).get("price_thresholds", {})
    max_price = thresholds.get("max_price") or product.get("max_price")

    stages: List[Dict] = []

    def _record(stage: str, passed: bool, **extra) -> None:
        entry = {"stage": stage, "passed": bool(passed)}
        entry.update(extra)
        stages.append(entry)

    # 1. Child-variant inventory check (phantom stock trap)
    try:
        inventory = await platform.check_inventory(product["id"], size)
        inv = check_size_availability(inventory, size)
        _record("inventory", inv["valid"], reason=inv.get("reason"),
                data={"inventory_status": inventory.get("inventory_status"), "size": size})
    except Exception as e:
        _record("inventory", False, error=str(e))

    # 2. Pin-code delivery check (silent checkout failure trap)
    try:
        delivery = await platform.check_delivery(product["id"], address.get("pin_code", ""))
        pin = validate_delivery_pin(delivery)
        _record("delivery_pin", pin["valid"], reason=pin.get("reason"),
                data={"serviceable": delivery.get("serviceable"), "pin_code": address.get("pin_code", "")})
    except Exception as e:
        _record("delivery_pin", False, error=str(e))

    # 3. Price verification (price change mid-checkout guard)
    try:
        expected = product.get("current_price") or 0
        current = await platform.get_current_price(product["id"]) or 0
        price = verify_price(expected, current,
                             config.get("pipeline", {}).get("price_tolerance_percent", 0))
        _record("price", price["verified"], reason=price.get("reason"),
                data={"expected": expected, "current": current, "change_percent": price.get("change_percent")})
    except Exception as e:
        _record("price", False, error=str(e))

    # 4. Add to cart + live total + gatekeeper (bundle coupon failure trap)
    cart = None
    try:
        cart = await platform.add_to_cart(product["id"], quantity=max(1, body.quantity), size=size)
        if not cart.get("success"):
            _record("cart", False, reason="CART_ADD_FAILED", data=cart)
        else:
            cart_total = await platform.get_cart_total(cart["cart_id"])
            gate = validate_cart_total(cart_total, max_price)
            _record("cart_gatekeeper", gate["valid"], reason=gate.get("reason"),
                    data={"cart_id": cart["cart_id"], "cart_total": cart_total, "limit": max_price})
            if not gate["valid"]:
                try:
                    await platform.cancel_order(cart.get("cart_id", ""))  # best-effort cleanup
                except Exception:
                    pass
    except Exception as e:
        _record("cart", False, error=str(e))

    # 5. Bank offer check (card discount trap)
    try:
        offers = await platform.get_applicable_offers(product["id"])
        cards = config.get("payment", {}).get("saved_cards", [])
        offer_check = check_bank_offer(offers, cards)
        _record("bank_offers", True,
                data={"applicable": offer_check["applicable"],
                      "missed_best_offer": offer_check["missed_best_offer"]})
    except Exception as e:
        _record("bank_offers", False, error=str(e))

    # 6. Simulated checkout (only when every gate passed)
    checkout_sim = None
    all_passed = all(s.get("passed") for s in stages)
    if all_passed and cart and cart.get("success"):
        try:
            # WP-19: the simulated checkout honors the COD velocity guard too.
            guard = resolve_payment(config, payment)
            if guard["blocked"]:
                checkout_sim = {"success": False, "reason": "COD_VELOCITY_BLOCKED",
                                "message": "No COD velocity left on any account and no prepaid card"}
            else:
                checkout_sim = await platform.checkout(cart["cart_id"], address, guard["payment"])
                if guard["account"]:
                    checkout_sim["account"] = guard["account"]
                if guard["fallback_used"]:
                    checkout_sim["cod_fallback_used"] = True
        except Exception as e:
            checkout_sim = {"success": False, "error": str(e)}
        _record("checkout", bool(checkout_sim.get("success")), data=checkout_sim)

    result = {
        "success": True,
        "simulated": True,
        "order_recorded": False,
        "message": "Test checkout complete — no real order was placed.",
        "product": {
            "id": product["id"],
            "title": product.get("title"),
            "platform": platform_name,
        },
        "all_gates_passed": all(s.get("passed") for s in stages),
        "checkout": checkout_sim,
        "stages": stages,
    }
    await manager.broadcast("TEST_CHECKOUT", result)
    return result


# ---------- Manual approval buy (WP-23) ----------
class ApproveBuyRequest(BaseModel):
    """Body for a manual-mode 'Buy Now' — resolves a fresh product server-side
    and runs the full 8-gate checkout (inventory, pin, price, cart, bank offer,
    COD velocity) exactly like an AUTO_BUY would."""
    platform: str
    product_id: str
    size: Optional[str] = None


@app.post("/api/approve-buy")
async def approve_buy(req: ApproveBuyRequest):
    """Execute a manual buy from the manual-approval grid or the wishlist.

    Re-resolves the product from the platform catalog (fresh price/image), runs
    buy_single() — the same validated checkout an AUTO_BUY uses — and broadcasts
    the resulting NEW_ORDER / PURCHASE_FAILED over the dashboard WebSocket.
    """
    from services.storage import storage
    from services.websocket import manager

    engine = checkout_engines.get(req.platform)
    if not engine:
        raise HTTPException(status_code=404, detail=f"No checkout engine for platform '{req.platform}'")

    platform = engine.platform
    detail = await platform.get_product_detail(req.product_id)
    if not detail or detail.get("error"):
        raise HTTPException(status_code=404, detail="Product not found")

    result = await engine.buy_single(detail, size=req.size)
    if result.get("success"):
        await manager.broadcast("NEW_ORDER", result["order"])
        return {"success": True, "order": result["order"], "stage": result.get("stage")}
    await manager.broadcast("PURCHASE_FAILED", {
        "reason": result.get("reason", "CHECKOUT_FAILED"),
        "message": result.get("details", {}).get("message", ""),
        "platform": req.platform,
        "product_id": req.product_id,
        "product_name": detail.get("title"),
        "timestamp": __import__("utils.helpers", fromlist=["now_iso"]).now_iso(),
    })
    return {"success": False, "reason": result.get("reason"), "stage": result.get("stage"),
            "details": result.get("details")}


@app.post("/api/notifications/test")
async def test_notification():
    """Send a test alert through every configured notification channel.

    Fires sound, desktop, and webhook (if configured) via the NotificationService
    and reports which channels are active so the dashboard can confirm setup.
    """
    from services.notifications import notifications
    from services.websocket import manager

    notifications.reload_config()
    await notifications.notify(
        "TEST_ALERT",
        "Test Notification",
        "This is a test alert from EcomPriceTracker — alerts are working.",
        {"source": "quick-actions", "test": True},
    )

    config = load_json("config.json", {})
    n = config.get("notifications", {})
    channels = {
        "sound": bool(n.get("sound_enabled", True)),
        "desktop": bool(n.get("desktop_enabled", True)),
        "telegram": bool(n.get("telegram_enabled", False)) and bool(n.get("telegram_bot_token", "")) and bool(n.get("telegram_chat_id", "")),
        "whatsapp": bool(n.get("whatsapp_enabled", False)) and bool(n.get("whatsapp_webhook_url", "")),
        "webhook": bool(n.get("webhook_enabled", False)) and bool(n.get("webhook_url", "")),
    }
    await manager.broadcast("TEST_ALERT", channels)

    return {
        "success": True,
        "message": "Test notification sent",
        "channels": channels,
    }


# ---------- Price-change approvals (WP-17 / Scenario 9) ----------
class PriceApprovalResolve(BaseModel):
    decision: str  # "approve" | "abort" | "notify"


@app.get("/api/price-approvals")
async def list_price_approvals():
    """Return pending price-change approvals so the dashboard can rehydrate
    its approval cards on page reload."""
    from services.checkout import checkout_engines
    pending = []
    for engine in checkout_engines.values():
        pending.extend(engine.get_pending_price_approvals())
    return {"success": True, "approvals": pending}


@app.post("/api/price-approvals/{approval_id}/resolve")
async def resolve_price_approval(approval_id: str, payload: PriceApprovalResolve):
    """Resolve a pending price-change approval: approve / abort / notify."""
    from services.checkout import checkout_engines
    for engine in checkout_engines.values():
        result = await engine.resolve_price_approval(approval_id, payload.decision)
        if result.get("found"):
            if not result.get("success"):
                raise HTTPException(status_code=400, detail=result)
            return result
    raise HTTPException(status_code=404, detail={"error": "Approval not found or expired"})


# ---------- WebSocket ----------
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Receive control messages from the dashboard
            data = await websocket.receive_text()
            if data == "ping":
                await manager.broadcast_to(websocket, "pong", "ok")
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
    except Exception as e:
        logger.debug(f"WebSocket error: {e}")
        await manager.disconnect(websocket)


# Serve dashboard
if os.path.isdir(STATIC_DIR):
    app.mount("/dashboard", StaticFiles(directory=STATIC_DIR, html=True), name="dashboard")


def main() -> None:
    import uvicorn
    config = load_json("config.json", {})
    host = config.get("app", {}).get("host", "0.0.0.0")
    port = config.get("app", {}).get("port", 8000)
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
