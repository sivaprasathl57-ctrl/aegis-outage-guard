.PHONY: up down start-services stop-services test benchmark build-go build-frontend

up:
	docker compose up --build -d

down:
	docker compose down

start-services:
	bash scripts/start_microservices.sh

stop-services:
	bash scripts/stop_microservices.sh

test:
	PYTHONPATH=backend:. pytest backend/tests -v

benchmark:
	python3 backend/scripts/run_benchmark.py

build-go:
	cd ingester-go && go test ./... && go build -o ingester .

build-frontend:
	cd frontend && npm install && npm run build
