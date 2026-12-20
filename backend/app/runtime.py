from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .autosre.engine import AutoSREEngine
from .config import settings
from .db import Database
from .deepfake.tracker import DeepfakeTracker
from .demo.orchestrator import DemoOrchestrator
from .digital_id.vc import SDJWTIssuerVerifier
from .event_bus import EventBus
from .guard.rollout import SafeChangeGuard
from .investigator.service import OutageInvestigator
from .microgrid.scheduler import MicrogridScheduler
from .security import HashChainedAuditLog
from .session_auth.engine import ContinuousSessionAuth
from .simulator.engine import CitySimulator
from .storage import ArtifactStore
from .telemetry_otel import TelemetryBridge


class AegisRuntime:
    """Shared container assembling M0-M7 services (used by standalone tests and microservices)."""

    def __init__(self, infra_mode: str | None = None) -> None:
        mode = infra_mode or settings.infra_mode
        self.otel = TelemetryBridge(settings.otel_service_name, settings.otel_endpoint)
        self.bus = EventBus(settings.redis_url, infra_mode=mode)
        self.db = Database(settings.database_url, settings.sqlite_fallback_path, infra_mode=mode)
        self.store = ArtifactStore(
            endpoint=settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            bucket=settings.minio_bucket,
            secure=settings.minio_secure,
            local_dir=settings.local_artifact_dir,
            infra_mode=mode,
        )
        self.audit = HashChainedAuditLog()
        self.sim = CitySimulator(self.bus, seed=42)
        self.guard = SafeChangeGuard(self.sim, self.bus, self.audit)
        self.investigator = OutageInvestigator(self.sim, self.db, self.store)
        self.microgrid = MicrogridScheduler()
        self.session_auth = ContinuousSessionAuth(self.audit)
        self.vc = SDJWTIssuerVerifier(settings.secret_key, self.audit)
        self.deepfake = DeepfakeTracker()
        self.autosre = AutoSREEngine()
        self.demo = DemoOrchestrator(
            self.sim,
            self.guard,
            self.investigator,
            self.microgrid,
            self.session_auth,
            self.vc,
            self.deepfake,
        )
        self.benchmark_cache: dict[str, Any] | None = self._load_cached_benchmark()
        self._seed_initial_audit()

    def _seed_initial_audit(self) -> None:
        entry = self.audit.append(
            actor="aegis-boot",
            role="system",
            action="platform.startup",
            target="aegis-city",
            outcome="ok",
            details={"bus": self.bus.backend, "db": self.db.backend, "store": self.store.backend},
        )
        self.db.save_audit(entry)

    def _load_cached_benchmark(self) -> dict[str, Any] | None:
        candidates = [
            Path(__file__).resolve().parents[2] / "benchmark" / "benchmark_results.json",
            Path("./benchmark/benchmark_results.json"),
        ]
        for p in candidates:
            if p.exists():
                try:
                    return json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    return None
        return None
