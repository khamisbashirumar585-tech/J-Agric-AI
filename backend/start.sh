#!/bin/sh
# Container entrypoint: apply database migrations, then start the API.
set -e

echo "Applying database migrations..."
alembic upgrade head

echo "Starting J-AGRIC AI API on port ${PORT:-8000}..."
exec uvicorn app.main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8000}" \
  --proxy-headers \
  --forwarded-allow-ips='*'
