r"""Payment method & bank offer API routes.

Manages the dashboard's saved cards (last-four digits only -- full card
numbers and CVVs are NEVER persisted), the active payment method
(COD / CARD / UPI), and the per-platform bank-offer reference table that
checkout actually evaluates.

SECURITY: only `last_four` (4 digits) is stored per card; enforced by the
Pydantic `^\d{4}$` pattern. No full-number or CVV field exists anywhere here.
"""
from typing import Dict, List, Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from utils.helpers import load_json, save_json

router = APIRouter(prefix="/api/payment", tags=["payment"])

_PAYMENT_METHODS = ("COD", "CARD", "UPI")

# Static reference of bank offers per platform. These EXACTLY match the
# platform adapters' `get_applicable_offers` demo payloads, which is what
# checkout actually evaluates.
_PLATFORM_OFFERS: Dict[str, List[Dict]] = {
    "flipkart": [
        {"bank": "HDFC", "type": "credit", "discount_percent": 10, "max_discount": 1000},
        {"bank": "ICICI", "type": "debit", "discount_percent": 5, "max_discount": 500},
    ],
    "amazon": [
        {"bank": "HDFC", "type": "credit", "discount_percent": 10, "max_discount": 750},
        {"bank": "SBI", "type": "credit", "discount_percent": 5, "max_discount": 500},
    ],
    "myntra": [
        {"bank": "HDFC", "type": "credit", "discount_percent": 10, "max_discount": 800},
        {"bank": "ICICI", "type": "debit", "discount_percent": 5, "max_discount": 400},
    ],
    "ajio": [
        {"bank": "ICICI", "type": "credit", "discount_percent": 10, "max_discount": 600},
        {"bank": "Axis", "type": "credit", "discount_percent": 5, "max_discount": 400},
    ],
}


class CardCreate(BaseModel):
    bank: str = Field(..., min_length=1)
    card_type: Literal["credit", "debit"]
    last_four: str = Field(..., pattern=r"^\d{4}$")
    is_default: bool = False

    @field_validator("bank")
    @classmethod
    def _strip_bank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("bank must not be empty")
        return value


class CardUpdate(BaseModel):
    bank: Optional[str] = Field(default=None, min_length=1)
    card_type: Optional[Literal["credit", "debit"]] = None
    last_four: Optional[str] = Field(default=None, pattern=r"^\d{4}$")
    is_default: Optional[bool] = None

    @field_validator("bank")
    @classmethod
    def _strip_bank(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("bank must not be empty")
        return value


class MethodUpdate(BaseModel):
    method: Literal["COD", "CARD", "UPI"]


def _load_payment(config: Dict) -> Dict:
    """Return the payment section with safe defaults.

    Guarantees a dict shaped {"method": str, "saved_cards": list} even when
    config is missing, malformed, or partially populated.
    """
    payment = config.get("payment")
    if not isinstance(payment, dict):
        payment = {}
    method = payment.get("method", "COD")
    if method not in _PAYMENT_METHODS:
        method = "COD"
    cards = payment.get("saved_cards")
    if not isinstance(cards, list):
        cards = []
    return {"method": method, "saved_cards": cards}


def _enforce_card_default_rule(cards: List[Dict]) -> None:
    """Enforce is_default exclusivity: at most one flagged, non-empty lists keep one.

    Legacy cards carry no is_default flag, so a list with zero flags promotes
    cards[0] to default (mirrors `_enforce_default_rule` in config_routes).
    Empty list is a no-op.
    """
    if not cards:
        return
    default_indices = [i for i, card in enumerate(cards) if card.get("is_default")]
    if not default_indices:
        cards[0]["is_default"] = True
    elif len(default_indices) > 1:
        for i in default_indices[1:]:
            cards[i]["is_default"] = False


def _persist(config: Dict, payment: Dict) -> None:
    """Write the payment section to config.json and refresh runtime singletons."""
    config["payment"] = payment
    save_json("config.json", config)
    from routes.config_routes import _reload_runtime

    _reload_runtime()


def _sorted_cards(cards: List[Dict]) -> List[Dict]:
    """Order cards default-first, then by id."""
    return sorted(cards, key=lambda c: (not bool(c.get("is_default")), str(c.get("id", ""))))


@router.get("/cards")
async def get_cards():
    """List saved cards (default first) and the active payment method."""
    config = load_json("config.json", {})
    payment = _load_payment(config)
    return {
        "success": True,
        "cards": _sorted_cards(payment["saved_cards"]),
        "method": payment["method"],
    }


@router.post("/cards", status_code=201)
async def add_card(card_in: CardCreate):
    """Add a saved card (last-four only); a flagged default wins the slot."""
    config = load_json("config.json", {})
    payment = _load_payment(config)
    cards = payment["saved_cards"]

    card: Dict = {
        "id": f"card-{len(cards)}",
        "bank": card_in.bank,
        "card_type": card_in.card_type,
        "last_four": card_in.last_four,
        "is_default": card_in.is_default,
    }
    # Newly-flagged default wins over any existing default.
    if card["is_default"]:
        for existing in cards:
            existing["is_default"] = False
    cards.append(card)
    _enforce_card_default_rule(cards)

    _persist(config, payment)
    return {"success": True, "card": card, "cards": _sorted_cards(cards)}


@router.put("/cards/{index}")
async def update_card(index: int, update: CardUpdate):
    """Update a saved card in place (merged fields)."""
    config = load_json("config.json", {})
    payment = _load_payment(config)
    cards = payment["saved_cards"]
    if index < 0 or index >= len(cards):
        raise HTTPException(status_code=404, detail="Card not found")

    data = update.model_dump(exclude_none=True)
    # Explicitly-flagged default wins over any other default.
    if data.get("is_default"):
        for i, card in enumerate(cards):
            if i != index:
                card["is_default"] = False
    cards[index] = {**cards[index], **data}
    _enforce_card_default_rule(cards)

    _persist(config, payment)
    return {"success": True, "card": cards[index], "cards": _sorted_cards(cards)}


@router.delete("/cards/{index}")
async def delete_card(index: int):
    """Remove a saved card; fall back to COD if the last card is deleted."""
    config = load_json("config.json", {})
    payment = _load_payment(config)
    cards = payment["saved_cards"]
    if index < 0 or index >= len(cards):
        raise HTTPException(status_code=404, detail="Card not found")

    cards.pop(index)
    _enforce_card_default_rule(cards)

    # CARD requires at least one saved card; drop to COD otherwise.
    if payment["method"] == "CARD" and not cards:
        payment["method"] = "COD"

    _persist(config, payment)
    return {"success": True, "method": payment["method"], "cards": cards}


@router.get("/method")
async def get_method():
    """Return the active payment method and saved-card count."""
    config = load_json("config.json", {})
    payment = _load_payment(config)
    return {
        "success": True,
        "method": payment["method"],
        "cards_count": len(payment["saved_cards"]),
    }


@router.post("/method")
async def set_method(update: MethodUpdate):
    """Set the active payment method (COD / CARD / UPI)."""
    config = load_json("config.json", {})
    payment = _load_payment(config)
    payment["method"] = update.method
    _persist(config, payment)
    return {
        "success": True,
        "method": payment["method"],
        "cards_count": len(payment["saved_cards"]),
    }


@router.get("/offers/{platform}")
async def get_platform_offers(platform: str):
    """List bank offers for a platform, flagged active when a saved card matches."""
    offers = _PLATFORM_OFFERS.get(platform)
    if offers is None:
        raise HTTPException(status_code=404, detail=f"Platform {platform} not found")

    config = load_json("config.json", {})
    payment = _load_payment(config)
    banks = {
        card.get("bank", "").strip().lower()
        for card in payment["saved_cards"]
        if card.get("bank")
    }
    result = []
    for offer in offers:
        status = "active" if offer["bank"].lower() in banks else "missing"
        result.append({**offer, "status": status})
    return {"success": True, "platform": platform, "offers": result}
