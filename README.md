# PMU Tracker v2

Application personnelle de suivi des courses PMU, **pensée pour le téléphone** (installable sur iPhone et Android),
qui tourne seule sur un serveur Docker.

> ⚠️ Outil d'aide à la lecture des courses. **Aucune méthode ne garantit un gain** : sur des milliers de courses,
> parier le favori du PMU perd environ 9 % des mises en simple gagnant. Cette appli vous dit honnêtement,
> chiffres à l'appui, si elle fait mieux ou non que le favori. Jouez avec modération.

## Ce que fait l'appli

| Écran | Contenu |
|---|---|
| **Courses** | Programme du jour (date, réunions), puis pour chaque course : cotes en direct, probabilité de victoire de chaque cheval, étiquettes **Sous-coté / Surcoté**, évolution de la cote, fiche détaillée (forme, musique décodée, jockey/driver et entraîneur sur 90 jours, alertes). |
| **Ticket** | Composez votre pari avec le pouce (+ sur chaque cheval). Seuls les paris **réellement proposés sur la course** sont listés (simple, couplé, couplé ordre, 2 sur 4, trio, trio ordre, tiercé, quarté+, quinté+, multi, mini multi, super 4). L'appli affiche la **chance d'obtenir un rapport** (détail ordre / désordre / bonus), le nombre de combinaisons, puis les numéros en très gros pour le comptoir. |
| **Bilan** | Le bilan **réel** : 3 minutes avant chaque départ, l'appli enregistre son choix (et celui du favori) **sans pouvoir le modifier ensuite**, puis le confronte à l'arrivée et aux rapports officiels. Taux de réussite, rendement, résultat en € pour 1 € par pari, intervalle de confiance. |
| **Santé** | Le collecteur tourne-t-il ? Combien de courses en base ? Le modèle est-il adopté ou non ? Journal des erreurs. Réglage facultatif de la **sauvegarde quotidienne sur Nextcloud**. |

## Comment sont calculées les probabilités

1. **Point de départ : le marché.** La probabilité implicite d'une cote est `(1/cote) / Σ(1/cotes)`.
2. **Historique local** (12 mois, mis à jour chaque nuit) : forme récente du cheval, régularité, incidents,
   jockey/driver et entraîneur sur 90 jours, aptitude distance/hippodrome/discipline, gains, etc.
   Seules les courses **antérieures au jour de la course** sont utilisées (aucune triche avec le futur).
3. **Un modèle par famille** (trot, plat, obstacle) corrige la probabilité du marché.
   Il n'est **adopté** que s'il prédit mieux que les cotes seules **sur des courses qu'il n'a jamais vues**
   (30 % des courses les plus récentes, test statistique à 95 %). Sinon l'appli l'indique et affiche les probabilités du marché.
4. **Sous-coté** : probabilité × cote ≥ 1,15 (et probabilité ≥ 5 %) ; **Surcoté** : l'inverse marqué.
   Ces étiquettes n'apparaissent que si le modèle est adopté (sinon la probabilité affichée *est* la cote).
5. **Placé et combinaisons** : méthode « Harville escompté » (2e place tirée avec des poids p^λ2, 3e avec p^λ3…),
   λ calibrés sur nos arrivées réelles par discipline. Sert aux chances « Placé » et aux chances de chaque ticket.
6. Réentraînement automatique chaque lundi à 04:30.

## Installation (serveur Docker)

```bash
git clone <url-de-votre-depot> pmu-tracker
cd pmu-tracker
./install.sh            # options : --port 8502  --seed /chemin/vers/data
```

Puis ouvrez `http://IP-DU-SERVEUR:8502`. Au premier démarrage sur une base vide, le collecteur télécharge
12 mois d'historique en arrière-plan (environ 3 à 4 h) ; l'appli est utilisable pendant ce temps.

Mise à jour : `./update.sh` (récupère la dernière version, reconstruit l'image, redémarre, puis **nettoie** :
images orphelines et cache de construction supprimés, aucune ancienne image gardée ; vos données sont conservées).
Sauvegarde à la demande : `./backup.sh`. Nettoyage seul : `./nettoyage.sh`.

Guide complet (Proxmox, Portainer, accès depuis le téléphone, HTTPS, sécurité) : [docs/GUIDE_DEPLOIEMENT.md](docs/GUIDE_DEPLOIEMENT.md).
Base de connaissances (règles des paris, données PMU, méthodes) : [docs/BASE_DE_CONNAISSANCES.md](docs/BASE_DE_CONNAISSANCES.md).
Historique des versions : [CHANGELOG.md](CHANGELOG.md). Consignes de contribution : [AGENTS.md](AGENTS.md).

## Fonctionnement autonome

Deux conteneurs, redémarrage automatique (`restart: unless-stopped`) :

- **web** : le site + l'API (FastAPI) ;
- **collector** : toutes les minutes — programme (toutes les 10 min), photos des cotes à 30, 10 et 3 min du départ,
  pronostic figé à 3 min, arrivées et rapports officiels ; chaque nuit à 03:00 — sauvegarde (7 copies gardées)
  et rattrapage des 7 derniers jours ; chaque lundi — réentraînement validé.

Données dans le volume Docker `pmu_data` : `pmu.db` (SQLite), `raw/` (réponses PMU brutes compressées,
pour pouvoir tout recalculer), `models/`, `backups/`.

## Développement

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
python -m pmutracker.backfill --days 365     # historique brut
python -m pmutracker.ingest                  # chargement en base
python -m pmutracker.model                   # entraînement + validation
uvicorn web.server:app --reload --port 8502  # site
python -m pmutracker.collector               # collecteur
python -m pytest -q                          # tests
git config core.hooksPath .githooks          # une fois : version incrémentée à chaque commit
```

Source des données : API publique non officielle `turfinfo.api.pmu.fr` (celle du site PMU). Elle peut changer
sans préavis : l'onglet Santé et les tests le signaleront.
