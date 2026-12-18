# Avancement de la mission 2 (mis à jour au fil de l'eau)

> Les sections « Reprise » et « Si la session a été coupée » datent de la construction initiale (téléchargement de
> l'historique sur le PC) ; elles ne servent plus une fois l'appli installée sur le serveur.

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

Après la mise en service (versions 2.0.1 → 2.0.22, détail dans `CHANGELOG.md`) :

- [x] Installation serveur (`install.sh`, `update.sh`, nettoyage Docker sans `prune -a`)
- [x] Sauvegardes compressées (volume, dossier externe, Nextcloud) ; téléchargement depuis l'appli
- [x] Restauration depuis l'appli, essayée grandeur nature (aucune écriture perdue)
- [x] Onglet Sauvegarde séparé de Santé ; mise en page ordinateur (menu à gauche, Courses en deux volets)
- [x] Mémoire bornée et pages rapides même si le PMU est lent (2.0.18) ; pas de classement sans cotes
- [x] Bilan et Santé en langage simple, examen sur l'historique d'abord (2.0.20 → 2.0.21)
- [x] Études niches et signaux outsiders ; conseil 💡 et repères 🔎/⚠️ (2.0.22)
- [x] Études délaissés, débusquer les outsiders, vitesse, joueur occasionnel ; 🎯 pari qui perd le moins et repère
      « Parmi les plus rapides du lot » (2.0.24)
- [x] Vitesse du trot dans la note 📚 Historique (2.0.25) ; calcul des chances inchangé (apport non prouvé)
- [x] Test hebdomadaire des chronos dans le calcul des chances, adoption automatique si gain sûr (2.0.26)
- [x] Études drivers/écuries et corde ; place à l'autostart dans la note historique, le calcul des chances (retenue
      au test) et les repères (2.0.27)
- [x] Étude déferrage ; repères ⚠️ Regarni et 🔎 Déferré pour le jour J, variante « ferrure » testée chaque lundi (2.0.28)
- [x] Études sexe/âge/œillères/poids et météo/terrain ; test de plus-value : seule « femelle face aux mâles » passe
      (note 📚 Historique, plat), testée chaque lundi dans chaque discipline (2.0.29)
- [x] Mode d'emploi : tableau de tous les paramètres et mise à jour des drivers/entraîneurs/écuries (2.0.30)
- [x] Nextcloud : lien du dossier collé compris, adresse vérifiée (plus de plantage), cases étiquetées (2.0.32)
- [x] Nextcloud : jours et heure de sauvegarde au choix (2.0.33)
- [x] Captures format téléphone dans le README et le mode d'emploi, bannière (2.0.34)
- [x] Dossier externe : 7 copies par défaut ; « Sauvegarder maintenant » sans toucher aux copies de la nuit ; encadré
      État des sauvegardes lisible (2.0.35)
- [x] Bilan : les 4 premiers du classement, rang par rang (gagnant / 3 premiers), appli, favoris, 📚 Historique (2.0.36) ;
      explication des trois colonnes dans l'appli et le mode d'emploi (2.0.37)
- [x] Page d'une course : « Les 4 premiers selon » favoris / appli / historique, chevaux hors favoris entourés (2.0.38)
- [x] Étude de 11 filtres de sélection (2.0.40) ; aucun prouvé. Carte 🔬 piste à l'essai ajoutée en 2.0.40, retirée en
      2.0.41 (décision de l'utilisateur)
- [x] Journal : plus de fausse erreur « programme.json.gz » à minuit (2.0.43)
- [x] Études archivées : jeux combinés, fiabilité des calculs et niches des jeux simples ; aucune niche prouvée,
      aucune modification de l'appli (2.0.42)

En attente (décision de l'utilisateur, « pas maintenant ») : documentation de l'onglet Ticket, suppression du champ
« Mise de base ».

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
