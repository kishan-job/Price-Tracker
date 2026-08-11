"""Background monitoring service.

Scans configured products across platforms on an interval, detects matches,
and routes them based on the pipeline mode (AUTO_BUY / MANUAL_APPROVE /
LIST_ONLY). Also handles restock watching for out-of-stock items.
"""
import asyncio
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from platforms.base import BasePlatform
from services.checkout import CheckoutEngine
from services.notifications import notifications
from services.storage import storage
from services.websocket import manager
from utils.helpers import (generate_id, get_address_for_platform, get_default_address,
                           load_json, now_iso, utc_now)
from utils.logger import logger


class RestockWatcher:
    """Watches out-of-stock items and notifies (or auto-buys) on restock."""

    def __init__(self):
        self._watchlist: Dict[str, Dict] = {}
        self._lock = asyncio.Lock()

    def add(self, product: Dict, platform: BasePlatform, settings: Optional[Dict] = None) -> None:
        settings = settings or {}
        self._watchlist[product["id"]] = {
            "product": product,
            "platform": platform,
            "auto_buy": settings.get("auto_buy_on_restock", False),
            "notify": settings.get("notify", True),
            "added_at": now_iso(),
            "status": "WATCHING",
        }

    def remove(self, product_id: str) -> bool:
        return self._watchlist.pop(product_id, None) is not None

    def items(self) -> List[Dict]:
        return list(self._watchlist.values())

    async def check_all(self, checkout_engine: CheckoutEngine) -> None:
        for key, watch in list(self._watchlist.items()):
            try:
                inventory = await watch["platform"].check_inventory(
                    watch["product"]["id"], watch["product"].get("size_variant")
                )
                if inventory.get("inventory_status") == "AVAILABLE":
                    watch["status"] = "RESTOCKED"
                    watch["restocked_at"] = now_iso()

                    if watch["notify"]:
                        await notifications.notify(
                            "RESTOCK",
                            "Item Restocked!",
                            f"{watch['product'].get('title')} is available again",
                            watch["product"],
                        )

                    if watch["auto_buy"]:
                        config = load_json("config.json", {})
                        address = get_address_for_platform(config, watch["platform"].name)
                        payment = config.get("payment", {"method": "COD"})
                        await checkout_engine.buy_single(watch["product"], address, payment)

                    await manager.broadcast("RESTOCK_ALERT", watch["product"])
                    self._watchlist.pop(key, None)
            except Exception as e:
                logger.debug(f"Restock check error for {key}: {e}")


class MonitorService:
    """Periodically scans tracked products and routes matches."""

    def __init__(self, platforms: Dict[str, BasePlatform], checkout_engines: Dict[str, CheckoutEngine]):
        self.platforms = platforms
        self.checkout_engines = checkout_engines
        self.config = load_json("config.json", {})
        self._running = False
        self._paused = False
        self._stop_event = asyncio.Event()
        self.restock_watcher = RestockWatcher()
        self._scans_run = 0

    def reload_config(self) -> None:
        self.config = load_json("config.json", {})

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_paused(self) -> bool:
        return self._paused

    def set_paused(self, paused: bool) -> None:
        self._paused = paused
        logger.info(f"Monitoring {'paused' if paused else 'resumed'}")

    def toggle_pause(self) -> bool:
        self._paused = not self._paused
        return self._paused

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._stop_event.clear()
        asyncio.create_task(self._run_loop())
        logger.info("Monitor started")

    async def stop(self) -> None:
        self._running = False
        self._stop_event.set()
        logger.info("Monitor stopped")

    def emergency_stop_autobuy(self) -> None:
        """Immediately switch AUTO_BUY to LIST_ONLY (emergency kill)."""
        self.config["pipeline"]["mode"] = "LIST_ONLY"
        self._save_pipeline_mode("LIST_ONLY")
        logger.warning("EMERGENCY STOP: AUTO_BUY switched to LIST_ONLY")

    def _save_pipeline_mode(self, mode: str) -> None:
        self.config["pipeline"]["mode"] = mode
        from utils.helpers import save_json
        save_json("config.json", self.config)

    async def _run_loop(self) -> None:
        logger.info("Monitor loop started")
        while self._running:
            # Re-read config each iteration so dashboard changes to mode,
            # scenario, or scan interval apply without a server restart.
            self.reload_config()
            scan_interval = self._current_scan_interval()
            max_runs = self._current_max_runs()
            single_run = self._current_single_run()

            if not self._paused:
                try:
                    await self._scan_once()
                    self._scans_run += 1
                    if single_run and self._scans_run >= 1:
                        logger.info("single_run scenario complete; stopping auto-scan")
                        await self.stop()
                        break
                    if max_runs and self._scans_run >= max_runs:
                        logger.info(f"Reached max runs ({max_runs}); stopping auto-scan")
                        await self.stop()
                        break
                except Exception as e:
                    logger.error(f"Scan error: {e}")

                # Restock watch in parallel
                for platform_name, engine in self.checkout_engines.items():
                    try:
                        await self.restock_watcher.check_all(engine)
                    except Exception as e:
                        logger.debug(f"Restock check error: {e}")

            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=max(scan_interval, 1))
                break  # stop requested
            except asyncio.TimeoutError:
                continue

    def _current_scan_interval(self) -> int:
        """Resolve the active scenario's scan interval (fallback to default)."""
        interval = self.config.get("monitoring", {}).get("default_scan_interval", 60)
        scenario = self.config.get("scenarios", {})
        preset = scenario.get("presets", {}).get(scenario.get("active", ""), {})
        return preset.get("scan_interval", interval)

    def _current_max_runs(self) -> Optional[int]:
        """Resolve the active scenario's max_runs (None = unlimited)."""
        scenario = self.config.get("scenarios", {})
        preset = scenario.get("presets", {}).get(scenario.get("active", ""), {})
        return preset.get("max_runs")

    def _current_single_run(self) -> bool:
        """Return True when the active scenario should run exactly once."""
        scenario = self.config.get("scenarios", {})
        preset = scenario.get("presets", {}).get(scenario.get("active", ""), {})
        return bool(preset.get("single_run"))

    def _current_high_claim_threshold(self) -> Optional[float]:
        """Resolve the active scenario's high-claim auto-buy gate (None = disabled).

        WP-20 (Scenario 8): an explicit gate that force-buys any matching deal
        above this claim % so it can't sell out between scan and checkout.
        A per-preset value wins over the scenario-level toggle; either being
        unset disables the gate.
        """
        scenario = self.config.get("scenarios", {})
        preset = scenario.get("presets", {}).get(scenario.get("active", ""), {})
        threshold = preset.get("auto_buy_high_claim_threshold")
        if threshold is None:
            threshold = scenario.get("auto_buy_high_claim_threshold")
        return threshold

    async def _scan_once(self) -> None:
        products = storage.get_products()
        if not products:
            return

        # Prioritize high-claim lightning deals so they get bought first
        # before they sell out (only in AUTO_BUY, where order matters).
        if self.config.get("tracking", {}).get("prioritize_high_claim_deals", True):
            products = sorted(
                products,
                key=lambda p: (p.get("claim_percent") or 0),
                reverse=True,
            )

        mode = self.config.get("pipeline", {}).get("mode", "MANUAL_APPROVE")
        payment = self.config.get("payment", {"method": "COD"})

        for product in products:
            if not self._running or self._paused:
                return
            platform = self.platforms.get(product.get("platform"))
            if not platform or not platform.config.get("enabled", True):
                continue
            address = get_address_for_platform(self.config, product.get("platform"))

            high_priority = False
            try:
                high_priority = bool(
                    await self._process_product(product, platform, mode, address, payment)
                )
                await storage.record_price(product["id"], product.get("current_price") or 0, product.get("platform"))
            except Exception as e:
                logger.warning(f"Processing {product.get('title')} failed: {e}")

            # Respect rate limits between products, but skip the throttle right
            # after a HIGH-priority force-buy (WP-20) so the deal can't sell
            # out between scan and checkout.
            if not high_priority:
                delay = self.config.get("monitoring", {}).get("request_delay_ms", 500) / 1000
                await asyncio.sleep(delay)

    async def _process_product(self, product: Dict, platform: BasePlatform, mode: str,
                               address: Dict, payment: Dict) -> bool:
        """Process one matched product.

        Returns True when a HIGH-priority force-buy (WP-20 >threshold claim
        gate) actually placed an order, so _scan_once can skip the throttle.
        """
        # Fetch fresh detail
        detail = await platform.get_product_detail(product["id"])
        if not detail or detail.get("error"):
            return False

        current = detail.get("current_price") or await platform.get_current_price(product["id"])

        # Match threshold check
        thresholds = self.config.get("tracking", {}).get("price_thresholds", {})
        max_price = thresholds.get("max_price") or product.get("max_price")
        min_discount = thresholds.get("min_discount_percent") or product.get("min_discount_percent", 0)

        discount = detail.get("discount_percent", 0)
        matches = True
        if max_price and (current or 0) > max_price:
            matches = False
        if min_discount and discount < min_discount:
            matches = False

        if not matches:
            return False

        claim_percent = detail.get("claim_percent") or 0
        lightning_deal = bool(detail.get("lightning_deal"))

        # Broadcast match to dashboard
        await manager.broadcast("PRODUCT_MATCH", {
            **product,
            "current_price": current,
            "discount_percent": discount,
            "claim_percent": claim_percent,
            "lightning_deal": lightning_deal,
            "status": "MATCHED",
        })

        # WP-16: Price drop / discount threshold alerts (fire regardless of mode)
        await self._maybe_fire_threshold_alert(product, platform.name, current, discount)

        if mode == "LIST_ONLY":
            await manager.broadcast("NEW_LISTING", {
                **product, "current_price": current,
                "claim_percent": claim_percent, "lightning_deal": lightning_deal,
            })
            return False

        if mode == "MANUAL_APPROVE":
            # WP-23: push the match into the manual-approval card GRID so the
            # dashboard shows a buyable card (Buy Now / Wishlist / Remove) in
            # addition to the ephemeral approval stream.
            await manager.broadcast("MANUAL_MATCH", {
                **product, "current_price": current, "discount_percent": discount,
                "claim_percent": claim_percent, "lightning_deal": lightning_deal,
                "platform": platform.name,
                "status": "MANUAL_MATCH",
            })
            approval = {
                "approval_id": generate_id("APPR-"),
                "product": {
                    **product, "current_price": current, "discount_percent": discount,
                    "claim_percent": claim_percent, "lightning_deal": lightning_deal,
                },
                "platform": platform.name,
                "created_at": now_iso(),
                "expires_at": (utc_now() + timedelta(seconds=60)).isoformat(),
            }
            await manager.broadcast("APPROVAL_REQUIRED", approval)
            return False

        # AUTO_BUY
        if mode == "AUTO_BUY":
            engine = self.checkout_engines.get(platform.name)
            if not engine:
                return False

            # WP-20 (Scenario 8): explicit high-claim gate. Force-buy any deal
            # above the scenario threshold so it can't sell out between scan and
            # checkout. HIGH-priority buys skip the inter-product throttle.
            high_claim_threshold = self._current_high_claim_threshold()
            is_high_priority = (high_claim_threshold is not None
                                and claim_percent > high_claim_threshold)
            if is_high_priority:
                logger.info(f"HIGH PRIORITY: {product.get('title')} @ {claim_percent}% "
                            f"claimed (> threshold {high_claim_threshold}%) - force-buy")

            # Dedupe: don't re-buy a product that already has a PLACED order.
            already_bought = [
                o for o in storage.get_orders("PLACED")
                if o.get("product_id") == product["id"] and o.get("platform") == platform.name
            ]
            if already_bought:
                logger.info(f"Already purchased {product.get('title')} - skipping duplicate")
                return False

            # Daily purchase / spend limits
            limit = self._check_daily_limits()
            if limit.get("hit"):
                logger.warning(f"Auto-buy limit reached ({limit['reason']}): {limit}")
                await manager.broadcast("LIMIT_REACHED", limit)
                await notifications.notify(
                    "AUTO_BUY_LIMIT", "Auto-Buy Limit Reached",
                    f"{limit['reason']}: {limit.get('count', 0)}/{limit.get('limit', '')}",
                    limit,
                )
                self.emergency_stop_autobuy()  # switch AUTO_BUY -> LIST_ONLY
                return False

            result = await engine.buy_single(
                {**product, "current_price": current, "discount_percent": discount,
                 "claim_percent": claim_percent, "lightning_deal": lightning_deal,
                 "priority": "HIGH" if is_high_priority else None},
                address, payment,
            )
            if result.get("success"):
                await manager.broadcast("NEW_ORDER", result["order"])
            # Only a succeeded HIGH-priority force-buy tells _scan_once to skip
            # the next throttle; a failed buy still rate-limits normally.
            return is_high_priority and bool(result.get("success"))

    async def _maybe_fire_threshold_alert(self, product: Dict, platform_name: str,
                                          current_price: float, discount_percent: float) -> None:
        """Fire a PRICE_ALERT when a matched product crosses configured thresholds.

        Reads notifications.threshold_alerts:
          - price_drop_threshold: alert when current price drops to/below this ₹ value
          - discount_threshold:  alert when discount % reaches/beats this value
        Skips silently when threshold alerts are disabled or no threshold is set.
        """
        ta = self.config.get("notifications", {}).get("threshold_alerts", {})
        if ta.get("price_drop_alert") is False:
            return

        price_drop = ta.get("price_drop_threshold")
        min_discount = ta.get("discount_threshold") or 0

        reasons = []
        if price_drop is not None and current_price is not None and current_price <= price_drop:
            reasons.append(f"price ₹{current_price:,.0f} ≤ threshold ₹{price_drop:,.0f}")
        if min_discount and discount_percent is not None and discount_percent >= min_discount:
            reasons.append(f"discount {discount_percent}% ≥ {min_discount}%")

        if not reasons:
            return

        data = {
            "product_id": product.get("id"),
            "title": product.get("title"),
            "platform": platform_name,
            "current_price": current_price,
            "discount_percent": discount_percent,
            "reason": reasons,
        }
        await manager.broadcast("PRICE_ALERT", data)
        await notifications.notify(
            "PRICE_ALERT",
            f"Price alert: {product.get('title')}",
            f"{platform_name} · " + " · ".join(reasons),
            data,
        )

    def _check_daily_limits(self) -> Dict:
        """Check daily AUTO_BUY purchase count and spend limits."""
        limits = self.config.get("pipeline", {}).get("auto_buy_limits", {})
        daily_limit = limits.get("daily_purchase_limit")
        spend_limit = limits.get("daily_spend_limit")
        today = utc_now().date().isoformat()
        placed_today = [
            o for o in storage.get_orders("PLACED")
            if o.get("timestamp", "").startswith(today)
        ]
        count = len(placed_today)
        spend = round(sum(o.get("purchase_price") or 0 for o in placed_today), 2)
        if daily_limit and count >= daily_limit:
            return {"hit": True, "reason": "DAILY_PURCHASE_LIMIT",
                    "count": count, "limit": daily_limit, "spend": spend}
        if spend_limit and spend >= spend_limit:
            return {"hit": True, "reason": "DAILY_SPEND_LIMIT",
                    "spend": spend, "limit": spend_limit, "count": count}
        return {"hit": False, "count": count, "spend": spend}


# Lazy singleton wired up at server startup
monitor: Optional[MonitorService] = None


def init_monitor(platforms: Dict[str, BasePlatform],
                 checkout_engines: Dict[str, CheckoutEngine]) -> MonitorService:
    """Initialize (or re-initialize) the monitor singleton."""
    global monitor
    monitor = MonitorService(platforms, checkout_engines)
    return monitor
