#!/usr/bin/env bash
# Builds the checked-out code, backs up, migrates and restarts the API.
# To publish a new version: git -C /opt/rapidquiz-backend pull --ff-only && bash deploy/update.sh
set -euo pipefail
cd "$(dirname "$0")"

docker compose build api
docker compose up -d --wait db
./backup.sh
docker compose run --rm -T api sh -c "python manage.py migrate --noinput && python manage.py seed_questions --if-empty"
docker compose up -d api

for _ in $(seq 30); do
  if curl -fsS http://127.0.0.1:8001/api/v1/health/; then
    echo
    docker image prune -f > /dev/null
    echo "API çalışıyor."
    exit 0
  fi
  sleep 1
done
echo "API sağlık kontrolünü geçemedi. Son loglar:" >&2
docker compose logs --tail 40 api >&2
exit 1
