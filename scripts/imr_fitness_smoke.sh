#!/usr/bin/env bash
set -euo pipefail
docker network create --internal fitness-ci-network
docker volume create fitness-ci-db
docker run -d --name fitness-ci-api --network fitness-ci-network --network-alias api \
  --mount source=fitness-ci-db,target=/app/db \
  -e DJANGO_SECRET_KEY=synthetic-ci-only-not-a-deployment-secret \
  -e DJANGO_DEBUG=False -e SQLITE_DB_PATH=/app/db/db.sqlite3 \
  -e ALLOWED_HOSTS=localhost,127.0.0.1 \
  -e CORS_ALLOWED_ORIGINS=http://localhost \
  fitness-ci-api:local /start
docker run -d --name fitness-ci-nginx --network fitness-ci-network fitness-ci-nginx:local
ready=false
for i in $(seq 1 60); do
  if docker exec fitness-ci-nginx wget -qO- http://127.0.0.1/api/v1/auth/status/ > "$RUNNER_TEMP/fitness-auth.json"; then
    ready=true
    break
  fi
  sleep 2
done
if [[ "$ready" != true ]]; then
  echo "Fitness API did not become ready within the smoke-test deadline" >&2
  exit 1
fi
python3 -c 'import json,sys; assert json.load(open(sys.argv[1])) == {"authenticated":False}' "$RUNNER_TEMP/fitness-auth.json"
# Read the entire response and check wget's exit status before inspecting HTML.
# grep -q in a pipe can terminate the producer with SIGPIPE under pipefail.
docker exec fitness-ci-nginx wget -qO- http://127.0.0.1/ > "$RUNNER_TEMP/fitness-index.html"
grep -qi '<html' "$RUNNER_TEMP/fitness-index.html"
docker exec fitness-ci-api python manage.py migrate --check
docker exec fitness-ci-api python -c 'import sqlite3; db=sqlite3.connect("file:/app/db/db.sqlite3?mode=ro",uri=True); assert db.execute("PRAGMA integrity_check").fetchall()==[("ok",)]; assert db.execute("SELECT COUNT(*) FROM django_migrations").fetchone()[0]>0'
