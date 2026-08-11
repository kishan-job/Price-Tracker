"""Checkout execution engine with all safety validators.

Runs the full pre-purchase pipeline: price verification, inventory check,
pin-code check, coupon application, cart-total gatekeeper, bank offer check.

Also implements the three-way price-change approval dialog (Scenario 9): when
the live price moves at the price gate, instead of silently aborting the bot
pauses and pushes a card asking the user to APPROVE the new price, ABORT, or
NOTIFY them to keep watching.
"""
import asyncio
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from platforms.base import BasePlatform
from services.cod_guard import cod_guard, prepaid_payment, resolve_payment
from services.notifications import notifications
from services.storage import storage
from services.validators import (
    ValidationError,
    apply_twa_filter,
    check_bank_offer,
    check_size_availability,
    evaluate_coupons,
    validate_cart_total,
    validate_delivery_pin,
    verify_price,
)
from services.websocket import manager
from utils.constants import CANCEL_WINDOWS, FAILURE_REASONS
from utils.helpers import generate_id, get_address_for_platform, now_iso, utc_now
from utils.logger import logger


class CheckoutEngine:
    """Orchestrates the purchase pipeline for a single product."""

    def __init__(self, platform: BasePlatform, config: Dict):
        self.platform = platform
        self.config = config
        # Pending price-change approvals (Scenario 9 three-way dialog).
        # Each pending approval owns an asyncio.Event that the awaiting
        # buy_single call waits on until the dashboard resolves it.
        self._price_approvals: Dict[str, Dict] = {}
        self._price_approval_events: Dict[str, asyncio.Event] = {}
        self._price_approval_decisions: Dict[str, str] = {}
        # product_id -> unix ts until which we stop re-prompting after an
        # abort/notify decision, so a persistently high price doesn't spam cards.
        self._price_approval_suppressed: Dict[str, float] = {}

    def reload_config(self) -> None:
        """Re-read config.json so dashboard pipeline/payment changes apply
        without a server restart (mirrors monitor/group_manager reload)."""
        from utils.helpers import load_json
        self.config = load_json("config.json", {})

    async def _log_failure(self, product: Dict, reason: str, details: Dict) -> None:
        failure = {
            "id": generate_id("FAIL-"),
            "timestamp": now_iso(),
            "platform": self.platform.name,
            "product_id": product.get("id"),
            "product_name": product.get("title"),
            "reason": reason,
            "details": details,
        }
        await storage.log_failure(failure)
        await notifications.notify(
            "PURCHASE_FAILED",
            "Purchase Failed",
            f"{product.get('title', '')} - {reason}",
            failure,
        )
        logger.warning(f"Purchase failed: {reason} for {product.get('title')}")

    async def buy_single(self, product: Dict, address: Optional[Dict] = None,
                         payment: Optional[Dict] = None,
                         size: Optional[str] = None, max_price: Optional[float] = None) -> Dict:
        """Execute a validated single-product purchase.

        Address and payment may be omitted: they resolve from the platform's
        per-platform default (falling back to the global default) and the saved
        payment method, so callers never have to know the address schema.

        Returns a dict with either an order or a failure reason.
        """
        product_id = product.get("id")
        if address is None:
            address = get_address_for_platform(self.config, self.platform.name)
        if payment is None:
            payment = self.config.get("payment", {"method": "COD"})

        # 1. Child-variant inventory check (phantom stock trap)
        inventory = await self.platform.check_inventory(product_id, size)
        inv_check = check_size_availability(inventory, size)
        if not inv_check["valid"]:
            await self._log_failure(product, inv_check["reason"], {"size": size, "inventory": inventory})
            return {"success": False, "reason": inv_check["reason"], "stage": "inventory"}

        # 2. Pin-code availability (silent checkout failure trap)
        pin_code = address.get("pin_code", "")
        if pin_code:
            delivery = await self.platform.check_delivery(product_id, pin_code)
            pin_check = validate_delivery_pin(delivery)
            if not pin_check["valid"]:
                details = {
                    "pin_code": pin_code,
                    "delivery": delivery,
                    "alternate_sellers": pin_check.get("alternate_sellers") or [],
                    "nearby_pins": pin_check.get("nearby_pins") or [],
                }
                await self._log_failure(product, pin_check["reason"], details)
                return {"success": False, "reason": pin_check["reason"], "stage": "delivery",
                        "details": details}

        # 3. Price verification (price change mid-checkout guard)
        expected = product.get("current_price") or await self.platform.get_current_price(product_id)
        gate_price = await self.platform.get_current_price(product_id)
        price_check = verify_price(expected or 0, gate_price or 0,
                                  self.config.get("pipeline", {}).get("price_tolerance_percent", 0),
                                  stage="CHECKOUT")
        if not price_check["verified"]:
            # Scenario 9: three-way dialog (approve new price / abort / notify).
            # auto_abort_on_price_change:true keeps the old silent-abort behavior.
            decision = await self._handle_price_change(product, price_check)
            if decision == "approve":
                gate_price = price_check["new_price"]  # buy at the confirmed new price
                expected = gate_price
            else:
                details = {**price_check, "decision": decision}
                await self._log_failure(product, "PRICE_CHANGED", details)
                return {"success": False, "reason": "PRICE_CHANGED", "stage": "price",
                        "details": details, "decision": decision}

        # 4. Add to cart
        cart = await self.platform.add_to_cart(product_id, quantity=1, size=size)
        if not cart.get("success"):
            await self._log_failure(product, "CART_ADD_FAILED", cart)
            return {"success": False, "reason": "CART_ADD_FAILED", "stage": "cart"}

        # 5. Cart total gatekeeper (bundle coupon failure trap)
        cart_total = await self.platform.get_cart_total(cart["cart_id"])
        gate = validate_cart_total(cart_total, max_price)
        if not gate["valid"]:
            await self.platform.cancel_order(cart.get("cart_id", ""))  # best-effort cleanup
            await self._log_failure(product, gate["reason"], gate)
            return {"success": False, "reason": gate["reason"], "stage": "gatekeeper", "details": gate}

        # 6. Bank offer check (card discount trap)
        offers = await self.platform.get_applicable_offers(product_id)
        cards = self.config.get("payment", {}).get("saved_cards", [])
        offer_check = check_bank_offer(offers, cards)
        if offer_check.get("missed_best_offer"):
            logger.info(
                f"Missed bank offer {offer_check['missed_best_offer'].get('bank')} "
                f"for {product.get('title')} - card not saved"
            )

        # 7. Execute checkout (Constraint 3: COD velocity guard + account rotation).
        guard_result = resolve_payment(self.config, payment)
        if guard_result["blocked"]:
            await self._log_failure(product, "COD_VELOCITY_BLOCKED", {
                "cod_velocity": self.config.get("payment", {}).get("cod_velocity", {}),
            })
            return {"success": False, "reason": "COD_VELOCITY_BLOCKED", "stage": "checkout"}

        resolved_payment = guard_result["payment"]
        cod_account = guard_result["account"]
        result = await self.platform.checkout(cart["cart_id"], address, resolved_payment)
        cod_fallback_used = bool(guard_result["fallback_used"])

        # Constraint 3: a shadow-banned account gets COD stripped mid-checkout.
        # Flag the account for a cooldown and retry once with the prepaid card.
        if (result.get("cod_stripped") and resolved_payment.get("method") == "COD" and cod_account):
            cod = self.config.get("payment", {}).get("cod_velocity", {})
            cooldown = float(cod.get("shadow_ban_cooldown_minutes", 30))
            cod_guard.record_cod_stripped(cod_account, cooldown)
            logger.warning(
                f"COD stripped for account {cod_account} - shadow-ban flagged, "
                "retrying with prepaid card"
            )
            card_payment = prepaid_payment(self.config, resolved_payment)
            if card_payment:
                result = await self.platform.checkout(cart["cart_id"], address, card_payment)
                cod_fallback_used = True

        if not result.get("success"):
            reason = result.get("reason", "CHECKOUT_FAILED")
            await self._log_failure(product, reason, result)
            return {"success": False, "reason": reason, "stage": "checkout", "details": result}

        # 8. Record order
        # The final payment method is whatever the successful checkout used (a
        # COD-strip retry may have placed the order via the prepaid card).
        final_method = result.get("payment_method") or resolved_payment.get("method", "COD")
        order = {
            "order_id": result.get("order_id") or generate_id(f"{self.platform.name.upper()}-"),
            "platform": self.platform.name,
            "product_id": product.get("id"),
            "product_name": product.get("title"),
            "product_url": product.get("url", ""),
            "image_url": product.get("image_url", ""),
            "original_price": product.get("original_price"),
            "purchase_price": result.get("total") or gate_price,
            "discount_percent": product.get("discount_percent"),
            "size_variant": size or product.get("size_variant"),
            "payment_method": final_method,
            "delivery_estimate": result.get("delivery_estimate", ""),
            "shipping_address": address.get("name", ""),
            "shipping_pin_code": address.get("pin_code", ""),
            "status": "PLACED",
            "timestamp": now_iso(),
            "cancellation_window_minutes": CANCEL_WINDOWS.get(self.platform.name, 10),
            "cancellable": True,
            "notes": [f"Missed best bank offer: {offer_check['missed_best_offer'].get('bank')}"]
                    if offer_check.get("missed_best_offer") else [],
        }
        # WP-19: stamp the chosen account profile and prepaid-fallback flag so the
        # order records which profile carried the COD and whether a card replaced it.
        if cod_account:
            order["account"] = cod_account
        if cod_fallback_used:
            order["cod_fallback_used"] = True
        # WP-20: a monitor-initiated HIGH-priority force-buy is stamped on the
        # order so the dashboard can surface it. Absent for normal purchases.
        if product.get("priority"):
            order["priority"] = product["priority"]
        await storage.add_order(order)
        # Constraint 3: count a COD order against the account's velocity window.
        # A stripped-then-prepaid order doesn't consume COD velocity (the shadow
        # ban cooldown already blocks that account anyway).
        if final_method == "COD" and cod_account:
            cod_guard.record_cod_order(cod_account)
        await storage.record_price(product_id, gate_price, self.platform.name)

        await notifications.notify(
            "NEW_ORDER",
            "Order Placed",
            f"{order['product_name']} @ ₹{order['purchase_price']}",
            order,
        )
        logger.info(f"Order placed: {order['order_id']} for {order['product_name']} @ ₹{order['purchase_price']}")
        return {"success": True, "order": order, "stage": "complete"}

    # ---------- Price-change approval dialog (Scenario 9) ----------
    async def _handle_price_change(self, product: Dict, price_check: Dict) -> str:
        """Decide how to proceed when the live price moved at the price gate.

        Returns one of "approve" / "abort" / "notify".

        - pipeline.auto_abort_on_price_change:true (legacy) -> abort silently.
        - A recently-declined product -> abort silently (avoid dialog spam while
          the price stays high between scans).
        - Otherwise broadcast a three-way approval card and wait for the user's
          decision up to the configured timeout. A timeout defaults to abort.
        """
        pipeline = self.config.get("pipeline", {})
        if pipeline.get("auto_abort_on_price_change"):
            return "abort"

        product_id = product.get("id")
        if time.time() < self._price_approval_suppressed.get(product_id, 0):
            return "abort"

        approval_id = generate_id("PRC-")
        payload = self._build_price_approval_payload(product, price_check, approval_id)
        event = asyncio.Event()
        self._price_approvals[approval_id] = payload
        self._price_approval_events[approval_id] = event

        await manager.broadcast("PRICE_APPROVAL_REQUIRED", payload)
        await notifications.notify(
            "PRICE_APPROVAL",
            "Price Changed - Approval Needed",
            f"{product.get('title')}: ₹{price_check.get('old_price', 0):,.0f} → "
            f"₹{price_check.get('new_price', 0):,.0f} (+{price_check.get('change_percent', 0)}%)",
            payload,
        )

        timeout = float(pipeline.get("price_approval", {}).get("timeout_seconds", 60))
        decision = "abort"
        try:
            await asyncio.wait_for(event.wait(), timeout=timeout)
            decision = self._price_approval_decisions.pop(approval_id, "abort")
        except asyncio.TimeoutError:
            logger.info(f"Price approval {approval_id} timed out after {timeout}s - aborting")
        finally:
            self._price_approval_events.pop(approval_id, None)
            self._price_approvals.pop(approval_id, None)

        if decision in ("abort", "notify"):
            suppress_minutes = float(pipeline.get("price_approval", {}).get("suppress_minutes", 15))
            self._price_approval_suppressed[product_id] = time.time() + suppress_minutes * 60
            logger.info(f"Price approval {approval_id} -> {decision}; re-prompt suppressed "
                        f"{suppress_minutes:g}m for {product.get('title')}")

        if decision == "notify":
            await notifications.notify(
                "PRICE_WATCH",
                "Watching Price",
                f"{product.get('title')} - will alert again if it matches your thresholds",
                {"product_id": product_id, "title": product.get("title"), "platform": self.platform.name},
            )

        await manager.broadcast("PRICE_APPROVAL_RESOLVED", {
            "approval_id": approval_id, "decision": decision, "product_id": product_id,
        })
        return decision

    def _build_price_approval_payload(self, product: Dict, price_check: Dict,
                                      approval_id: str) -> Dict:
        """Build the dashboard card payload for a price-change approval."""
        old_price = float(price_check.get("old_price") or 0)
        new_price = float(price_check.get("new_price") or 0)
        timeout = float(self.config.get("pipeline", {}).get("price_approval", {}).get("timeout_seconds", 60))
        return {
            "approval_id": approval_id,
            "type": "price_approval",
            "platform": self.platform.name,
            "old_price": old_price,
            "new_price": new_price,
            "price_diff": round(new_price - old_price, 2),
            "change_percent": float(price_check.get("change_percent") or 0),
            "direction": price_check.get("direction", "INCREASE"),
            "stage": price_check.get("stage", "CHECKOUT"),
            "product": {
                "id": product.get("id"),
                "title": product.get("title"),
                "url": product.get("url", ""),
                "original_price": product.get("original_price"),
                "size_variant": product.get("size_variant"),
                "inventory_status": product.get("inventory_status", "AVAILABLE"),
                "claim_percent": product.get("claim_percent"),
                "lightning_deal": product.get("lightning_deal"),
            },
            "created_at": now_iso(),
            "expires_at": (utc_now() + timedelta(seconds=timeout)).isoformat(),
        }

    async def resolve_price_approval(self, approval_id: str, decision: str) -> Dict:
        """Resolve a pending price-change approval from the dashboard.

        decision is one of "approve" / "abort" / "notify". Only the first
        resolution is honored; the pending entry is removed once the awaiting
        checkout wakes up.
        """
        if approval_id not in self._price_approval_events:
            return {"found": False, "success": False, "error": "Approval not found or expired"}
        if decision not in ("approve", "abort", "notify"):
            return {"found": True, "success": False, "error": "Invalid decision"}
        self._price_approval_decisions[approval_id] = decision
        self._price_approval_events[approval_id].set()
        # Consume the pending entry immediately so a concurrent GET stops
        # reporting it as pending. The awaiting checkout holds its own event
        # reference and cleans the decision dict when it wakes.
        self._price_approval_events.pop(approval_id, None)
        self._price_approvals.pop(approval_id, None)
        logger.info(f"Price approval {approval_id} resolved by user: {decision}")
        return {"found": True, "success": True, "decision": decision}

    def get_pending_price_approvals(self) -> List[Dict]:
        """Return a snapshot of pending price approvals (dashboard rehydrate)."""
        return list(self._price_approvals.values())

    async def cancel(self, order_id: str) -> Dict:
        """Cancel an order within its cancellation window."""
        order = await storage.get_order(order_id)
        if not order:
            return {"success": False, "error": "Order not found"}

        if not order.get("cancellable"):
            return {"success": False, "error": "Order is no longer cancellable"}

        try:
            ts = datetime.fromisoformat(order["timestamp"])
        except (ValueError, KeyError):
            return {"success": False, "error": "Invalid order timestamp"}

        window = order.get("cancellation_window_minutes", 10)
        if (utc_now() - ts).total_seconds() / 60 > window:
            order["cancellable"] = False
            await storage.update_order(order_id, {"cancellable": False})
            return {"success": False, "error": "Cancellation window expired"}

        result = await self.platform.cancel_order(order["order_id"])
        if result.get("success"):
            await storage.update_order(order_id, {"status": "CANCELLED", "cancellable": False})
            await notifications.notify("ORDER_CANCELLED", "Order Cancelled",
                                       f"{order.get('product_name', '')}", order)
            return {"success": True, "message": "Order cancelled successfully", "order": order}
        return {"success": False, "error": result.get("message", "Cancellation failed")}


# Singleton checkouts per platform (created by server startup)
checkout_engines: Dict[str, CheckoutEngine] = {}


async def get_engine_for_order(order_id: str) -> Optional[CheckoutEngine]:
    """Look up the checkout engine responsible for an order by its platform."""
    order = await storage.get_order(order_id)
    if not order:
        return None
    return checkout_engines.get(order.get("platform"))
