"""
Minimal PS-3 security helpers:
1. Two-role check: 'supervisor' vs 'inspector' via X-Role header.
2. Consumer ID masking everywhere in UI, APIs, and exports.
"""

from typing import Optional
from fastapi import Header, HTTPException

ALLOWED_ROLES = {"supervisor", "inspector"}


def get_current_role(x_role: Optional[str] = Header("inspector", alias="X-Role")) -> str:
    role = (x_role or "inspector").strip().lower()
    if role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=403,
            detail=f"Invalid role '{role}'. Allowed roles: {sorted(ALLOWED_ROLES)}",
        )
    return role


def require_supervisor(x_role: Optional[str] = Header("inspector", alias="X-Role")) -> str:
    role = get_current_role(x_role)
    if role != "supervisor":
        raise HTTPException(
            status_code=403,
            detail="Supervisor role required for this action (Human Verification Gate).",
        )
    return role


def mask_consumer_id(consumer_id: Optional[str]) -> str:
    """
    Ensure consumer IDs are always masked in API responses and CSV exports.
    Preserves prefix/suffix while masking middle characters.
    """
    if not consumer_id:
        return "MASKED-UNKNOWN"
    raw = str(consumer_id).strip()
    if "*" in raw:
        return raw
    if len(raw) <= 4:
        return f"{raw[0]}***"
    if len(raw) <= 8:
        return f"{raw[:2]}***{raw[-2:]}"
    return f"{raw[:3]}****{raw[-3:]}"
