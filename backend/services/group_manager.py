"""Grouped Purchases & Bundle Discounts manager.

Detects bundle opportunities (Buy X Get Y, threshold coupons, category combos,
multi-pack), groups qualifying items, and either auto-checks-out or requests
manual approval depending on the configured group mode.
"""
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from platforms.base import BasePlatform
from services.cod_guard import cod_guard, prepaid_payment, resolve_payment
from services.notifications import notifications
from services.storage import storage
from services.websocket import manager
from utils.helpers import (generate_id, get_address_for_platform, get_default_address,
                           now_iso, utc_now)
from utils.logger import logger


class GroupedPurchaseManager:
    """Manages purchase groups and bundle opportunities."""

    def __init__(self, platforms: Dict[str, BasePlatform], config: Dict):
        self.platforms = platforms
        self.config = config
        self.active_groups: Dict[str, Dict] = {}
        self.pending_items: List[Dict] = []
        self._group_settings = config.get("group_purchases", {})

    def reload_config(self) -> None:
        self.config = __import__("utils.helpers", fromlist=["load_json"]).load_json("config.json", {})
        self._group_settings = self.config.get("group_purchases", {})

    @property
    def mode(self) -> str:
        return self._group_settings.get("mode", "MANUAL_APPROVE_GROUP")

    @property
    def enabled(self) -> bool:
        return self._group_settings.get("enabled", True)

    # ---------- Item pool ----------
    async def add_item_to_pool(self, product: Dict, platform_name: str) -> Dict:
        """Add a matched item to the group pool and check for opportunities."""
        if not self.enabled:
            return {"status": "DISABLED", "message": "Group purchases disabled"}

        entry = {
            "item_id": generate_id("ITEM-"),
            "product": product,
            "platform": platform_name,
            "added_at": now_iso(),
            "price": product.get("current_price") or product.get("price"),
        }
        self.pending_items.append(entry)

        opportunity = await self.evaluate_opportunities()
        if opportunity:
            group = await self._create_group(opportunity)
            if self.mode == "AUTO_GROUP":
                return await self._auto_checkout(group)
            # MANUAL_APPROVE_GROUP
            return {
                "status": "PENDING_APPROVAL",
                "group": self._format_group(group),
                "expires_in_seconds": 300,
            }

        return {
            "status": "PENDING",
            "message": "Item added to pool. Waiting for grouping opportunity.",
            "pending_count": len(self.pending_items),
        }

    # ---------- Opportunity detection ----------
    async def evaluate_opportunities(self) -> Optional[Dict]:
        """Find the best grouping opportunity from the pending pool."""
        strategies = self._group_settings.get("strategies", [])
        if not strategies:
            return None

        best = None
        best_savings = 0.0

        for strategy in strategies:
            strategy_type = strategy.get("type")

            if strategy_type == "BUY_X_GET_Y":
                # Buy X Get Y (same platform + category)
                by_category = {}
                for item in self.pending_items:
                    cat = item["product"].get("category", "other")
                    by_category.setdefault(cat, []).append(item)

                for category, items in by_category.items():
                    trigger = strategy.get("trigger", {})
                    if trigger.get("category") == category and len(items) >= trigger.get("min_items", 3):
                        deal = self._buy_x_get_y(items, strategy)
                        if deal and deal["savings"] > best_savings:
                            best, best_savings = deal, deal["savings"]

            elif strategy_type == "THRESHOLD_DISCOUNT":
                # Threshold coupons (same platform)
                by_platform = {}
                for item in self.pending_items:
                    by_platform.setdefault(item["platform"], []).append(item)

                for platform_name, items in by_platform.items():
                    total = sum(i["price"] or 0 for i in items)
                    min_order = strategy.get("trigger", {}).get("min_order", 0)
                    if total >= min_order:
                        savings = strategy.get("discount", {}).get("flat_amount", 0)
                        if savings > best_savings:
                            best = {
                                "type": "THRESHOLD_DISCOUNT",
                                "name": strategy.get("name", "Threshold Deal"),
                                "platform": platform_name,
                                "items": items,
                                "savings": savings,
                                "total": total - savings,
                                "coupon_code": strategy.get("name"),
                            }
                            best_savings = savings

            elif strategy_type == "PERCENTAGE_DISCOUNT":
                # Percentage discount (platform + category group)
                wanted_category = strategy.get("trigger", {}).get("category")
                by_platform_category = {}
                for item in self.pending_items:
                    cat = item["product"].get("category", "other")
                    by_platform_category.setdefault((item["platform"], cat), []).append(item)

                for (platform_name, category), items in by_platform_category.items():
                    if wanted_category and category != wanted_category:
                        continue
                    deal = self._percentage_discount(items, strategy)
                    if deal and deal["savings"] > best_savings:
                        best, best_savings = deal, deal["savings"]

            elif strategy_type == "CATEGORY_COMBO":
                # Category combo (same platform)
                by_platform = {}
                for item in self.pending_items:
                    by_platform.setdefault(item["platform"], []).append(item)

                for platform_name, items in by_platform.items():
                    deal = self._category_combo(items, strategy)
                    if deal and deal["savings"] > best_savings:
                        best, best_savings = deal, deal["savings"]

            elif strategy_type == "MULTI_PACK":
                # Multi-pack (same platform)
                by_platform = {}
                for item in self.pending_items:
                    by_platform.setdefault(item["platform"], []).append(item)

                for platform_name, items in by_platform.items():
                    deal = self._multi_pack(items, strategy)
                    if deal and deal["savings"] > best_savings:
                        best, best_savings = deal, deal["savings"]

            elif strategy_type == "BANK_OFFER":
                # Bank offer (same platform)
                by_platform = {}
                for item in self.pending_items:
                    by_platform.setdefault(item["platform"], []).append(item)

                for platform_name, items in by_platform.items():
                    deal = self._bank_offer(items, strategy)
                    if deal and deal["savings"] > best_savings:
                        best, best_savings = deal, deal["savings"]

        return best

    def _buy_x_get_y(self, items: List[Dict], strategy: Dict) -> Optional[Dict]:
        trigger = strategy.get("trigger", {})
        min_items = trigger.get("min_items", 3)
        if len(items) < min_items:
            return None

        sorted_items = sorted(items, key=lambda i: i["price"] or 0, reverse=True)
        deal_items = sorted_items[:min_items]
        cheapest = sorted_items[-1]
        savings = cheapest["price"] or 0
        total = sum(i["price"] or 0 for i in deal_items) - savings

        return {
            "type": "BUY_X_GET_Y",
            "name": strategy.get("name", "Buy X Get Y"),
            "platform": deal_items[0]["platform"],
            "items": deal_items,
            "free_item": cheapest,
            "savings": savings,
            "total": total,
        }

    def _percentage_discount(self, items: List[Dict], strategy: Dict) -> Optional[Dict]:
        trigger = strategy.get("trigger", {})
        min_items = trigger.get("min_items", 1)
        if len(items) < min_items:
            return None

        total = sum(i["price"] or 0 for i in items)
        discount = strategy.get("discount", {})
        percent = discount.get("percent", 0)
        max_discount = discount.get("max_discount")
        savings = total * percent / 100
        if max_discount is not None:
            savings = min(savings, max_discount)

        return {
            "type": "PERCENTAGE_DISCOUNT",
            "name": strategy.get("name", "Percentage Discount"),
            "platform": items[0]["platform"],
            "items": items,
            "savings": savings,
            "total": total - savings,
            "coupon_code": strategy.get("name"),
        }

    def _category_combo(self, items: List[Dict], strategy: Dict) -> Optional[Dict]:
        trigger = strategy.get("trigger", {})
        categories = trigger.get("categories", [])
        min_per_category = trigger.get("min_per_category", 1)
        flat_amount = strategy.get("discount", {}).get("flat_amount", 0)

        by_category = {}
        for item in items:
            cat = item["product"].get("category", "other")
            by_category.setdefault(cat, []).append(item)

        for category in categories:
            if len(by_category.get(category, [])) < min_per_category:
                return None

        total = sum(i["price"] or 0 for i in items)
        savings = flat_amount

        return {
            "type": "CATEGORY_COMBO",
            "name": strategy.get("name", "Category Combo"),
            "platform": items[0]["platform"],
            "items": items,
            "savings": savings,
            "total": total - savings,
        }

    def _multi_pack(self, items: List[Dict], strategy: Dict) -> Optional[Dict]:
        trigger = strategy.get("trigger", {})
        quantity = trigger.get("quantity", 3)
        pack_price = strategy.get("discount", {}).get("pack_price", 0)

        # Prefer same category: fill the pack from the largest category group first.
        by_category = {}
        for item in items:
            cat = item["product"].get("category", "other")
            by_category.setdefault(cat, []).append(item)

        selected = []
        for cat_items in sorted(by_category.values(), key=len, reverse=True):
            for item in sorted(cat_items, key=lambda i: i["price"] or 0, reverse=True):
                if len(selected) >= quantity:
                    break
                selected.append(item)
            if len(selected) >= quantity:
                break

        if len(selected) < quantity:
            return None

        sorted_items = sorted(selected, key=lambda i: i["price"] or 0, reverse=True)
        total = sum(i["price"] or 0 for i in sorted_items)
        savings = max(total - pack_price, 0)
        if savings <= 0:
            return None

        return {
            "type": "MULTI_PACK",
            "name": strategy.get("name", "Multi Pack"),
            "platform": items[0]["platform"],
            "items": sorted_items,
            "savings": savings,
            "total": pack_price,
        }

    def _bank_offer(self, items: List[Dict], strategy: Dict) -> Optional[Dict]:
        trigger = strategy.get("trigger", {})
        card_bank = trigger.get("card_bank", "")
        saved_cards = self.config.get("payment", {}).get("saved_cards", [])
        if not card_bank or not any(card_bank.lower() in str(card).lower() for card in saved_cards):
            return None

        total = sum(i["price"] or 0 for i in items)
        discount = strategy.get("discount", {})
        percent = discount.get("percent", 0)
        max_discount = discount.get("max_discount")
        savings = total * percent / 100
        if max_discount is not None:
            savings = min(savings, max_discount)

        return {
            "type": "BANK_OFFER",
            "name": strategy.get("name", "Bank Offer"),
            "platform": items[0]["platform"],
            "items": items,
            "savings": savings,
            "total": total - savings,
        }

    # ---------- Group lifecycle ----------
    async def _create_group(self, opportunity: Dict) -> Dict:
        group = {
            "group_id": generate_id("GRP-"),
            "opportunity": opportunity,
            "items": opportunity["items"],
            "status": "PENDING_APPROVAL" if self.mode == "MANUAL_APPROVE_GROUP" else "READY",
            "created_at": now_iso(),
            "expires_at": (utc_now() + timedelta(minutes=5)).isoformat(),
            "total_savings": opportunity["savings"],
            "final_total": opportunity["total"],
            "mode": self.mode,
        }
        self.active_groups[group["group_id"]] = group
        return group

    async def _auto_checkout(self, group: Dict) -> Dict:
        result = await self._execute_group_checkout(group)
        return result

    async def approve_group(self, group_id: str, approved: bool) -> Dict:
        """Handle user approval/decline of a grouped purchase."""
        group = self.active_groups.get(group_id)
        if not group:
            return {"success": False, "error": "Group not found"}

        try:
            expires = datetime.fromisoformat(group["expires_at"])
            if utc_now() > expires:
                group["status"] = "EXPIRED"
                return {"success": False, "error": "Approval window expired"}
        except (ValueError, KeyError):
            pass

        if not approved:
            group["status"] = "DECLINED"
            await manager.broadcast("GROUP_DECLINED", {"group_id": group_id})
            return {"success": True, "message": "Group declined"}

        group["status"] = "APPROVED"
        result = await self._execute_group_checkout(group)

        # Remove purchased items from pool
        purchased_ids = {i["item_id"] for i in group["items"]}
        self.pending_items = [i for i in self.pending_items if i["item_id"] not in purchased_ids]
        self.active_groups.pop(group_id, None)

        return result

    async def _execute_group_checkout(self, group: Dict) -> Dict:
        """Check out all items in a group together via the platform."""
        platform_name = group["opportunity"]["platform"]
        platform = self.platforms.get(platform_name)
        if not platform:
            return {"success": False, "error": f"Platform {platform_name} not configured"}

        address = get_address_for_platform(self.config, platform_name)
        payment = self.config.get("payment", {"method": "COD"})

        try:
            # Add all items to the same cart (needed for bundle/quantity coupons)
            cart_id = None
            for item in group["items"]:
                cart = await platform.add_to_cart(
                    item["product"]["id"], quantity=1,
                    size=item["product"].get("size_variant"), cart_id=cart_id,
                )
                cart_id = cart.get("cart_id", cart_id)

            # Apply coupon for threshold deals
            if group["opportunity"].get("coupon_code"):
                await platform.apply_coupon(cart_id, group["opportunity"]["coupon_code"])

            # Final total check
            cart_total = await platform.get_cart_total(cart_id)
            expected = group["opportunity"]["total"]
            if abs(cart_total - expected) > max(expected * 0.05, 50):
                logger.warning(f"Group total mismatch: expected {expected}, got {cart_total}")
                group["status"] = "PRICE_MISMATCH"
                return {"success": False, "error": "PRICE_MISMATCH", "expected": expected, "actual": cart_total}

            # Constraint 3: COD velocity guard applies to group checkouts too.
            guard = resolve_payment(self.config, payment)
            if guard["blocked"]:
                return {"success": False, "error": "COD_VELOCITY_BLOCKED"}
            resolved_payment = guard["payment"]
            cod_account = guard["account"]

            result = await platform.checkout(cart_id, address, resolved_payment)
            if not result.get("success"):
                reason = result.get("reason", "CHECKOUT_FAILED")
                return {"success": False, "error": reason, "details": result}

            order = {
                "order_id": result.get("order_id") or generate_id(f"{platform_name.upper()}-GRP-"),
                "platform": platform_name,
                "product_id": [i["product"].get("id") for i in group["items"]],
                "product_name": f"Group: {group['opportunity']['name']} ({len(group['items'])} items)",
                "items": [i["product"].get("title") for i in group["items"]],
                "image_url": group["items"][0]["product"].get("image_url") if group["items"] else "",
                "original_price": round(sum((i["price"] or 0) for i in group["items"]) + group["opportunity"]["savings"], 2),
                "purchase_price": group["opportunity"]["total"],
                "discount_percent": round(group["opportunity"]["savings"] / max(group["original_price"] if False else sum(i["price"] or 0 for i in group["items"]), 1) * 100, 1),
                "size_variant": None,
                "payment_method": resolved_payment.get("method", "COD"),
                "delivery_estimate": result.get("delivery_estimate", ""),
                "shipping_address": address.get("name", ""),
                "shipping_pin_code": address.get("pin_code", ""),
                "status": "PLACED",
                "timestamp": now_iso(),
                "group_type": group["opportunity"]["type"],
                "bundle_name": group["opportunity"]["name"],
                "cancellation_window_minutes": 10,
                "cancellable": True,
            }
            if cod_account:
                order["account"] = cod_account
            if guard["fallback_used"]:
                order["cod_fallback_used"] = True
            await storage.add_order(order)
            if resolved_payment.get("method") == "COD" and cod_account:
                cod_guard.record_cod_order(cod_account)
            await manager.broadcast("NEW_ORDER", order)
            await notifications.notify("GROUP_ORDER_PLACED", "Group Order Placed",
                                       f"{order['product_name']} @ ₹{order['purchase_price']}", order)
            return {"success": True, "order": order}

        except Exception as e:
            logger.error(f"Group checkout failed: {e}")
            return {"success": False, "error": str(e)}

    # ---------- Formatting ----------
    def _format_group(self, group: Dict) -> Dict:
        return {
            "group_id": group["group_id"],
            "opportunity_type": group["opportunity"]["type"],
            "opportunity_name": group["opportunity"]["name"],
            "platform": group["opportunity"]["platform"],
            "items": [{
                "title": i["product"].get("title"),
                "price": i["price"],
                "size_variant": i["product"].get("size_variant"),
                "platform": i["platform"],
            } for i in group["items"]],
            "free_item": group["opportunity"].get("free_item", {}).get("product", {}).get("title"),
            "savings": group["total_savings"],
            "final_total": group["final_total"],
            "expires_at": group["expires_at"],
            "status": group["status"],
            "item_count": len(group["items"]),
            "subtotal": round(group["final_total"] + group["total_savings"], 2),
            "group_needs": self._group_needs(self._strategy_for(group["opportunity"])),
            "payment_method": self.config.get("payment", {}).get("method", "COD"),
            "delivery_estimate": "2-5 days",
            "mode": group["mode"],
        }

    def _strategy_for(self, opportunity: Dict) -> Optional[Dict]:
        """Return the configured strategy matching an opportunity's type and name."""
        for s in self._group_settings.get("strategies", []):
            if s.get("type") == opportunity.get("type") and s.get("name") == opportunity.get("name"):
                return s
        return None

    def _group_needs(self, strategy: Optional[Dict]) -> Optional[int]:
        """Minimum item count a strategy requires to trigger (None if not count-based)."""
        if not strategy:
            return None
        t = strategy.get("trigger", {})
        stype = strategy.get("type")
        if stype in ("BUY_X_GET_Y", "PERCENTAGE_DISCOUNT"):
            return t.get("min_items")
        if stype == "MULTI_PACK":
            return t.get("quantity")
        if stype == "CATEGORY_COMBO":
            return t.get("min_per_category", 1) * len(t.get("categories", []))
        return None  # THRESHOLD_DISCOUNT / BANK_OFFER

    def get_pending_groups(self) -> List[Dict]:
        return [
            self._format_group(g)
            for g in self.active_groups.values()
            if g["status"] == "PENDING_APPROVAL"
        ]

    def get_pool_status(self) -> Dict:
        active = self._active_strategy()
        needed, potential = (None, 0.0) if active is None else self._strategy_potential(active)
        return {
            "pending_count": len(self.pending_items),
            "mode": self.mode,
            "enabled": self.enabled,
            "items": [{"title": i["product"].get("title"), "platform": i["platform"], "price": i["price"]}
                      for i in self.pending_items],
            "strategy": {"type": active["type"], "name": active["name"]} if active else None,
            "needed_count": needed,
            "potential_savings": potential,
        }

    def _strategy_potential(self, strategy: Dict) -> tuple:
        """Return (needed_count, potential_savings) for ONE strategy against the whole pool."""
        pool = self.pending_items
        prices = [(i["price"] or 0) for i in pool]
        total = sum(prices)
        t = strategy.get("trigger", {})
        d = strategy.get("discount", {})
        stype = strategy.get("type")

        if stype == "BUY_X_GET_Y":
            needed = t.get("min_items")
            cat = t.get("category")
            cat_p = [i["price"] or 0 for i in pool if i["product"].get("category") == cat]
            sav = min(cat_p) if len(cat_p) >= needed else 0.0
        elif stype == "THRESHOLD_DISCOUNT":
            needed = None
            sav = d.get("flat_amount", 0) if total >= t.get("min_order", 0) else 0.0
        elif stype == "PERCENTAGE_DISCOUNT":
            needed = t.get("min_items", 1)
            cat = t.get("category")
            cat_p = [i["price"] or 0 for i in pool if i["product"].get("category") == cat]
            raw = sum(cat_p) * d.get("percent", 0) / 100
            sav = min(raw, d.get("max_discount") or raw) if len(cat_p) >= needed else 0.0
        elif stype == "CATEGORY_COMBO":
            needed = t.get("min_per_category", 1) * len(t.get("categories", []))
            ok = all(sum(1 for i in pool if i["product"].get("category") == c)
                     >= t.get("min_per_category", 1) for c in t.get("categories", []))
            sav = d.get("flat_amount", 0) if ok else 0.0
        elif stype == "MULTI_PACK":
            needed = t.get("quantity")
            sav = max(sum(sorted(prices, reverse=True)[:needed]) - d.get("pack_price", 0), 0) if len(pool) >= needed else 0.0
        elif stype == "BANK_OFFER":
            needed = None
            cards = self.config.get("payment", {}).get("saved_cards", [])
            raw = total * d.get("percent", 0) / 100
            sav = min(raw, d.get("max_discount") or raw) if any(
                t.get("card_bank", "").lower() in str(c).lower() for c in cards) else 0.0
        else:
            needed, sav = None, 0.0
        return needed, round(sav, 2)

    def _active_strategy(self) -> Optional[Dict]:
        best, best_sav = None, -1.0
        for s in self._group_settings.get("strategies", []):
            _, sav = self._strategy_potential(s)
            if sav > best_sav:
                best, best_sav = s, sav
        return best

    def _strategy_categories(self, strategy: Dict) -> List[str]:
        t = strategy.get("trigger", {})
        if t.get("category"):
            return [t["category"]]
        return list(t.get("categories") or [])

    def get_matching_items(self) -> List[Dict]:
        """Tracked products matching the active category-scoped strategy, not already pooled."""
        active = None
        best_sav = -1.0
        for s in self._group_settings.get("strategies", []):
            cats = self._strategy_categories(s)
            if not cats:
                continue
            _, sav = self._strategy_potential(s)
            if sav > best_sav:
                active, best_sav = s, sav
        if not active:
            return []
        cats = self._strategy_categories(active)
        in_pool = {i["product"].get("id") for i in self.pending_items}
        out = []
        for p in storage.get_products():
            if not p.get("category") or p["category"] not in cats or p.get("id") in in_pool:
                continue
            out.append({
                "product_id": p.get("id"),
                "title": p.get("title"),
                "category": p.get("category"),
                "price": p.get("current_price") or p.get("price"),
                "platform": p.get("platform"),
            })
        return out

    async def clear_pool(self) -> None:
        self.pending_items = []


# Lazy singleton wired up at server startup
group_manager: Optional[GroupedPurchaseManager] = None


def init_group_manager(platforms: Dict[str, BasePlatform], config: Dict) -> GroupedPurchaseManager:
    """Initialize (or re-initialize) the group manager singleton."""
    global group_manager
    group_manager = GroupedPurchaseManager(platforms, config)
    return group_manager
