-- AEGIS City — Initial PostgreSQL + TimescaleDB Schema
-- Safe to run multiple times (IF NOT EXISTS).

CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;

CREATE TABLE IF NOT EXISTS users (
    id              TEXT PRIMARY KEY,
    username        TEXT UNIQUE NOT NULL,
    full_name       TEXT NOT NULL,
    role            TEXT NOT NULL CHECK (role IN ('viewer', 'operator', 'approver', 'admin', 'auditor')),
    password_hash   TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_log (
    seq             BIGSERIAL PRIMARY KEY,
    event_id        TEXT UNIQUE NOT NULL,
    ts              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actor           TEXT NOT NULL,
    role            TEXT NOT NULL,
    action          TEXT NOT NULL,
    target          TEXT NOT NULL,
    outcome         TEXT NOT NULL,
    details_json    JSONB NOT NULL DEFAULT '{}'::jsonb,
    prev_hash       TEXT NOT NULL,
    entry_hash      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS telemetry_points (
    ts              TIMESTAMPTZ NOT NULL,
    run_id          TEXT NOT NULL,
    sim_time_sec    INTEGER NOT NULL,
    node_id         TEXT NOT NULL,
    metric_name     TEXT NOT NULL,
    value           DOUBLE PRECISION NOT NULL
);

SELECT create_hypertable('telemetry_points', 'ts', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS idx_telemetry_node_metric ON telemetry_points (node_id, metric_name, ts DESC);

CREATE TABLE IF NOT EXISTS changes (
    change_id       TEXT PRIMARY KEY,
    title           TEXT NOT NULL,
    change_type     TEXT NOT NULL,
    target_node     TEXT NOT NULL,
    region          TEXT NOT NULL,
    fault_domain    TEXT NOT NULL,
    risk_level      TEXT NOT NULL,
    author          TEXT NOT NULL,
    approver        TEXT,
    stage_pct       INTEGER NOT NULL DEFAULT 0,
    status          TEXT NOT NULL,
    policy_passed   BOOLEAN NOT NULL DEFAULT FALSE,
    is_bad          BOOLEAN NOT NULL DEFAULT FALSE,
    metadata_json   JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS incidents (
    incident_id         TEXT PRIMARY KEY,
    title               TEXT NOT NULL,
    scenario_id         TEXT,
    severity            TEXT NOT NULL,
    status              TEXT NOT NULL,
    origin_node         TEXT,
    cause_category      TEXT,
    confidence          DOUBLE PRECISION,
    blast_radius_pct    DOUBLE PRECISION,
    mttd_min            DOUBLE PRECISION,
    mttrc_min           DOUBLE PRECISION,
    mttr_min            DOUBLE PRECISION,
    summary_json        JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS vc_registry (
    vc_id           TEXT PRIMARY KEY,
    subject_id      TEXT NOT NULL,
    vc_type         TEXT NOT NULL,
    issuer          TEXT NOT NULL,
    revoked         BOOLEAN NOT NULL DEFAULT FALSE,
    revoked_reason  TEXT,
    issued_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS deepfake_cases (
    case_id         TEXT PRIMARY KEY,
    title           TEXT NOT NULL,
    media_hash      TEXT NOT NULL,
    incident_id     TEXT,
    risk_score      DOUBLE PRECISION NOT NULL,
    verdict         TEXT NOT NULL,
    sla_minutes     INTEGER NOT NULL,
    status          TEXT NOT NULL DEFAULT 'open',
    details_json    JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
