"""Validation logic: cart gatekeeper, price verification, pin-code checks."""
from typing import Dict, List, Optional

from utils.logger import logger


class ValidationError(Exception):
    """Raised when a purchase validation fails."""

    def __init__(self, reason: str, details: Optional[Dict] = None):
        self.reason = reason
        self.details = details or {}
        super().__init__(f"Validation failed: {reason}")


def validate_cart_total(cart_total: float, max_total: Optional[float]) -> Dict:
    """Cart Total Gatekeeper.

    Stops checkout instantly if live cart total exceeds the user's target limit
    (e.g., a bundle coupon failed to apply and the full retail price is charged).
    """
    if max_total is None:
        return {"valid": True, "cart_total": cart_total}

    if cart_total > max_total:
        logger.warning(
            f"Cart gatekeeper ABORT: cart ₹{cart_total:.2f} > limit ₹{max_total:.2f}"
        )
        return {
            "valid": False,
            "reason": "CART_TOTAL_EXCEEDED",
            "cart_total": cart_total,
            "limit": max_total,
            "excess": round(cart_total - max_total, 2),
        }

    return {"valid": True, "cart_total": cart_total}


def verify_price(expected: float, actual: float, tolerance_percent: float = 0.0,
                 stage: str = "CHECKOUT") -> Dict:
    """Price Change Mid-Checkout guard.

    Detects price increases between scan and checkout. A positive tolerance
    allows minor fluctuations. `stage` labels which gate caught the change
    (SCAN / CART / CHECKOUT) so the approval card can show where it happened.
    """
    if actual <= expected:
        return {"verified": True, "price": actual, "stage": stage}

    change_percent = ((actual - expected) / expected) * 100 if expected else 0.0
    if change_percent <= tolerance_percent:
        return {"verified": True, "price": actual, "stage": stage}

    return {
        "verified": False,
        "reason": "PRICE_CHANGED",
        "stage": stage,
        "old_price": expected,
        "new_price": actual,
        "price_diff": round(actual - expected, 2),
        "change_percent": round(change_percent, 2),
        "direction": "INCREASE",
    }


def validate_delivery_pin(delivery_info: Dict) -> Dict:
    """Pin-code serviceability check.

    Aborts when the seller does not deliver to the user's pin code, so the bot
    does not attempt an order that will be cancelled by the platform.

    When the check fails it carries over any alternate_sellers / nearby_pins the
    platform reported, so the failure card can offer a "Change Address" retry
    (WP-18) instead of a blind repeat of the same pin.
    """
    if delivery_info.get("serviceable"):
        return {"valid": True, "delivery_info": delivery_info}

    return {
        "valid": False,
        "reason": "PIN_CODE_NOT_SERVICEABLE",
        "delivery_info": delivery_info,
        "alternate_sellers": delivery_info.get("alternate_sellers") or [],
        "nearby_pins": delivery_info.get("nearby_pins") or [],
    }


def check_size_availability(inventory: Dict, target_size: Optional[str]) -> Dict:
    """Child-variant inventory check.

    Confirms the specific size variant is AVAILABLE rather than trusting the
    parent product listing (guards against phantom stock / broken assortment).
    """
    if inventory.get("inventory_status") == "AVAILABLE":
        if target_size and inventory.get("size") and inventory["size"] != target_size:
            return {"valid": False, "reason": "OUT_OF_STOCK", "inventory": inventory}
        return {"valid": True, "inventory": inventory}

    return {"valid": False, "reason": "OUT_OF_STOCK", "inventory": inventory}


def evaluate_coupons(applied: List[Dict]) -> Dict:
    """Coupon stacking check.

    Many platforms allow only one coupon per order. This evaluates applied
    coupons and keeps the best single one, flagging combinations that failed.
    """
    if not applied:
        return {"best_code": None, "best_savings": 0.0, "results": [], "total_savings": 0.0}

    results = []
    best = None
    best_savings = 0.0

    for coupon in applied:
        savings = float(coupon.get("discount_amount", 0))
        status = "APPLIED" if savings > 0 else "FAILED"
        results.append({
            "code": coupon.get("code"),
            "status": status,
            "savings": savings,
            "reason": coupon.get("message", "") if status == "FAILED" else None,
        })
        if savings > best_savings:
            best_savings = savings
            best = coupon.get("code")

    # Only the best coupon actually applies in Indian e-commerce
    return {
        "best_code": best,
        "best_savings": best_savings,
        "results": results,
        "total_savings": best_savings,
        "stacked": False,
        "note": "Only the best coupon applies per order on most platforms",
    }


def check_bank_offer(offers: List[Dict], saved_cards: List[Dict]) -> Dict:
    """Bank offer / card discount trap guard.

    Matches the user's saved cards against platform offers. If the best offer
    requires a card the user does not have, we surface that before checkout.
    """
    if not offers or not saved_cards:
        return {"applicable": [], "missed_best_offer": None}

    applicable = []
    for card in saved_cards:
        bank = card.get("bank", "").upper()
        for offer in offers:
            if offer.get("bank", "").upper() == bank:
                applicable.append({
                    "card": card.get("last_four", "****"),
                    "bank": bank,
                    "discount_percent": offer.get("discount_percent", 0),
                    "max_discount": offer.get("max_discount", 0),
                    "estimated_savings": min(
                        offer.get("discount_percent", 0) / 100 * 10000,
                        offer.get("max_discount", 0),
                    ),
                })

    best_offer = max(offers, key=lambda o: o.get("discount_percent", 0), default=None)
    missed = None
    if best_offer and not any(a.get("bank") == best_offer.get("bank", "").upper() for a in applicable):
        missed = best_offer

    return {"applicable": applicable, "missed_best_offer": missed}


def apply_twa_filter(price_history: List[Dict], clear_days: int = 7) -> List[Dict]:
    """Predatory Price Pump Inoculation (TWA window).

    Clears pricing logs from the N days directly preceding a sale so inflated
    baselines don't make weak discounts look massive.
    """
    from datetime import datetime, timedelta
    from utils.helpers import utc_now

    cutoff = (utc_now() - timedelta(days=clear_days)).isoformat()
    return [entry for entry in price_history if entry.get("timestamp", "") <= cutoff]
