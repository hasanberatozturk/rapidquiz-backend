#!/usr/bin/env bash
# Dumps the database; keeps the last 14 days.
set -euo pipefail
cd "$(dirname "$0")"
dir="${BACKUP_DIR:-/var/backups/rapidquiz}"
umask 077
mkdir -p "$dir"
file="$dir/rapidquiz-$(date +%Y%m%d-%H%M%S).dump"
docker compose exec -T db pg_dump -U rapidquiz -Fc rapidquiz > "$file.tmp"
mv "$file.tmp" "$file"
find "$dir" -name 'rapidquiz-*.dump*' -mtime +14 -delete
echo "Yedek: $file"
