# Base de connaissances — PMU Tracker v2

Référence métier et technique de l'appli. À tenir à jour à chaque changement de règle, de donnée ou de méthode
(voir `AGENTS.md`). Légende : **[OBS]** observé dans les données PMU, **[MÉTIER]** connaissance hippique générale
(à confirmer sur les règlements officiels PMU / LeTrot / France Galop), **[APPLI]** choix fait dans l'appli.

---

## 1. Disciplines

| Code API (`discipline`) | Groupe modèle | Particularités utiles |
|---|---|---|
| `ATTELE` | TROT | Départ **autostart** (place derrière la voiture = `placeCorde`) ou **volte** (échelons de 25 m : `handicapDistance` = recul). Disqualification aux allures (« D ») fréquente. Ferrure déclarée. [MÉTIER] |
| `MONTE` | TROT | Comme l'attelé, avec un cavalier ; poids du cavalier (`poidsConditionMonte`). [MÉTIER] |
| `PLAT` | PLAT | Stalle (`placeCorde`), poids porté (`handicapPoids`, en hectogrammes), handicaps (`handicapValeur`), terrain très influent. [MÉTIER] |
| `HAIE`, `STEEPLECHASE`, `CROSS` | OBSTACLE | Poids élevés, chutes (T), arrêts (A) ; la stalle compte peu. [MÉTIER] |

Type de départ : lu dans le texte des conditions (`AUTOSTART` / `VOLTE`). [APPLI]

## 2. Musique

- Écrite **de la plus récente à la plus ancienne**, **sans dates**. [OBS]
- Place : chiffre 1–9 ; `0` = au-delà de la 9ᵉ (l'appli la compte 10ᵉ) ; `D` disqualifié, `A` arrêté, `T` tombé, `R` rétrogradé. [OBS/MÉTIER]
- Discipline : `a` attelé, `m` monté, `p` plat, `h` haies, `s` steeple, `c` cross. [OBS]
- `(25)` = changement d'année : ce qui suit date de 2025. [OBS]
- Dans l'appli : 6 dernières performances, poids décroissant (×0,75 par course plus ancienne, ÷2 par année
  précédente) → `mus_forme`, `mus_victoire`, `mus_incidents`. [APPLI]

## 3. Ferrure (`deferre`) [OBS]

| Code appli | Valeur API | Sens |
|---|---|---|
| `D4` | `DEFERRE_ANTERIEURS_POSTERIEURS` | déferré des 4 pieds |
| `DA` / `DP` | `DEFERRE_ANTERIEURS` / `DEFERRE_POSTERIEURS` | déferré des antérieurs / postérieurs |
| `PA-DP`, `DA-PP` | protégé d'un côté, déferré de l'autre | déferrage partiel |
| `P4`, `PA`, `PP` | protégé(s) | plaques de protection |
| `R4` | `REFERRE_ANTERIEURS_POSTERIEURS` | referré |

Variables : `d4`, `d_partiel` (DA, DP, PA-DP, DA-PP), `premier_d4` (D4 aujourd'hui, jamais D4 dans ses courses
connues de la même discipline, au moins une course connue). [APPLI]

## 4. Source des données : API PMU (non officielle)

Base : `https://turfinfo.api.pmu.fr/rest/client/60/programme/{JJMMAAAA}`

| Ressource | Chemin | Contenu |
|---|---|---|
| Programme | `/programme/{date}` | réunions, courses, `arriveeDefinitive`, `ordreArrivee`, `paris` proposés, `rapportsDefinitifsDisponibles` |
| Partants | `/R{r}/C{c}/participants` | chevaux, jockey/driver, entraîneur, musique, ferrure, carrière, cotes tabac |
| Cotes en ligne | `/R{r}/C{c}/rapports/E_SIMPLE_GAGNANT` | `rapportDirect` (cote du moment), `rapportReference` (cote de référence, relevée environ 30 min avant le départ en médiane [OBS], pas le matin) |
| Rapports officiels | `/R{r}/C{c}/rapports-definitifs` | dividendes par pari ; `dividendePourUnEuro` **en centimes** |

Faits établis [OBS] :
- `idCheval` = identifiant stable du cheval.
- `nombrePlaces` **≠ podium** (inclut d'autres places) → utiliser `nombrePlacesSecond` + `nombrePlacesTroisieme`.
- `gainsParticipant` en centimes.
- `dernierRapportDirect` d'une course passée = **cote finale**, horodatée après le départ (99,8 % des cas).
- HTTP 204/400/404 = « pas disponible » (ex. pas de rapports pour certaines courses étrangères).
- L'API peut changer sans préavis : l'onglet Santé et les tests le signalent.

Débit : 6 requêtes/s maximum (`PMU_RATE_PER_SECOND`), réessais avec attente. [APPLI]

## 5. Règle d'or : pas de fuite d'information

Une variable n'entre dans le modèle que si elle est **connue avant le départ**. [APPLI]
- **Interdits** comme entrées : `ordreArrivee`, `tempsObtenu`, `reductionKilometrique`, `incident` du jour, rapports,
  et la cote finale d'une course **passée** utilisée comme « cote avant départ » d'une autre.
- Les statistiques historiques n'utilisent que les **jours strictement antérieurs** (`FeatureBuilder.flush_before`).
- Les pronostics du Bilan sont **figés 3 min avant le départ** et jamais réécrits.

## 6. Variables du modèle (31 de base + variantes)

Liste en français simple, avec l'usage de chaque variable : `docs/MODE_EMPLOI.md`, section 9 (à tenir à jour à chaque
ajout ou retrait de variable).

| Famille | Variables |
|---|---|
| Marché | `log_p_marche` (log de la probabilité implicite) ; `mouvement_cote` = log(cote de référence / cote actuelle), borné ±2 (cheval « joué » si > 0) |
| Historique local du cheval | `h_nb`, `h_sans_histo`, `h_victoire`, `h_top3`, `h_forme` (5 dernières, ×0,7), `h_jours_repos`, `h_distance` (±12 %), `h_hippodrome`, `h_incidents` |
| Musique | `mus_forme`, `mus_victoire`, `mus_incidents`, `mus_vide` |
| Carrière | `car_victoire`, `car_podium`, `gains_course` (gains par course, écart à la moyenne du lot) |
| Hommes | `j_victoire_90j` (jockey/driver), `e_victoire_90j` (entraîneur), `jh_deja` (le jockey connaît le cheval) |
| Course | `age`, `poids` (écart à la moyenne), `recul` (en échelons de 25 m), `corde` (plat), `avis_pos`, `avis_neg`, `oeilleres` |
| Ferrure | `d4`, `d_partiel`, `premier_d4` |

Variables hors `FEATURES` (colonnes supplémentaires de `COLONNES`, utilisées selon le calcul) :

| Famille | Variables | Calcul des chances | Note historique |
|---|---|---|---|
| Vitesse (trot) | `v_rang`, `v_ecart`, `v_sans` | variante « vitesse » du lundi (écartée au 05/12) | toujours (`FEATURES_HISTORIQUE`) |
| Autostart (trot) | `ca_2_3`, `ca_4_6`, `ca_9`, `ca_2e_ligne` | variante « corde » (retenue au 05/12) | toujours |
| Ferrure (trot) | `regarni`, `def_jour_j` | variante « ferrure » (écartée au 05/12) | jamais (aucun apport) |
| Sexe | `fem_males` | jamais (aucun apport) | variante « sexe » du lundi, chaque discipline (retenue en plat au 05/12) |

Mise à jour des hommes : clé = `parsing.normalise_nom` (accents, points, casse et suffixe entre parenthèses retirés),
aucune liste figée ; `State.jockeys` / `State.entraineurs` = (jour, gagne) par course, fenêtre glissante de 90 jours
(`_rate_90j`), lissage `shrink(·, ·, 0,1, 20)` ; résultats intégrés en fin de journée (`flush_before`) ; état
reconstruit par `service.state_for` quand la signature de l'historique change (rattrapage nocturne 03:00 sur 7 jours).
`ecurie` (lettre de couplage) et `proprietaire` : stockés, hors calcul.

Les taux sont **lissés** (rétrécissement bayésien vers une moyenne a priori) pour ne pas sur-réagir à 1 course sur 1.

## 7. Probabilités

**Implicite (marché)** : `p_i = (1/cote_i) / Σ_j (1/cote_j)`. La somme brute des 1/cote (> 1) mesure le prélèvement.

**Modèle** : logit conditionnel (softmax par course), un modèle par groupe (TROT, PLAT, OBSTACLE), régularisation L2,
variables standardisées.
- Validation chronologique : 70 % des courses les plus anciennes pour apprendre, **30 % les plus récentes** pour tester.
- **Adopté** seulement si l'intervalle de confiance à 95 % (bootstrap) du gain de log-vraisemblance face au marché
  seul est **entièrement positif**. Sinon « non adopté » : l'appli affiche la probabilité du marché.
- Réentraînement chaque lundi 04:30 et après tout rattrapage d'historique.
- **Variantes testées à chaque réentraînement** (`model.VARIANTES`, 2.0.26) : au trot, la version « + vitesse »
  (`v_rang`, `v_ecart`, `v_sans`) est apprise sur les mêmes courses ; retenue seulement si elle bat le marché (IC > 0)
  ET la version de base (IC 95 % de l'écart de log-vraisemblance > 0, mêmes courses de test). Résultat dans
  `groupes.TROT.variante` (`retenue`, `apport`, `ic95`) ; les variables utilisées sont dans `features` (par discipline,
  aussi dans `modeles` et `validation`). Au 05/12/2026 : écartée.
  Depuis la 2.0.27, `VARIANTES["TROT"]` est une suite testée dans l'ordre (vitesse, puis corde, puis ferrure depuis
  la 2.0.28) ; chaque variante est
  comparée au calcul retenu jusque-là, résultat dans `groupes.TROT.variantes`. Au 05/12/2026 : vitesse écartée, corde
  **retenue** (+0,0024, IC [+0,0005 ; +0,0044]).

**Note historique** (`model.note_historique`, `predict_historique`) : même logit conditionnel, entraîné **sans la cote
ni son mouvement** (`FEATURES_HISTORIQUE` = les 31 variables moins `log_p_marche` et `mouvement_cote`, plus les 3
variables de vitesse du trot `v_rang`, `v_ecart`, `v_sans` depuis la 2.0.25 et de place à l'autostart `ca_2_3`,
`ca_4_6`, `ca_9`, `ca_2e_ligne` depuis la 2.0.27 ; elles ne sont pas dans `FEATURES`, donc
pas dans le calcul des chances, où elles n'apportent rien de sûr — `outils/etude_vitesse_modele.py`). Toujours
affichée (c'est un avis, pas un remplaçant du marché), avec sa fiabilité mesurée sur les 30 % de courses récentes jamais
vues : % de victoires et de top 3 de son n°1, comparés au favori, et résultats quand son n°1 n'est pas parmi les 3
favoris. Badge **« Délaissé par les parieurs »** : top 3 de l'historique mais au-delà du 5ᵉ rang du marché.
Elle ne change ni le classement, ni les rôles, ni les sélections (qui suivent le modèle adopté ou le marché).
Premier essai (3,5 mois) : son n°1 gagne 27 % en trot et 20 % en plat, contre 36 % et 32 % pour le favori.
**Variantes de la note historique** (`model.VARIANTES_HISTORIQUE`, 2.0.29) : à chaque réentraînement, chaque discipline
essaie `fem_males` (femelle face à des mâles ou hongres) ; retenue seulement si le gain de log-vraisemblance sur les
courses jamais vues est sûr (IC 95 % > 0). Résultat dans `historique.groupes.<g>.variantes`, variables utilisées dans
`historique.groupes.<g>.features` (`predict_historique` s'y fie, repli sur `historique.features`). Au 05/12/2026 :
retenue en plat (+0,0033, IC [+0,0002 ; +0,0062]), écartée au trot et en obstacle.

**Sans cote** (course à venir, cotes pas encore publiées) : `model.predict` renvoie `p_marche = p_modele = None`
(jamais de probabilités égales, qui donneraient un faux classement 1, 2, 3…) ; la vue course renvoie
`sans_cotes: true`, aucune sélection, et classe les chevaux par la note historique.

**Sous-coté / Surcoté** : espérance `p_modèle × cote ≥ 1,15` (et p ≥ 5 %) / `≤ 0,8`. N'existent que si le modèle
est adopté (avec les probabilités du marché, p × cote < 1 par construction). Depuis la 2.0.45, le badge **Sous-coté** n'est
affiché que s'il est prouvé (`model.sous_cotes` → `groupes.<g>.sous_cotes.prouve` : ≥ 300 chevaux avec rapport et IC 95 %
du rendement > 0 sur les courses jamais vues ; `service.sous_cote_prouve`). Au 27/12/2026, trot : 306 chevaux, 22,0 %
annoncés, 18,6 % réels, 15,9 % selon les cotes, rendement +22 % IC [−20 ; +71] → masqué. En direct (05→26/12) : 58
chevaux, 18,8 % annoncés, 10,3 % réels. `choix_value` reste figé dans `predictions` pour continuer la mesure.

**Arrivées (placé, combinaisons)** : « Harville escompté » (Lo & Bacon-Shone). La 2ᵉ place est tirée parmi les
restants avec des poids `p^λ2`, la 3ᵉ avec `p^λ3`, etc. (λ < 1 corrige le biais de Harville qui surestime les favoris
pour les places). λ2, λ3, λ4 calibrés par maximum de vraisemblance sur nos arrivées officielles, par groupe
(défaut 1 ; 0,81 ; 0,65 ; 0,6). Les chances de ticket sont estimées par 20 000 arrivées simulées (graine fixe), sauf le
simple placé : formule exacte (`arrivees.places_exactes`) puis correction, le même chiffre que sur la fiche.

**Correction des chances de placé** (`arrivees.calibrer_places`, 2.0.45) : λ seul laisse les favoris trop hauts (au trot,
80 % et plus : 86 % annoncés, 77 % réels). `logit(corrigé) = a + b·logit(x) + c·logit(x)²`, toujours croissante (l'ordre des
chevaux ne change pas), apprise par discipline sur les 70 % de courses anciennes à partir des chances **affichées** (modèle
adopté, sinon cotes), jugée sur les 30 % récentes : retenue seulement si l'IC 95 % du gain est > 0, puis réapprise sur
tout. Résultat dans `places.<g>` (`retenue`, `apport`, `ic95`, `coef`, `coef_validation` pour le suivi reconstitué, tranches
`avant` / `apres`). Au 27/12/2026 : trot +0,0020 IC [+0,0012 ; +0,0029] et plat +0,0007 IC [+0,0004 ; +0,0010] retenues,
obstacle écartée. En direct (05→26/12, avec la bonne règle de places) : trot +0,0038 IC [+0,0017 ; +0,0060], plat
+0,0045 IC [+0,0029 ; +0,0063] ; il reste un léger optimisme en plat au-delà de 65 % (cotes à 3 min, moins sûres que les
finales). Un modèle sans `places` est recalculé une fois au démarrage (`collector.modele_incomplet`). Les
chances des paris combinés ne sont pas corrigées.

## 8. Paris PMU [MÉTIER]

| Pari | Chevaux | Gagnant si… |
|---|---|---|
| Simple gagnant | 1 | 1ᵉʳ |
| Simple placé | 1 | dans les 3 premiers (8 chevaux **déclarés** et plus) ; les 2 premiers (4 à 7 déclarés). Les non-partants comptent [OBS : 15 879 courses sur 15 929, contre 15 548 en comptant les partants réels] |
| Couplé gagnant | 2+ | les 2 premiers, dans n'importe quel ordre |
| Couplé ordre | 2+ | les 2 premiers dans l'ordre |
| Couplé placé | 2+ | 2 chevaux parmi les 3 premiers |
| 2 sur 4 | 2+ | 2 chevaux parmi les 4 premiers |
| Trio / Trio ordre | 3+ | les 3 premiers (désordre / ordre) |
| Tiercé | 3+ | les 3 premiers : ordre ou désordre |
| Quarté+ | 4+ | les 4 premiers (ordre, désordre) ; **bonus** : les 3 premiers parmi vos 4 |
| Quinté+ | 5+ | les 5 premiers (ordre, désordre) ; **bonus 4 sur 5** : 4 chevaux parmi les 5 premiers (libellé PMU « Bonus 4sur5 ») ; **bonus 3** : les 3 premiers |
| Multi | 4 à 7 | les 4 premiers parmi les chevaux joués |
| Mini Multi | 4 à 6 | idem, sur les courses où il est proposé |
| Super 4 | 4+ | les 4 premiers dans l'ordre |

- Tiercé, Quarté+, Quinté+ : uniquement sur la **course Quinté du jour** [OBS] → l'appli ne propose que les paris
  listés par le PMU pour la course (`paris`, préfixe `E_` = en ligne, suffixe `_INTERNATIONAL` ignorés). [APPLI]
- Combinaisons d'un « combiné » : C(n, k) pour les paris sans ordre ; n!/(n−k)! pour couplé ordre / trio ordre /
  super 4 avec plus de chevaux que nécessaire ; 1 si le nombre exact est joué. [APPLI]
- Pari mutuel : les cotes bougent jusqu'au départ et le prélèvement rend le rendement moyen négatif. Un pronostic
  n'est rentable que s'il repère des chevaux **sous-estimés** par le marché, pas seulement des chevaux qui gagnent.

## 9. Pastille de potentiel d'une course (reprise de l'appli d'origine) [APPLI]

Indicateur **informatif** (enjeux, lisibilité), pas une probabilité. Score sur 100 :

| Critère | Points |
|---|---|
| Événement | Quinté+ 25 ; sinon Pick 5 15 |
| Partants | ≥ 14 : 25 ; ≥ 12 : 20 ; ≥ 10 : 15 ; ≥ 8 : 8 ; sinon 0 |
| Allocation | ≥ 50 000 € : 20 ; ≥ 28 000 € : 14 ; ≥ 18 000 € : 8 ; sinon 2 |
| Nombre de paris proposés | ≥ 16 : 15 ; ≥ 13 : 10 ; sinon 3 |
| Discipline | attelé / plat 15 ; monté 10 ; obstacle 6 ; autre 8 |

🟢 Haut potentiel ≥ 65 · 🟠 Potentiel intermédiaire ≥ 40 · 🔴 Faible potentiel < 40.

**Quinté+ du jour** : course dont les paris contiennent `QUINTE_PLUS` / `E_QUINTE_PLUS`, ou signalée `evenement`.
**Heure de départ** : `heureDepart` (ms) affichée en heure française ; le `timezoneOffset` de l'API vaut toujours
l'heure de Paris, y compris pour les réunions étrangères [OBS].

## 10. Rôles, degré de confiance et sélections (reprise de l'appli d'origine) [APPLI]

Rôles (p = probabilité de victoire affichée) :

| Rôle | Règle v2 |
|---|---|
| 🛡️ Base solide | p ≥ 23 % |
| ⚡ Challenger | p ≥ 12 % |
| 💣 Outsider spéculatif | p ≥ 5 %, cote ≥ 8,5 et (cote en baisse ≥ 10 %, avis positif ou chance placé ≥ 25 %) |
| 📋 Chance régulière | p ≥ 5 % sinon |
| 🎲 Coup de poker | p < 5 %, cote ≥ 18 et (D4 ou avis positif) |
| 📉 Second choix | le reste |

Degré de confiance (règle de l'origine) : ≥ 2 bases et favori ≤ 3,8 → 🟢 Élevé ; ≥ 1 base ou ≥ 3 challengers →
🟡 Moyen ; sinon 🔴 Spéculatif. Seuils 23 % / 12 % choisis pour retrouver la répartition de l'origine
(2 514 courses : 22 / 73 / 5 %, contre 24 / 71 / 5 % pour l'ancienne appli).

Sélections (classement par probabilité, tailles de l'origine) : Quinté+ 8 (champ réduit : 2 bases + 5 associés,
C(5,3) = 10 combinaisons), Tiercé 5, Quarté+ 6, Trio 4, 2 sur 4 3, couplé sécurité (2 premiers), couplé spéculatif
(1er + 1er outsider à cote ≥ 7,5), simple base, simple placé outsider, Multi en 4 à 7, Super 4.

**Favoris & mouvements du marché** : Top 3 = cotes du moment les plus basses ; chevaux soutenus = les 3 plus fortes
baisses absolues (cote du moment − cote de référence du PMU < 0), comme l'origine.

## 10 bis. Suivi de fiabilité des sélections (`pmutracker/suivi.py`)

- **En direct** : à 3 min du départ, `service.freeze_prediction` appelle `suivi.figer` → table `selections_figees`
  (source `direct`, `INSERT OR IGNORE`, jamais réécrite) : sélections `{titre, type, nums}`, favoris par cote, voyant.
- **Reconstitué** : `suivi.reconstituer()` après chaque entraînement, sur la période de test (début = plus ancien
  `validation.debut_test` du modèle) : `FeatureBuilder` (jours antérieurs seulement), coefficients `validation`
  (appris sans ces courses) si la discipline est adoptée, sinon marché ; cotes de départ (`cote_finale`), placé par
  formule exacte et `coef_validation`. Ne remplace jamais une sélection directe.
- **Gains** (`suivi.evaluer`) : sélection jouée en combiné, **1 € par combinaison**. Combinaisons : C(n,k) ; paris
  dans l'ordre (couplé ordre, trio ordre, Super 4) joués avec n = k chevaux → 1 combinaison ; Multi / Mini Multi en n
  → 1 ticket payé au rapport « en n ». Une combinaison reçoit le meilleur rapport dont les chevaux sont tous dedans
  (bonus compris) ; un rapport « Ordre » exige notre ordre (classement de l'appli). Lignes « NP » ignorées. Convention :
  le rendement par euro ne dépend pas de la mise de base.
- **Rapports** : `rapports_detail` (clé course, pari, rang, combinaison) garde ordre, désordre, bonus, Multi en 4…7.
  `rapports` (une ligne par combinaison) ne sert qu'au simple gagnant / placé.
- Référence : mêmes paris sur les n premiers favoris PMU. Si le modèle n'est pas adopté, l'appli classe par les cotes :
  ses sélections sont alors proches de celles des favoris, c'est normal.

## 11. Repères chiffrés (audit, 2 301 courses, août–déc. 2026)

| Méthode | Gagnant | Placé | Rendement simple gagnant |
|---|---|---|---|
| Ancienne appli (n°1) | 26,6 % | 53,8 % | −6,8 % |
| Favori PMU | 34,0 % | 61,7 % | −9,0 % |

Les résultats de la v2 sur 12 mois sont dans le rapport final et, au fil de l'eau, dans l'onglet **Bilan**.

## 11 bis. Sauvegardes (`collector.backup`, `pmutracker/nextcloud.py`)

- Nuit (03:00) : `db.sauvegarde_gz` (API `backup` SQLite → gzip niveau 6 → relecture complète, contrôle CRC → renommage
  atomique) → volume `data/backups/pmu_*.db.gz` (7) ; même fichier + modèle → `PMU_SAUVEGARDE_EXTERNE` (`PMU_SAUVEGARDE_JOURS`, 7 par défaut
  depuis 2.0.35, transmis aussi au conteneur web pour l'affichage x/N).
- « Sauvegarder maintenant » (2.0.35) : `collector.envoi_nextcloud_maintenant()` = copie temporaire comme l'envoi
  programmé ; n'appelle plus `backup()` (qui prenait une des 7 places de la nuit et une copie du dossier externe).
- `restauration.resume()` → `nextcloud.garder` et `nextcloud.prochain` (`nextcloud.prochain_envoi`, d'après la meta
  « nextcloud » du dernier envoi programmé) pour la case Nextcloud de l'onglet.
- Nextcloud (2.0.33) : **jours et heure au choix** (`reglages.json` → `nextcloud.jours` 0 = lundi … 6 = dimanche,
  `heure` « HH:MM », défaut tous les jours 03:00 ; `verifie_jours` / `verifie_heure` → 400 lisible). La boucle du
  collecteur (chaque minute) appelle `nextcloud.a_envoyer(maintenant, meta « nextcloud »)` : activé, jour coché, heure
  atteinte, pas déjà fait ce jour → `collector.envoi_nextcloud_programme()` : copie fraîche via `copie_a_telecharger`
  (dossier temporaire, n'use pas les 7 copies de la nuit), `sauvegarde_quotidienne` puis effacement ; meta « nextcloud »
  = date du jour (serveur éteint à l'heure prévue → envoi à son retour, même jour). N copies gardées, 1 à 365 ;
  `envoyer` ne recompresse pas un gzip. `nightly()` n'envoie plus rien sur Nextcloud. Chaque copie = base
  **complète** (≈ 55 Mo gz par année, contre ≈ 166 Mo non compressée). Toutes les copies sont compressées depuis la
  2.0.15 ; `compresser_anciennes_copies` convertit les `.db` laissées par les versions précédentes (au démarrage du
  collecteur et chaque nuit), l'original n'étant effacé qu'après contrôle.
- Nextcloud = WebDAV `{adresse}/remote.php/dav/files/{identifiant}/{dossier}` : `MKCOL`, `PUT`, `PROPFIND`, `DELETE`,
  authentification Basic avec un **mot de passe d'application** (seul moyen avec la 2FA ; l'identifiant est le nom
  d'utilisateur Nextcloud, pas forcément l'e-mail). `normalise_adresse` retire `/index.php…`, `/apps/…`, `/login`,
  `/remote.php/…` et reprend l'identifiant d'une adresse WebDAV ; `dossier_de_adresse` tire le dossier d'un lien
  collé (`?dir=/A/B` de la barre d'adresse, ou chemin après l'identifiant WebDAV) ; `verifie_adresse` refuse à
  l'enregistrement une adresse sans hôte valide (espaces, `%`, nom de dossier mis à la place) → HTTP 400 lisible ;
  adresse locale sans schéma → `http://`. Les routes tester / maintenant ne renvoient jamais de 500. Codes : 401 identifiants, 403 anti-force brute ou
  droits, 404 adresse/identifiant, 405 sur `MKCOL` = dossier existant, 507 quota.
- À la demande (onglet Sauvegarde) : `GET /api/sauvegarde/telecharger` → `collector.copie_a_telecharger()` : copie SQLite
  cohérente + gzip dans `data/telechargement_XXXX/` (dossier unique, effacé après l'envoi par une `BackgroundTask` ;
  restes > 1 h purgés à l'appel suivant), une préparation à la fois (sinon 429). N'affecte pas les rotations nocturnes.
  Le service worker ne met jamais `/api/sauvegarde/` en cache (fichier de plusieurs dizaines de Mo).
- Résumé (onglet Sauvegarde) : `GET /api/sauvegarde/etat` → `restauration.resume()` (dernière copie, x/7 volume, x/N
  externe avec N = `PMU_SAUVEGARDE_JOURS`, 7 par défaut ; Nextcloud sans mot de passe, avec `garder` et `prochain` ;
  `a_jour` si copie < 26 h).
- Restauration (`pmutracker/restauration.py`, onglet Sauvegarde) : `preparer_fichier|serveur|nextcloud` décompresse dans
  `data/restauration/candidat.db` (gzip ou SQLite reconnus par leur contenu, 8 Go max) et vérifie : `quick_check`,
  tables requises, aucune vue/déclencheur/table inconnue (`trusted_schema=OFF`), ≥ 1 course terminée ; infos + jeton
  dans `candidat.json`. `appliquer(jeton)` : copie de sécurité d'abord, puis, sous `BEGIN IMMEDIATE` sur la base actuelle (le collecteur
  attend, `timeout` 30 s), `db.init` sur le candidat et reprise `INSERT OR IGNORE` de `predictions`,
  `selections_figees`, `cotes_snapshots` depuis la base actuelle (ATTACH) ; copie de sécurité
  `backups/avant_restauration_*.db.gz` (2 gardées) ; puis aussitôt `candidat.backup(base)` (API SQLite, verrouillée,
  sans arrêt ; les écritures en attente arrivent dans la base restaurée),
  meta `restauration=a_rattraper`. Un seul traitement à la fois (verrou). Copies proposées : identifiants `volume:nom` /
  `externe:nom` issus de la liste seulement (aucun chemin libre). Le conteneur web lit `sauvegardes/quotidiennes` en
  lecture seule (`PMU_SAUVEGARDE_LECTURE`). API : `GET /api/restauration`, `GET /api/restauration/nextcloud`,
  `POST …/preparer {source,id}`, `PUT …/fichier` (corps brut, en-tête `X-Nom-Fichier`), `POST …/appliquer {jeton}`,
  `POST …/abandonner`. Hors cache du service worker.
- Rattrapage (`collector`) : `verifier_restauration()` à chaque tour voit le drapeau et lance
  `lancer_amorcage_si_besoin("restauration")` → `amorcage(manquants, a_recharger, reentrainer=True)`. `jours_a_recharger`
  = jours dans l'archive brute mais absents de la base (rechargés sans téléchargement, aussi au démarrage : corrige
  une restauration manuelle d'une copie ancienne) ; réentraînement si restauration ou si des jours ont été ajoutés.
  Meta `amorcage_motif` (historique / restauration) pour le bandeau de Santé.
- Non sauvegardé hors du volume : l'archive brute `raw/` (reconstruction seulement).

## 12. Glossaire

- **Favori** : cheval à la cote la plus basse.
- **Cote de référence** : cote PMU relevée environ 30 min avant le départ ; **cote directe** : cote du moment.
- **Value / sous-coté** : cheval dont la chance estimée dépasse ce que la cote laisse penser.
- **Fuite (leakage)** : utiliser, même indirectement, une information connue seulement après le départ.
- **Log-vraisemblance** : mesure de la qualité de probabilités ; plus haute = meilleures probabilités.

## Interface : téléphone et ordinateur (`web/static/`)

Captures (README, mode d'emploi) : `docs/captures/`, refaites par `outils/captures_ecran/` (390 × 844 à ×3,
service worker bloqué, rien d'enregistré ; les champs Nextcloud de la capture sont des exemples remplis à l'écran).

- Une seule appli (HTML/CSS/JS sans framework). Bascule par `matchMedia("(min-width: 1024px) and (hover: hover) and
  (pointer: fine)")` (`BUREAU` dans `app.js`, même requête dans `style.css`) : un écran tactile reste en mise en page
  téléphone. Changement de taille de fenêtre → l'onglet est redessiné.
- Téléphone : 5 onglets en bas (Courses, Ticket, Bilan, Sauvegarde, Santé), boutons ≥ 44 px, écran unique, bouton retour
  (historique du navigateur) pour quitter une course.
- Ordinateur : la barre d'onglets devient un menu à gauche (marque + version) ; `main` jusqu'à 1 440 px ; `.grille`
  (cartes en colonnes, `.large` = pleine largeur) pour Santé, Sauvegarde, Bilan, Ticket et suivi ; Courses en deux
  volets : `zone("liste")` / `zone("detail")` dans `#split` (liste collante qui défile seule, course choisie surlignée
  `.choisie`), sans `pushState` ni bouton retour. Sur téléphone, `zone()` renvoie `#view`.
- Page d'une course : carte **« Les 4 premiers selon… »** (2.0.38, `troisClassements` dans `app.js`, sans appel
  serveur) : ⭐ cote croissante, 🎯 `proba` décroissante (modèle, sinon marché), 📚 `rang_historique` ; entouré d'or
  = absent des 4 favoris ; fond vert = dans les 3 premiers de l'arrivée ; un appui fait défiler jusqu'à `[data-h]`.
- Lisibilité (décisions de l'utilisateur) : pas de jargon à l'écran ; **pourcentages** (pas d'euros « pour 100 € » :
  jugés peu parlants, 2.0.21). Bilan dans cet ordre depuis la 2.0.44 : 📅 vrais pronostics, 📚 examen (avec l'avertissement
  `FLATTEUR` : cotes finales), 🔢 rangs, sélections par pari ; ces deux derniers s'ouvrent sur les vrais pronostics dès
  300 courses (`assezDeVrais`), sinon sur l'examen. 📚 **Examen sur l'historique** (test du modèle, `/api/modele` :
  % gagnant du n°1 contre le favori par discipline, verdict 🟢/🟡/🔴 à ±1 point) ; 📅 **vrais pronostics** depuis
  l'installation (`/api/bilan`, ⏳ et jauge sous 300 courses, période par défaut « Tout ») ; 🔢 **les 4 premiers du
  classement** (2.0.36 : `model.rangs` → `rangs_modele` / `rangs_favori` dans chaque groupe de l'examen et
  `rangs_historique` dans la note historique, % gagnant et % dans les 3 premiers pour les rangs 1 à 4 + repère
  « au hasard » ; en direct, `bilan._compter_rangs` sur les `probas` figées : appli = `p_modele` sinon `p_marche`,
  favoris = cote croissante ; vert si ≥ 1 point d'avance ; « Toutes » = moyenne pondérée par courses) ; sélections par pari
  (`/api/suivi`, « Examen sur l'historique » = `reconstitue`). « Adopté / Non adopté » dit « ✅ L'appli
  calcule ses propres chances » / « 📊 Chances tirées des cotes ».
- Journal (table `sante`) : à 00:00 le collecteur appelle `tick_resultats(aujourd'hui)` avant que `ensure_programme`
  (toutes les 10 min) ait téléchargé le programme du nouveau jour → `tick_resultats` renvoie 0 sans programme
  (2.0.43 ; avant : fausse ERREUR FileNotFoundError chaque nuit, sans perte de données).
- Onglets : Santé = ce qu'on regarde (collecteur, base, modèle, journal) ; Sauvegarde = ce qu'on fait (état, télécharger,
  restaurer, Nextcloud).

## Mémoire et rapidité du serveur web (`service.state_for`, `features.build_state`)

- Les statistiques d'un jour (`FeatureBuilder`, historique des jours < J) : ≈ 100 Mo et ≈ 7 s de calcul avec 12 mois
  d'historique. Cache de `STATE_MAX = 3` jours (le moins récemment utilisé part en premier, **avant** le calcul
  suivant : la mémoire reste bornée). Les jours > demain utilisent la clé « demain » (`_jour_stats`).
- `load_history` lit l'historique **jour par jour** (même ordre, même contenu) et `build_state` intègre au fil des
  jours : pic ≈ 120 Mo au lieu de ≈ 490 Mo. `Run` en `slots`, textes répétés internés, files jockey/entraîneur
  coupées à 90 jours.
- Un seul calcul à la fois (`_build_lock`) ; pendant un calcul, un jour déjà en mémoire est servi tel quel.
- Appels au PMU pendant qu'une page attend : `service.APPELS_RAPIDES` (activé par `web/server.py`) → 2 essais de 6 s.
  Le collecteur garde `retries=3, timeout=15`.
- Repères serveur (conteneurs) : web `mem_limit 768m`, collecteur `1g`.

## Études sur l'historique (décembre 2026) — `outils/etude_*.py`, lecture seule

Règle commune : recherche sur une période, contrôle sur une autre jamais regardée ; une piste n'est retenue que si elle
reste positive au contrôle **et** que le bas de son IC 95 % (bootstrap) est > 0. Cotes = cotes du départ (un peu
avantageuses par rapport à 3 min avant : environ 1 à 2 points, voir « Fiabilité des calculs » ci-dessous).

**Rendement par tranche de cote** (215 000 partants, simple gagnant) : ≤ 3 : 26 % des victoires, −12 % ; 3–6 : −11 % ;
6–10 : −11 % ; 10–20 : 13 % des victoires, −16 % ; 20–50 : −24 % ; > 50 : 1,4 % des victoires, **−43 %**
(biais favori–outsider : les gros outsiders sont surjoués).

**Niches** (`etude_niches.py`, 5 965 courses reconstituées, 1 958 cases pari × type de course, sélections de l'appli
ou des favoris) : 290 positives en recherche, 51 au contrôle, 6 « sûres » — ce que le hasard produit. La meilleure
(couplé gagnant des 2 favoris, trot 🟢 : +24 % sur 489 courses) donne **−20 % sur 1 152 courses** des 8 mois
antérieurs : écartée. **Aucune niche prouvée.**
Rendements de référence (recherche / contrôle) : simple placé n°1 −3 / −7 % ; couplé placé sécurité −8 / −5 % (favoris
−11 / −8 %) ; couplé gagnant sécurité −15 / −2 % ; simple gagnant n°1 −8 / −14 % ; trio −17 / −14 % ; couplé ordre
−33 / −23 % ; Quinté+ −38 / −59 % ; Mini Multi en 4 −49 / −76 %. Couplé des 2 favoris en course 🔴 : −31 %.

**Signaux outsiders** (`etude_signaux_outsiders.py`, 100 620 outsiders cote 10–50, 21 signaux et leurs paires,
recherche < 01/08/2026, contrôle après) : référence −21 / −18 % ; 8 cases tiennent au contrôle, **aucune sûre**.
Moins perdants que la référence : cote −30 % depuis la cote de référence (−14 / −6 %), déferré nouveau (−9 / −14 %), descente de
catégorie (−11 / −9 %), entraîneur ≥ 20 % sur 30 j (−17 / −6 %). Surjoués : avis PMU positif (0,83× les victoires
attendues, −28 / −34 %), placé la dernière fois (0,79–0,86×, −26 / −33 %).
→ `pmutracker/conseils.py` : 💡 conseil par degré de confiance ; repères 🔎 (les 3 premiers ci-dessus, hors descente
de catégorie, faute d'allocation dans l'état) et ⚠️ (surjoués, tocards > 50). Jamais de promesse de gain.

**Favori fautif** (trot, recherche < 01/08/2026) : un favori avec 2 fautes ou plus sur 5 est disqualifié 24–28 % du
temps (13–14 % sans faute), mais aucune des 30 stratégies « jouer contre lui » n'est positive : c'est déjà dans les
cotes, et les outsiders réguliers sans faute sont surjoués (−24 à −31 %).

**Délaissés** (`etude_delaisses.py`, note historique apprise sur les courses anciennes puis appliquée à des courses
jamais vues, A = 40–70 %, B = 30 % les plus récentes, 127 000 chevaux) : top 3 de l'historique et au-delà du 5ᵉ des
cotes → 111 victoires pour 112 attendues (A), 119 pour 123 (B) : **la foule les estime correctement**. Gagnant −23 /
−20 %, placé −26 / −18 % (autres outsiders −30 %, favoris placé −5 %). Couplé favori + délaissé : placé −17 / −18 %,
gagnant −8 / −30 %. Aucune case positive sur A et B.

**Débusquer les outsiders placés** (`etude_debusquer_outsiders.py`, 16 583 courses ≥ 8 partants, 132 107 outsiders
cote ≥ 10) : au moins un outsider dans les 3 premiers dans **81 %** des courses (89 % à 14 partants et plus, 73 % de
8 à 10). Placés par tranche : 10–20 ≈ 25 %, 20–40 ≈ 15 %, > 40 ≈ 6 %. À cote égale (×, recherche / contrôle) :
top 3 des réductions km récentes (trot) ×1,16 / ×1,17 ; + cote en baisse ×1,20 / ×1,18 ; déferré nouveau ×1,13 /
×1,08 ; top 3 des gains de l'année ×1,05 / ×1,10 ; cote −30 % ×1,07 / ×1,08. Défavorables : rentrée ≥ 60 j ×0,95 /
×0,91, montée de catégorie, cote en hausse, 2 fautes sur 5. Sans effet (déjà vus de tous) : placé la dernière fois,
2 podiums sur 5, % de places en carrière, avis PMU. **Désignation d'un outsider par course** (note apprise sur A) :
placé 28 % en contrôle, contre **27 % pour la plus petite cote des outsiders** et 16 % au hasard.

**Indice de vitesse corrigé** (`etude_vitesse.py`, trot, 8 796 courses) : réduction km comparée au temps habituel
(spécialité, départ, hippodrome, tranche de 250 m, appris sur le passé) ou au vainqueur de chaque course. Outsiders
dans le top 3 de l'indice : brute ×1,14 / ×1,15 ; corrigée ×1,18 / ×1,15 ; écart au vainqueur ×1,11 / ×1,07.
**La correction n'ajoute rien** ; désigner l'outsider le plus rapide donne 20 % de placés contre 27 % pour la plus
petite cote. → repère 🔎 « Parmi les plus rapides du lot » (réduction brute, meilleure des 5 dernières sur 365 j).

**Vitesse dans le modèle** (`etude_vitesse_modele.py`, trot, 9 375 courses, deux découpages) : dans le calcul des
chances (avec la cote), apport −0,0017 IC [−0,0046 ; +0,0012] sur les 30 % récentes, +0,0039 IC [+0,0017 ; +0,0061]
sur 40–70 % → **pas prouvé**, non retenu (et le modèle avec vitesse ne passerait plus l'adoption sur les récentes).
Dans la note historique : +0,0153 IC [+0,0069 ; +0,0239] et +0,0324 IC [+0,0250 ; +0,0397] → **retenu** (2.0.25) ;
n°1 gagnant 27,3 → 28,0 % et 27,7 → 29,7 %, dans les 3 premiers 54,2 → 54,9 % et 54,2 → 55,8 %.

**Filtres de sélection** (`etude_filtres.py`, 5 876 courses jamais vues : 70 % anciennes pour apprendre Appli et
Historique, 30 % récentes coupées en A 21/08–29/10 et B 16/10–05/12 selon la discipline ; 1 € par cheval). % gagnant /
% placé / rendement gagnant / placé : favori n°1 33 / 63 / −9 / −5 % ; Appli n°1 33 / 63 / −10 / −5 % ; Historique
n°1 26 / 55 / −5 / −6 % ; triple accord (même n°1 partout, 46 % des courses) 36 / 66 / −13 / −5 % ; course lisible
(≤ 10 partants, favori ≥ 35 %) 46 / **79** / −12 / −4 % ; favori ≥ 2 × le 2e 44 / 72 / −8 / −3 % ; trot Appli n°1
34 / 62 / −9 / **≈ 0 %** ; trot sous-coté 18 / 38 / +1 / −4 % ; cote ≥ 8 en baisse ≥ 30 % + Historique top 3
8 / 28 / −17 / −17 %. **Filtrer fait gagner plus souvent, jamais plus.** Seul **Historique n°1 hors des 3 favoris**
(18 % des courses) est positif en A et B : 10 / 30 / **+21 / +31 % (AB +26 %, IC [−5 ; +66])** / −12 % ; par
discipline trot +41 %, plat +4 %, obstacle +60 % (89 courses), tout IC traversant 0 ; gain porté par quelques
grosses cotes. À rapprocher de « Délaissés » ci-dessus (top 3 Historique au-delà du 5e favori : −23 / −20 %) :
prudence. Suivi dans le Bilan ajouté en 2.0.40, **retiré en 2.0.41** (jugé inutile par l'utilisateur) : rien
n'est intégré à l'appli.

**Jeux combinés** (`etude_combines.py`, 15 290 courses avec rapports dont 364 Quinté+ ; ordre Appli / Historique sur
4 554 courses jamais vues dont 100 Quinté+ ; rendement pour 1 € par combinaison, `suivi.evaluer`). Favoris toute
l'année, taille habituelle : simple placé −4 % ; couplé placé −10 % ; 2 sur 4 en 2 / 3 / 4 −15 / −15 / −20 % ; trio
en 3 / 4 / 5 −21 / −20 / −23 % ; Super 4 −26 % ; Mini Multi en 4 / 5 / 6 −43 / −40 / −27 % ; Multi en 4 / 5 / 6 / 7
−35 / −40 / −36 / −31 % ; Tiercé, Quarté+, Quinté+ −20 à −60 % selon la taille. **Plus le jeu est combiné, plus le
prélèvement pèse.** Couverture : les 4 premiers d'une course ordinaire sont dans les 7 favoris 49 % du temps (8 : 63 %,
10 : 82 %) ; au Quinté+, les 5 premiers sont dans les 8 favoris **18 %** du temps (10 : 44 %, 12 : 66 %). Appli ≈
favoris (trio en 4 −16 contre −19 %, 2 sur 4 en 3 −13 contre −14 %) ; Historique touche moins souvent, paie un peu
plus, pas mieux au total ; mélanges favoris + Historique ou + « délaissés au mérite » : rien de solide. **Quinté+ =
loterie** : un seul rapport fait l'année (7 chevaux Historique +3 390 %, **−20 % sans** l'Ordre + Tirelire du
04/10/2026 ; 8 favoris +11 %, −48 % sans l'Ordre du 20/04/2026 ; Quarté 6 Historique +109 % → −8 %) ; ≈ 360 Quinté+
par an : aucune méthode Quinté+ n'est vérifiable avant des dizaines d'années. Filtres de course (favoris) : Multi en 6
favori net −20 % (−36 % en tout), trio en 4 à 14 partants et plus −14 %, trio trot −16 % : aucun positif. Moins
perdants : 2 sur 4 en 3, trio en 4 (grands pelotons, trot), Multi en 6 ou 7 plutôt qu'en 4 ou 5, Mini Multi en 6.
Piste non explorée : la popularité des combinaisons (« rapports probables » couplé, trio, multi), seule information
que l'appli n'a pas ; existence et intérêt non vérifiés.

**Fiabilité des calculs et niches des jeux simples** (`etude_fiabilite_niches.py`, 19 582 courses, A / B = moitiés
de l'année). **Cotes finales** : les études choisissent le favori avec la cote du départ, inconnue au moment du pari ;
même favori à la cote de référence (~30 min avant) et au départ dans 60 % des courses (trot 67 %, plat 52 %). Favori au départ / à la référence : simple
placé −4,0 / −6,3 % (trot −1,5 / −2,5 %, plat −8,4 / −13,1 %), simple gagnant −7,3 / −9,3 % → les études sur le passé
sont **flatteuses d'environ 1 à 2 points** (la réalité à 3 min est entre les deux, plus près du départ) ; le Bilan
« 📅 Vrais pronostics » du serveur n'a pas ce biais. **Mesuré en direct** (1 178 pronostics figés, 05→26/12/2026) :
n°1 de l'appli 28,1 % gagnant, favori à 3 min 28,4 %, favori final 31,6 % ; le favori à 3 min n'est plus le favori
final dans 30 % des courses (plat 41 %). L'examen est donc trop haut d'environ 3 points sur le % gagnant. **Taille d'échantillon** (fourchette ±2 points) : simple placé
favori ≈ 6 600 paris, simple gagnant favori ≈ 21 000, simple gagnant cote 10–20 ≈ 150 000 (invérifiable). Signaux
joués seuls (SG / SP) : corde 4–6 −11 / −17 % (cote ≤ 10 : +3 % IC [−5 ; +12] / −4 %) ; le plus rapide du lot −10 /
−10 % ; cote −30 % et ≤ 10 −4 / −8 % ; favori avis positif −6 / −2 % ; regarni −56 / −51 %. **Seule piste sérieuse :
nouveau déferrage chez un entraîneur qui déferre peu** (trot, `def_jour_j`, calculé sur les 365 jours précédents, sans
fuite) : 621 chevaux, **83 victoires pour 57 attendues** (×1,45), SG **+64 % IC [+8 ; +131]**, A +89 / B +42 %, 3
trimestres sur 4 positifs ; cote ≤ 10 SG +46 / +37 %, SP +12 / +2 %. Fragile : sans les 5 plus gros rapports +4 %,
sans les 10 plus gros −24 % ; seuil de 30 % choisi après coup ; avec la correction pour les nombreux essais, la
fourchette repasse sous 0 ; variante « ferrure » non retenue par le calcul. → aucune modification ; à suivre avec le
repère 🔎 « Déferré pour le jour J » (≈ 2 chevaux par jour), un à deux ans pour conclure.

**Simple placé sur le favori** (`etude_place_favori.py`, % placé / rendement, toute l'année) : trot 3 places 61 % /
−2 % (A −1,6 %, B −2,0 %), 2 places 68 % / −3 % ; plat 60 % / −9 %, 64 % / −10 % ; obstacle 61 % / −6 %, 66 % / −1 %
(326 courses seulement). Refait le 27/12/2026 avec les places payées d'après les chevaux déclarés. → 🎯 « Pari qui perd le moins » (`conseils.PLACE_FAVORI`).

**Joueur occasionnel** (`etude_joueur_occasionnel.py`, séries de N paris de 1 € tirées au hasard parmi les vrais
paris) : chance de finir gagnant après 10 / 30 / 100 paris — simple placé favori trot 47 / 45 / 43 % ; simple placé
favori 43 / 40 / 32 % ; couplé placé des 2 favoris 38 / 34 / 26 % ; simple placé outsider 10–20 32 / 25 / 12 % ;
simple placé tocard 24 / 16 / 6 %. Jouer rarement ne change pas la moyenne d'un pari, seulement la part de hasard.

**Drivers, entraîneurs, propriétaires, écuries** (`etude_drivers_ecuries.py`, 195 000 chevaux, × = réel / attendu
d'après la cote, recherche / contrôle) : montée en gamme du driver (trot, +5 points de réussite sur 90 j par rapport
au précédent) gagne ×1,10 / ×1,09 ; descente en gamme ×0,86 / ×0,95 ; driver déjà gagnant avec le cheval placé ×1,04 /
×1,04 ; duo habituel driver-entraîneur placé ×1,03 / ×1,03 ; driver en réussite sur l'hippodrome (outsiders trot)
placé ×1,13 / ×1,13 (≈ 800 chevaux). Pièges : grand driver (≥ 20 %, ≥ 50 courses) nouveau sur un outsider de trot
gagne ×0,64 / ×0,31 ; chevaux « en écurie » (couplés, même propriétaire) placés ×0,95 / ×0,88, le plus joué du couple
×0,96 / ×0,83 ; entraîneur-driver sur un outsider gagne ×0,74 / ×0,88. Sans effet : propriétaire en forme, driver en
réussite en général (déjà dans les cotes). Le champ `ecurie` du PMU n'est qu'une lettre de couplage du jour ; le
propriétaire est enregistré mais inutilisé. Non intégré à l'appli pour l'instant.

**Corde** (`etude_corde.py`, 116 000 chevaux). Trot autostart, % gagnant / placé et × cote (recherche / contrôle) :
n°1 9,9 / 8,9 % · 29 % · ×0,99 / ×0,96 ; n°2-3 10,0 / 8,9 % · 30 % · **×0,93 / ×0,85** ; **n°4-6 11,6 / 12,3 % · 32 % ·
×1,10 / ×1,15** ; n°7-8 ×1,01 / ×1,06 ; n°9 5,8 / 5,4 % · 20 % ; 2ᵉ ligne n°10-11 5,4 / 5,6 % · 19 % · ×0,93 / ×0,95 ;
**n°12-14 3,8 / 4,4 % · 14 / 17 % · ×0,79 / ×0,89**. Distance < 2 200 m : n°1-3 ×0,92 / ×0,74. Attention : la 1ʳᵉ
ligne compte 8 ou 9 chevaux selon l'hippodrome. Plat : intérieur 28 % de placés contre 26 % à l'extérieur, ×1,00
partout (déjà dans les cotes) ; par hippodrome, l'avantage de l'intérieur se répète en partie (ParisLongchamp
+8,5 → +8,4 points, Kempton +10 → +11 ; corrélation recherche / contrôle +0,38). → 2.0.27 : variables `ca_*`, repères
de corde autostart.

**Déferrage** (`etude_deferrage.py`, 108 000 partants de trot, × face à la cote, recherche / contrôle) : **regarni**
(ferré, déferré à la dernière) gagne ×0,78 / ×0,80, placé ×0,79 / ×0,73 (13 / 11 % de placés) ; après un D4 ×0,73 /
×0,70 ; outsiders regarnis ×0,66 / ×0,60 — effet le plus fort et le plus régulier de toutes les études. **Nouveau
déferrage chez un entraîneur qui déferre peu** (< 30 % de ses partants sur un an) : gagne ×1,29 / ×1,57, placé ×1,21 /
×1,21 (≈ 700 chevaux). Chez un entraîneur qui déferre beaucoup : pas net. « Entraîneur qui réussit ses déferrages » :
pas net. Saison : hiver ×1,14 / ×1,06, printemps-été ×1,09 / ×1,04 (pas de différence). D4 habituel : aucun effet. D4
pour la 1ʳᵉ fois : ×1,09 / ×1,17, pas sûr. Terrain : non renseigné au trot. → 2.0.28 : variables `regarni`,
`def_jour_j` (calcul des chances : variante testée chaque lundi, non retenue au 05/12/2026 ; pas dans la note
historique, qu'elles n'améliorent pas), repères ⚠️ Regarni et 🔎 Déferré pour le jour J.

**Sexe, âge, œillères, poids porté** (`etude_sexe_age_oeilleres_poids.py`, 195 000 partants, × face à la cote,
recherche / contrôle) : trot, le plus vieux du lot gagne ×0,82 / ×0,69 (placé 12 / 13 %) ; plat, 8 ans et plus ×0,84 /
×0,91 ; plat, 2 kg ou plus sous la moyenne du lot ×0,93 / ×0,87 ; femelle face aux mâles un peu surjouée (trot gagne
×0,92 / ×0,95, plat placée ×0,95 / ×0,97). Pose ou retrait des œillères, allégé / alourdi : rien de sûr. Obstacle :
rien. Décharge d'apprenti et poids du cheval : absents des données PMU.

**Plus-value réelle** (`test_plus_value.py`, 2.0.29) — règle : un paramètre n'entre que s'il améliore le calcul sur des
courses jamais vues (IC 95 % > 0), sinon il est jeté. Vieux cheval, poids léger : aucune (l'âge et le poids porté
relatif sont déjà des variables). Femelle face aux mâles : seulement la note historique en plat (n°1 gagnant 23,1 →
23,3 %). Météo et terrain : aucune.

**Météo et terrain** (`etude_meteo_terrain.py`) : la météo est une prévision PMU par réunion (`meteo` du programme :
nébulosité, température, vent), lue dans l'archive brute, non stockée en base. Terrain (`penetrometre.intitule`) :
renseigné en plat et en obstacle, quasi jamais au trot (231 courses sur 9 600). Au trot, un déferré se place 28 % du
temps par temps sec, sous la pluie, par froid (≤ 5 °C) ou par chaleur (≥ 25 °C), contre 20-21 % pour un ferré : **la
météo ne change pas l'effet du déferrage**. Cheval déjà placé sur le terrain du jour (lourd, PSF, bon) : 30-35 % de
placés contre 20-22 % pour celui qui n'y a jamais été placé, mais ×1,00 face à la cote et aucune plus-value au calcul
(ce sont surtout les bons chevaux, déjà repérés par leur forme).
