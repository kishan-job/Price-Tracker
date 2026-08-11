"""Platform registry: creates and caches platform adapter instances."""
from typing import Dict

from utils.helpers import load_json
from utils.logger import logger

_instances: Dict = {}


def get_platforms() -> Dict:
    """Get (and lazily create) all platform adapters."""
    if _instances:
        return _instances

    config = load_json("config.json", {})
    platforms_cfg = config.get("platforms", {})

    from platforms.ajio import AjioPlatform
    from platforms.amazon import AmazonPlatform
    from platforms.flipkart import FlipkartPlatform
    from platforms.myntra import MyntraPlatform

    classes = {
        "flipkart": FlipkartPlatform,
        "amazon": AmazonPlatform,
        "myntra": MyntraPlatform,
        "ajio": AjioPlatform,
    }

    for name, cls in classes.items():
        try:
            _instances[name] = cls(platforms_cfg.get(name, {}))
        except Exception as e:
            logger.error(f"Failed to init platform {name}: {e}")

    return _instances


def get_platform(name: str):
    """Get a single platform adapter by name."""
    return get_platforms().get(name)


async def close_platforms() -> None:
    """Close all platform HTTP clients."""
    for platform in _instances.values():
        try:
            await platform.close()
        except Exception:
            pass
