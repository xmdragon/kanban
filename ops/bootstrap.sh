#!/bin/bash
set -eu
umask 077
test ! -e .env
echo DB_PASSWORD=$(openssl rand -hex 24) >.env
echo APP_KEY=$(openssl rand -hex 32) >>.env
echo INITIAL_PASSWORD=$(openssl rand -hex 16) >>.env
