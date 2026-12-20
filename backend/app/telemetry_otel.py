from __future__ import annotations

import logging
import uuid
from contextlib import contextmanager
from typing import Any, Iterator

logger = logging.getLogger("aegis.otel")


class TelemetryBridge:
    """OpenTelemetry wrapper that uses real OTel SDK when available, else lightweight span IDs."""

    def __init__(self, service_name: str, endpoint: str = "") -> None:
        self.service_name = service_name
        self.endpoint = endpoint
        self.enabled = False
        self._tracer: Any = None
        self._init_otel()

    def _init_otel(self) -> None:
        try:
            from opentelemetry import trace
            from opentelemetry.sdk.resources import Resource
            from opentelemetry.sdk.trace import TracerProvider

            resource = Resource.create({"service.name": self.service_name})
            provider = TracerProvider(resource=resource)
            if self.endpoint:
                try:
                    from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                        OTLPSpanExporter,
                    )
                    from opentelemetry.sdk.trace.export import BatchSpanProcessor

                    provider.add_span_processor(
                        BatchSpanProcessor(OTLPSpanExporter(endpoint=self.endpoint))
                    )
                except Exception as exc:
                    logger.warning("OTLP exporter unavailable, using local provider: %s", exc)
            trace.set_tracer_provider(provider)
            self._tracer = trace.get_tracer(self.service_name)
            self.enabled = True
        except Exception:
            self.enabled = False

    @contextmanager
    def span(self, name: str, attributes: dict[str, Any] | None = None) -> Iterator[str]:
        if self.enabled and self._tracer is not None:
            with self._tracer.start_as_current_span(name) as s:
                if attributes:
                    for k, v in attributes.items():
                        s.set_attribute(k, str(v))
                ctx = s.get_span_context()
                yield f"{ctx.trace_id:032x}"
        else:
            yield uuid.uuid4().hex
