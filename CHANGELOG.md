# Journal des modifications

Format inspiré de *Keep a Changelog*. La version (dernier chiffre) s'incrémente automatiquement à chaque commit
(hook `.githooks/pre-commit`). Chaque commit ajoute ici une entrée.

## [2.0.45] — 2026-12-27
### Corrigé
- **Places payées** : le PMU compte les chevaux déclarés, non-partants compris. Avec 8 déclarés et 1 non-partant, il paie
  3 places ; l'appli en annonçait 2 et sous-estimait la chance de placé. Cas d'environ 1 course sur 5 parmi celles
  annoncées à 2 places. Les chiffres du conseil 🎯 « Pari qui perd le moins » sont refaits avec la bonne règle.
- **Chances de placé trop optimistes** pour les favoris, au trot et en plat : corrigées d'après les arrivées réelles.
  Au trot, « 80 % et plus » se plaçait en vrai 77 % du temps (moyenne annoncée : 86 %). La correction n'est gardée que si
  son gain est sûr sur des courses jamais vues : retenue au trot et en plat, écartée en obstacle. Gain confirmé sur les
  1 044 vrais pronostics de trot et de plat du 5 au 26/12.
### Modifié
- **Badge « Sous-coté » masqué** tant qu'il n'est pas prouvé gagnant (au moins 300 chevaux et rendement sûrement positif).
  Au trot, il annonçait 22 % de victoires pour 19 % constatées. Testé à chaque réentraînement (résultat dans Santé) ; le
  Bilan continue de le mesurer. « Surcoté » ne change pas.
- Après la mise à jour, le modèle est recalculé une seule fois tout de suite, sans attendre lundi (1 à 2 minutes).

## [2.0.44] — 2026-12-26
### Corrigé
- **Quinté+** : la chance affichée oubliait une partie du bonus 4 sur 5. Le PMU paie dès que 4 chevaux joués sont parmi
  les 5 premiers ; l'appli exigeait les 4 premiers. Sur 22 vrais Quintés, elle annonçait 48 % en moyenne pour 73 %
  constatés ; avec la bonne règle, 66 %. Les gains du Bilan étaient déjà justes (rapports officiels du PMU).
- **Mouvement de cote** : la cote de référence du PMU date d'environ 30 minutes avant le départ, pas du matin. Textes
  corrigés dans l'appli et la documentation ; le calcul ne change pas.
### Modifié
- **Bilan** : les 📅 vrais pronostics passent en premier, et l'examen sur l'historique dit qu'il est un peu flatteur (il
  utilise les cotes finales, inconnues au moment de choisir). Les 4 premiers du classement et les sélections par pari
  s'ouvrent sur les vrais pronostics dès 300 courses.

## [2.0.43] — 2026-12-18
### Corrigé
- Journal (onglet Santé) : fausse erreur chaque nuit à 00:00 « FileNotFoundError … programme.json.gz ». Juste après
  minuit, le collecteur cherchait les arrivées du nouveau jour avant d'avoir téléchargé son programme. Il attend
  désormais le passage suivant (10 min plus tard), sans rien journaliser. Aucune donnée n'était perdue.

## [2.0.42] — 2026-12-06
### Documentation
- Deux études archivées dans `outils/` (lecture seule) et résumées dans la base de connaissances :
  - `etude_combines.py` : jeux combinés (Quinté+, Quarté+, Tiercé, Multi, Mini Multi, Super 4, Trio, 2 sur 4). Plus
    le jeu est combiné, plus le PMU prélève ; le Quinté+ est une loterie, où un seul rapport fait l'année.
  - `etude_fiabilite_niches.py` : fiabilité des calculs et niches des jeux simples. Les études sur le passé sont
    flatteuses d'environ 1 à 2 points, à cause des cotes du départ. Seule piste sérieuse : le nouveau déferrage chez
    un entraîneur qui déferre peu, fragile et non prouvé.
- Mode d'emploi, questions fréquentes : « Et le Quinté+, les Multi, le Tiercé ? » et « Existe-t-il une niche
  gagnante ? ».
- Aucune modification de l'appli.

## [2.0.41] — 2026-12-06
### Retiré
- Carte **🔬 Piste à l'essai** du Bilan, et la note historique ajoutée au pronostic figé pour elle (décision de
  l'utilisateur : option jugée inutile). L'étude `outils/etude_filtres.py` et ses résultats restent comme référence.

## [2.0.40] — 2026-12-06
### Ajouté
- **Bilan → 🔬 Piste à l'essai : le mérite délaissé.** Suivi, sur les vrais pronostics, du n°1 de la note 📚 Historique
  quand les parieurs ne le mettent pas dans leurs 3 favoris (1 € gagnant) : courses jouées, % gagnées, rendement et
  sa fourchette à 95 %, verdict ⏳ (moins de 300 courses) / ✅ prouvé / 🤔 pas tranché / ❌ à abandonner. **Pas intégré
  aux sélections** : il n'y entrera que si le bas de la fourchette devient positif.
- Le pronostic figé avant le départ garde désormais la note historique de chaque cheval (`p_historique` dans
  `predictions.probas`) ; la piste ne compte que les courses notées à partir de cette version.
- `outils/etude_filtres.py` : étude de 11 filtres sur 5 876 courses jamais vues (deux périodes). Filtrer fait gagner
  plus souvent (course lisible : 79 % placé) mais jamais plus ; seul « Historique n°1 hors des 3 favoris » est positif
  sur les deux périodes (+26 % en simple gagnant, fourchette −5 % à +66 %) : non prouvé, d'où ce suivi.

## [2.0.39] — 2026-12-06
### Documentation
- Relecture de tous les .md après les versions 2.0.33 à 2.0.38 : base de connaissances (résumé des sauvegardes :
  x/N du dossier externe, prochain envoi Nextcloud) et AGENTS.md (examen et bilan rang par rang) remis à jour.

## [2.0.38] — 2026-12-06
### Ajouté
- **Page d'une course → « Les 4 premiers selon… »** : trois lignes de numéros, ⭐ Favoris (cote), 🎯 Appli (chances
  affichées), 📚 Historique (sans la cote). Un cheval absent des 4 favoris est **entouré d'or** : on voit tout de suite
  quand l'appli ou l'historique ne pense pas comme la foule. Course terminée : fond vert pour les 3 premiers de
  l'arrivée. Un appui sur un numéro descend jusqu'au cheval. Phrase de synthèse dessous.
- Captures du README et du mode d'emploi refaites avec cette carte.

## [2.0.37] — 2026-12-06
### Ajouté
- Bilan → 🔢 : volet **« Que veulent dire Appli, Favoris, Historique ? »** sous le tableau (comment chaque colonne
  classe les chevaux ; en plat et obstacle, si la formule n'est pas adoptée, la fiche affiche les chances des cotes :
  différence entre la colonne Appli de l'examen et celle des vrais pronostics). Même explication, en tableau, dans
  le mode d'emploi (section 4, point 3).

## [2.0.36] — 2026-12-06
### Ajouté
- **Bilan → 🔢 Les 4 premiers du classement** : pour le n°1, n°2, n°3 et n°4 de l'appli, % de courses où le cheval
  gagne et où il finit dans les 3 premiers, comparés au 1er…4ᵉ favori des parieurs et au classement 📚 Historique
  (sans la cote), avec le repère « au hasard ». Boutons 📚 Examen / 📅 Vrais pronostics, discipline, Placé / Gagnant.
  L'examen est calculé au réentraînement (le prochain lundi 04:30 sur le serveur) ; les vrais pronostics tout de suite.
  Sur l'historique local : n°1 placé 62 % (appli) contre 63 % (favori), n°2 52 % / 52 %, n°3 43 % / 43 %,
  n°4 35 % / 35 % ; 📚 Historique 55 / 46 / 39 / 34 % ; au hasard 30 %.

## [2.0.35] — 2026-12-06
### Modifié
- **Dossier externe** (`sauvegardes/quotidiennes`) : **7 copies** gardées par défaut au lieu de 30. Installations
  existantes : le `.env` garde `PMU_SAUVEGARDE_JOURS=30` tant qu'on ne le change pas (commande dans le guide de
  déploiement, section 5).
- Onglet Sauvegarde, **État des sauvegardes** : chaque case dit d'où vient son chiffre (« chaque nuit à 3 h »), une
  ligne explique « 4/7 » ; la case Nextcloud affiche le nombre de copies gardées et le prochain envoi.
### Corrigé
- **Sauvegarder maintenant** ne prend plus la place d'une copie de la nuit sur le serveur ni une copie du dossier
  externe : copie temporaire, envoyée puis effacée (comme l'envoi programmé).
- Le nombre de copies du dossier externe affiché par l'onglet (« x/30 ») ne suivait pas `PMU_SAUVEGARDE_JOURS` :
  la variable est maintenant transmise aussi au conteneur web.

## [2.0.34] — 2026-12-06
### Ajouté
- **Captures d'écran format téléphone** : bannière en tête du README, galerie « En images » (programme, course,
  chevaux, sélections par pari, ticket, bilan, bilan par pari, santé, sauvegarde Nextcloud), et captures dans les
  sections du mode d'emploi. Fichiers dans `docs/captures/` ; outil pour les refaire : `outils/captures_ecran/`.

## [2.0.33] — 2026-12-05
### Ajouté
- **Sauvegarde Nextcloud : jours et heure au choix** (onglet 💾 Sauvegarde) : 7 boutons Lun … Dim à cocher et une
  heure (par défaut tous les jours à 03:00, comme avant). Serveur éteint à l'heure prévue : envoi à son retour, le même
  jour, jamais deux fois par jour. Chaque envoi part d'une copie fraîche de la base, sans toucher aux 7 copies de la
  nuit sur le serveur. Jour ou heure invalides : message clair à l'enregistrement.
### Modifié
- La sauvegarde de la nuit (3 h) n'envoie plus elle-même sur Nextcloud : l'envoi suit le nouveau réglage.

## [2.0.32] — 2026-12-05
### Corrigé
- **Sauvegarde Nextcloud** : un nom de dossier mis dans la case « Adresse » faisait planter le test (« Internal Server
  Error », puis « Unexpected token 'I'… is not valid JSON » à l'écran) ou donnait « no host given ». L'adresse est
  désormais vérifiée à l'enregistrement, avec un message clair (`nextcloud.verifie_adresse`) ; toute erreur
  inattendue du test ou de l'envoi est rendue en message lisible, jamais en page d'erreur.
### Ajouté
- **Coller le lien du dossier** ouvert dans Nextcloud (barre d'adresse `…/apps/files/…?dir=/A/B`, ou adresse WebDAV
  `…/remote.php/dav/files/ID/A/B`) dans la case Adresse : l'appli en tire l'adresse du serveur et remplit le dossier
  (`nextcloud.dossier_de_adresse`). `%20` dans le dossier est compris comme un espace. Adresse locale (192.168…, 10…,
  172.16-31…) sans `http(s)://` : `http://` ajouté.
- Écran Sauvegarde : **nom visible au-dessus de chaque case** (Adresse, Utilisateur, Mot de passe d'application,
  Dossier, Copies gardées) ; les cases se remettent à jour avec ce qui a été réellement enregistré.

## [2.0.31] — 2026-12-05
### Documentation
- README et mode d'emploi : les familles de calcul sont précisées — trot = attelé + monté, obstacle = haies +
  steeple-chase + cross (le trot attelé n'est pas oublié : c'est l'essentiel du « trot »).

## [2.0.30] — 2026-12-05
### Documentation
- Mode d'emploi, nouvelle **section 9 « Sur quoi l'appli se base »** : tableau de **tous** les paramètres en français
  simple (ce qu'ils mesurent ; utilisés dans les chances, la note 📚 Historique ou les deux ; testés chaque lundi et
  leur résultat au 05/12), paramètres étudiés puis écartés, et **mise à jour des drivers, jockeys, entraîneurs et
  écuries** (pas de liste figée, noms uniformisés, 90 jours glissants jusqu'à la veille, rattrapage nocturne,
  réapprentissage le lundi ; écurie et propriétaire hors calcul).
- README : renvoi vers cette section. Base de connaissances : tableau des variables complété (vitesse, autostart,
  ferrure, sexe et leur usage) et mise à jour des jockeys/entraîneurs.

## [2.0.29] — 2026-12-05
### Ajouté
- **Règle « une plus-value prouvée, sinon poubelle »** appliquée à l'âge, au poids porté, au sexe, à la météo et au
  terrain (`outils/test_plus_value.py`) : chaque paramètre est ajouté seul au calcul des chances puis à la note
  📚 Historique et mesuré sur les 30 % de courses récentes jamais vues (IC 95 % du gain de log-vraisemblance > 0).
  - Vieux cheval, poids léger (plat), déferré × pluie / froid / chaleur, aptitude au terrain lourd, à la PSF, au bon
    terrain, à la pluie : **aucune plus-value** → non intégrés. L'âge et le poids porté sont déjà dans le calcul.
  - **Femelle face aux mâles** : plus-value prouvée **seulement dans la note Historique en plat** (+0,0033, IC
    [+0,0002 ; +0,0062] ; n°1 gagnant 23,1 → 23,3 %, placé 54,3 → 54,5 %).
- Variable `fem_males` (`features.VARIABLES_SEXE`) et **test du lundi de la note Historique**
  (`model.VARIANTES_HISTORIQUE`, chaque discipline) : retenue seulement la semaine où sa plus-value est sûre, sinon
  ignorée. Variables propres à chaque discipline dans `historique.groupes.<g>.features` (repli sur la liste globale pour
  les anciens modèles). Premier essai : retenue en plat, écartée au trot et en obstacle.
- Santé : ligne « ♀️ Femelle face aux mâles » (prise en compte ou non dans la note Historique).
- Études `outils/etude_sexe_age_oeilleres_poids.py` et `outils/etude_meteo_terrain.py` (lecture seule). La météo
  (prévision PMU par réunion) n'est lue que dans l'archive brute, pas enregistrée en base : elle n'apporte rien.

## [2.0.28] — 2026-12-05
### Ajouté
- **Ferrure au trot** (`outils/etude_deferrage.py`) : variables `regarni` (ferré alors qu'il courait déferré à sa
  dernière course de trot) et `def_jour_j` (nouveau déferrage chez un entraîneur qui déferre moins de 30 % de ses
  partants sur un an, au moins 20 partants connus). L'historique garde, par entraîneur, ses partants et déferrés du
  trot sur un an (une entrée par jour, `State.entr_ferrure`).
- Repères pour **tous les chevaux** au trot : ⚠️ « Regarni » (placés environ 1 fois sur 10 ; ×0,78 / ×0,80 en victoires
  et ×0,79 / ×0,73 en places face à la cote) et 🔎 « Déferré pour le jour J » (×1,29 / ×1,57, sur peu de cas). Le
  repère outsider « Déferré pour l'occasion » ne s'affiche plus en double.
- Test du lundi : 3ᵉ variante « ferrure » (après vitesse et corde). Premier essai : **pas encore retenue** (apport
  +0,0009, IC [−0,0001 ; +0,0019], juste à la limite). Santé : ligne « 🔧 Regarni et déferrage jour J ».
- Non ajoutées à la note 📚 Historique : elles ne l'améliorent pas (n°1 gagnant 28,3 → 28,3 %) — leur effet est
  surtout une erreur de la foule, donc relatif à la cote.

## [2.0.27] — 2026-12-05
### Ajouté
- **Place derrière l'autostart (trot)** : nouvelles variables `ca_2_3`, `ca_4_6`, `ca_9`, `ca_2e_ligne`
  (`features.corde_autostart`), jusque-là ignorées alors que le PMU les fournit.
  - Dans la note 📚 Historique (trot : n°1 gagnant 28,0 → 28,3 %, placé 54,9 → 55,1 %).
  - Dans le test hebdomadaire du calcul des chances (`model.VARIANTES`, désormais une suite de variantes testées
    l'une après l'autre : vitesse puis corde) : **retenue** dès le premier essai (apport +0,0024, IC [+0,0005 ; +0,0044]).
    Les chronos restent écartés.
  - Repères pour **tous les chevaux** au trot autostart : 🔎 « Bien placé à l'autostart » (n°4 à 6, sous-estimés :
    ×1,10 / ×1,15), ⚠️ « Corde 2-3 surjouée » (×0,93 / ×0,85), ⚠️ « 2ᵉ ligne à l'autostart » (n°10 et plus : placés
    15 à 19 fois sur 100 contre ~30 en 1ʳᵉ ligne). Le numéro d'autostart s'affiche sur la carte du cheval.
- Santé : une ligne par variante testée (⏱️ chronos, 🏁 place à l'autostart).
- Études `outils/etude_drivers_ecuries.py` et `outils/etude_corde.py` (lecture seule ; résultats dans la base de
  connaissances).
### Modifié
- Fiche du cheval : « Repères » au lieu de « Repères outsider » (les repères de corde concernent tous les chevaux).

## [2.0.26] — 2026-12-05
### Ajouté
- **Test automatique des chronos du trot, chaque lundi** : au réentraînement, l'appli apprend deux versions du calcul
  des chances au trot, sans et avec la vitesse (`model.VARIANTES`). La version avec vitesse n'est retenue que si elle
  bat les cotes (IC 95 % > 0) **et** fait mieux que la version sans, sur les mêmes courses jamais vues (IC 95 % de
  l'écart > 0). Aujourd'hui : écartée (apport −0,0017, IC [−0,0047 ; +0,0012]) ; si un petit gain réel existe,
  l'historique qui grossit le fera apparaître et l'appli l'adoptera seule.
- Santé, carte « Le calcul des chances », trot : ligne « ⏱️ Chronos du trot : pris en compte » ou « testés à chaque
  réentraînement, pas encore pris en compte ».
### Modifié
- Les variables du calcul des chances sont enregistrées par discipline (`features` dans `modeles`, `groupes` et
  `validation`) ; `predict` et la reconstitution du suivi les lisent, avec repli sur la liste globale pour les modèles
  enregistrés avant cette version.

## [2.0.25] — 2026-12-05
### Modifié
- **La note 📚 Historique tient compte de la vitesse au trot** : trois nouvelles variables (`v_rang` : rang de la
  meilleure réduction kilométrique récente dans le lot, `v_ecart` : écart en secondes au km avec le milieu du lot,
  `v_sans` : pas de chrono), calculées par `FeatureBuilder._vitesse` et ajoutées seulement à `FEATURES_HISTORIQUE`.
  Sur des courses jamais vues, le n°1 de l'historique au trot gagne 28,0 % au lieu de 27,3 % et finit dans les 3
  premiers 54,9 % au lieu de 54,1 % (gain sûr sur deux découpages). Plat et obstacle : inchangés (pas de chrono).
- **Le calcul des chances (avec la cote) ne change pas** : la vitesse ne l'améliore pas de façon sûre (négatif, non
  significatif, sur les courses les plus récentes). `FEATURES` est inchangé, le modèle adopté aussi.
- Compatibilité : un modèle entraîné avant cette version reste lisible ; la nouvelle note s'applique au prochain
  réentraînement (lundi 04:30, automatique). `model.Sample.X` suit désormais `COLONNES` (FEATURES puis vitesse).
- `outils/etude_vitesse_modele.py` : l'étude qui compare les deux calculs avec et sans vitesse.

## [2.0.24] — 2026-12-05
### Ajouté
- **🎯 Pari qui perd le moins** sur la page d'une course (avant le départ, cotes publiées, simple placé proposé) :
  le simple placé sur le favori des parieurs, avec ce qu'il a donné sur l'historique pour la discipline et le nombre
  de places payées (trot, 3 places : placé 61 fois sur 100, perte moyenne 1 % ; plat : 60 %, −8 % ; obstacle : 61 %,
  −5 %), et la chance d'être placé calculée par l'appli pour cette course (`conseils.pari_moins_perdant`).
- **Repère 🔎 « Parmi les plus rapides du lot »** (trot, outsiders de 10 à 50) : une des 3 meilleures réductions
  kilométriques récentes de la course (meilleure des 5 dernières courses de l'année écoulée). À cote égale, ces
  outsiders finissent dans les 3 premiers environ 15 % plus souvent (×1,14 en recherche, ×1,15 au contrôle). La
  réduction kilométrique est désormais gardée dans l'historique en mémoire (`Run.red`, un entier).
- Études versionnées (lecture seule) : `outils/etude_delaisses.py`, `etude_debusquer_outsiders.py`,
  `etude_vitesse.py`, `etude_place_favori.py`, `etude_joueur_occasionnel.py`. Conclusions dans la base de
  connaissances : les « délaissés » gagnent autant que leur cote l'annonce ; une vitesse corrigée (piste, distance,
  départ) n'apporte rien de plus que la réduction brute ; aucune combinaison d'indices ne fait mieux que la cote pour
  désigner l'outsider à jouer.

## [2.0.23] — 2026-12-05
### Documentation
- README : lignes Courses (conseil 💡, repères outsiders, cotes non publiées), Bilan (examen sur l'historique, vrais
  pronostics, pourcentages) et Santé (calcul des chances) remises à jour ; avertissement complété ; commandes des études.
- RAPPORT_V2 : section 7 « Études sur l'historique » (tranches de cote, niches, signaux outsiders, suites données).
- AVANCEMENT : étapes réalisées depuis la mise en service.

## [2.0.22] — 2026-12-05
### Ajouté
- **💡 Conseil de jeu** sur la page d'une course (avant le départ), selon le degré de confiance : quels paris perdent
  le moins (simple placé, couplé placé) et lesquels perdent le plus (Mini Multi, Quinté+, couplé ordre).
- **Repères sur les outsiders** (cote 10 à 50) et tocards (> 50), sur la carte et dans la fiche du cheval :
  🔎 cote en forte baisse, déferré pour l'occasion, entraîneur en forme ; ⚠️ souvent surjoué (avis PMU positif, placé
  la dernière fois), tocard surjoué. Issus de deux études sur l'année d'historique avec période de contrôle ; formulés
  comme des tendances, jamais comme des promesses de gain (`pmutracker/conseils.py`).
- `outils/etude_niches.py`, `outils/etude_signaux_outsiders.py` : études reproductibles en lecture seule ; résultats
  dans la base de connaissances (« Études sur l'historique »). Conclusion : aucune niche ni aucun signal rentable prouvé.

## [2.0.21] — 2026-12-05
### Modifié
- **Bilan réorganisé** pour répondre à « pourquoi une vingtaine de courses alors qu'on a un an d'historique ? » :
  en haut **📚 L'examen sur l'historique** (le n°1 de l'appli contre le favori sur les ~5 900 courses du test du
  modèle, par discipline, verdict 🟢/🟡/🔴), puis **📅 Les vrais pronostics depuis l'installation** (⏳ et jauge tant
  qu'il y a moins de 300 courses, période « Tout » par défaut), détail replié. Les sélections par pari s'ouvrent sur
  l'examen sur l'historique (boutons « 📚 Examen sur l'historique » / « 📅 Vrais pronostics »).
- **Retour aux pourcentages** dans Bilan et Santé (les « x € rendus pour 100 € » de la 2.0.20 étaient peu parlants).
- Mode d'emploi, section Bilan réécrite (avec l'explication de l'historique contre les vrais pronostics).

## [2.0.20] — 2026-12-05
### Modifié
- **Bilan réécrit en langage simple** : rappel « Comment lire cette page ? » (carnet de notes des courses passées,
  pas la course en cours), carte **En résumé** 🟢/🟡/🔴/⏳ (« l'appli fait mieux / pareil / moins bien que le
  favori »), chiffres en « x fois sur 100 » et « x € rendus pour 100 € joués » au lieu de rendements en %, gagnants
  en vert dans les dernières courses. Sélections par pari : « Depuis l'installation » / « Mois passés (recalculés) »,
  « mieux / pareil / moins bien que les favoris », verdict ✅/❌/❔ expliqué, dates en français.
- **Santé, cadre « Le calcul des chances (modèle) »** : explication de ce qu'est le modèle, « ✅ L'appli calcule ses
  propres chances » / « 📊 Chances tirées des cotes » au lieu de « Adopté / Non adopté », résultats en phrases, ligne 👉
  quand le n°1 ne fait pas mieux que le favori malgré l'adoption, chiffres bruts repliés dans « Détails techniques ».
- Message du modèle sur la page d'une course reformulé.
- Mode d'emploi : sections Bilan et Santé réécrites.

## [2.0.19] — 2026-12-05
### Documentation
- Mode d'emploi, page d'une course : bandeau « ⏳ Cotes pas encore publiées » (chances « – », classement par
  l'historique, bouton « Sélections par pari » absent tant que les cotes ne sont pas publiées).

## [2.0.18] — 2026-12-05
### Corrigé
- **Appli lente, « Load failed » sur le téléphone, serveur web qui redémarrait** : le calcul des statistiques d'un jour
  montait à près de 500 Mo et l'appli en gardait jusqu'à 4 (≈ 600 Mo) dans un conteneur limité à 768 Mo ; le
  conteneur était arrêté faute de mémoire et la page en cours échouait. Désormais :
  - l'historique est lu jour par jour (pic de calcul ≈ 120 Mo au lieu de ≈ 490 Mo, résultats identiques, vérifiés
    sur 119 courses) et chaque jour gardé en mémoire pèse ≈ 100 Mo au lieu de ≈ 145 Mo ;
  - 3 jours au plus en mémoire (aujourd'hui, demain, un autre) ; tous les jours à venir partagent les statistiques de
    demain (aucun résultat n'existe encore entre les deux) : ouvrir le 7 ou le 9 ne recalcule plus rien ;
  - pendant un calcul, les pages des jours déjà en mémoire restent servies au lieu d'attendre ;
  - la mémoire libérée est rendue au système.
  Mesure en local sur 12 mois d'historique : le processus web plafonne à ≈ 305 Mo en passant d'un jour à l'autre.
- **Pronostics « 1, 2, 3, 4… »** sur les courses dont les cotes ne sont pas encore publiées (jours à venir) : sans
  cote, tous les chevaux recevaient la même chance et restaient dans l'ordre des numéros. Maintenant : bandeau
  « ⏳ Cotes pas encore publiées », pas de chances de gain ni de sélections, chevaux classés d'après leur historique.
- Quand le site du PMU est lent, une page de l'appli n'attend plus jusqu'à ~80 s : 2 essais de 6 s au plus pour une
  page (le collecteur garde ses essais longs), et plus d'attente inutile après le dernier essai.
- Un élément masqué l'est aussi sur le téléphone (le bouton « Sélections par pari » restait visible).

## [2.0.17] — 2026-12-05
### Ajouté
- Onglet **💾 Sauvegarde**, séparé de Santé : état des copies en haut (dernière copie, x/7 sur le serveur, x/30 dans
  le dossier externe, Nextcloud ✅/❌), puis Télécharger, Restaurer et réglages Nextcloud. Santé ne garde que ce qu'on
  regarde : collecteur, base de données (en chiffres), modèle, journal. Durée depuis le dernier signe de vie lisible
  (min / h / jours au lieu de secondes).
- **Mise en page ordinateur** (écran large + souris) : menu à gauche avec version, contenu en colonnes, survols,
  champs et boutons à taille de bureau ; **Courses en deux volets** (liste à gauche qui défile seule, course choisie à
  droite et surlignée, sélections et favoris en grille). Le téléphone et les tablettes tactiles ne changent pas
  (5 onglets en bas, au pouce).
- `GET /api/sauvegarde/etat` (résumé des sauvegardes, sans mot de passe).

## [2.0.16] — 2026-12-05
### Corrigé
- Restauration pendant que le collecteur écrit : une écriture tombant pile entre la reprise des données récentes et
  le remplacement pouvait être perdue (1 sur 1 928 lors d'un essai à 20 écritures/s). La base est désormais
  verrouillée en écriture pendant la reprise : le collecteur attend quelques secondes et ses écritures arrivent dans la
  base restaurée. La copie de sécurité est faite en premier.
### Vérifié
- Essai complet sur une copie de la base réelle (12 mois) avec un collecteur simulé écrivant en continu : sauvegarde
  téléchargée intègre, restauration d'une copie de la nuit compressée, 0 écriture perdue ou refusée, pronostics récents
  conservés, rattrapage + réentraînement en ≈ 95 s, conversion des anciennes copies, retour en arrière exact par la
  copie de sécurité.

## [2.0.15] — 2026-12-05
### Modifié
- Les 7 copies de la nuit gardées dans le volume et les copies de sécurité avant restauration sont désormais
  **compressées** comme les autres (≈ 55 Mo au lieu de ≈ 166 Mo par année d'historique : ≈ 0,8 Go libérés la 1ʳᵉ
  année). Chaque copie compressée est relue en entier (somme de contrôle) avant d'être validée.
- Les anciennes copies non compressées sont converties automatiquement au démarrage du collecteur (l'original n'est
  effacé qu'après contrôle).
- Une seule compression par nuit : la même copie sert au volume, au dossier externe et à Nextcloud.

## [2.0.14] — 2026-12-05
### Ajouté
- Onglet Santé : **♻️ Restaurer une sauvegarde**, sans ligne de commande. Sources : fichier de l'appareil, copies de la
  nuit sur le serveur, copies Nextcloud. La copie est vérifiée et décrite avant toute action (intégrité, base PMU
  Tracker, contenu comparé à la base actuelle), puis remplacée après confirmation, sans arrêter l'appli.
  Les pronostics figés plus récents sont conservés ; une copie de sécurité de la base d'avant permet d'annuler ;
  le collecteur recharge ensuite les jours manquants, réentraîne le modèle et reconstitue le suivi (bandeau ♻️).
- `docker-compose.yml` : le conteneur web lit le dossier des copies de la nuit en lecture seule.
### Corrigé
- Après la restauration d'une copie ancienne (y compris en ligne de commande), les jours présents dans l'archive brute
  mais absents de la base n'étaient pas rechargés (sauf les 7 derniers) : ils le sont désormais au démarrage.

## [2.0.13] — 2026-12-05
### Ajouté
- Onglet Santé : bouton **⬇️ Télécharger une sauvegarde maintenant**. Copie à jour et cohérente de la base, compressée
  (≈ 55 Mo par année d'historique, ≈ 6 s), enregistrée par le navigateur sur le PC ou le téléphone. Les sauvegardes
  nocturnes ne sont pas touchées ; le fichier temporaire est effacé après l'envoi ; jamais mis en cache hors ligne.
- Mode d'emploi, guide (restauration depuis un fichier téléchargé), README, base de connaissances, AGENTS.md.

## [2.0.12] — 2026-12-05
### Corrigé
- Sur ordinateur (souris), les réunions R1, R2… et les filtres passent à la ligne : toutes visibles et cliquables
  (on ne pouvait pas faire défiler la barre sans écran tactile). Sur téléphone, rien ne change (glissement au doigt).

## [2.0.11] — 2026-12-05
### Ajouté
- **Mode d'emploi** `docs/MODE_EMPLOI.md` : chaque écran expliqué simplement (pastilles, degré de confiance, rôles,
  note historique, sélections, ticket, bilan et suivi, santé, actualisation), sauvegarde Nextcloud pas à pas.
- Onglet Santé : aide « ❓ Comment faire ? » pour Nextcloud, y compris avec la **double authentification** (mot de passe
  d'application, nom d'utilisateur ≠ e-mail, écran WebDAV).
- Nextcloud : l'adresse copiée depuis le navigateur ou l'adresse WebDAV est acceptée et nettoyée (identifiant repris
  de l'adresse WebDAV).
### Corrigé
- Nextcloud : messages d'erreur qui disent quoi faire (2FA / mot de passe d'application, trop d'essais, adresse
  introuvable, certificat HTTPS, serveur injoignable, espace plein) au lieu d'un code HTTP.
- Guide de déploiement et README : taille réelle des sauvegardes (≈ 55 Mo par année d'historique, « N copies » = N
  dernières nuits complètes), historique jamais effacé (≈ 350 Mo/an), dates et durée du premier téléchargement
  (≈ 3 h, limite volontaire de débit), archive brute non sauvegardée hors du volume, adresse du dépôt.

## [2.0.10] — 2026-12-05
### Corrigé
- L'actualisation (automatique chaque minute sur la page d'une course, ou bouton ⟳) ne ramène plus en haut de page :
  les panneaux ouverts (Sélections par pari, Favoris & mouvements, Ce que dit l'historique), les fiches dépliées et la
  position restent en place, sans écran de chargement. Une actualisation qui échoue garde l'écran affiché.

## [2.0.9] — 2026-12-05
### Ajouté
- Onglet Santé : avancement du téléchargement automatique de l'historique (installation sans `--seed`).
- `install.sh` : sans `--seed`, annonce le téléchargement automatique de 12 mois (≈ 3 h) et où suivre l'avancement.

## [2.0.8] — 2026-12-05
### Corrigé
- `install.sh --seed` (ou `--port`) sans valeur : message clair au lieu de « $2: unbound variable ».

## [2.0.7] — 2026-12-05
### Ajouté
- **Suivi de fiabilité des sélections par pari** (onglet Bilan) : chaque sélection proposée (Quinté+ 8 chevaux,
  Tiercé, Quarté+, Trio, 2 sur 4, couplés, simples, Multi, Super 4…) est figée automatiquement 3 min avant le départ,
  puis comparée à l'arrivée et aux rapports officiels. Par sélection : % de courses touchées, rendement théorique pour
  1 € par combinaison (aucun jeu réel), comparaison avec les mêmes paris joués sur les favoris, détail par degré de
  confiance 🟢/🟡/🔴, ce qui a été touché (ordre, désordre, bonus), marge d'incertitude et courbe du résultat cumulé.
- **Suivi reconstitué** sur les courses récentes jamais vues par le modèle (historique arrêté à la veille, modèle de
  validation ou marché, cotes de départ), clairement séparé du suivi en direct. Recalculé après chaque entraînement.
### Corrigé
- Les rapports qui partagent la même combinaison s'écrasaient en base (Quinté+/Quarté+/Tiercé ordre remplacé par le
  désordre, Multi en 4/5/6/7 confondus). Nouvelle table `rapports_detail` : un rapport par ligne. Les bases existantes
  sont rechargées automatiquement depuis l'archive brute au démarrage du collecteur. (Le bilan simple gagnant / placé
  n'était pas touché.)
- Les fichiers de l'appli sont revalidés à chaque ouverture : après une mise à jour, plus d'ancienne interface restée
  dans le cache du navigateur.
- Message d'erreur lisible au lieu de « [object Object] ».
### Documentation
- `RAPPORT_V2.md` : résultats complets sur 12 mois (modèle, note historique, suivi des sélections).

## [2.0.6] — 2026-12-05
### Ajouté
- **Note historique** de chaque cheval : chance de victoire calculée **sans regarder la cote** (forme, carrière,
  jockey / entraîneur sur 90 jours, ferrure, distance, hippodrome, repos, musique), affichée sur la fiche avec son rang.
- Bouton **« 📚 Ce que dit l'historique »** sur chaque course : classement selon l'historique comparé au rang du marché,
  et fiabilité mesurée honnêtement sur des courses récentes jamais vues (comparée au favori).
- Badge **« Délaissé par les parieurs »** : cheval du top 3 de l'historique mais au-delà du 5ᵉ rang du marché.

## [2.0.5] — 2026-12-05
### Corrigé (régression par rapport à l'appli d'origine)
- Écran **« Favoris & mouvements du marché »** rétabli sur la page de chaque course : 🥇 Top 3 favoris (cote PMU.fr,
  cote tabac, sexe/âge, poids, driver, musique, ferrure) et 📉 les 3 chevaux soutenus (plus forte baisse de cote depuis
  la cote de référence du matin), comme l'onglet « Analyse des cotes & favoris » de l'origine.

## [2.0.4] — 2026-12-05
### Corrigé (régressions par rapport à l'appli d'origine)
- **Degré de confiance 🟢 / 🟡 / 🔴** de chaque course (Élevé / Moyen / Spéculatif) avec son commentaire, même règle
  que l'origine ; seuils recalibrés sur les probabilités v2 pour garder la même répartition (22 / 73 / 5 % contre 24 / 71 / 5 %).
- **Rôles des chevaux** rétablis : 🛡️ Base solide, ⚡ Challenger, 💣 Outsider spéculatif, 📋 Chance régulière,
  🎲 Coup de poker, 📉 Second choix.
- **Sélections par pari** rétablies (mêmes tailles que l'origine) : Quinté+ 8 chevaux avec champ réduit (2 bases +
  associés), Tiercé 5, Quarté+ 6, Trio 4, 2 sur 4 3, couplés sécurité / spéculatif / placé / ordre, simple base et
  outsider, Multi en 4 à 7, Mini Multi, Super 4 ; « Sélection prioritaire » hors Quinté. Seulement les paris proposés
  sur la course, avec la chance d'obtenir un rapport et un bouton « Mettre dans mon ticket ».

## [2.0.3] — 2026-12-05
### Corrigé (régression par rapport à l'appli d'origine)
- **Pastilles de potentiel 🟢 / 🟠 / 🔴** rétablies sur chaque course, avec exactement la même formule et les mêmes
  seuils que l'appli d'origine (événement Quinté+ / Pick 5, partants, allocation, offre de paris, discipline).
- Quinté+ du jour **mis en avant** en haut du programme, bandeau « Course événement du Quinté+ de ce jour » sur sa page,
  détection aussi par le signal `evenement` du PMU (même règle que l'origine).
### Vérifié
- Heures de départ identiques à l'appli d'origine (heure française), contrôlé sur 20 réunions FR et étrangères.

## [2.0.2] — 2026-12-05
### Ajouté
- `CHANGELOG.md` (ce fichier), base de connaissances `docs/BASE_DE_CONNAISSANCES.md`, `AGENTS.md` complet.

## [2.0.1] — 2026-12-05
### Ajouté
- Version incrémentée automatiquement à chaque commit (hook git).
- Caches de l'appli mobile nommés d'après la version : chaque mise à jour remplace l'ancienne interface sur les téléphones.

## [2.0.0] — 2026-12-04 / 05 (première version v2)
### Ajouté
- Client PMU robuste (limite de débit, réessais), archive brute compressée, base SQLite structurée.
- Historique 12 mois ; statistiques chevaux / jockeys / entraîneurs calculées **sans fuite** (jours antérieurs seulement).
- Modèle de probabilités par discipline, **adopté seulement s'il bat le marché** sur des courses jamais vues.
- Variables ferrure (déferré partiel, déferré des 4 pieds pour la 1re fois) et mouvement de cote depuis le matin.
- Chances **placé** par cheval et **chances de chaque ticket** (Harville escompté calibré sur nos arrivées).
- Ticket : uniquement les paris réellement proposés sur la course ; ajout Trio ordre, Mini Multi ; bonus Quarté+/Quinté+.
- Collecteur autonome : programme, cotes à 30/10/3 min, pronostic figé à 3 min, arrivées et rapports, rattrapage nocturne,
  réentraînement hebdomadaire, téléchargement des seuls jours manquants au démarrage.
- Bilan honnête (appli / favori / sous-cotés) sur les pronostics figés avant départ.
- Appli mobile installable (PWA) : Courses, Ticket, Bilan, Santé ; mode hors ligne.
- Sauvegardes : quotidienne dans le volume (7 copies), copie hors volume (30 copies), option **Nextcloud** réglable dans
  l'onglet Santé (test en bandeau vert / rouge).
- Docker (web + collecteur), `install.sh`, `update.sh` (sans cache + nettoyage), `nettoyage.sh`, `backup.sh`.
- Tests automatiques (50), README, guide de déploiement (Proxmox, Portainer, Tailscale).
### Corrigé (par rapport à l'appli d'origine, voir l'audit)
- Podium calculé avec `nombrePlaces` ; gains de l'année perdus ; Multi 5 mal jugé ; cotes post-départ dans le bilan ;
  « Quinté 48,7 % » gonflé par des sélections = tout le champ ; score sans valeur au-delà de la cote.
### Retiré
- Aide à la mise (budget / Kelly) : l'appli reste centrée sur la sélection des chevaux.
