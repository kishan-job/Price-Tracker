"""AJIO platform integration (simulation-first with live API hooks)."""
import random
from typing import Any, Dict, List, Optional

from platforms.base import BasePlatform
from utils.helpers import extract_percent, extract_price, now_iso


class AjioPlatform(BasePlatform):
    name = "ajio"
    base_url = "https://www.ajio.com"
    cancel_window_minutes = 10

    _SIM_CATALOG = [
        {
            "id": "AJIO-HM-TSHIRT",
            "title": "H&M Basic Oversized T-shirt (Black)",
            "category": "clothing",
            "brand": "H&M",
            "base_price": 999.0,
            "original_price": 1999.0,
            "size": "M",
            "inventory_status": "AVAILABLE",
        },
        {
            "id": "AJIO-HM-SHORTS",
            "title": "H&M Cotton Chino Shorts (Black)",
            "category": "clothing",
            "brand": "H&M",
            "base_price": 1299.0,
            "original_price": 1999.0,
            "size": "M",
            "inventory_status": "AVAILABLE",
        },
        {
            "id": "AJIO-PUMA-HOODIE",
            "title": "Puma Essentials Hoodie (Grey)",
            "category": "clothing",
            "brand": "Puma",
            "base_price": 2999.0,
            "original_price": 4499.0,
            "size": "L",
            "inventory_status": "AVAILABLE",
        },
        {
            "id": "AJIO-CROCS",
            "title": "Crocs Classic Clog (Navy)",
            "category": "footwear",
            "brand": "Crocs",
            "base_price": 2499.0,
            "original_price": 3499.0,
            "size": "UK-8",
            "inventory_status": "AVAILABLE",
        },
        {
            "id": "AJIO-ADIDAS-SHOES",
            "title": "Adidas Superstar Sneakers (White)",
            "category": "footwear",
            "brand": "Adidas",
            "base_price": 6999.0,
            "original_price": 9999.0,
            "size": "UK-9",
            "inventory_status": "LOW_STOCK",
            "claim_percent": 81,
        },
    ]

    def __init__(self, config=None):
        super().__init__(config)
        self._seed_catalog(list(self._SIM_CATALOG))

    async def search_products(self, query: str, **kwargs) -> List[Dict]:
        if self._is_demo():
            return [self._decorate(p) for p in self._sim_search(query)]
        url = f"{self.base_url}/api/search"
        data = await self._get_json(url, params={"query": query})
        return self._parse_search(data)

    async def get_product_detail(self, product_id: str) -> Dict:
        if self._is_demo():
            product = self._find_in_catalog(product_id)
            return self._decorate(product) if product else {"error": "not_found"}
        url = f"{self.base_url}/api/product/{product_id}"
        return await self._get_json(url)

    async def check_inventory(self, product_id: str, size: Optional[str] = None) -> Dict:
        if self._is_demo():
            product = self._find_in_catalog(product_id)
            if not product:
                return {"inventory_status": "NOT_FOUND", "available": False}
            available = product.get("inventory_status") == "AVAILABLE"
            if size and product.get("size") and size != product.get("size"):
                available = False
            return {"inventory_status": "AVAILABLE" if available else "OUT_OF_STOCK",
                    "available": available, "size": size or product.get("size")}
        url = f"{self.base_url}/api/product/{product_id}/inventory"
        return await self._get_json(url)

    async def get_current_price(self, product_id: str) -> Optional[float]:
        if self._is_demo():
            product = self._find_in_catalog(product_id)
            return self._sim_price(product) if product else None
        url = f"{self.base_url}/api/product/{product_id}/price"
        data = await self._get_json(url)
        return extract_price(str(data.get("price", "")))

    async def add_to_cart(self, product_id: str, quantity: int = 1, size: Optional[str] = None, cart_id: Optional[str] = None) -> Dict:
        if self._is_demo():
            return self._sim_add_to_cart(product_id, quantity, size, cart_id)
        url = f"{self.base_url}/api/cart/add"
        return await self._post_json(url, {"product_id": product_id, "quantity": quantity, "size": size})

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
        return await self._post_json(url, {"code": code})

    async def checkout(self, cart_id: str, address: Dict, payment: Dict) -> Dict:
        if self._is_demo():
            return self._sim_checkout(cart_id, address, payment)
        url = f"{self.base_url}/api/checkout/{cart_id}"
        return await self._post_json(url, {"address": address, "payment": payment})

    async def cancel_order(self, order_id: str) -> Dict:
        if self._is_demo():
            return self._sim_cancel_order(order_id)
        url = f"{self.base_url}/api/orders/{order_id}/cancel"
        return await self._post_json(url, {})

    async def get_applicable_offers(self, product_id: str) -> List[Dict]:
        if self._is_demo():
            return [
                {"bank": "ICICI", "type": "credit", "discount_percent": 10, "max_discount": 600},
                {"bank": "Axis", "type": "credit", "discount_percent": 5, "max_discount": 400},
            ]
        url = f"{self.base_url}/api/product/{product_id}/offers"
        return await self._get_json(url)

    async def check_delivery(self, product_id: str, pin_code: str) -> Dict:
        if self._is_demo():
            return await self._sim_check_delivery(
                product_id, pin_code, seller="AJIO Logistics", estimated_days="3-5"
            )
        url = f"{self.base_url}/api/product/{product_id}/delivery"
        return await self._get_json(url, params={"pin": pin_code})

    def _decorate(self, product: Dict) -> Dict:
        price_info = self._sim_discount(product)
        return {"id": product["id"], "title": product["title"], "category": product.get("category"),
                "brand": product.get("brand"), "platform": self.name, "url": f"{self.base_url}/p/{product['id']}",
                "image_url": product.get("image_url"),
                **price_info, **self._sim_deal_info(product), "size_variant": product.get("size"),
                "inventory_status": product.get("inventory_status", "AVAILABLE"),
                "in_stock": product.get("inventory_status") == "AVAILABLE"}

    def _parse_search(self, data: Dict) -> List[Dict]:
        products = data.get("products", [])
        return [{"id": str(p.get("id", "")), "title": p.get("name", ""), "platform": self.name,
                 "image_url": p.get("image_url") or p.get("thumbnail", ""),
                 "current_price": extract_price(str(p.get("price", ""))),
                 "original_price": extract_price(str(p.get("original_price", ""))),
                 "discount_percent": extract_percent(str(p.get("discount", ""))) or 0,
                 "in_stock": p.get("available", True)} for p in products]
