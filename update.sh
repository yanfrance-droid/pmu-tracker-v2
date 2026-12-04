#!/usr/bin/env bash
# PMU Tracker v2 — mise à jour : récupère la dernière version et redémarre sans perdre les données.
set -euo pipefail
cd "$(dirname "$0")"
git pull --ff-only
docker compose up -d --build
docker image prune -f >/dev/null
docker compose ps
