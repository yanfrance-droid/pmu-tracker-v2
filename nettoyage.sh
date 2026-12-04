#!/usr/bin/env bash
# Nettoyage Docker après installation / mise à jour (appelé par install.sh et update.sh, ou à la main).
#  - supprime les anciennes images de l'appli devenues orphelines (<none>) après reconstruction ;
#  - vide le cache de construction (builder).
# Volontairement SANS « -a » : les images de vos autres conteneurs (même arrêtés) ne sont jamais touchées.
# Les données (volume pmu_data) ne sont jamais touchées.
set -uo pipefail
avant=$(docker system df --format '{{.Size}}' 2>/dev/null | paste -sd' ' -)
docker image prune -f >/dev/null
docker builder prune -f >/dev/null 2>&1 || true
apres=$(docker system df --format '{{.Size}}' 2>/dev/null | paste -sd' ' -)
echo "Nettoyage Docker effectué (images orphelines + cache de construction supprimés)."
echo "  Occupation (images / conteneurs / volumes / cache) avant : ${avant:-?}"
echo "                                                      après : ${apres:-?}"
