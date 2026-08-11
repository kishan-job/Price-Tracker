"""Helper functions for the application."""
import asyncio
import json
import os
import re
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from utils.constants import DATA_DIR
from utils.logger import logger


def now_iso() -> str:
    """Return current UTC time as ISO string."""
    return datetime.utcnow().isoformat()


def utc_now() -> datetime:
    """Return current UTC datetime."""
    return datetime.utcnow()


def generate_id(prefix: str = "") -> str:
    """Generate a short unique ID with optional prefix."""
    return f"{prefix}{uuid.uuid4().hex[:12]}" if prefix else uuid.uuid4().hex[:12]


def extract_price(text: str) -> Optional[float]:
    """Extract numeric price from a string like '₹54,999' or '54,999.00'."""
    if not text:
        return None
    cleaned = text.replace("₹", "").replace("Rs.", "").replace("Rs", "").replace(",", "")
    match = re.search(r"(\d+(?:\.\d+)?)", cleaned)
    return float(match.group(1)) if match else None


def extract_percent(text: str) -> Optional[float]:
    """Extract percentage from string like '30% off'."""
    if not text:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
    return float(match.group(1)) if match else None


def load_json(path: str, default: Any = None) -> Any:
    """Load JSON from a file, returning default on error."""
    try:
        if not os.path.exists(path):
            return default if default is not None else {}
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.warning(f"Could not load {path}: {e}")
        return default if default is not None else {}


def save_json(path: str, data: Any) -> bool:
    """Save data to a JSON file, creating parent dirs."""
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
        return True
    except OSError as e:
        logger.error(f"Could not save {path}: {e}")
        return False


def get_default_address(config: Dict) -> Dict:
    """Return the is_default delivery address, else addresses[0], else a minimal fallback."""
    delivery = config.get("delivery") or {}
    addresses = delivery.get("addresses") or []
    for addr in addresses:
        if addr.get("is_default"):
            return addr
    if addresses:
        return addresses[0]
    return {"name": "Home", "pin_code": delivery.get("pin_code", ""),
            "address": "", "city": "", "state": ""}


def get_address_for_platform(config: Dict, platform_name: str) -> Dict:
    """Return the platform-specific default address if one is configured,
    else fall back to the global default address."""
    delivery = config.get("delivery") or {}
    addresses = delivery.get("addresses") or []
    platform_defaults = delivery.get("platform_defaults") or {}
    index = platform_defaults.get(platform_name)
    if isinstance(index, int) and 0 <= index < len(addresses):
        return addresses[index]
    return get_default_address(config)


def data_file(name: str) -> str:
    """Get full path for a data file."""
    return os.path.join(DATA_DIR, name)


def humanize_duration(seconds: float) -> str:
    """Convert seconds to a human-readable duration."""
    if seconds < 60:
        return f"{int(seconds)}s"
    minutes = seconds / 60
    if minutes < 60:
        return f"{int(minutes)}m {int(seconds % 60)}s"
    hours = minutes / 60
    if hours < 24:
        return f"{int(hours)}h {int(minutes % 60)}m"
    days = hours / 24
    return f"{int(days)}d {int(hours % 24)}h"


def is_within_window(timestamp: str, window_minutes: float) -> bool:
    """Check if a timestamp is within a window (minutes) from now."""
    try:
        ts = datetime.fromisoformat(timestamp)
        elapsed = (utc_now() - ts).total_seconds() / 60
        return elapsed <= window_minutes
    except (ValueError, TypeError):
        return False


def mask_card_number(card_number: str) -> str:
    """Mask a card number showing only last 4 digits."""
    if len(card_number) <= 4:
        return "*" * len(card_number)
    return "*" * (len(card_number) - 4) + card_number[-4:]


def format_inr(amount: float) -> str:
    """Format an amount as Indian Rupees with proper grouping."""
    if amount is None:
        return "N/A"
    try:
        amount = float(amount)
        s = f"{amount:,.2f}"
        # Indian numbering system: last 3 digits, then groups of 2
        if "." in s:
            int_part, dec_part = s.split(".")
        else:
            int_part, dec_part = s, "00"
        if len(int_part) > 3:
            head, tail = int_part[:-3], int_part[-3:]
            groups = []
            while head:
                groups.append(head[-2:])
                head = head[:-2]
            int_part = ",".join(reversed(groups)) + "," + tail
        return f"₹{int_part}.{dec_part}"
    except (TypeError, ValueError):
        return "N/A"


def async_wrapper(func):
    """Run a synchronous function in the event loop's executor."""
    async def wrapper(*args, **kwargs):
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, lambda: func(*args, **kwargs))
    return wrapper


def parse_csv_bool(value: Any) -> bool:
    """Parse a value into a boolean."""
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("true", "1", "yes", "on")


def clean_text(text: str) -> str:
    """Clean and normalize text for comparison."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", text.strip().lower())


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Safe division returning default on zero denominator."""
    if not denominator:
        return default
    return numerator / denominator


def merge_dicts(base: Dict, override: Dict) -> Dict:
    """Deep merge two dictionaries, override takes precedence."""
    result = dict(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_dicts(result[key], value)
        else:
            result[key] = value
    return result
