r"""Coupon catalog, coupon-application state, and discount calculator API.

Replaces the demo `applyCouponDemo` JS with a real backend that mirrors
Scenario 7 ("Coupons That Don't Stack") from the price-system blueprint:

  * a per-platform catalog of known coupon codes (type FLAT / PERCENT,
    value, max_discount, min_order, optional requires_bank);
  * a single-coupon-per-order evaluation reusing `evaluate_coupons` from
    services/validators.py (best coupon wins, losers are flagged
    "Cannot combine with <best>");
  * an in-memory applied-coupons session store keyed by platform
    (NO persistence: coupons are a per-session evaluation, unlike saved
    payment cards which persist in config.json).

The dashboard owns the cart total: every call passes `cart_total`
(explicitly stateless except for the applied-coupons store).
"""
from typing import Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from services.validators import evaluate_coupons

router = APIRouter(prefix="/api/coupons", tags=["coupons"])

_PLATFORMS = ("flipkart", "amazon", "myntra", "ajio")

# ---------------------------------------------------------------------------
# Coupon catalog (static reference, mirrors the `_PLATFORM_OFFERS` pattern in
# routes/payment_routes.py). The codes are the base set from
# platforms/base.py `_sim_apply_coupon`, enriched with full coupon semantics.
# ---------------------------------------------------------------------------
_COUPONS: Dict[str, Dict] = {
    "FLAT500": {
        "code": "FLAT500", "description": "Flat ₹500 off", "type": "FLAT",
        "value": 500, "max_discount": None, "min_order": 2000,
        "platforms": ["flipkart", "amazon"], "requires_bank": None,
    },
    "NEWUSER20": {
        "code": "NEWUSER20", "description": "20% off (Max ₹500)", "type": "PERCENT",
        "value": 20, "max_discount": 500, "min_order": 0,
        "platforms": ["flipkart", "amazon", "myntra", "ajio"], "requires_bank": None,
    },
    "FESTIVE15": {
        "code": "FESTIVE15", "description": "15% off (Max ₹2,000)", "type": "PERCENT",
        "value": 15, "max_discount": 2000, "min_order": 5000,
        "platforms": ["flipkart"], "requires_bank": None,
    },
    "AMZ500": {
        "code": "AMZ500", "description": "Amazon ₹500 off", "type": "FLAT",
        "value": 500, "max_discount": None, "min_order": 0,
        "platforms": ["amazon"], "requires_bank": None,
    },
    "NEWYEAR": {
        "code": "NEWYEAR", "description": "Flat ₹1,000 off", "type": "FLAT",
        "value": 1000, "max_discount": None, "min_order": 3000,
        "platforms": ["flipkart", "amazon", "myntra", "ajio"], "requires_bank": None,
    },
    "MYNTRA200": {
        "code": "MYNTRA200", "description": "Flat ₹200 off", "type": "FLAT",
        "value": 200, "max_discount": None, "min_order": 500,
        "platforms": ["myntra"], "requires_bank": None,
    },
    "SALE30": {
        "code": "SALE30", "description": "Flat ₹500 off (Sale)", "type": "FLAT",
        "value": 500, "max_discount": None, "min_order": 1500,
        "platforms": ["flipkart", "amazon", "myntra", "ajio"], "requires_bank": None,
    },
    "AJIO100": {
        "code": "AJIO100", "description": "Flat ₹100 off", "type": "FLAT",
        "value": 100, "max_discount": None, "min_order": 0,
        "platforms": ["ajio"], "requires_bank": None,
    },
    "AJIO500": {
        "code": "AJIO500", "description": "Flat ₹500 off", "type": "FLAT",
        "value": 500, "max_discount": None, "min_order": 2000,
        "platforms": ["ajio"], "requires_bank": None,
    },
    "HDFC10": {
        "code": "HDFC10", "description": "Extra 10% off with HDFC card (Max ₹1,000)", "type": "PERCENT",
        "value": 10, "max_discount": 1000, "min_order": 0,
        "platforms": ["flipkart", "amazon", "myntra", "ajio"], "requires_bank": "HDFC",
    },
}

# ---------------------------------------------------------------------------
# Applied-coupons session store. In-memory ONLY (module-level dict keyed by
# platform). Coupons are a per-session evaluation; nothing is persisted.
# ---------------------------------------------------------------------------
_APPLIED_COUPONS: Dict[str, List[str]] = {}


# ---------------------------------------------------------------------------
# Core evaluation helpers
# ---------------------------------------------------------------------------
def _get_catalog_or_404(platform: str) -> List[Dict]:
    """Return the catalog for a platform, or 404 for an unknown platform."""
    if platform not in _PLATFORMS:
        raise HTTPException(status_code=404, detail=f"Platform {platform} not found")
    return [c for c in _COUPONS.values() if platform in c["platforms"]]


def _coupon_savings(coupon: Dict, cart_total: float) -> float:
    """Gross discount this coupon would give at `cart_total` (before eligibility)."""
    if coupon["type"] == "PERCENT":
        raw = cart_total * coupon["value"] / 100.0
        cap = coupon.get("max_discount")
        return round(min(raw, cap) if cap is not None else raw, 2)
    return round(min(float(coupon["value"]), cart_total), 2)


def _coupon_fail_reason(coupon: Dict, cart_total: float) -> Optional[str]:
    """Eligibility check. Returns None if the coupon is individually applicable."""
    min_order = coupon.get("min_order") or 0
    if cart_total < min_order:
        need = min_order - cart_total
        return f"Min ₹{min_order:,.0f} required (need ₹{need:,.0f} more)"
    bank = coupon.get("requires_bank")
    if bank:
        return f"Requires {bank} card"
    return None


def _build_payload(platform: str, cart_total: float) -> Dict:
    """Full panel payload: catalog with per-coupon status, applied codes,
    best-savings lines, and the discount-calculator numbers."""
    catalog = _get_catalog_or_404(platform)
    applied_codes = list(_APPLIED_COUPONS.get(platform, []))
    applied_set = set(applied_codes)

    # Feed exactly the APPLIED coupons to the stacking evaluator.
    applied_payload = []
    for c in catalog:
        if c["code"] in applied_set:
            applied_payload.append({
                "code": c["code"],
                "discount_amount": _coupon_savings(c, cart_total),
                "message": "",
            })
    evaluation = evaluate_coupons(applied_payload)
    best_code = evaluation.get("best_code")
    best_savings = evaluation.get("best_savings", 0.0)

    best_available_code = None
    best_available_savings = 0.0
    statuses = []
    for c in catalog:
        code = c["code"]
        savings = _coupon_savings(c, cart_total)
        if code in applied_set:
            if code == best_code:
                status = "APPLIED"
                reason = None
            else:
                # A second coupon was applied but only the best stacks.
                status = "FAILED"
                reason = f"Cannot combine with {best_code}"
                savings = 0.0
        else:
            reason = _coupon_fail_reason(c, cart_total)
            if reason is None:
                status = "APPLICABLE"
                if savings > best_available_savings:
                    best_available_savings = savings
                    best_available_code = code
            else:
                status = "FAILED"
                savings = 0.0
        statuses.append({
            "code": code,
            "description": c["description"],
            "type": c["type"],
            "value": c["value"],
            "max_discount": c.get("max_discount"),
            "min_order": c.get("min_order"),
            "requires_bank": c.get("requires_bank"),
            "status": status,
            "savings": savings,
            "reason": reason,
        })

    coupon_discount = best_savings if best_code else 0.0
    bundle_savings = 0.0  # Grouped-purchase bundle savings live in the group panel; not computed here.
    final_total = round(max(cart_total - coupon_discount - bundle_savings, 0.0), 2)
    total_savings = round(coupon_discount + bundle_savings, 2)
    savings_percent = round(total_savings / cart_total * 100, 1) if cart_total > 0 else 0.0

    return {
        "success": True,
        "platform": platform,
        "cart_total": round(float(cart_total), 2),
        "catalog": statuses,
        "applied_codes": applied_codes,
        "best_applied": {"code": best_code, "savings": best_savings} if best_code else None,
        "best_available": {"code": best_available_code, "savings": best_available_savings}
        if best_available_code else None,
        "calculator": {
            "cart_total": round(float(cart_total), 2),
            "coupon_discount": coupon_discount,
            "bundle_savings": bundle_savings,
            "final_total": final_total,
            "total_savings": total_savings,
            "savings_percent": savings_percent,
        },
        "evaluation": evaluation,
    }


# ---------------------------------------------------------------------------
# Pydantic request bodies
# ---------------------------------------------------------------------------
class CouponEval(BaseModel):
    platform: str
    cart_total: float = Field(default=14497.0, ge=0)


class CouponApply(CouponEval):
    code: str


class CouponRemove(CouponEval):
    code: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@router.get("/{platform}")
async def get_coupons(platform: str, cart_total: float = 14497.0):
    """Catalog + current applied codes + full evaluation for a platform."""
    _get_catalog_or_404(platform)
    return _build_payload(platform, cart_total)


@router.post("/apply")
async def apply_coupon(body: CouponApply):
    """Apply a coupon for the platform + cart_total.

    Individually ineligible coupons (min order / requires bank / zero
    savings) are rejected with `applied: False` and an `error` reason and
    are NOT added to the store. Eligible coupons are always added; stacking
    is resolved by the evaluation (loser -> "Cannot combine with <best>").
    """
    catalog = _get_catalog_or_404(body.platform)
    coupon = next((c for c in catalog if c["code"] == body.code), None)
    if coupon is None:
        raise HTTPException(
            status_code=404,
            detail=f"Coupon {body.code} not available on {body.platform}",
        )
    applied = _APPLIED_COUPONS.setdefault(body.platform, [])
    if body.code in applied:
        return {**_build_payload(body.platform, body.cart_total), "applied": True, "error": None}

    reason = _coupon_fail_reason(coupon, body.cart_total)
    savings = _coupon_savings(coupon, body.cart_total)
    if reason is not None or savings <= 0:
        return {
            **_build_payload(body.platform, body.cart_total),
            "applied": False,
            "error": reason or "Coupon not applicable at this cart total",
        }
    applied.append(body.code)
    return {**_build_payload(body.platform, body.cart_total), "applied": True, "error": None}


@router.post("/remove")
async def remove_coupon(body: CouponRemove):
    """Remove a coupon from the applied set (idempotent)."""
    _get_catalog_or_404(body.platform)
    applied = _APPLIED_COUPONS.get(body.platform, [])
    if body.code in applied:
        applied.remove(body.code)
    return _build_payload(body.platform, body.cart_total)


@router.post("/clear")
async def clear_coupons(body: CouponEval):
    """Clear all applied coupons for the platform."""
    _get_catalog_or_404(body.platform)
    _APPLIED_COUPONS[body.platform] = []
    return _build_payload(body.platform, body.cart_total)


@router.post("/evaluate")
async def evaluate(body: CouponEval):
    """Full evaluation + calculator numbers for platform + cart_total (no mutation)."""
    _get_catalog_or_404(body.platform)
    return _build_payload(body.platform, body.cart_total)
