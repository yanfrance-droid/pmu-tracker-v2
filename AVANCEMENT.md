# Avancement de la mission 2 (mis à jour au fil de l'eau)

- [x] Client API PMU robuste (`pmutracker/api.py`)
- [x] Archive brute + remplissage 12 mois (`pmutracker/backfill.py`, en cours : 2 passes de 6 mois)
- [x] Base structurée + chargement (`pmutracker/db.py`, `ingest.py`, `parsing.py`)
- [x] Statistiques historiques sans fuite (`pmutracker/features.py`)
- [x] Modèle de probabilités + validation vs marché (`pmutracker/model.py`)
- [x] Collecteur autonome (programme, cotes avant départ, résultats, réentraînement, sauvegardes)
- [x] Bilan honnête (prédictions figées avant départ, ROI vs favori)
- [x] API web + appli mobile installable (PWA) + écran « Mon ticket »
- [x] Tests automatiques
- [x] Docker, install.sh, update.sh, guide de déploiement Proxmox/Tailscale
- [x] Note historique, suivi de fiabilité des sélections par pari
- [x] Rapport final v2 (`RAPPORT_V2.md`)

Reprise : relancer `python -m pmutracker.backfill --days 183 --end 2026-12-03` puis
`python -m pmutracker.backfill --days 182 --end 2026-06-03` (chacun reprend où il s'est arrêté),
puis `python -m pmutracker.ingest`, puis `python -m pmutracker.model`.

## Si la session a été coupée (quota épuisé)

Les tâches tournent seules sur le PC, sans Claude :
1. `data/backfill.log` : téléchargement 2026-12-03 → 2026-06-04 ;
2. `data/backfill2.log` : téléchargement 2026-06-03 → 2025-12-04 (démarre après le 1er) ;
3. `data/final.log` : chargement en base + entraînement/validation du modèle (démarre après le 2e).

Quand `data/final.log` se termine par « === Terminé », il ne reste que le rapport final : dire « continue » à Claude.
Si le PC a redémarré entre-temps, relancer les commandes de reprise ci-dessus (elles reprennent où elles en étaient).
