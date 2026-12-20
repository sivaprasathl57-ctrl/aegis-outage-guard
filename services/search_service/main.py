from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.simulator.scenarios import list_scenarios
from app.simulator.topology import build_city_nodes
from services.common import IsolatedServiceFaultState

PORT = int(os.getenv("PORT", "8002"))
fault_state = IsolatedServiceFaultState(
    service_name="search-service",
    port=PORT,
    description="Isolated Search & Indexing backend (nodes, scenarios, runbooks, advisories). Crash this service to prove auth/guard/investigator keep running!",
)

# Pre-built independent search index (no shared process/memory with auth or simulator)
_INDEX: list[dict[str, Any]] = []
for _n in build_city_nodes():
    _INDEX.append(
        {
            "type": "node",
            "id": _n.id,
            "title": _n.name,
            "snippet": f"{_n.layer} · {_n.district} · {_n.region} · {_n.description}",
            "keywords": f"{_n.id} {_n.name} {_n.layer} {_n.district} {_n.region} {_n.description}".lower(),
        }
    )
for _sc in list_scenarios():
    _INDEX.append(
        {
            "type": "scenario",
            "id": _sc["id"],
            "title": _sc["title"],
            "snippet": _sc["description"],
            "keywords": f"{_sc['id']} {_sc['title']} {_sc['description']} {_sc['expected_cause_category']}".lower(),
        }
    )
_INDEX.extend(
    [
        {
            "type": "runbook",
            "id": "rb-storage-rollback",
            "title": "Runbook: Roll back storage config via Safe Change Guard",
            "snippet": "Engage kill switch, isolate fd-west-1, revert latest config, verify 911/Hospital SLAs.",
            "keywords": "runbook storage rollback canary kill switch fd-west-1".lower(),
        },
        {
            "type": "runbook",
            "id": "rb-dns-failover",
            "title": "Runbook: Anycast DNS edge routing recovery",
            "snippet": "Revert routing weight policy, drain degraded edge PoP, broadcast verified VC alert.",
            "keywords": "runbook dns routing edge front door failover".lower(),
        },
        {
            "type": "runbook",
            "id": "rb-session-hijack",
            "title": "Runbook: Respond to hijacked operator session",
            "snippet": "Lock session via M5 Continuous Auth, rotate credentials, require M6 SD-JWT re-attestation.",
            "keywords": "runbook session hijack lock break glass sd-jwt".lower(),
        },
    ]
)

app = FastAPI(title="AEGIS Search & Indexing Microservice", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(fault_state.build_router())


def _guard() -> None:
    fault_state.ensure_healthy()


@app.get("/api/v1/search", dependencies=[Depends(_guard)])
def search(q: str = "", doc_type: str = "") -> dict[str, Any]:
    query = q.strip().lower()
    hits = []
    for doc in _INDEX:
        if doc_type and doc["type"] != doc_type:
            continue
        if not query or query in doc["keywords"]:
            hits.append(
                {
                    "type": doc["type"],
                    "id": doc["id"],
                    "title": doc["title"],
                    "snippet": doc["snippet"],
                }
            )
    return {
        "query": q,
        "count": len(hits),
        "results": hits[:40],
        "handled_by": "search-service",
        "port": PORT,
    }


@app.post("/api/v1/search/index", dependencies=[Depends(_guard)])
def index_doc(doc: dict[str, Any]) -> dict[str, Any]:
    title = str(doc.get("title", "Untitled"))
    snippet = str(doc.get("snippet", ""))
    entry = {
        "type": str(doc.get("type", "custom")),
        "id": str(doc.get("id", f"doc-{len(_INDEX)+1}")),
        "title": title,
        "snippet": snippet,
        "keywords": f"{title} {snippet}".lower(),
    }
    _INDEX.append(entry)
    return {"indexed": True, "id": entry["id"], "total_docs": len(_INDEX), "handled_by": "search-service"}
