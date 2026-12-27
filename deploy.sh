#!/usr/bin/env bash
set -euo pipefail
npm ci
npm run build
tar czf - compose.yaml Dockerfile .dockerignore Caddyfile *.py requirements.txt dist | ssh kanban 'set -e; cd /opt/kanban; tar xzf -; docker compose up -d --build; docker compose exec -T caddy caddy reload --config /etc/caddy/Caddyfile'
