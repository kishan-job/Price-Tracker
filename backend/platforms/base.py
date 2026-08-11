"""Base platform adapter with shared HTTP/parsing logic.

Each e-commerce platform subclasses this and overrides the parse methods.
The production adapter shells out to platform-specific modules; for local
development without credentials, a simulated fallback provides deterministic
responses so the full pipeline (monitoring, grouping, checkout) can be tested.
"""
import asyncio
import random
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import httpx

from utils.helpers import load_json, now_iso, utc_now
from utils.logger import logger


class RateLimiter:
    """Simple token-bucket rate limiter for platform requests."""

    def __init__(self, per_minute: int = 10):
        self.max_tokens = per_minute
        self.tokens = per_minute
        self.updated_at = time.monotonic()

    @property
    def percent_used(self) -> int:
        """Current token-bucket utilization as an integer 0–100."""
        if self.max_tokens <= 0:
            return 0
        return max(0, min(100, int((1 - self.tokens / self.max_tokens) * 100)))

    async def acquire(self) -> None:
        """Wait until a request slot is available."""
        while True:
            elapsed = time.monotonic() - self.updated_at
            self.tokens = min(self.max_tokens, self.tokens + elapsed * (self.max_tokens / 60.0))
            self.updated_at = time.monotonic()
            if self.tokens >= 1:
                self.tokens -= 1
                return
            await asyncio.sleep(0.1)


class BasePlatform(ABC):
    """Abstract base class for all platform integrations."""

    name: str = "base"
    base_url: str = ""
    api_url: str = ""
    cancel_window_minutes: int = 10
    sim_only: bool = True  # No live API keys available -> simulate

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.headers = dict(self.config.get("headers", {}))
        self.headers.setdefault(
            "User-Agent",
            self.config.get(
                "mobile_user_agent",
                "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Mobile",
            ),
        )
        self.rate_limiter = RateLimiter(self.config.get("rate_limit_per_minute", 10))
        self.client = httpx.AsyncClient(
            headers=self.headers,
            timeout=self.config.get("timeout_seconds", 3.0),
            follow_redirects=True,
        )
        self._catalog: List[Dict] = []  # seeded simulated products
        self._sim_carts: Dict[str, Dict] = {}  # cart_id -> cart state
        self._sim_coupons: Dict[str, Dict] = {}  # cart_id -> applied coupon
        self._sim_orders: Dict[str, Dict] = {}  # order_id -> order state
        self._sim_prices: Dict[str, float] = {}  # product_id -> current sim price
        self._sim_claims: Dict[str, int] = {}  # product_id -> lightning-deal claim %
        self._sim_deal_windows: Dict[str, float] = {}  # product_id -> started_at timestamp
        self._sim_unserviceable_pins: set = set()  # pins blocked for testing (WP-18)
        self._sim_cod_stripped: bool = False  # COD stripped by server (WP-19)

    # ---------- Lifecycle ----------
    async def close(self) -> None:
        await self.client.aclose()

    # ---------- Abstract API ----------
    @abstractmethod
    async def search_products(self, query: str, **kwargs) -> List[Dict]:
        """Search for products by keyword."""

    @abstractmethod
    async def get_product_detail(self, product_id: str) -> Dict:
        """Fetch full product details including variants."""

    @abstractmethod
    async def check_inventory(self, product_id: str, size: Optional[str] = None) -> Dict:
        """Check availability of a specific size/variant."""

    @abstractmethod
    async def get_current_price(self, product_id: str) -> Optional[float]:
        """Get the current selling price."""

    @abstractmethod
    async def add_to_cart(self, product_id: str, quantity: int = 1, size: Optional[str] = None) -> Dict:
        """Add an item to the cart."""

    @abstractmethod
    async def get_cart_total(self, cart_id: str) -> float:
        """Get the live cart total (after coupons)."""

    @abstractmethod
    async def apply_coupon(self, cart_id: str, code: str) -> Dict:
        """Apply a coupon to the cart."""

    @abstractmethod
    async def checkout(self, cart_id: str, address: Dict, payment: Dict) -> Dict:
        """Execute checkout. Returns order details."""

    @abstractmethod
    async def cancel_order(self, order_id: str) -> Dict:
        """Cancel an existing order."""

    @abstractmethod
    async def get_applicable_offers(self, product_id: str) -> List[Dict]:
        """Return bank/card offers applicable to a product."""

    @abstractmethod
    async def check_delivery(self, product_id: str, pin_code: str) -> Dict:
        """Check delivery availability to a pin code."""

    # ---------- Shared helpers ----------
    async def _get_json(self, url: str, **kwargs) -> Dict:
        """Rate-limited GET returning JSON."""
        await self.rate_limiter.acquire()
        try:
            resp = await self.client.get(url, **kwargs)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.warning(f"[{self.name}] GET failed {url}: {e}")
            raise

    async def _post_json(self, url: str, payload: Dict, **kwargs) -> Dict:
        """Rate-limited POST returning JSON."""
        await self.rate_limiter.acquire()
        try:
            resp = await self.client.post(url, json=payload, **kwargs)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.warning(f"[{self.name}] POST failed {url}: {e}")
            raise

    def _is_demo(self) -> bool:
        """Whether we should use simulated data (no tokens configured)."""
        tokens = load_json("data/tokens.json", {})
        token = tokens.get(self.name, {}).get("token", "")
        return self.sim_only or not token

    async def _sim_check_delivery(self, product_id: str, pin_code: str,
                                  seller: str = "Seller", estimated_days: str = "3-5") -> Dict:
        """Simulated delivery check with an address-switch testing lever (WP-18).

        Pins marked via _sim_block_pin() report as unserviceable and carry
        alternate_sellers + nearby_pins so the "Change Address" retry flow can be
        exercised end-to-end. Every other pin is serviceable to the given seller.
        """
        if pin_code in self._sim_unserviceable_pins:
            return {
                "serviceable": False,
                "primary_seller": seller,
                "estimated_days": "N/A",
                "pin_code": pin_code,
                "message": "Seller does not deliver to this pin code",
                "alternate_sellers": [
                    {"seller": "Seller B", "pin_code": "560103", "estimated_days": "3-5"},
                    {"seller": "Seller C", "pin_code": "560004", "estimated_days": "2-4"},
                ],
                "nearby_pins": ["560103", "560004"],
            }
        return {
            "serviceable": True,
            "primary_seller": seller,
            "estimated_days": estimated_days,
            "pin_code": pin_code,
        }

    def _sim_block_pin(self, pin_code: str) -> None:
        """Mark a pin code unserviceable for every product (test lever)."""
        self._sim_unserviceable_pins.add(pin_code)

    def _sim_strip_cod(self, strip: bool = True) -> None:
        """Toggle the shadow-ban lever (Constraint 3): the server strips COD from
        the checkout response, mimicking an account whose COD got shadow-banned."""
        self._sim_cod_stripped = strip

    async def get_rate_limit_status(self) -> Dict:
        """Return current rate-limit utilization for the health monitor."""
        percent = self.rate_limiter.percent_used
        state = "safe"
        if percent > 80:
            state = "critical"
        elif percent > 60:
            state = "caution"
        return {
            "percent_used": percent,
            "max_per_minute": self.rate_limiter.max_tokens,
            "state": state,
        }

    # ---------- Simulated catalog ----------
    def _seed_catalog(self, products: List[Dict]) -> None:
        self._catalog = products

    def _find_in_catalog(self, product_id: str) -> Optional[Dict]:
        for product in self._catalog:
            if product.get("id") == product_id:
                return product
        return None

    # Category synonyms (WP-22) so plain-language queries like "shoes" match the
    # catalog's "footwear" category, letting a broad query list every product in it.
    _CATEGORY_SYNONYMS = {
        "footwear": ["shoes", "shoe", "sneakers", "sneaker", "kicks", "clog", "clogs"],
        "clothing": ["tshirt", "tshirts", "t-shirt", "shirt", "shirts", "short",
                     "shorts", "hoodie", "jeans", "jean", "jacket", "dress"],
        "accessories": ["watch", "band", "bag", "bottle", "wallet", "sunglasses"],
    }

    def _sim_search(self, query: str) -> List[Dict]:
        """Deterministic simulated search over the seeded catalog.

        Each query token is matched against the product title, brand or category,
        and category synonyms are resolved (e.g. "shoes" -> footwear) so a broad
        query like "complete shoes" lists every product in that category. An empty
        query returns the whole catalog (browse mode).
        """
        query = (query or "").lower()
        tokens = [t for t in query.replace(",", " ").split() if t]
        if not tokens:
            return list(self._catalog)

        def _category_synonym_match(category: str) -> bool:
            category = (category or "").lower()
            for cat, synonyms in self._CATEGORY_SYNONYMS.items():
                if category == cat and any(t in synonyms for t in tokens):
                    return True
            return False

        def _matches(p: Dict) -> bool:
            haystack = " ".join([
                str(p.get("title", "")),
                str(p.get("brand", "")),
                str(p.get("category", "")),
            ]).lower()
            for t in tokens:
                if t in haystack or _category_synonym_match(p.get("category", "")):
                    return True
            return False

        return [p for p in self._catalog if _matches(p)]

    def _sim_price(self, product: Dict, variation: float = 0.02) -> float:
        """Simulated price, stable per product within a session.

        The first call generates a small variation around the base price and
        caches it, so get_product_detail / get_current_price / cart totals all
        agree. This keeps the price-verification guard meaningful: only an
        explicit price pump (or a fresh platform session) changes the price.
        """
        pid = product.get("id")
        if pid and pid in self._sim_prices:
            return self._sim_prices[pid]
        base = product.get("base_price", product.get("price", 0))
        delta = base * random.uniform(-variation, variation)
        price = round(base + delta, 2)
        if pid:
            self._sim_prices[pid] = price
        return price

    def _sim_discount(self, product: Dict) -> Dict:
        """Simulated MRP-vs-sale pricing so discount % is realistic.

        `base_price` is the live selling price; `original_price` is the MRP
        (explicit in the catalog, else a deterministic per-product ~20-55%
        markup). This makes the min-discount search/browse filter meaningful in
        sim mode instead of always ~0% (the old ±2% jitter only).
        """
        base = product.get("base_price", product.get("price", 0))
        current = self._sim_price(product)
        original = product.get("original_price")
        if not original:
            seed = sum(ord(c) for c in str(product.get("id", "")))
            original = round(base * (1.2 + (seed % 36) / 100.0), 2)
        discount = round(((original - current) / original) * 100, 1) if original else 0.0
        return {
            "original_price": original,
            "current_price": current,
            "discount_percent": discount,
        }

    def _sim_deal_info(self, product: Dict) -> Dict:
        """Lightning-deal claim % and time window, stable per product within a session.

        Products seeded with claim_percent in catalog are lightning deals.
        Returns claim_percent (0-99), lightning_deal flag, total_time (seconds),
        and time_remaining (seconds) computed from a session-persistent started_at.
        """
        import time
        pid = product.get("id")

        # Claim percent (existing logic preserved)
        if pid and pid in self._sim_claims:
            claim = self._sim_claims[pid]
        else:
            seed = product.get("claim_percent")
            claim = max(0, min(99, seed if isinstance(seed, int) else 0))
            if pid:
                self._sim_claims[pid] = claim

        is_lightning = claim > 0

        # Time window simulation
        total_time = 7200  # 2 hours default
        time_remaining = 0

        if is_lightning and pid:
            now = time.time()
            if pid not in self._sim_deal_windows:
                # Start the deal window now on first query
                self._sim_deal_windows[pid] = now

            started_at = self._sim_deal_windows[pid]
            elapsed = now - started_at
            time_remaining = max(0, total_time - elapsed)

        return {
            "claim_percent": claim,
            "lightning_deal": is_lightning,
            "total_time": total_time,
            "time_remaining": int(time_remaining),
        }

    # ---------- Stateful simulated cart/order handling ----------
    def _sim_add_to_cart(self, product_id: str, quantity: int = 1, size: Optional[str] = None,
                         cart_id: Optional[str] = None) -> Dict:
        product = self._find_in_catalog(product_id)
        if not product:
            return {"success": False, "error": "not_found"}
        price = self._sim_price(product)
        if not cart_id or cart_id not in self._sim_carts:
            cart_id = f"{self.name.upper()}-CART-{len(self._sim_carts) + 1:05d}"
            self._sim_carts[cart_id] = {
                "cart_id": cart_id,
                "items": [],
                "subtotal": 0.0,
                "platform": self.name,
            }
        item = {
            "product_id": product_id,
            "title": product["title"],
            "quantity": quantity,
            "unit_price": price,
            "line_total": price * quantity,
        }
        self._sim_carts[cart_id]["items"].append(item)
        self._sim_carts[cart_id]["subtotal"] += price * quantity
        return {
            "success": True,
            "cart_id": cart_id,
            "items": self._sim_carts[cart_id]["items"],
            "subtotal": self._sim_carts[cart_id]["subtotal"],
        }

    def _sim_apply_coupon(self, cart_id: str, code: str) -> Dict:
        cart = self._sim_carts.get(cart_id)
        if not cart:
            return {"success": False, "code": code, "discount_amount": 0.0, "message": "Cart not found"}
        known = {
            "FLAT500": 500.0, "NEWUSER20": 300.0, "FESTIVE15": 2000.0,
            "AMZ500": 500.0, "NEWYEAR": 1000.0, "MYNTRA200": 200.0, "SALE30": 500.0,
            "AJIO100": 100.0, "AJIO500": 500.0,
        }
        discount = min(known.get(code, 0.0), cart["subtotal"])
        self._sim_coupons[cart_id] = {"code": code, "discount": discount}
        return {
            "success": True, "code": code, "discount_amount": discount,
            "message": f"Coupon {code} applied" if discount else "Coupon not applicable",
        }

    def _sim_get_cart_total(self, cart_id: str) -> float:
        """Live cart total.

        Simulates the platform's automatic bundle discount: if 3+ items of the
        same category are in the cart, the cheapest one is free (Buy 2 Get 1).
        This lets the grouped-purchase flow be tested end-to-end.
        """
        cart = self._sim_carts.get(cart_id)
        if not cart:
            return 0.0
        total = cart["subtotal"]
        # Auto bundle: Buy 2 Get 1 by category (cheapest free)
        by_category: Dict[str, List[Dict]] = {}
        for item in cart["items"]:
            product = self._find_in_catalog(item["product_id"])
            cat = product.get("category", "other") if product else "other"
            by_category.setdefault(cat, []).append(item)
        for items in by_category.values():
            if len(items) >= 3:
                cheapest = min(items, key=lambda i: i["line_total"])
                total -= cheapest["line_total"]
        coupon = self._sim_coupons.get(cart_id)
        if coupon:
            total -= coupon["discount"]
        return round(max(total, 0.0), 2)

    def _sim_checkout(self, cart_id: str, address: Dict, payment: Dict) -> Dict:
        cart = self._sim_carts.get(cart_id)
        if not cart:
            return {"success": False, "error": "cart_not_found"}
        # Constraint 3: a shadow-banned account has COD stripped at checkout.
        if payment.get("method") == "COD" and self._sim_cod_stripped:
            return {
                "success": False,
                "cod_stripped": True,
                "reason": "COD_STRIPPED",
                "message": "COD is not available for this account (shadow-ban). "
                           "Use a prepaid card instead.",
            }
        total = self._sim_get_cart_total(cart_id)
        order_id = f"{self.name.upper()}-{random.randint(10000000, 99999999)}"
        order = {
            "success": True,
            "order_id": order_id,
            "platform": self.name,
            "status": "PLACED",
            "total": total,
            "payment_method": payment.get("method", "COD"),
            "delivery_estimate": "2-5 days",
            "timestamp": now_iso(),
            "items": [i["title"] for i in cart["items"]],
        }
        self._sim_orders[order_id] = order
        self._sim_carts.pop(cart_id, None)
        self._sim_coupons.pop(cart_id, None)
        return order

    def _sim_cancel_order(self, order_id: str) -> Dict:
        if order_id in self._sim_orders:
            self._sim_orders[order_id]["status"] = "CANCELLED"
        return {"success": True, "order_id": order_id, "status": "CANCELLED", "refund": "No charge (COD)"}
