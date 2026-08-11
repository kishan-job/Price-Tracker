"""COD velocity guard, account rotation & shadow-ban detection (WP-19).

Implements Hard Constraint 3 (blueprint lines 239-248): e-commerce risk engines
track automated velocity profiles, so consecutive COD orders in a tight window
trigger an instant shadow-ban flag and the platform strips COD from the profile.
The guard interleaves COD across multiple account profiles and falls back to a
saved card when velocity is exhausted or COD is stripped.
"""
import time
from datetime import datetime
from typing import Any, Dict, List, Optional


def _iso_to_ts(value: Any) -> Optional[float]:
    try:
        return datetime.fromisoformat(str(value)).timestamp()
    except (TypeError, ValueError):
        return None


class CodVelocityGuard:
    """In-process COD velocity tracker + shadow-ban registry.

    State is in-memory by design; on startup the guard re-seeds velocity from
    PLACED COD orders so it survives restarts (see load_from_orders).
    """

    def __init__(self) -> None:
        self._cod_orders: Dict[str, List[float]] = {}  # account_id -> [unix ts]
        self._shadow_bans: Dict[str, float] = {}  # account_id -> unix ts until

    def reset(self) -> None:
        """Clear all tracked state (used by tests and at startup)."""
        self._cod_orders = {}
        self._shadow_bans = {}

    # ---------- Recording ----------
    def record_cod_order(self, account_id: str, ts: Optional[float] = None) -> None:
        """Record a successful COD order against an account."""
        ts = ts if ts is not None else time.time()
        self._cod_orders.setdefault(str(account_id), []).append(ts)

    def record_cod_stripped(self, account_id: str, cooldown_minutes: float = 30) -> None:
        """Flag the account shadow-banned (Constraint 3): server stripped COD."""
        self._shadow_bans[str(account_id)] = time.time() + cooldown_minutes * 60

    # ---------- Queries ----------
    def is_shadow_banned(self, account_id: str) -> bool:
        return self._shadow_bans.get(str(account_id), 0.0) > time.time()

    def cod_count_in_window(self, account_id: str, window_minutes: float) -> int:
        cutoff = time.time() - window_minutes * 60
        return sum(1 for t in self._cod_orders.get(str(account_id), []) if t >= cutoff)

    def cod_available(self, account_id: str, max_consecutive: int, window_minutes: float) -> bool:
        return (not self.is_shadow_banned(account_id)
                and self.cod_count_in_window(account_id, window_minutes) < max_consecutive)

    def select_account(self, accounts: List[Dict], default_max: int,
                       default_window: float) -> Optional[str]:
        """Rotation: pick the enabled account with the fewest recent COD orders,
        skipping shadow-banned or over-limit accounts. Per-account cod_velocity
        overrides the guard defaults. None when every account is exhausted."""
        usable: List[tuple] = []
        for acc in accounts:
            aid = str(acc.get("id", ""))
            if not aid or not acc.get("enabled", True):
                continue
            cv = acc.get("cod_velocity", {})
            max_c = int(cv.get("max_consecutive", default_max))
            window = float(cv.get("window_minutes", default_window))
            if not self.cod_available(aid, max_c, window):
                continue
            usable.append((self.cod_count_in_window(aid, window), aid))
        if not usable:
            return None
        usable.sort()  # fewest COD orders first -> interleave rotation
        return usable[0][1]

    # ---------- Durability ----------
    def load_from_orders(self, orders: List[Dict], window_minutes: float) -> None:
        """Re-seed velocity from PLACED COD orders so it survives a restart."""
        cutoff = time.time() - window_minutes * 60
        for o in orders or []:
            if o.get("payment_method") != "COD":
                continue
            account = o.get("account")
            if not account:
                continue
            ts = _iso_to_ts(o.get("timestamp"))
            if ts is not None and ts >= cutoff:
                self.record_cod_order(account, ts)


def prepaid_payment(config: Dict, payment: Dict) -> Optional[Dict]:
    """Return a CARD payment using the default saved card, or None if none saved."""
    cards = config.get("payment", {}).get("saved_cards", [])
    if not cards:
        return None
    default = next((c for c in cards if c.get("is_default")), cards[0])
    return {
        "method": "CARD",
        "account": payment.get("account"),
        "bank": default.get("bank"),
        "card_type": default.get("card_type"),
        "card": default.get("last_four"),
    }


def resolve_payment(config: Dict, payment: Dict) -> Dict:
    """Apply the COD velocity guard before a checkout executes.

    Returns {payment, account, blocked, fallback_used}:
      - payment:  the payment to send to the platform (COD tagged with the
                  chosen account, or a CARD fallback).
      - account:  the chosen account id (None for non-COD / prepaid).
      - blocked:  True when COD was requested but no account had velocity left
                  and no prepaid card was available.
      - fallback_used: True when prepaid replaced COD.
    """
    out: Dict[str, Any] = {
        "payment": payment, "account": None, "blocked": False, "fallback_used": False,
    }
    if payment.get("method") != "COD":
        return out

    cod = config.get("payment", {}).get("cod_velocity", {})
    if not cod.get("enabled", True):
        return out

    default_max = int(cod.get("max_consecutive", 2))
    default_window = float(cod.get("window_minutes", 180))
    accounts = config.get("accounts", [])

    account = cod_guard.select_account(accounts, default_max, default_window) if accounts else "default"
    if account is None:
        if cod.get("prepaid_fallback", True):
            card_payment = prepaid_payment(config, payment)
            if card_payment:
                out["payment"] = card_payment
                out["fallback_used"] = True
                return out
        out["blocked"] = True
        return out

    out["account"] = account
    out["payment"] = {**payment, "account": account}
    return out


# Module-level singleton (mirrors storage / notifications / monitor).
cod_guard = CodVelocityGuard()
