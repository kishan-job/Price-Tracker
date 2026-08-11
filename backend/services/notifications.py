"""Notification service: sound, desktop push, and webhook alerts."""
import asyncio
import json
import os
import platform
import subprocess
from typing import Any, Dict, Optional

import httpx

from utils.helpers import load_json
from utils.logger import logger


class NotificationService:
    """Handles all outbound notifications (sound, desktop, webhook)."""

    def __init__(self):
        self.config_path = "config.json"
        self._config = load_json(self.config_path, {})

    def reload_config(self) -> None:
        self._config = load_json(self.config_path, {})

    # ---------- Sound ----------
    def play_sound(self, event_type: str = "default") -> None:
        """Play a notification sound (best-effort, cross-platform)."""
        # Check if sound is enabled globally
        if not self._config.get("notifications", {}).get("sound_enabled", True):
            return

        # Check if this specific event type has sound enabled
        event_toggles = self._config.get("notifications", {}).get("event_toggles", {})
        if event_type != "default" and not event_toggles.get(event_type, True):
            return

        volume = self._config.get("notifications", {}).get("sound_volume", 70)
        try:
            system = platform.system()
            if system == "Windows":
                import winsound
                # winsound.MessageBeep doesn't support volume, but we can use PlaySound with SND_ALIAS
                # For volume control, we'd need a more complex solution; for now just play
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            else:
                # macOS / Linux
                subprocess.Popen(["afplay", "/System/Library/Sounds/Ping.aiff"] if system == "Darwin"
                                 else ["paplay", "/usr/share/sounds/freedesktop/stereo/complete.oga"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            logger.debug(f"Sound playback failed: {e}")

    # ---------- Desktop ----------
    def desktop_notification(self, title: str, message: str, event_type: str = "default") -> None:
        """Send a non-blocking desktop notification (best-effort, auto-dismiss)."""
        # Check if desktop notifications enabled globally
        if not self._config.get("notifications", {}).get("desktop_enabled", True):
            return

        # Check if this specific event type has desktop enabled
        event_toggles = self._config.get("notifications", {}).get("event_toggles", {})
        if event_type != "default" and not event_toggles.get(event_type, True):
            return
        try:
            system = platform.system()
            if system == "Windows":
                # Fire-and-forget PowerShell toast (non-blocking)
                ps = (
                    "Add-Type -AssemblyName System.Windows.Forms;"
                    "Add-Type -AssemblyName System.Drawing;"
                    f"$n = New-Object System.Windows.Forms.NotifyIcon;"
                    "$n.Icon = [System.Drawing.SystemIcons]::Information;"
                    f"$n.BalloonTipTitle = '{title[:60]}';"
                    f"$n.BalloonTipText = '{message[:200]}';"
                    "$n.Visible = $true;"
                    "$n.ShowBalloonTip(4000);"
                    "Start-Sleep -Seconds 5;"
                    "$n.Dispose();"
                )
                subprocess.Popen(
                    ["powershell", "-NoProfile", "-Command", ps],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
            elif system == "Darwin":
                subprocess.Popen(["osascript", "-e",
                                  f'display notification "{message}" with title "{title}"'],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            logger.debug(f"Desktop notification failed: {e}")

    # ---------- Webhook (Telegram/WhatsApp/Generic) ----------
    async def send_webhook(self, event_type: str, data: Dict) -> bool:
        """Send an event to a configured webhook (Telegram/WhatsApp/HTTP)."""
        webhook_url = self._config.get("notifications", {}).get("webhook_url", "")
        if not webhook_url:
            return False

        payload = {
            "event": event_type,
            "data": data,
        }
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(webhook_url, json=payload)
                return resp.status_code < 400
        except Exception as e:
            logger.warning(f"Webhook send failed: {e}")
            return False

    async def send_telegram(self, event_type: str, title: str, message: str, data: Dict) -> bool:
        """Send a notification via Telegram Bot API."""
        tg_enabled = self._config.get("notifications", {}).get("telegram_enabled", False)
        bot_token = self._config.get("notifications", {}).get("telegram_bot_token", "")
        chat_id = self._config.get("notifications", {}).get("telegram_chat_id", "")

        if not tg_enabled or not bot_token or not chat_id:
            return False

        payload = {
            "chat_id": chat_id,
            "text": f"*{title}*\n{message}",
            "parse_mode": "Markdown"
        }

        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(url, json=payload)
                return resp.status_code < 400
        except Exception as e:
            logger.warning(f"Telegram send failed: {e}")
            return False

    async def send_whatsapp(self, event_type: str, title: str, message: str, data: Dict) -> bool:
        """Send a notification via WhatsApp webhook (generic HTTP)."""
        wa_enabled = self._config.get("notifications", {}).get("whatsapp_enabled", False)
        webhook_url = self._config.get("notifications", {}).get("whatsapp_webhook_url", "")

        if not wa_enabled or not webhook_url:
            return False

        payload = {
            "event": event_type,
            "title": title,
            "message": message,
            "data": data
        }
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(webhook_url, json=payload)
                return resp.status_code < 400
        except Exception as e:
            logger.warning(f"WhatsApp webhook send failed: {e}")
            return False

    # ---------- Price threshold check ----------
    def check_price_threshold(self, product_price: float, product_name: str, platform: str) -> bool:
        """Check if price dropped below threshold and return whether to alert."""
        ta = self._config.get("notifications", {}).get("threshold_alerts", {})
        if ta.get("price_drop_alert") is False:
            return False
        threshold = ta.get("price_drop_threshold")
        if threshold is None:
            return False
        return product_price <= threshold

    # ---------- High-level notify ----------
    async def notify(self, event_type: str, title: str, message: str, data: Optional[Dict] = None) -> None:
        """Fire all configured notification channels for an event."""
        # Map event types to config keys
        event_key_map = {
            "PRICE_MATCH": "price_match",
            "ORDER_PLACED": "order_placed",
            "APPROVAL_WAITING": "approval_waiting",
            "RESTOCK_ALERT": "restock_alert",
            "TEST_ALERT": "price_match",  # Use price_match as default for test
        }

        event_key = event_key_map.get(event_type, "price_match")

        self.play_sound(event_key)

        # Desktop content detail: "Show order details" off => toast shows title only.
        show_details = self._config.get("notifications", {}).get("desktop_show_details", True)
        self.desktop_notification(title, message if show_details else "", event_key)

        # Generic webhook
        if self._config.get("notifications", {}).get("webhook_enabled", False):
            try:
                asyncio.create_task(self.send_webhook(event_type, data or {}))
            except Exception as e:
                logger.debug(f"Webhook task error: {e}")

        # Telegram
        try:
            asyncio.create_task(self.send_telegram(event_type, title, message, data or {}))
        except Exception as e:
            logger.debug(f"Telegram task error: {e}")

        # WhatsApp
        try:
            asyncio.create_task(self.send_whatsapp(event_type, title, message, data or {}))
        except Exception as e:
            logger.debug(f"WhatsApp task error: {e}")

        logger.info(f"NOTIFY [{event_type}]: {title} - {message}")


# Singleton
notifications = NotificationService()
