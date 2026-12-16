#!/bin/sh
# Container start: apply migrations, seed exercises + first admin/therapist (safe to rerun),
# optionally load demo data once (SEED_DEMO=true), then serve.
set -e
alembic upgrade head
python -m seed.seed
if [ "$SEED_DEMO" = "true" ]; then
  python -m seed.demo --once
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips='*'
