package main

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestIngestBatchAndStats(t *testing.T) {
	srv := NewIngesterServer("")
	payload := []map[string]interface{}{
		{"event_id": "evt-1", "stream": "aegis.metrics", "event_type": "telemetry.sample", "node_id": "sto-primary-west", "region": "west", "severity": "info"},
		{"event_id": "evt-bad", "event_type": "", "node_id": ""},
	}
	raw, _ := json.Marshal(payload)
	req := httptest.NewRequest(http.MethodPost, "/ingest", bytes.NewReader(raw))
	w := httptest.NewRecorder()
	srv.handleIngest(w, req)

	if w.Code != http.StatusAccepted {
		t.Fatalf("expected 202, got %d", w.Code)
	}
	if srv.accepted != 1 || srv.rejected != 1 {
		t.Fatalf("expected accepted=1 rejected=1, got accepted=%d rejected=%d", srv.accepted, srv.rejected)
	}

	hReq := httptest.NewRequest(http.MethodGet, "/health", nil)
	hW := httptest.NewRecorder()
	srv.handleHealth(hW, hReq)
	if hW.Code != http.StatusOK {
		t.Fatalf("expected 200 on health, got %d", hW.Code)
	}
}
