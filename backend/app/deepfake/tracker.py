from __future__ import annotations

import hashlib
import threading
from typing import Any

from ..schemas import new_id, utc_now_iso


def _simhash_64(text: str) -> int:
    """Deterministic 64-bit perceptual/semantic fingerprint for re-upload matching."""
    tokens = [t.strip(".,!?:;").lower() for t in text.split() if t.strip()]
    if not tokens:
        return 0
    vec = [0] * 64
    for tok in tokens:
        h = int(hashlib.sha256(tok.encode("utf-8")).hexdigest()[:16], 16)
        for bit in range(64):
            vec[bit] += 1 if (h >> bit) & 1 else -1
    out = 0
    for bit in range(64):
        if vec[bit] >= 0:
            out |= 1 << bit
    return out


def _hamming_distance(a: int, b: int) -> int:
    return (a ^ b).bit_count()


class DeepfakeTracker:
    """M7 ensemble media authenticity analyzer with C2PA check, perceptual-hash matching, and SLA queue."""

    SENSATIONAL_TERMS = {
        "hacked",
        "grid collapsed",
        "cyberattack confirmed",
        "total blackout",
        "emergency leak",
        "bankrupt",
        "all 911 down",
        "poisoned",
    }

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.cases: dict[str, dict[str, Any]] = {}
        self.known_hashes: list[tuple[str, int]] = []
        self._seed_cases()

    def _seed_cases(self) -> None:
        self.analyze_and_track(
            title="Viral Clip: 'City Power Grid Hacked & Total Blackout'",
            media_text="BREAKING: City power grid hacked by foreign group total blackout cyberattack confirmed share now!",
            source_account="@anon_rumor_wire",
            c2pa_signed=False,
            c2pa_issuer_trusted=False,
            audio_artifact_score=0.81,
            frame_inconsistency_score=0.77,
            media_fingerprint_seed="city-blackout-fake-clip-v1",
            incident_id="inc-seeded-rumor",
        )
        # Re-upload match test
        self.analyze_and_track(
            title="Re-uploaded Clip: 'Total Blackout Cyberattack Confirmed'",
            media_text="BREAKING: City power grid hacked by foreign group total blackout cyberattack confirmed urgent!",
            source_account="@mirror_clip_99",
            c2pa_signed=False,
            c2pa_issuer_trusted=False,
            audio_artifact_score=0.79,
            frame_inconsistency_score=0.75,
            media_fingerprint_seed="city-blackout-fake-clip-v1",
            incident_id="inc-seeded-rumor",
        )

    def analyze_and_track(
        self,
        title: str,
        media_text: str,
        source_account: str = "unknown_viral_acct",
        c2pa_signed: bool = False,
        c2pa_issuer_trusted: bool = False,
        audio_artifact_score: float = 0.7,
        frame_inconsistency_score: float = 0.65,
        media_fingerprint_seed: str = "",
        incident_id: str | None = None,
    ) -> dict[str, Any]:
        fp = _simhash_64(media_fingerprint_seed or media_text)
        fp_hex = f"{fp:016x}"

        reupload_match = None
        with self._lock:
            for existing_id, existing_fp in self.known_hashes:
                dist = _hamming_distance(fp, existing_fp)
                if dist <= 10:
                    reupload_match = {"matched_case_id": existing_id, "hamming_distance": dist}
                    break

        text_l = media_text.lower()
        hits = [term for term in self.SENSATIONAL_TERMS if term in text_l]
        text_risk = min(1.0, len(hits) * 0.28)
        c2pa_risk = 0.0 if (c2pa_signed and c2pa_issuer_trusted) else (0.35 if c2pa_signed else 0.85)
        media_artifact_risk = 0.52 * audio_artifact_score + 0.48 * frame_inconsistency_score

        ensemble_score = round(
            min(
                1.0,
                0.40 * media_artifact_risk
                + 0.30 * c2pa_risk
                + 0.20 * text_risk
                + (0.10 if reupload_match else 0.0),
            ),
            3,
        )
        if ensemble_score >= 0.68:
            verdict = "likely_manipulated"
            sla_min = 15
        elif ensemble_score >= 0.40:
            verdict = "needs_verification"
            sla_min = 45
        else:
            verdict = "likely_authentic"
            sla_min = 240

        explanations = []
        if not c2pa_signed:
            explanations.append("Missing C2PA Content Credentials provenance manifest.")
        elif not c2pa_issuer_trusted:
            explanations.append("C2PA signature present but issuer is not on trusted civic registry.")
        else:
            explanations.append("Valid C2PA provenance signature from trusted issuer.")
        if audio_artifact_score >= 0.6:
            explanations.append(f"Spectral audio artifact score elevated ({audio_artifact_score:.2f}).")
        if frame_inconsistency_score >= 0.6:
            explanations.append(f"Frame-to-frame lip/lighting inconsistency elevated ({frame_inconsistency_score:.2f}).")
        if hits:
            explanations.append(f"High-panic claim phrases detected: {', '.join(hits)}.")
        if reupload_match:
            explanations.append(
                f"Perceptual-hash re-upload match to case {reupload_match['matched_case_id']} (distance={reupload_match['hamming_distance']})."
            )

        case_id = new_id("dfk")
        record = {
            "case_id": case_id,
            "title": title,
            "source_account": source_account,
            "incident_id": incident_id,
            "phash": fp_hex,
            "reupload_match": reupload_match,
            "c2pa_status": "verified" if (c2pa_signed and c2pa_issuer_trusted) else ("untrusted_signer" if c2pa_signed else "missing"),
            "ensemble_risk_score": ensemble_score,
            "confidence": round(min(0.98, 0.55 + abs(ensemble_score - 0.5) * 0.85), 3),
            "verdict": verdict,
            "explanations": explanations,
            "sla_minutes": sla_min,
            "status": "open" if verdict != "likely_authentic" else "cleared",
            "counter_advisory": (
                "Link OfficialAlert VC status update on the out-of-band status page to counter misinformation."
                if verdict != "likely_authentic"
                else "No counter-advisory needed."
            ),
            "created_at": utc_now_iso(),
        }
        with self._lock:
            self.cases[case_id] = record
            self.known_hashes.append((case_id, fp))
        return record

    def resolve_case(self, case_id: str, action: str = "takedown_requested") -> dict[str, Any]:
        with self._lock:
            if case_id not in self.cases:
                raise KeyError(f"Unknown case: {case_id}")
            self.cases[case_id]["status"] = action
            self.cases[case_id]["resolved_at"] = utc_now_iso()
            return dict(self.cases[case_id])

    def list_cases(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(reversed(list(self.cases.values())))
