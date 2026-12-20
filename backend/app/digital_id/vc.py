from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
from typing import Any

from ..schemas import new_id, utc_now_iso
from ..security import HashChainedAuditLog


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64u_dec(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class SDJWTIssuerVerifier:
    """W3C-style Verifiable Credentials with Selective Disclosure (SD-JWT) & revocation."""

    ISSUER = "did:web:aegis-city.gov:authority"

    def __init__(self, secret_key: str, audit_log: HashChainedAuditLog) -> None:
        self.secret_key = secret_key
        self.audit = audit_log
        self._lock = threading.RLock()
        self.issued: dict[str, dict[str, Any]] = {}
        self.revoked: dict[str, str] = {}
        self._seed_defaults()

    def _seed_defaults(self) -> None:
        self.issue_credential(
            subject_id="approver",
            subject_name="Marcus Chen",
            role="authorized_change_approver",
            clearance_level=4,
            region_scope="all",
            vc_type="OperatorRoleCredential",
        )
        self.issue_credential(
            subject_id="cit-alerts",
            subject_name="AEGIS City Emergency Operations",
            role="official_alert_publisher",
            clearance_level=5,
            region_scope="all",
            vc_type="OfficialAlertCredential",
            alert_message="Verified Status: Harbor District storage config fault contained; 911 & Hospitals remain operational.",
        )

    def _sign_jwt(self, header: dict[str, Any], payload: dict[str, Any]) -> str:
        h = _b64u(json.dumps(header, separators=(",", ":")).encode())
        p = _b64u(json.dumps(payload, separators=(",", ":")).encode())
        signing = f"{h}.{p}"
        sig = hmac.new(self.secret_key.encode(), signing.encode(), hashlib.sha256).digest()
        return f"{signing}.{_b64u(sig)}"

    def issue_credential(
        self,
        subject_id: str,
        subject_name: str,
        role: str,
        clearance_level: int = 3,
        region_scope: str = "all",
        vc_type: str = "OperatorRoleCredential",
        alert_message: str | None = None,
    ) -> dict[str, Any]:
        vc_id = new_id("vc")
        claims: dict[str, Any] = {
            "subject_name": subject_name,
            "role": role,
            "clearance_level": clearance_level,
            "region_scope": region_scope,
            "employee_badge": f"BADGE-{subject_id.upper()}-4921",
        }
        if alert_message:
            claims["alert_message"] = alert_message

        disclosures: dict[str, str] = {}
        sd_digests: list[str] = []
        for k, v in claims.items():
            salt = secrets.token_urlsafe(12)
            disc_b64 = _b64u(json.dumps([salt, k, v], separators=(",", ":")).encode())
            digest = _b64u(hashlib.sha256(disc_b64.encode()).digest())
            disclosures[k] = disc_b64
            sd_digests.append(digest)

        payload = {
            "iss": self.ISSUER,
            "sub": f"did:aegis:{subject_id}",
            "jti": vc_id,
            "vct": vc_type,
            "iat": utc_now_iso(),
            "_sd_alg": "sha-256",
            "_sd": sd_digests,
        }
        issuer_jwt = self._sign_jwt({"alg": "HS256", "typ": "vc+sd-jwt"}, payload)
        rec = {
            "vc_id": vc_id,
            "subject_id": subject_id,
            "subject_name": subject_name,
            "vc_type": vc_type,
            "issuer": self.ISSUER,
            "claims_available": list(claims.keys()),
            "issuer_jwt": issuer_jwt,
            "disclosures": disclosures,
            "revoked": False,
            "issued_at": payload["iat"],
        }
        with self._lock:
            self.issued[vc_id] = rec
        return {k: v for k, v in rec.items() if k != "disclosures"} | {"claims_available": rec["claims_available"]}

    def present_selective(self, vc_id: str, disclosed_claims: list[str]) -> dict[str, Any]:
        with self._lock:
            if vc_id not in self.issued:
                raise KeyError(f"Unknown credential: {vc_id}")
            rec = self.issued[vc_id]
            selected = [rec["disclosures"][c] for c in disclosed_claims if c in rec["disclosures"]]
            hidden = [c for c in rec["claims_available"] if c not in disclosed_claims]
            sd_jwt = "~".join([rec["issuer_jwt"], *selected]) + "~"
            return {
                "vc_id": vc_id,
                "presentation_sd_jwt": sd_jwt,
                "disclosed_claim_names": [c for c in disclosed_claims if c in rec["disclosures"]],
                "hidden_claim_names": hidden,
                "data_minimization_note": f"Revealed {len(selected)}/{len(rec['claims_available'])} claims; {len(hidden)} kept private via salted SHA-256 commitments.",
            }

    def verify_presentation(
        self,
        presentation_sd_jwt: str,
        required_claim: str = "role",
        required_value: str | None = "authorized_change_approver",
    ) -> dict[str, Any]:
        parts = [p for p in presentation_sd_jwt.split("~") if p]
        if not parts:
            return {"valid": False, "reason": "Empty SD-JWT presentation"}
        jwt_part = parts[0]
        discs = parts[1:]

        jwt_segs = jwt_part.split(".")
        if len(jwt_segs) != 3:
            return {"valid": False, "reason": "Malformed JWT structure"}
        signing = f"{jwt_segs[0]}.{jwt_segs[1]}"
        expected_sig = _b64u(hmac.new(self.secret_key.encode(), signing.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(expected_sig, jwt_segs[2]):
            return {"valid": False, "reason": "Invalid issuer signature"}

        payload = json.loads(_b64u_dec(jwt_segs[1]))
        vc_id = payload.get("jti", "")
        with self._lock:
            if vc_id in self.revoked:
                return {"valid": False, "vc_id": vc_id, "revoked": True, "reason": f"Credential revoked: {self.revoked[vc_id]}"}

        sd_set = set(payload.get("_sd", []))
        verified_claims: dict[str, Any] = {}
        for d in discs:
            digest = _b64u(hashlib.sha256(d.encode()).digest())
            if digest not in sd_set:
                return {"valid": False, "vc_id": vc_id, "reason": "Tampered disclosure digest mismatch"}
            _salt, name, value = json.loads(_b64u_dec(d))
            verified_claims[name] = value

        predicate_ok = required_claim in verified_claims and (
            required_value is None or str(verified_claims[required_claim]) == str(required_value)
        )
        return {
            "valid": predicate_ok,
            "vc_id": vc_id,
            "issuer": payload.get("iss"),
            "vc_type": payload.get("vct"),
            "revoked": False,
            "verified_claims": verified_claims,
            "predicate_checked": f"{required_claim} == {required_value}" if required_value else f"has({required_claim})",
            "reason": "SD-JWT signature, selective-disclosure digests, revocation list, and role predicate verified."
            if predicate_ok
            else f"Required claim '{required_claim}' missing or did not match '{required_value}'",
        }

    def revoke(self, vc_id: str, reason: str) -> dict[str, Any]:
        with self._lock:
            if vc_id not in self.issued:
                raise KeyError(f"Unknown credential: {vc_id}")
            self.revoked[vc_id] = reason
            self.issued[vc_id]["revoked"] = True
        self.audit.append(
            actor="authority",
            role="admin",
            action="vc.revoke",
            target=vc_id,
            outcome="revoked",
            details={"reason": reason},
        )
        return {"vc_id": vc_id, "revoked": True, "reason": reason}

    def list_registry(self) -> list[dict[str, Any]]:
        with self._lock:
            out = []
            for rec in self.issued.values():
                out.append(
                    {
                        "vc_id": rec["vc_id"],
                        "subject_id": rec["subject_id"],
                        "subject_name": rec["subject_name"],
                        "vc_type": rec["vc_type"],
                        "issuer": rec["issuer"],
                        "claims_available": rec["claims_available"],
                        "revoked": rec["vc_id"] in self.revoked,
                        "revoked_reason": self.revoked.get(rec["vc_id"]),
                        "issued_at": rec["issued_at"],
                    }
                )
            return out
