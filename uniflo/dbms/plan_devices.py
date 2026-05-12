"""Plan tier → allowed storage device types (DBMS)."""

from __future__ import annotations

from typing import FrozenSet

# Keys match sys_users.plan_tier (default free)
PLAN_DEVICE_TYPES: dict[str, FrozenSet[str]] = {
    "free": frozenset({"local"}),
    "pro": frozenset({"local", "smb"}),
    "max": frozenset({"local", "smb", "nas"}),
    "ultra": frozenset({"local", "smb", "nas", "cloud"}),
}


def allowed_device_types_for(*, role: str, plan_tier: str) -> FrozenSet[str]:
    if role == "admin":
        return frozenset(PLAN_DEVICE_TYPES.get("ultra", ())) | frozenset({"s3", "custom"})
    tier = (plan_tier or "free").strip().lower()
    return PLAN_DEVICE_TYPES.get(tier, PLAN_DEVICE_TYPES["free"])
