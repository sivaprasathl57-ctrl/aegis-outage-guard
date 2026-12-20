package main

import (
	"bytes"
	"encoding/json"
	"log"
	"net/http"
	"os"
	"sync"
	"time"
)

type TelemetryEvent struct {
	EventID      string                 `json:"event_id"`
	Stream       string                 `json:"stream"`
	EventType    string                 `json:"event_type"`
	NodeID       string                 `json:"node_id"`
	Region       string                 `json:"region"`
	FaultDomain  string                 `json:"fault_domain"`
	Severity     string                 `json:"severity"`
	SimTimeSec   int                    `json:"sim_time_sec"`
	Payload      map[string]interface{} `json:"payload"`
	IngestedAt   string                 `json:"ingested_at"`
	SourceModule string                 `json:"source_module"`
}

type IngestStats struct {
	AcceptedEvents uint64 `json:"accepted_events"`
	RejectedEvents uint64 `json:"rejected_events"`
	BufferSize     int    `json:"buffer_size"`
	UptimeSec      int64  `json:"uptime_sec"`
}

type IngesterServer struct {
	mu        sync.Mutex
	buffer    []TelemetryEvent
	accepted  uint64
	rejected  uint64
	startedAt time.Time
	forwardTo string
	maxBuffer int
}

func NewIngesterServer(forwardTo string) *IngesterServer {
	return &IngesterServer{
		buffer:    make([]TelemetryEvent, 0, 512),
		startedAt: time.Now(),
		forwardTo: forwardTo,
		maxBuffer: 4000,
	}
}

func (s *IngesterServer) handleHealth(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(map[string]interface{}{
		"status":  "ok",
		"service": "ingester-go",
		"role":    "High-throughput telemetry ingestion microservice",
	})
}

func (s *IngesterServer) handleStats(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	stats := IngestStats{
		AcceptedEvents: s.accepted,
		RejectedEvents: s.rejected,
		BufferSize:     len(s.buffer),
		UptimeSec:      int64(time.Since(s.startedAt).Seconds()),
	}
	s.mu.Unlock()
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(stats)
}

func (s *IngesterServer) handleIngest(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
		return
	}
	var batch []TelemetryEvent
	if err := json.NewDecoder(r.Body).Decode(&batch); err != nil {
		s.mu.Lock()
		s.rejected++
		s.mu.Unlock()
		http.Error(w, "invalid JSON array payload", http.StatusBadRequest)
		return
	}
	acceptedNow := 0
	rejectedNow := 0
	now := time.Now().UTC().Format(time.RFC3339)
	s.mu.Lock()
	for _, ev := range batch {
		if ev.NodeID == "" || ev.EventType == "" {
			rejectedNow++
			continue
		}
		ev.IngestedAt = now
		if ev.SourceModule == "" {
			ev.SourceModule = "ingester-go"
		}
		if len(s.buffer) >= s.maxBuffer {
			s.buffer = s.buffer[1:]
		}
		s.buffer = append(s.buffer, ev)
		acceptedNow++
	}
	s.accepted += uint64(acceptedNow)
	s.rejected += uint64(rejectedNow)
	s.mu.Unlock()

	if s.forwardTo != "" && acceptedNow > 0 {
		go func(payload []TelemetryEvent) {
			raw, err := json.Marshal(payload)
			if err != nil {
				return
			}
			client := &http.Client{Timeout: 2 * time.Second}
			_, _ = client.Post(s.forwardTo, "application/json", bytes.NewReader(raw))
		}(batch)
	}

	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusAccepted)
	_ = json.NewEncoder(w).Encode(map[string]interface{}{
		"accepted": acceptedNow,
		"rejected": rejectedNow,
		"service":  "ingester-go",
	})
}

func (s *IngesterServer) handleRecent(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	start := 0
	if len(s.buffer) > 50 {
		start = len(s.buffer) - 50
	}
	out := make([]TelemetryEvent, len(s.buffer[start:]))
	copy(out, s.buffer[start:])
	s.mu.Unlock()
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(map[string]interface{}{
		"count":  len(out),
		"events": out,
	})
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8090"
	}
	forwardTo := os.Getenv("FORWARD_URL")
	srv := NewIngesterServer(forwardTo)

	mux := http.NewServeMux()
	mux.HandleFunc("/health", srv.handleHealth)
	mux.HandleFunc("/stats", srv.handleStats)
	mux.HandleFunc("/ingest", srv.handleIngest)
	mux.HandleFunc("/recent", srv.handleRecent)

	log.Printf("AEGIS Go Telemetry Ingester listening on :%s", port)
	if err := http.ListenAndServe(":"+port, mux); err != nil {
		log.Fatalf("server failed: %v", err)
	}
}
