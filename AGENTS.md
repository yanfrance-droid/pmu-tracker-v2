# AGENTS.md — consignes pour toute personne ou IA qui modifie PMU Tracker v2

Lire aussi : `docs/BASE_DE_CONNAISSANCES.md` (règles métier, données PMU, méthodes) et `CHANGELOG.md`.
Documentation utilisateur : `docs/MODE_EMPLOI.md` (l'appli, écran par écran) et `docs/GUIDE_DEPLOIEMENT.md` (serveur).

## Objectif de l'appli

Aider à **sélectionner les chevaux** de façon juste et honnête, sur téléphone. Pas d'aide à la mise.
Une méthode qui ne bat pas le marché doit le dire (statut « non adopté ») et afficher les probabilités du marché.

## Structure

| Chemin | Rôle |
|---|---|
| `pmutracker/api.py` | client PMU (débit limité, réessais), archive brute `data/raw/AAAAMMJJ/*.json.gz` |
| `pmutracker/backfill.py` | téléchargement de l'historique |
| `pmutracker/parsing.py`, `ingest.py`, `db.py` | lecture des réponses PMU → base SQLite `data/pmu.db` |
| `pmutracker/features.py` | variables du modèle, historique **sans fuite** |
| `pmutracker/model.py` | logit conditionnel par discipline, validation et adoption ; note historique (sans la cote) ; examen rang par rang (`rangs`) |
| `pmutracker/arrivees.py` | placé, combinaisons, règles des paris (Harville escompté) ; places payées d'après les chevaux **déclarés** (`nb_places_payees`) ; correction des chances de placé (`calibrer_places`) |
| `pmutracker/service.py` | vues programme / course, ticket, pronostics figés |
| `pmutracker/bilan.py` | bilan réel sur pronostics figés, dont les 4 premiers rang par rang (appli / favoris) |
| `pmutracker/collector.py` | collecteur 24 h/24 (cotes, résultats, nuit, lundi, amorçage) |
| `pmutracker/strategies.py` | rôles des chevaux, degré de confiance 🟢/🟡/🔴, sélections par pari (fonctions de l'origine) |
| `pmutracker/conseils.py` | conseil de jeu par degré de confiance, 🎯 pari qui perd le moins (simple placé favori, chiffres de `PLACE_FAVORI`), repères outsiders 🔎/⚠️ dont « Parmi les plus rapides du lot » (issus des études, sans promesse) |
| `outils/etude_*.py` | études reproductibles en lecture seule (niches, signaux outsiders, délaissés, débusquer les outsiders, vitesse, vitesse dans le modèle, simple placé favori, joueur occasionnel, drivers et écuries, corde, déferrage, filtres de sélection, jeux combinés, fiabilité et niches des jeux simples) : `PYTHONPATH=. python outils/etude_niches.py sortie.json` |
| `outils/captures_ecran/` | captures format téléphone du README et du mode d'emploi (`docs/captures/`) : `capture.py` (Playwright + Chrome installé, appli locale sur le port 8512) puis `cadre.py` (cadre de téléphone, bannière) ; à refaire quand un écran change nettement |
| `pmutracker/potentiel.py` | pastille de potentiel d'une course (formule de l'appli d'origine) |
| `pmutracker/suivi.py` | suivi de fiabilité des sélections par pari (figées, reconstituées, gains réels) |
| `pmutracker/restauration.py` | restauration depuis l'appli : vérification, reprise des pronostics récents, copie de sécurité, remplacement à chaud |
| `pmutracker/nextcloud.py` | sauvegarde Nextcloud facultative (WebDAV), jours et heure au choix (`a_envoyer`, envoi par `collector.envoi_nextcloud_programme`) ; sauvegarde à télécharger : `collector.copie_a_telecharger` + `GET /api/sauvegarde/telecharger` |
| `web/server.py`, `web/static/` | API FastAPI + appli mobile (PWA, sans framework) |
| `tests/` | tests automatiques (pytest) |
| `Dockerfile`, `docker-compose.yml`, `*.sh` | déploiement, mise à jour, nettoyage, sauvegarde |

## Règles non négociables

1. **Pas de fuite temporelle.** Toute variable doit être connue avant le départ. Interdits en entrée :
   `ordreArrivee`, `tempsObtenu`, `reductionKilometrique`, `incident` du jour, rapports, cote finale d'une course
   passée utilisée comme « cote avant départ ». `FeatureBuilder.flush_before(jour)` n'intègre que les jours
   strictement antérieurs : ne pas contourner. Test : `tests/test_features.py`.
2. **Pronostics figés** : tables `predictions` et `selections_figees` en `INSERT OR IGNORE`, jamais après `depart_ts`,
   jamais réécrits. Le suivi « reconstitué » reste séparé du direct (colonne `source`) et sans fuite.
3. **Adoption du modèle** : seulement si l'IC 95 % du gain de log-vraisemblance face au marché, sur les 30 % de
   courses les plus récentes, est > 0. Sinon `non_adopte` → probabilités du marché. Ne pas assouplir ce critère.
   La **note historique** (sans la cote) est un avis affiché à côté, toujours avec sa fiabilité mesurée ; elle ne doit
   jamais remplacer silencieusement les probabilités affichées ni contenir une variable de marché. Ses variables :
   `FEATURES_HISTORIQUE` (dont la vitesse au trot) ; celles du calcul des chances : `FEATURES`. Une variable n'entre
   dans l'un ou l'autre que si une étude sur des courses jamais vues montre un apport sûr (IC > 0). Une variable
   candidate peut aussi être testée à chaque réentraînement (`model.VARIANTES`, suite testée dans l'ordre : vitesse,
   corde puis ferrure au trot) : retenue seulement si elle bat le marché ET le calcul retenu jusque-là sur les mêmes courses
   de test. De même pour la note historique (`model.VARIANTES_HISTORIQUE`, `fem_males` dans chaque discipline) :
   retenue seulement si son gain sur les courses jamais vues est sûr. Règle de l'utilisateur : chaque paramètre ajouté
   doit apporter une plus-value prouvée, sinon il est jeté (`outils/test_plus_value.py` sert de modèle de test).
   Tout ajout, retrait ou changement d'état d'une variable se reporte dans le tableau du mode d'emploi (section 9)
   et dans la section 6 de la base de connaissances. Les variables d'un modèle se lisent dans son
   `features` par discipline (repli sur la liste globale pour les anciens modèles).
4. **Paris** : ne proposer que les paris listés par le PMU pour la course ; règles dans la base de connaissances.
5. **API PMU** (`turfinfo.api.pmu.fr`, non officielle) : toujours passer par `pmutracker/api.py`.
   `dividendePourUnEuro` et gains en centimes. `nombrePlaces` ≠ podium.
6. **Archive brute = source de vérité** : la base se reconstruit avec `python -m pmutracker.ingest`.
7. **Le collecteur ne meurt jamais** : toute erreur est journalisée dans la table `sante` et la boucle continue. Ne pas
   journaliser de fausses erreurs : un cas attendu (ex. programme du jour pas encore téléchargé à minuit,
   `tick_resultats`) se traite sans exception.
8. **Secrets** : le mot de passe Nextcloud reste dans `data/reglages.json`, n'est jamais renvoyé par l'API et est
   effacé si l'adresse ou l'utilisateur change. Aucune donnée (`data/`, `.env`) dans git.
9. **Pas de régression par rapport à l'appli d'origine** (`../pmu_tracker`, en lecture seule) : programme et heures
   de départ, détection du Quinté+, pastilles de potentiel 🟢/🟠/🔴 (`pmutracker/potentiel.py`, formule identique),
   degré de confiance 🟢/🟡/🔴, rôles et sélections par pari (`pmutracker/strategies.py`), favoris & chevaux soutenus,
   musique, ferrure. Toute fonction visible de l'origine doit exister dans la v2 ou son retrait être décidé par l'utilisateur.
10. **Nettoyage Docker** : jamais de `prune -a` ni de suppression de volume dans les scripts.
11. **Mémoire bornée** (conteneur web 768 Mo) : ne pas agrandir le cache de statistiques (`service.STATE_MAX`) ni
    recharger l'historique entier en mémoire ; tout ce qui lit l'historique passe par `features.load_history`
    (jour par jour). Une page ne doit jamais attendre longtemps le PMU (`service.APPELS_RAPIDES`).
12. **Jamais de classement inventé** : sans cote, pas de probabilité ni de sélection (pas de chances égales).
13. **Jamais de promesse de gain** : aucun écran ne dit qu'une course ou un cheval « rapporte ». Un nouveau conseil ou
    repère doit venir d'une étude avec période de contrôle jamais regardée (voir « Études » dans la base de
    connaissances) et être formulé comme une tendance mesurée. Le badge « Sous-coté » n'est affiché que si
    `model.sous_cotes` le prouve : ne pas assouplir ce critère. De même, la correction des chances de placé n'est
    appliquée que si son gain est sûr (`places.<discipline>.retenue`).

## À chaque commit (obligatoire)

1. `python -m pytest -q` : tout doit passer.
2. Ajouter une entrée en tête de `CHANGELOG.md` avec la version **qui sera créée** (version actuelle + 1 au dernier chiffre).
3. Mettre à jour `docs/BASE_DE_CONNAISSANCES.md` si une règle, une donnée ou une méthode change, ce fichier si la
   structure ou les règles changent, `README.md` / `docs/GUIDE_DEPLOIEMENT.md` si l'installation ou l'administration
   change, `docs/MODE_EMPLOI.md` si un écran ou son usage change (rédigé pour un utilisateur non technicien).
4. Commit : le hook `.githooks/pre-commit` incrémente la version dans `pmutracker/__init__.py` (affichée dans Santé, et en bas du menu sur ordinateur).
   Activer une fois par copie du dépôt : `git config core.hooksPath .githooks`.
   Pour une version mineure ou majeure, modifier `__version__` à la main : le hook la respecte.

## Commandes utiles

```bash
python -m pmutracker.backfill --days 365     # historique brut
python -m pmutracker.ingest                  # chargement en base
python -m pmutracker.model                   # entraînement + validation
uvicorn web.server:app --port 8502           # site
python -m pmutracker.collector               # collecteur
python -m pytest -q                          # tests
```
