from __future__ import annotations

import base64
import hashlib
import hmac
import json
import threading
import time
from typing import Any

from .schemas import new_id, utc_now_iso

DEMO_USERS: dict[str, dict[str, str]] = {
    "admin": {"id": "usr-admin", "full_name": "Elena Vance (SRE Lead)", "role": "admin"},
    "approver": {"id": "usr-approver", "full_name": "Marcus Chen (Change Lead)", "role": "approver"},
    "operator": {"id": "usr-operator", "full_name": "Priya Nair (On-Call Ops)", "role": "operator"},
    "auditor": {"id": "usr-auditor", "full_name": "Sam Okafor (Risk Auditor)", "role": "auditor"},
    "viewer": {"id": "usr-viewer", "full_name": "City Judge (Read-Only)", "role": "viewer"},
}

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "viewer": {"read"},
    "auditor": {"read", "audit:verify"},
    "operator": {"read", "sim:inject", "change:create", "investigate"},
    "approver": {"read", "sim:inject", "change:create", "change:approve", "investigate"},
    "admin": {
        "read",
        "sim:inject",
        "change:create",
        "change:approve",
        "guard:override",
        "investigate",
        "audit:verify",
        "vc:issue",
        "session:break_glass",
    },
}


def hash_password(password: str, salt: str = "aegis-static-salt-demo") -> str:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return base64.b64encode(dk).decode("ascii")


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_dec(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def issue_access_token(username: str, secret_key: str, ttl_sec: int = 3600 * 8) -> dict[str, Any]:
    user = DEMO_USERS.get(username, DEMO_USERS["viewer"])
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": username,
        "uid": user["id"],
        "name": user["full_name"],
        "role": user["role"],
        "iat": int(time.time()),
        "exp": int(time.time()) + ttl_sec,
    }
    signing_input = (
        f"{_b64u(json.dumps(header, separators=(',', ':')).encode())}."
        f"{_b64u(json.dumps(payload, separators=(',', ':')).encode())}"
    )
    sig = hmac.new(secret_key.encode(), signing_input.encode(), hashlib.sha256).digest()
    return {
        "access_token": f"{signing_input}.{_b64u(sig)}",
        "token_type": "bearer",
        "user": payload,
    }


def verify_access_token(token: str, secret_key: str) -> dict[str, Any] | None:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        signing_input = f"{parts[0]}.{parts[1]}"
        expected = _b64u(hmac.new(secret_key.encode(), signing_input.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(expected, parts[2]):
            return None
        payload = json.loads(_b64u_dec(parts[1]))
        if payload.get("exp", 0) < time.time():
            return None
        return payload
    except Exception:
        return None


def has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set())


class HashChainedAuditLog:
    """Tamper-evident append-only audit log chained with SHA-256."""

    GENESIS_HASH = "0" * 64

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: list[dict[str, Any]] = []

    @staticmethod
    def _compute_hash(entry: dict[str, Any]) -> str:
        material = json.dumps(
            {
                "seq": entry["seq"],
                "event_id": entry["event_id"],
                "ts": entry["ts"],
                "actor": entry["actor"],
                "role": entry["role"],
                "action": entry["action"],
                "target": entry["target"],
                "outcome": entry["outcome"],
                "details": entry["details"],
                "prev_hash": entry["prev_hash"],
            },
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()

    def append(
        self,
        actor: str,
        role: str,
        action: str,
        target: str,
        outcome: str,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            seq = len(self._entries) + 1
            prev_hash = self._entries[-1]["entry_hash"] if self._entries else self.GENESIS_HASH
            entry = {
                "seq": seq,
                "event_id": new_id("aud"),
                "ts": utc_now_iso(),
                "actor": actor,
                "role": role,
                "action": action,
                "target": target,
                "outcome": outcome,
                "details": details or {},
                "prev_hash": prev_hash,
            }
            entry["entry_hash"] = self._compute_hash(entry)
            self._entries.append(entry)
            return dict(entry)

    def list_entries(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(e) for e in reversed(self._entries[-limit:])]

    def verify_integrity(self) -> dict[str, Any]:
        with self._lock:
            expected_prev = self.GENESIS_HASH
            for idx, entry in enumerate(self._entries):
                if entry["prev_hash"] != expected_prev:
                    return {
                        "valid": False,
                        "checked": idx + 1,
                        "broken_seq": entry["seq"],
                        "reason": "prev_hash mismatch",
                    }
                computed = self._compute_hash(entry)
                if entry["entry_hash"] != computed:
                    return {
                        "valid": False,
                        "checked": idx + 1,
                        "broken_seq": entry["seq"],
                        "reason": "entry_hash tampered",
                    }
                expected_prev = entry["entry_hash"]
            return {
                "valid": True,
                "checked": len(self._entries),
                "head_hash": expected_prev,
                "broken_seq": None,
            }
