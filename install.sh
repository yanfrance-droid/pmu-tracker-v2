#!/usr/bin/env bash
# PMU Tracker v2 — installation sur un hôte Docker (Debian/Ubuntu, LXC/VM Proxmox…)
#   git clone <votre dépôt> pmu-tracker && cd pmu-tracker && ./install.sh
# Options :
#   --port 8502              port du site sur la machine
#   --seed /chemin/data      reprendre une base existante (dossier data/ copié depuis le PC) au lieu
#                            de retélécharger 12 mois d'historique (sinon : téléchargement automatique)
set -euo pipefail
cd "$(dirname "$0")"

PORT=""
SEED=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --port) [[ $# -ge 2 ]] || { echo "--port demande un numéro, ex. : ./install.sh --port 8502"; exit 1; }
            PORT="$2"; shift 2 ;;
    --seed) [[ $# -ge 2 ]] || { echo "--seed demande le dossier data/ copié depuis le PC, ex. : ./install.sh --seed ~/pmu-seed"
                                echo "(sans --seed, l'historique est retéléchargé automatiquement)"; exit 1; }
            SEED="$2"; shift 2 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "Option inconnue : $1"; exit 1 ;;
  esac
done

vert() { printf '\033[32m%s\033[0m\n' "$*"; }
rouge() { printf '\033[31m%s\033[0m\n' "$*"; }

command -v docker >/dev/null || { rouge "Docker n'est pas installé."; exit 1; }
docker compose version >/dev/null 2>&1 || { rouge "Le plugin 'docker compose' est requis."; exit 1; }

[[ -f .env ]] || cp .env.example .env
if [[ -n "$PORT" ]]; then
  sed -i "s/^PMU_PORT=.*/PMU_PORT=$PORT/" .env
fi
PORT=$(grep -E '^PMU_PORT=' .env | cut -d= -f2)
PORT=${PORT:-8502}

# dossier de sauvegarde quotidienne hors volume, accessible en écriture par le conteneur (uid 1000)
SAUV=$(grep -E '^PMU_SAUVEGARDE_DOSSIER=' .env | cut -d= -f2)
SAUV=${SAUV:-./sauvegardes/quotidiennes}
mkdir -p "$SAUV" && (chown 1000:1000 "$SAUV" 2>/dev/null || sudo chown 1000:1000 "$SAUV" 2>/dev/null || chmod 777 "$SAUV")

vert "1/5 Construction de l'image (image de base à jour, sans cache)…"
docker compose build --pull --no-cache

if [[ -n "$SEED" ]]; then
  [[ -f "$SEED/pmu.db" ]] || { rouge "$SEED/pmu.db introuvable"; exit 1; }
  vert "2/5 Copie de la base existante dans le volume pmu_data…"
  docker volume create pmu_data >/dev/null
  docker run --rm -v pmu_data:/data -v "$(cd "$SEED" && pwd)":/seed:ro --user 0 pmu-tracker:latest \
    sh -c 'cp -a /seed/. /data/ && rm -f /data/*.log && chown -R 1000:1000 /data'
else
  vert "2/5 Pas de base fournie : le collecteur télécharge seul 12 mois d'historique (≈ 3 h, en arrière-plan)."
  vert "    L'appli est utilisable tout de suite ; avancement dans l'onglet Santé, modèle entraîné à la fin."
fi

vert "3/5 Démarrage…"
docker compose up -d --remove-orphans

vert "4/5 Nettoyage…"
./nettoyage.sh

vert "5/5 Vérification…"
for i in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:${PORT}/healthz" >/dev/null 2>&1; then
    IP=$(hostname -I 2>/dev/null | awk '{print $1}')
    vert "PMU Tracker est en ligne : http://${IP:-localhost}:${PORT}"
    echo "Suivi : docker compose logs -f collector   |   Santé : onglet « Santé » de l'appli"
    exit 0
  fi
  sleep 2
done
rouge "Le site ne répond pas encore. Regardez : docker compose logs web"
exit 1
