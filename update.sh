#!/usr/bin/env bash
# PMU Tracker v2 — mise à jour : récupère la dernière version, reconstruit, redémarre, nettoie.
# Les données (volume pmu_data : base, historique, modèles, réglages) sont conservées.
set -euo pipefail
cd "$(dirname "$0")"

vert() { printf '\033[32m%s\033[0m\n' "$*"; }
rouge() { printf '\033[31m%s\033[0m\n' "$*"; }

AVANT=$(git rev-parse --short HEAD)
vert "1/4 Récupération de la dernière version…"
git pull --ff-only
APRES=$(git rev-parse --short HEAD)
if [[ "$AVANT" == "$APRES" ]]; then
  echo "Déjà à jour ($APRES). Reconstruction quand même (mises à jour de sécurité de l'image de base)."
else
  echo "Version $AVANT → $APRES :"
  git log --oneline "$AVANT..$APRES" | sed 's/^/  - /'
fi

vert "2/4 Reconstruction de l'image (image de base à jour, sans cache)…"
docker compose build --pull --no-cache

vert "3/4 Redémarrage…"
docker compose up -d --remove-orphans

vert "4/4 Nettoyage…"
./nettoyage.sh

PORT=$(grep -E '^PMU_PORT=' .env 2>/dev/null | cut -d= -f2); PORT=${PORT:-8502}
for i in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:${PORT}/healthz" >/dev/null 2>&1; then
    vert "Mise à jour terminée : PMU Tracker répond sur le port ${PORT}."
    docker compose ps
    exit 0
  fi
  sleep 2
done
rouge "Le site ne répond pas encore. Regardez : docker compose logs web"
exit 1
