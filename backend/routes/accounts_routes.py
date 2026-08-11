"""Accounts & COD-velocity API route (additive).

Surfaces the config `accounts[]` list together with the live COD velocity
guard state (used-in-window, remaining, shadow-ban/blocked) so the dashboard
can show which account the next COD purchase will use — and warn before the
guard blocks a purchase. Read-only; never mutates the guard.
"""
from typing import List

from fastapi import APIRouter

from services.cod_guard import cod_guard
from utils.helpers import load_json

router = APIRouter(prefix="/api/accounts", tags=["accounts"])


@router.get("")
async def list_accounts():
    config = load_json("config.json", {})
    accounts = config.get("accounts", [])
    global_velocity = config.get("payment", {}).get("cod_velocity", {})

    window = float(global_velocity.get("window_minutes", 180))
    max_consecutive = int(global_velocity.get("max_consecutive", 2))

    out = []
    for acct in accounts:
        acct_id = str(acct.get("id", ""))
        velocity = acct.get("cod_velocity") or global_velocity
        acct_window = float(velocity.get("window_minutes", window))
        acct_max = int(velocity.get("max_consecutive", max_consecutive))
        used = cod_guard.cod_count_in_window(acct_id, acct_window)
        banned = cod_guard.is_shadow_banned(acct_id)
        out.append({
            "id": acct_id,
            "label": acct.get("label", acct_id),
            "enabled": bool(acct.get("enabled", True)),
            "window_minutes": acct_window,
            "max_consecutive": acct_max,
            "cod_used_in_window": used,
            "cod_remaining": max(0, acct_max - used),
            "blocked": banned or (acct_max - used) <= 0,
            "shadow_banned": banned,
        })

    return {
        "accounts": out,
        "cod_velocity": {
            "enabled": bool(global_velocity.get("enabled", True)),
            "max_consecutive": max_consecutive,
            "window_minutes": window,
            "shadow_ban_cooldown_minutes": global_velocity.get("shadow_ban_cooldown_minutes", 30),
            "prepaid_fallback": bool(global_velocity.get("prepaid_fallback", True)),
        },
    }
