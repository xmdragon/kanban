#!/bin/bash
set -eu
dir=$(mktemp -d)
openssl req -x509 -newkey rsa:2048 -nodes -keyout "$dir/key" -out "$dir/crt" -days 1 -subj '/CN=localhost' 2>/dev/null
APP_KEY=$(openssl rand -hex 32) INITIAL_PASSWORD='test-local-first' ORIGIN=https://localhost:8642 DATABASE=sqlite:///$dir/test.db uvicorn main:app --port 8642 --ssl-keyfile "$dir/key" --ssl-certfile "$dir/crt" >"$dir/log" 2>&1 &
pid=$!
trap 'kill "$pid" || true' EXIT
sleep 1
kill -0 "$pid"
node tests/smoke.cjs
