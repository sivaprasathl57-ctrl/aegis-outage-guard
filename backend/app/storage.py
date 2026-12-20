from __future__ import annotations

import io
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger("aegis.storage")


class ArtifactStore:
    """MinIO S3-compatible artifact storage with local filesystem fallback."""

    def __init__(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        bucket: str,
        secure: bool = False,
        local_dir: str = "./data/artifacts",
        infra_mode: str = "auto",
    ) -> None:
        self.bucket = bucket
        self.local_dir = Path(local_dir)
        self.local_dir.mkdir(parents=True, exist_ok=True)
        self.backend = "local_fs"
        self._client: Any = None
        if infra_mode != "memory":
            try:
                from minio import Minio  # type: ignore

                client = Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)
                if not client.bucket_exists(bucket):
                    client.make_bucket(bucket)
                self._client = client
                self.backend = "minio"
                logger.info("Connected to MinIO bucket %s", bucket)
            except Exception as exc:
                if infra_mode == "strict":
                    raise RuntimeError(f"Strict infra mode requires MinIO: {exc}") from exc
                logger.info("MinIO unavailable (%s); using local artifact directory.", exc)

    def put_json(self, key: str, payload: dict[str, Any]) -> str:
        raw = json.dumps(payload, indent=2, default=str).encode("utf-8")
        if self._client is not None:
            try:
                self._client.put_object(
                    self.bucket,
                    key,
                    io.BytesIO(raw),
                    length=len(raw),
                    content_type="application/json",
                )
                return f"s3://{self.bucket}/{key}"
            except Exception as exc:
                logger.warning("MinIO put failed, falling back to local fs: %s", exc)
        path = self.local_dir / key.replace("/", "_")
        path.write_bytes(raw)
        return str(path)
