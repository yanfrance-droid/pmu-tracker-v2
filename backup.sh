#!/usr/bin/env bash
# Copie la base (et les modèles) du volume Docker vers ./sauvegardes/ — à lancer quand vous voulez.
# (Le collecteur fait déjà une sauvegarde chaque nuit dans le volume, 7 copies gardées.)
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p sauvegardes
NOM="pmu_$(date +%Y%m%d_%H%M).tar.gz"
docker run --rm -v pmu_data:/data:ro -v "$(pwd)/sauvegardes":/out --user 0 pmu-tracker:latest \
  sh -c "python -c \"import sqlite3; s=sqlite3.connect('/data/pmu.db'); d=sqlite3.connect('/tmp/pmu.db'); s.backup(d)\" \
         && tar czf /out/$NOM -C /tmp pmu.db -C /data models"
echo "Sauvegarde : sauvegardes/$NOM"
