"""Flipkart platform integration.

When no Flipkart session token is configured, the adapter runs in simulation
mode so the full monitoring/checkout/grouping pipeline is testable locally.
"""
import asyncio
import random
from typing import Any, Dict, List, Optional

from platforms.base import BasePlatform
from utils.helpers import extract_percent, extract_price, load_json, now_iso
from utils.logger import logger


class FlipkartPlatform(BasePlatform):
    name = "flipkart"
    base_url = "https://www.flipkart.com"
    cancel_window_minutes = 5

    # Seeded simulated product catalog (matches config brand/category examples)
    _SIM_CATALOG = [
        {
            "id": "FK-SAMSUNG-S23",
            "title": "Samsung Galaxy S23 5G (Phantom Black, 128 GB)",
            "category": "smartphones",
            "brand": "Samsung",
            "base_price": 54999.0,
            "size": None,
            "inventory_status": "AVAILABLE",
        },
        {
            "id": "FK-SAMSUNG-BUDS2",
            "title": "Samsung Galaxy Buds2 Pro (Graphite)",
            "category": "audio",
            "brand": "Samsung",
            "base_price": 12999.0,
            "size": None,
            "inventory_status": "AVAILABLE",
        },
        {
            "id": "FK-NIKE-AIRMAX270",
            "title": "Nike Air Max 270 Running Shoes (Black/White)",
            "category": "footwear",
            "brand": "Nike",
            "base_price": 12999.0,
            "size": "UK-9",
            "inventory_status": "AVAILABLE",
            "claim_percent": 72,
        },
        {
            "id": "FK-NIKE-REV6",
            "title": "Nike Revolution 6 Running Shoes (Grey)",
            "category": "footwear",
            "brand": "Nike",
            "base_price": 4999.0,
            "size": "UK-9",
            "inventory_status": "AVAILABLE",
        },
        {
            "id": "FK-NIKE-DOWNSHIFTER",
            "title": "Nike Downshifter 12 Running Shoes (Blue)",
            "category": "footwear",
            "brand": "Nike",
            "base_price": 2999.0,
            "size": "UK-9",
            "inventory_status": "AVAILABLE",
        },
        {
            "id": "FK-LEVIS-511",
            "title": "Levi's 511 Slim Fit Jeans (Dark Blue)",
            "category": "clothing",
            "brand": "Levi's",
            "base_price": 3499.0,
            "size": "32",
            "inventory_status": "LOW_STOCK",
        },
    ]

    def __init__(self, config=None):
        super().__init__(config)
        self._seed_catalog(list(self._SIM_CATALOG))

    # ---------- Public API ----------
    async def search_products(self, query: str, **kwargs) -> List[Dict]:
        if self._is_demo():
            results = self._sim_search(query)
            return [self._decorate(p) for p in results]
        # Live implementation: call Flipkart search API with mobile headers
        url = f"{self.base_url}/api/search?q={query}"
        data = await self._get_json(url)
        return self._parse_search(data)

    async def get_product_detail(self, product_id: str) -> Dict:
        if self._is_demo():
            product = self._find_in_catalog(product_id)
            if not product:
                return {"error": "not_found"}
            return self._decorate(product)
        url = f"{self.base_url}/api/product/{product_id}"
        data = await self._get_json(url)
        return self._parse_detail(data)

    async def check_inventory(self, product_id: str, size: Optional[str] = None) -> Dict:
        if self._is_demo():
            product = self._find_in_catalog(product_id)
            if not product:
                return {"inventory_status": "NOT_FOUND", "available": False}
            available = product.get("inventory_status") == "AVAILABLE"
            if size and product.get("size") and size != product.get("size"):
                available = False
            return {
                "inventory_status": "AVAILABLE" if available else "OUT_OF_STOCK",
                "available": available,
                "size": size or product.get("size"),
            }
        url = f"{self.base_url}/api/product/{product_id}/inventory"
        data = await self._get_json(url)
        return self._parse_inventory(data, size)

    async def get_current_price(self, product_id: str) -> Optional[float]:
        if self._is_demo():
            product = self._find_in_catalog(product_id)
            if not product:
                return None
            return self._sim_price(product)
        url = f"{self.base_url}/api/product/{product_id}/price"
        data = await self._get_json(url)
        return extract_price(str(data.get("price", "")))

    async def add_to_cart(self, product_id: str, quantity: int = 1, size: Optional[str] = None, cart_id: Optional[str] = None) -> Dict:
        if self._is_demo():
            return self._sim_add_to_cart(product_id, quantity, size, cart_id)
        url = f"{self.base_url}/api/cart/add"
        data = await self._post_json(url, {
            "product_id": product_id,
            "quantity": quantity,
            "size": size,
        })
        return self._parse_cart_add(data)

    async def get_cart_total(self, cart_id: str) -> float:
        if self._is_demo():
            return self._sim_get_cart_total(cart_id)
        url = f"{self.base_url}/api/cart/{cart_id}"
        data = await self._get_json(url)
        return float(data.get("total", 0))

    async def apply_coupon(self, cart_id: str, code: str) -> Dict:
        if self._is_demo():
            return self._sim_apply_coupon(cart_id, code)
        url = f"{self.base_url}/api/cart/{cart_id}/coupon"
        data = await self._post_json(url, {"code": code})
        return self._parse_coupon(data)

    async def checkout(self, cart_id: str, address: Dict, payment: Dict) -> Dict:
        if self._is_demo():
            return self._sim_checkout(cart_id, address, payment)
        url = f"{self.base_url}/api/checkout/{cart_id}"
        data = await self._post_json(url, {
            "address": address,
            "payment": payment,
        })
        return self._parse_checkout(data)

    async def cancel_order(self, order_id: str) -> Dict:
        if self._is_demo():
            return self._sim_cancel_order(order_id)
        url = f"{self.base_url}/api/orders/{order_id}/cancel"
        data = await self._post_json(url, {})
        return self._parse_cancel(data)

    async def get_applicable_offers(self, product_id: str) -> List[Dict]:
        if self._is_demo():
            return [
                {"bank": "HDFC", "type": "credit", "discount_percent": 10, "max_discount": 1000},
                {"bank": "ICICI", "type": "debit", "discount_percent": 5, "max_discount": 500},
            ]
        url = f"{self.base_url}/api/product/{product_id}/offers"
        data = await self._get_json(url)
        return self._parse_offers(data)

    async def check_delivery(self, product_id: str, pin_code: str) -> Dict:
        if self._is_demo():
            return await self._sim_check_delivery(
                product_id, pin_code, seller="Flipkart Advantage", estimated_days="3-5"
            )
        url = f"{self.base_url}/api/product/{product_id}/delivery"
        data = await self._get_json(url, params={"pin": pin_code})
        return self._parse_delivery(data)

    # ---------- Decorators / parsers ----------
    def _decorate(self, product: Dict) -> Dict:
        price_info = self._sim_discount(product)
        return {
            "id": product["id"],
            "title": product["title"],
            "category": product.get("category"),
            "brand": product.get("brand"),
            "platform": self.name,
            "url": f"{self.base_url}/p/{product['id']}",
            "image_url": product.get("image_url"),
            **price_info,
            **self._sim_deal_info(product),
            "size_variant": product.get("size"),
            "inventory_status": product.get("inventory_status", "AVAILABLE"),
            "in_stock": product.get("inventory_status") == "AVAILABLE",
        }

    def _parse_search(self, data: Dict) -> List[Dict]:
        products = data.get("products", data.get("items", []))
        result = []
        for item in products:
            price = extract_price(str(item.get("price", "")))
            original = extract_price(str(item.get("original_price", ""))) or price
            result.append({
                "id": str(item.get("id", "")),
                "title": item.get("title", ""),
                "platform": self.name,
                "image_url": item.get("image_url") or item.get("thumbnail", ""),
                "current_price": price,
                "original_price": original,
                "discount_percent": extract_percent(str(item.get("discount", ""))) or 0,
                "in_stock": item.get("available", True),
            })
        return result

    def _parse_detail(self, data: Dict) -> Dict:
        return {
            "id": str(data.get("id", "")),
            "title": data.get("title", ""),
            "platform": self.name,
            "variants": data.get("variants", []),
            "price": extract_price(str(data.get("price", ""))),
        }

    def _parse_inventory(self, data: Dict, size: Optional[str]) -> Dict:
        variants = data.get("variants", [])
        if size:
            for variant in variants:
                if variant.get("size") == size:
                    return {
                        "inventory_status": variant.get("inventory_status", "OUT_OF_STOCK"),
                        "available": variant.get("inventory_status") == "AVAILABLE",
                        "size": size,
                    }
        return {
            "inventory_status": "AVAILABLE" if data.get("available", False) else "OUT_OF_STOCK",
            "available": data.get("available", False),
            "size": size,
        }

    def _parse_cart_add(self, data: Dict) -> Dict:
        return {
            "success": True,
            "cart_id": str(data.get("cart_id", "")),
            "subtotal": float(data.get("subtotal", 0)),
            "items": data.get("items", []),
        }

    def _parse_coupon(self, data: Dict) -> Dict:
        return {
            "success": data.get("success", False),
            "code": data.get("code", ""),
            "discount_amount": float(data.get("discount", 0)),
            "message": data.get("message", ""),
        }

    def _parse_checkout(self, data: Dict) -> Dict:
        return {
            "success": data.get("success", False),
            "order_id": str(data.get("order_id", "")),
            "status": data.get("status", "PLACED"),
            "total": float(data.get("total", 0)),
            "payment_method": data.get("payment_method", ""),
            "delivery_estimate": data.get("delivery_estimate", ""),
            "timestamp": now_iso(),
        }

    def _parse_cancel(self, data: Dict) -> Dict:
        return {
            "success": data.get("success", False),
            "status": data.get("status", ""),
            "refund": data.get("refund", ""),
        }

    def _parse_offers(self, data: Dict) -> List[Dict]:
        offers = data.get("offers", [])
        return [{
            "bank": o.get("bank", ""),
            "type": o.get("type", ""),
            "discount_percent": float(o.get("discount_percent", 0)),
            "max_discount": float(o.get("max_discount", 0)),
        } for o in offers]

    def _parse_delivery(self, data: Dict) -> Dict:
        return {
            "serviceable": data.get("serviceable", False),
            "primary_seller": data.get("seller", ""),
            "estimated_days": data.get("days", ""),
            "pin_code": data.get("pin_code", ""),
        }
