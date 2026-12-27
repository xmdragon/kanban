#!/bin/bash
set -eu
file=$(mktemp /run/kanban-docker.XXXXXX)
docker ps -a --format '{{.Names}} · {{.Status}}' > "$file"
chmod 644 "$file"
mv "$file" /run/kanban-containers
