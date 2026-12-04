# Consignes pour les agents (IA ou humains) qui modifient PMU Tracker v2

- **Pas de fuite temporelle** : toute variable d'un modèle doit être calculable AVANT le départ.
  Champs interdits comme entrées : `ordreArrivee`, `tempsObtenu`, `reductionKilometrique`, `incident` du jour,
  rapports, cote finale d'une course passée utilisée comme cote « avant départ ». `FeatureBuilder.flush_before(jour)`
  n'intègre que les jours strictement antérieurs : ne pas contourner. Test : `tests/test_features.py`.
- **Pronostics figés** : table `predictions` en `INSERT OR IGNORE`, jamais après `depart_ts`. Ne jamais réécrire.
- **Adoption du modèle** : seulement si l'IC 95 % du gain de log-vraisemblance vs marché, sur les 30 % de courses les
  plus récentes, est > 0. Sinon statut `non_adopte` et l'appli affiche les probabilités du marché. Ne pas assouplir.
- **API PMU** : `turfinfo.api.pmu.fr/rest/client/60/...`, non officielle. Passer par `pmutracker/api.py`
  (limiteur de débit, réessais). `dividendePourUnEuro` est en centimes. `nombrePlaces` ≠ podium.
- **Archive brute** (`data/raw/AAAAMMJJ/*.json.gz`) = source de vérité : la base se reconstruit avec `python -m pmutracker.ingest`.
- Avant tout commit : `python -m pytest -q`.
- Le collecteur ne doit jamais s'arrêter sur une erreur : journaliser dans `sante` et continuer.
- **Version** : incrémentée automatiquement à chaque commit (hook `.githooks/pre-commit`, dernier chiffre).
  Activer une fois par copie du dépôt : `git config core.hooksPath .githooks`. Version affichée dans l'onglet Santé.
