"""Thread-safe JSON file storage for orders, products, errors, and price history."""
import asyncio
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from utils.constants import (
    ERRORS_FILE,
    HISTORY_FILE,
    ORDERS_FILE,
    PRODUCTS_FILE,
    WISHLIST_FILE,
)
from utils.helpers import load_json, save_json, utc_now
from utils.logger import logger


class Storage:
    """Centralized JSON storage with in-memory cache and async-safe writes."""

    def __init__(self):
        self._orders = load_json(ORDERS_FILE, [])
        self._products = load_json(PRODUCTS_FILE, [])
        self._errors = load_json(ERRORS_FILE, [])
        self._history = load_json(HISTORY_FILE, {})
        self._wishlist = load_json(WISHLIST_FILE, [])
        self._lock = asyncio.Lock()

    # ---------- Orders ----------
    async def add_order(self, order: Dict) -> Dict:
        async with self._lock:
            self._orders.insert(0, order)
            save_json(ORDERS_FILE, self._orders)
        return order

    async def update_order(self, order_id: str, updates: Dict) -> Optional[Dict]:
        async with self._lock:
            for i, order in enumerate(self._orders):
                if order.get("order_id") == order_id or order.get("id") == order_id:
                    order.update(updates)
                    self._orders[i] = order
                    save_json(ORDERS_FILE, self._orders)
                    return order
        return None

    def get_orders(self, status: Optional[str] = None) -> List[Dict]:
        if status:
            return [o for o in self._orders if o.get("status") == status]
        return list(self._orders)

    async def get_order(self, order_id: str) -> Optional[Dict]:
        for order in self._orders:
            if order.get("order_id") == order_id or order.get("id") == order_id:
                return order
        return None

    # ---------- Products ----------
    async def add_product(self, product: Dict) -> Dict:
        async with self._lock:
            self._products.insert(0, product)
            save_json(PRODUCTS_FILE, self._products)
        return product

    async def update_product(self, product_id: str, updates: Dict) -> Optional[Dict]:
        async with self._lock:
            for i, product in enumerate(self._products):
                if product.get("id") == product_id:
                    product.update(updates)
                    self._products[i] = product
                    save_json(PRODUCTS_FILE, self._products)
                    return product
        return None

    async def remove_product(self, product_id: str) -> bool:
        async with self._lock:
            before = len(self._products)
            self._products = [p for p in self._products if p.get("id") != product_id]
            if len(self._products) != before:
                save_json(PRODUCTS_FILE, self._products)
                return True
        return False

    def get_products(self, platform: Optional[str] = None) -> List[Dict]:
        if platform:
            return [p for p in self._products if p.get("platform") == platform]
        return list(self._products)

    async def get_product(self, product_id: str) -> Optional[Dict]:
        for product in self._products:
            if product.get("id") == product_id:
                return product
        return None

    # ---------- Wishlist ----------
    async def add_to_wishlist(self, product: Dict) -> Dict:
        """Persist a product to the wishlist (idempotent per platform+id)."""
        async with self._lock:
            for w in self._wishlist:
                if w.get("id") == product.get("id") and w.get("platform") == product.get("platform"):
                    return w  # already wishlisted
            self._wishlist.insert(0, product)
            save_json(WISHLIST_FILE, self._wishlist)
            return product

    async def remove_from_wishlist(self, product_id: str, platform: Optional[str] = None) -> bool:
        async with self._lock:
            before = len(self._wishlist)
            self._wishlist = [
                w for w in self._wishlist
                if not (w.get("id") == product_id
                        and (platform is None or w.get("platform") == platform))
            ]
            if len(self._wishlist) != before:
                save_json(WISHLIST_FILE, self._wishlist)
                return True
            return False

    def get_wishlist(self) -> List[Dict]:
        return list(self._wishlist)

    # ---------- Errors ----------
    async def log_failure(self, failure: Dict) -> Dict:
        async with self._lock:
            self._errors.insert(0, failure)
            # Keep only last 500 errors
            self._errors = self._errors[:500]
            save_json(ERRORS_FILE, self._errors)
        return failure

    def get_errors(self, days: int = 7) -> List[Dict]:
        cutoff = utc_now() - timedelta(days=days)
        return [
            e for e in self._errors
            if datetime.fromisoformat(e.get("timestamp", "")) > cutoff
        ]

    async def clear_errors(self) -> None:
        async with self._lock:
            self._errors = []
            save_json(ERRORS_FILE, self._errors)

    # ---------- Price History ----------
    async def record_price(self, product_id: str, price: float, platform: str = "") -> None:
        async with self._lock:
            history = self._history.get(product_id, [])
            history.append({
                "price": price,
                "timestamp": utc_now().isoformat(),
                "platform": platform,
            })
            # Keep last 500 entries per product
            self._history[product_id] = history[-500:]
            save_json(HISTORY_FILE, self._history)

    def get_price_history(self, product_id: str, days: int = 30) -> List[Dict]:
        history = self._history.get(product_id, [])
        cutoff = (utc_now() - timedelta(days=days)).isoformat()
        return [h for h in history if h.get("timestamp", "") >= cutoff]

    async def clear_price_history(self, product_id: Optional[str] = None) -> None:
        async with self._lock:
            if product_id:
                self._history.pop(product_id, None)
            else:
                self._history = {}
            save_json(HISTORY_FILE, self._history)


# Singleton instance
storage = Storage()
