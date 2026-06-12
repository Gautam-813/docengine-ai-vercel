# ── Stage 1: Dependencies ──────────────────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy backend requirements (workers share same dependencies)
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Stage 2: Production ────────────────────────────────────────────────────
FROM python:3.12-slim

WORKDIR /app

# Copy installed packages
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy worker code
COPY workers/ .

# Create non-root user
RUN addgroup --system --gid 1001 workeruser && \
    adduser --system --uid 1001 workeruser && \
    chown -R workeruser:workeruser /app

USER workeruser

CMD ["celery", "-A", "celery_app", "worker", "--loglevel=info"]
