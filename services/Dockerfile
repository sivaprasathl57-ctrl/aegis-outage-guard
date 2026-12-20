FROM python:3.12-slim

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY services /app/services
COPY benchmark /app/benchmark

ENV PYTHONPATH=/app/backend:/app
ENV PORT=8000
ENV SERVICE_MODULE=services.api_gateway.main:app

CMD ["sh", "-c", "uvicorn ${SERVICE_MODULE} --host 0.0.0.0 --port ${PORT}"]
