#!/usr/bin/env bash
# For free hosting with room for one service: the API and the evaluation worker together.
# Each program gets only the database login of its own role. A worker that stops is started again.
if [ -z "$WORKER_DATABASE_URL" ]; then
  echo "WORKER_DATABASE_URL is missing. python -m app.database.roles prints it, see docs/DEPLOYMENT.md." >&2
  exit 1
fi
(
  export DATABASE_URL="$WORKER_DATABASE_URL"
  unset WORKER_DATABASE_URL
  while true; do python -m app.worker; sleep 5; done
) &
unset WORKER_DATABASE_URL
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
