#!/bin/bash
set -euo pipefail
cd /opt/kanban
umask 077
mkdir -p backups
file="backups/kanban-$(date +%F).dump"
docker compose exec -T db pg_dump -U postgres -Fc postgres > "$file.tmp"
docker compose exec -T db pg_restore -l < "$file.tmp" >/dev/null
mv "$file.tmp" "$file"
find backups -type f -name 'kanban-????-??-??.dump' -mtime +14 -delete
