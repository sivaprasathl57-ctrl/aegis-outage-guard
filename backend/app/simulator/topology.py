from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


@dataclass(frozen=True)
class TopologyNode:
    id: str
    name: str
    layer: str  # power | network | storage | compute | apps | citizen
    district: str
    region: str
    fault_domain: str
    criticality: int  # 1 (lowest) .. 5 (life-critical)
    base_latency_ms: float
    base_error_rate: float
    base_cpu_pct: float
    base_power_mw: float
    x: int
    y: int
    description: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TopologyEdge:
    source: str  # upstream dependency
    target: str  # downstream dependent
    weight: float = 1.0  # coupling strength 0..1
    edge_type: str = "depends_on"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_city_nodes() -> list[TopologyNode]:
    return [
        # Layer 0: Power (y=70)
        TopologyNode("pwr-solar-west", "West Solar Microgrid", "power", "Harbor District", "west", "fd-west-1", 4, 4.0, 0.001, 22.0, 18.0, 140, 70, "Solar generation + battery bank serving West Harbor."),
        TopologyNode("pwr-substation-central", "Central HV Substation", "power", "Civic Core", "central", "fd-central-1", 5, 3.0, 0.001, 34.0, 32.0, 480, 70, "Primary high-voltage substation with islanding breaker."),
        TopologyNode("pwr-grid-east", "East Grid Interconnect", "power", "Medical Park", "east", "fd-east-1", 5, 3.5, 0.001, 29.0, 26.0, 820, 70, "Grid utility feeder backing East Medical Park."),

        # Layer 1: Network (y=185)
        TopologyNode("net-dns-global", "Global Anycast DNS", "network", "Civic Core", "central", "fd-central-1", 5, 8.0, 0.002, 26.0, 4.5, 220, 185, "Authoritative and recursive DNS resolution layer."),
        TopologyNode("net-edge-frontdoor", "City Edge / Front Door", "network", "Harbor District", "west", "fd-west-1", 5, 14.0, 0.003, 38.0, 6.2, 480, 185, "Global load balancer, WAF, and TLS termination."),
        TopologyNode("net-core-east", "East Core Fiber Router", "network", "Medical Park", "east", "fd-east-1", 4, 7.0, 0.002, 31.0, 5.0, 740, 185, "High-throughput backbone switching for east district."),

        # Layer 2: Storage (y=300)
        TopologyNode("sto-primary-west", "Primary Storage Cluster", "storage", "Harbor District", "west", "fd-west-1", 5, 18.0, 0.002, 42.0, 11.5, 220, 300, "Replicated block/object storage backing core apps."),
        TopologyNode("sto-replica-central", "Metadata & Index Store", "storage", "Civic Core", "central", "fd-central-2", 5, 16.0, 0.002, 39.0, 9.8, 480, 300, "Distributed catalog, session index, and lease store."),
        TopologyNode("sto-archive-east", "Clinical & Audit Vault", "storage", "Medical Park", "east", "fd-east-1", 4, 24.0, 0.001, 28.0, 8.2, 740, 300, "Immutable compliance and hospital record storage."),

        # Layer 3: Compute (y=415)
        TopologyNode("cmp-control-plane", "Orchestration Control Plane", "compute", "Civic Core", "central", "fd-central-1", 5, 22.0, 0.003, 45.0, 10.4, 200, 415, "Cluster scheduler, config distribution, and health loops."),
        TopologyNode("cmp-worker-west", "West Compute Pool", "compute", "Harbor District", "west", "fd-west-2", 4, 28.0, 0.004, 48.0, 14.0, 480, 415, "Stateless service workers for citizen commerce."),
        TopologyNode("cmp-queue-east", "Event Broker & Mail Queue", "compute", "Medical Park", "east", "fd-east-2", 4, 25.0, 0.003, 41.0, 9.1, 760, 415, "Async messaging, dispatch events, and mail pipeline."),

        # Layer 4: Applications (y=530)
        TopologyNode("app-identity", "Identity & Auth Gateway", "apps", "Civic Core", "central", "fd-central-2", 5, 32.0, 0.003, 39.0, 5.2, 160, 530, "SSO, OAuth tokens, and operator session validation."),
        TopologyNode("app-checkout", "Municipal Payments & Checkout", "apps", "Harbor District", "west", "fd-west-2", 3, 48.0, 0.005, 44.0, 4.1, 380, 530, "Utility billing, permits, and merchant checkout API."),
        TopologyNode("app-messaging", "City Mail & Collaboration", "apps", "Civic Core", "central", "fd-central-2", 3, 55.0, 0.004, 37.0, 3.8, 600, 530, "Agency email, calendar, and incident comms."),
        TopologyNode("app-transit", "Smart Transit Telemetry API", "apps", "East Corridor", "east", "fd-east-2", 3, 41.0, 0.004, 35.0, 3.5, 820, 530, "Bus/rail dispatch signals and commuter updates."),

        # Layer 5: Citizen Services (y=645)
        TopologyNode("cit-911", "Emergency 911 Dispatch", "citizen", "Civic Core", "central", "fd-central-1", 5, 29.0, 0.001, 25.0, 3.0, 170, 645, "Life-safety call routing and responder coordination."),
        TopologyNode("cit-hospital", "Metro Hospital Ops", "citizen", "Medical Park", "east", "fd-east-1", 5, 34.0, 0.001, 30.0, 6.5, 380, 645, "ER triage, imaging links, and critical power alarms."),
        TopologyNode("cit-alerts", "Public Alert Broadcast", "citizen", "Harbor District", "west", "fd-west-1", 4, 21.0, 0.002, 20.0, 2.2, 600, 645, "Signed citizen emergency notifications & status page."),
        TopologyNode("cit-portal", "Citizen Self-Service Portal", "citizen", "Harbor District", "west", "fd-west-2", 2, 62.0, 0.006, 33.0, 2.8, 820, 645, "Non-critical permits, parks, and feedback portal."),
    ]


def build_city_edges() -> list[TopologyEdge]:
    return [
        # Power -> Network & Storage
        TopologyEdge("pwr-solar-west", "net-edge-frontdoor", 0.72, "power"),
        TopologyEdge("pwr-solar-west", "sto-primary-west", 0.85, "power"),
        TopologyEdge("pwr-substation-central", "net-dns-global", 0.90, "power"),
        TopologyEdge("pwr-substation-central", "sto-replica-central", 0.85, "power"),
        TopologyEdge("pwr-grid-east", "net-core-east", 0.80, "power"),
        TopologyEdge("pwr-grid-east", "sto-archive-east", 0.82, "power"),
        # Network -> Storage & Compute
        TopologyEdge("net-dns-global", "net-edge-frontdoor", 0.88, "network"),
        TopologyEdge("net-dns-global", "sto-replica-central", 0.75, "network"),
        TopologyEdge("net-edge-frontdoor", "sto-primary-west", 0.70, "network"),
        TopologyEdge("net-edge-frontdoor", "cmp-worker-west", 0.92, "network"),
        TopologyEdge("net-core-east", "cmp-queue-east", 0.84, "network"),
        TopologyEdge("net-core-east", "sto-archive-east", 0.72, "network"),
        # Storage -> Compute
        TopologyEdge("sto-primary-west", "cmp-control-plane", 0.86, "storage"),
        TopologyEdge("sto-primary-west", "cmp-worker-west", 0.94, "storage"),
        TopologyEdge("sto-replica-central", "cmp-control-plane", 0.92, "storage"),
        TopologyEdge("sto-replica-central", "cmp-queue-east", 0.78, "storage"),
        TopologyEdge("sto-archive-east", "cmp-queue-east", 0.65, "storage"),
        # Compute -> Apps
        TopologyEdge("cmp-control-plane", "app-identity", 0.92, "compute"),
        TopologyEdge("cmp-control-plane", "app-messaging", 0.74, "compute"),
        TopologyEdge("cmp-worker-west", "app-checkout", 0.95, "compute"),
        TopologyEdge("cmp-worker-west", "app-identity", 0.70, "compute"),
        TopologyEdge("cmp-queue-east", "app-messaging", 0.91, "compute"),
        TopologyEdge("cmp-queue-east", "app-transit", 0.88, "compute"),
        # Apps -> Citizen Services
        TopologyEdge("app-identity", "cit-911", 0.90, "service"),
        TopologyEdge("app-identity", "cit-hospital", 0.86, "service"),
        TopologyEdge("app-identity", "cit-portal", 0.78, "service"),
        TopologyEdge("app-checkout", "cit-portal", 0.92, "service"),
        TopologyEdge("app-messaging", "cit-alerts", 0.88, "service"),
        TopologyEdge("app-messaging", "cit-911", 0.72, "service"),
        TopologyEdge("app-transit", "cit-hospital", 0.60, "service"),
        TopologyEdge("sto-archive-east", "cit-hospital", 0.84, "storage"),
        TopologyEdge("net-edge-frontdoor", "cit-alerts", 0.70, "network"),
    ]


LAYER_ORDER = {
    "power": 0,
    "network": 1,
    "storage": 2,
    "compute": 3,
    "apps": 4,
    "citizen": 5,
}
