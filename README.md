# PMU Tracker v2

![PMU Tracker — le choix des chevaux, au pouce](docs/captures/banniere.png)

Application personnelle de suivi des courses PMU, **pensée pour le téléphone** (installable sur iPhone et Android),
qui tourne seule sur un serveur Docker.

> ⚠️ Outil d'aide au **choix des chevaux**. **Aucune méthode ne garantit un gain** : sur des milliers de courses,
> parier le favori du PMU perd environ 10 % des mises en simple gagnant, et deux études sur l'année d'historique
> n'ont trouvé aucun type de course ni aucun signal rentable de façon prouvée ([détails](RAPPORT_V2.md#7-études-sur-lhistorique-décembre-2026)).
> L'appli vous dit honnêtement, chiffres à l'appui, si elle fait mieux ou non que le favori, et quels paris perdent
> le moins. Jouez avec modération.

## En images

<table>
<tr>
<td align="center" width="33%"><img src="docs/captures/01_programme.png" width="250" alt="Programme du jour"><br><b>Programme du jour</b><br><sub>Quinté+ en tête, pastilles de potentiel</sub></td>
<td align="center" width="33%"><img src="docs/captures/02_course.png" width="250" alt="Page d'une course"><br><b>Une course</b><br><sub>Les 4 premiers selon les favoris, l'appli et l'historique</sub></td>
<td align="center" width="33%"><img src="docs/captures/03_chevaux.png" width="250" alt="Chevaux d'une course"><br><b>Les chevaux</b><br><sub>Chances gagnant / placé, rôles, repères, note historique</sub></td>
</tr>
<tr>
<td align="center"><img src="docs/captures/04_selections.png" width="250" alt="Sélections par pari"><br><b>Sélections par pari</b><br><sub>Quinté+, tiercé, quarté+… chance d'obtenir un rapport</sub></td>
<td align="center"><img src="docs/captures/05_ticket.png" width="250" alt="Ticket"><br><b>Mon ticket</b><br><sub>Numéros en grand pour le comptoir</sub></td>
<td align="center"><img src="docs/captures/06_bilan.png" width="250" alt="Bilan"><br><b>Bilan</b><br><sub>L'appli contre le favori, en %</sub></td>
</tr>
<tr>
<td align="center"><img src="docs/captures/07_bilan_paris.png" width="250" alt="Bilan des sélections par pari"><br><b>Bilan par pari</b><br><sub>% touché et rendement, face aux favoris</sub></td>
<td align="center"><img src="docs/captures/08_sante.png" width="250" alt="Santé"><br><b>Santé</b><br><sub>Le calcul des chances, discipline par discipline</sub></td>
<td align="center"><img src="docs/captures/09_sauvegarde.png" width="250" alt="Sauvegarde Nextcloud"><br><b>Sauvegarde</b><br><sub>Nextcloud aux jours et à l'heure choisis</sub></td>
</tr>
</table>

<sub>Captures faites sur l'appli réelle (courses du 05/12/2026), format téléphone. Adresse et utilisateur Nextcloud : exemples.</sub>

## Ce que fait l'appli

| Écran | Contenu |
|---|---|
| **Courses** | Programme du jour avec Quinté+ mis en avant et pastilles de potentiel 🟢/🟠/🔴 (taille de la course), puis pour chaque course : degré de confiance 🟢/🟡/🔴, **les 4 premiers selon ⭐ les favoris, 🎯 l'appli et 📚 l'historique** (chevaux absents des favoris entourés d'or), **💡 conseil** (paris qui perdent le moins sur ce type de course), **🎯 pari qui perd le moins** (simple placé sur le favori, avec ses chiffres sur l'historique), cotes en direct, chances gagnant / placé, **note historique** (sans la cote, chronos compris au trot), rôles des chevaux, étiquettes **Surcoté** (et **Sous-coté**, seulement si prouvé), évolution de la cote, **repères sur les outsiders** (🔎 cote en forte baisse, déferré pour l'occasion, entraîneur en forme, parmi les plus rapides du lot, bien placé à l'autostart, déferré pour le jour J ; ⚠️ corde 2-3 surjouée, 2ᵉ ligne à l'autostart, regarni ; ⚠️ souvent surjoué, tocard), fiche détaillée ; boutons **Sélections par pari**, **Favoris & mouvements du marché**, **Ce que dit l'historique**. Sans cotes publiées (courses à venir) : bandeau « ⏳ Cotes pas encore publiées », chevaux classés par l'historique, pas de sélection inventée. Actualisation automatique chaque minute, sans perdre sa place. |
| **Ticket** | Composez votre pari avec le pouce (+ sur chaque cheval). Seuls les paris **réellement proposés sur la course** sont listés (simple, couplé, couplé ordre, 2 sur 4, trio, trio ordre, tiercé, quarté+, quinté+, multi, mini multi, super 4). L'appli affiche la **chance d'obtenir un rapport** (détail ordre / désordre / bonus), le nombre de combinaisons, puis les numéros en très gros pour le comptoir. |
| **Bilan** | Le carnet de notes de l'appli, en pourcentages : « si je suivais son n°1, gagnerais-je plus souvent qu'en jouant le favori ? ». **📅 Vrais pronostics** enregistrés 3 min avant chaque départ depuis l'installation, sans pouvoir être modifiés (⏳ tant qu'il y a moins de 300 courses), puis **📚 examen sur l'historique** (des milliers de courses jamais vues, par discipline, verdict 🟢/🟡/🔴 ; un peu flatteur, car il utilise les cotes finales). **🔢 Les 4 premiers du classement** : pour le n°1, n°2, n°3 et n°4 de l'appli, % gagnant et % dans les 3 premiers, à côté du 1er…4ᵉ favori et du classement 📚 Historique (sans la cote). Puis les **sélections par pari** (Quinté+, Tiercé, Couplé…) : % touché, rendement, comparaison avec les mêmes paris sur les favoris, courbe, degré de confiance. |
| **Sauvegarde** | État des copies (serveur, dossier externe, Nextcloud) en un coup d'œil. **⬇️ Télécharger une sauvegarde** (copie à jour sur le PC ou le téléphone), **♻️ Restaurer une sauvegarde** (fichier, copie de la nuit ou Nextcloud, vérifiée, avec copie de sécurité), réglage facultatif de la **sauvegarde automatique sur Nextcloud** (jours et heure au choix, aide intégrée, compatible double authentification). |
| **Santé** | Le collecteur tourne-t-il ? Combien de courses en base, avancement du téléchargement initial ? **Le calcul des chances** par discipline (« ✅ l'appli calcule ses propres chances » ou « 📊 chances tirées des cotes »), avec le % de victoires de son n°1 contre le favori ; au trot, résultat du test hebdomadaire des chronos (⏱️), de la place à l'autostart (🏁) et de la ferrure (🔧) : pris en compte ou pas encore ; dans chaque discipline, test de « femelle face aux mâles » (♀️) pour la note 📚 Historique. Journal des erreurs. |

Sur **téléphone**, tout se fait au pouce (onglets en bas). Sur **ordinateur** (écran large et souris), la même adresse passe en mise en page de bureau : menu à gauche, contenu en colonnes, **Courses en deux volets** (liste à gauche, course choisie à droite).

📖 **[Mode d'emploi complet](docs/MODE_EMPLOI.md)** : chaque écran expliqué, pastilles, rôles, sélections, bilan,
sauvegarde Nextcloud pas à pas.

## Comment sont calculées les probabilités

1. **Point de départ : le marché.** La probabilité implicite d'une cote est `(1/cote) / Σ(1/cotes)`.
2. **Historique local** (12 mois, mis à jour chaque nuit) : forme récente du cheval, régularité, incidents,
   jockey/driver et entraîneur sur 90 jours, aptitude distance/hippodrome/discipline, gains, etc.
   Seules les courses **antérieures au jour de la course** sont utilisées (aucune triche avec le futur).
3. **Un modèle par famille** corrige la probabilité du marché. Les familles : **trot** = trot attelé + trot monté (un seul calcul : le monté seul a trop peu de courses, et ce sont souvent les mêmes chevaux) ; **plat** ; **obstacle** = haies + steeple-chase + cross.
   Chaque course garde sa vraie discipline à l'écran (« Trot attelé », « Haies »…).
   Il n'est **adopté** que s'il prédit mieux que les cotes seules **sur des courses qu'il n'a jamais vues**
   (30 % des courses les plus récentes, test statistique à 95 %). Sinon l'appli l'indique et affiche les probabilités du marché.
4. **Sous-coté** : probabilité × cote ≥ 1,15 (et probabilité ≥ 5 %) ; **Surcoté** : l'inverse marqué.
   Ces étiquettes n'apparaissent que si le modèle est adopté (sinon la probabilité affichée *est* la cote). « Sous-coté »
   reste en plus masqué tant que ces chevaux n'ont pas un rendement sûrement positif sur des courses jamais vues.
5. **Placé et combinaisons** : méthode « Harville escompté » (2e place tirée avec des poids p^λ2, 3e avec p^λ3…),
   λ calibrés sur nos arrivées réelles par discipline. Sert aux chances « Placé » et aux chances de chaque ticket.
   Les chances « Placé » sont ensuite corrigées d'après les arrivées réelles, si le gain est prouvé (trot et plat).
6. Réentraînement automatique chaque lundi à 04:30.

**La liste complète des paramètres** (ce que chacun mesure, s'il sert aux chances, à la note 📚 Historique ou aux
deux, ceux testés chaque lundi et ceux écartés) et **la mise à jour des drivers, jockeys, entraîneurs et écuries** sont
dans le [mode d'emploi, section 9](docs/MODE_EMPLOI.md#9-sur-quoi-lappli-se-base--tous-les-paramètres). Règle : un
paramètre n'est utilisé que s'il apporte une plus-value prouvée sur des courses jamais vues.

## Installation (serveur Docker)

```bash
git clone https://github.com/yanfrance-droid/pmu-tracker-v2.git
cd pmu-tracker-v2
./install.sh            # options : --port 8502  --seed /chemin/vers/data
```

Puis ouvrez `http://IP-DU-SERVEUR:8502`. Au premier démarrage sur une base vide, le collecteur télécharge
12 mois d'historique en arrière-plan (≈ 3 h, avancement dans l'onglet Santé) ; l'appli est utilisable pendant ce temps.
L'historique n'est jamais effacé ensuite (≈ 350 Mo de plus par an).

Mise à jour : `./update.sh` (récupère la dernière version, reconstruit l'image, redémarre, puis **nettoie** :
images orphelines et cache de construction supprimés, aucune ancienne image gardée ; vos données sont conservées).
Sauvegarde à la demande : `./backup.sh`. Nettoyage seul : `./nettoyage.sh`.

Mode d'emploi de l'appli : [docs/MODE_EMPLOI.md](docs/MODE_EMPLOI.md).
Guide complet (Proxmox, Portainer, accès depuis le téléphone, HTTPS, sauvegardes, sécurité) : [docs/GUIDE_DEPLOIEMENT.md](docs/GUIDE_DEPLOIEMENT.md).
Résultats mesurés sur 12 mois et études (niches, signaux sur les outsiders) : [RAPPORT_V2.md](RAPPORT_V2.md). Toutes les études (jeux combinés, fiabilité des calculs, niches…) sont résumées dans la [base de connaissances](docs/BASE_DE_CONNAISSANCES.md).
Base de connaissances (règles des paris, données PMU, méthodes) : [docs/BASE_DE_CONNAISSANCES.md](docs/BASE_DE_CONNAISSANCES.md).
Historique des versions : [CHANGELOG.md](CHANGELOG.md). Consignes de contribution : [AGENTS.md](AGENTS.md).

## Fonctionnement autonome

Deux conteneurs, redémarrage automatique (`restart: unless-stopped`) :

- **web** : le site + l'API (FastAPI) ;
- **collector** : toutes les minutes — programme (toutes les 10 min), photos des cotes à 30, 10 et 3 min du départ,
  pronostic et sélections figés à 3 min, arrivées et rapports officiels ; chaque nuit à 03:00 — sauvegardes
  (toutes compressées, ≈ 55 Mo par année d'historique ; volume : 7 copies ; dossier externe / NAS : 7 ; Nextcloud si activé, aux jours et à l'heure choisis) et rattrapage des 7 derniers jours ;
  chaque lundi — réentraînement validé puis suivi des sélections reconstitué.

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
PYTHONPATH=. python outils/etude_niches.py niches.json               # études (lecture seule)
PYTHONPATH=. python outils/etude_signaux_outsiders.py signaux.json
PYTHONPATH=. python outils/etude_vitesse.py                       # aussi : etude_delaisses, etude_debusquer_outsiders,
                                                                  # etude_place_favori, etude_joueur_occasionnel,
                                                                  # etude_vitesse_modele, etude_drivers_ecuries, etude_corde,
                                                                  # etude_deferrage
git config core.hooksPath .githooks          # une fois : version incrémentée à chaque commit
```

Source des données : API publique non officielle `turfinfo.api.pmu.fr` (celle du site PMU). Elle peut changer
sans préavis : l'onglet Santé et les tests le signaleront.
