# Avancement de la mission 2 (mis à jour au fil de l'eau)

- [x] Client API PMU robuste (`pmutracker/api.py`)
- [x] Archive brute + remplissage 6 mois (`pmutracker/backfill.py`, en cours)
- [x] Base structurée + chargement (`pmutracker/db.py`, `ingest.py`, `parsing.py`)
- [x] Statistiques historiques sans fuite (`pmutracker/features.py`)
- [x] Modèle de probabilités + validation vs marché (`pmutracker/model.py`)
- [ ] Collecteur autonome (programme, cotes avant départ, résultats, réentraînement, sauvegardes)
- [ ] Bilan honnête (prédictions figées avant départ, ROI vs favori)
- [ ] API web + appli mobile installable (PWA) + écran « Mon ticket »
- [ ] Tests automatiques
- [ ] Docker, install.sh, update.sh, guide de déploiement Proxmox/Tailscale
- [ ] Rapport final v2

Reprise : relancer `python -m pmutracker.backfill --days 183 --end 2026-12-03` (reprend où il s'est arrêté),
puis `python -m pmutracker.ingest`, puis `python -m pmutracker.model`.
