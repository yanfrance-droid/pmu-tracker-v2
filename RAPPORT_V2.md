# Rapport final — PMU Tracker v2 (5 décembre 2026)

> Sections 1 à 6 : bilan du lancement (version 2.0.x initiale). Section 7 : études ajoutées le 5 décembre au soir
> (version 2.0.22). Les chiffres à jour du modèle sont dans l'appli (onglets Bilan et Santé).

Toutes les mesures ci-dessous sont faites sur des **courses que le modèle n'avait jamais vues** (les 30 % les plus
récentes, fin août → 3/4 décembre 2026), après apprentissage sur les 70 % plus anciennes. Aucun jeu réel : les
rendements sont théoriques (1 € par pari ou par combinaison, rapports officiels PMU).

## 1. Données

- 12 mois téléchargés : 4 décembre 2025 → 5 décembre 2026, 367 jours, **0 erreur**.
- 20 572 courses, dont 20 312 avec arrivée officielle : plat 9 565, trot attelé 8 501, trot monté 1 088,
  haies 827, steeple-chase 511, cross 80.
- Archive brute ≈ 190 Mo, base ≈ 160 Mo (≈ 350 Mo par an au total).

## 2. Le modèle (chance de victoire de chaque cheval)

| Famille | Statut | Courses de test | N°1 de l'appli gagne | Favori gagne | Gain prouvé sur le marché |
|---|---|---|---|---|---|
| Trot (attelé + monté) | ✅ **Adopté** | 2 811 | 33,9 % | 34,5 % | oui (IC 95 % entièrement > 0) |
| Plat | Non adopté → cotes | 2 637 | 31,5 % | 31,2 % | non |
| Obstacle | Non adopté → cotes | 420 | 31,0 % | 32,6 % | non |

Lecture honnête : en trot, le modèle **estime mieux les chances de tous les chevaux** que les cotes seules (mesure de
log-vraisemblance), mais son n°1 ne gagne pas plus souvent que le favori. Ce n'est pas une machine à gagner : c'est une
meilleure carte des chances. En plat et en obstacle, l'appli affiche les probabilités du marché et le dit.

Pour comparaison, l'ancienne appli : son n°1 gagnait 26,6 % des courses (audit), contre 34,0 % pour le favori.

## 3. La note historique (sans regarder la cote)

| Famille | N°1 de l'historique gagne | Favori | Top 3 historique | Top 3 favori |
|---|---|---|---|---|
| Trot | 27,3 % | 34,5 % | 54,1 % | 62,0 % |
| Plat | 23,1 % | 31,2 % | 54,3 % | 62,8 % |
| Obstacle | 26,7 % | 32,6 % | 57,1 % | 67,9 % |

L'historique seul fait moins bien que les parieurs (comme l'ancienne appli) : c'est un **second avis**, affiché avec
ces chiffres. Depuis la 2.0.25, au trot, il tient compte des chronos récents comparés au lot : son n°1 gagne 28,0 % au
lieu de 27,3 % et finit dans les 3 premiers 54,9 % au lieu de 54,1 % (le calcul des chances, lui, n'y gagne rien de
sûr et reste inchangé). Depuis la 2.0.26, cette question est reposée **chaque lundi** : l'appli teste la formule
avec et sans chronos sur les courses récentes jamais vues, et n'adopte les chronos que si le gain devient sûr.

**La corde au trot autostart (2.0.27).** Jusque-là ignorée alors que le PMU la fournit. Les n°4 à 6 derrière
l'autostart sont la place la plus sous-estimée (×1,10 / ×1,15 face à la cote), les n°2-3 et la 2ᵉ ligne sont surjoués.
Ajoutée à la note historique et au test du lundi : **retenue dès le premier essai** dans le calcul des chances (gain
sûr sur les courses récentes), avec des repères 🔎/⚠️ sur la carte des chevaux. L'étude drivers/écuries montre aussi
que le changement de driver compte plus que son nom (non intégré pour l'instant).

**Le déferrage (2.0.28).** Le cheval **regarni** (ferré alors qu'il courait déferré) est le piège le plus net de
toutes les études : placé environ 1 fois sur 10, et 20 à 25 % moins souvent que sa cote ne l'annonce. À l'inverse, un
nouveau déferrage chez un entraîneur qui déferre rarement est un signal fort (×1,29 / ×1,57, sur peu de cas). Les deux
sont affichés en repères et testés chaque lundi dans le calcul des chances (pas encore retenus : gain tout juste à la
limite au premier essai).

**Âge, poids, sexe, météo, terrain (2.0.29).** Règle : un paramètre n'entre que s'il apporte une plus-value prouvée
sur des courses jamais vues. Vieux cheval, poids léger, aptitude au terrain ou à la pluie, déferrage selon la météo :
**aucune plus-value** (l'âge et le poids porté sont déjà dans le calcul ; un déferré se place 28 % du temps qu'il
pleuve ou non). Seule « femelle face aux mâles » améliore un peu la note 📚 Historique en plat (n°1 gagnant 23,1 →
23,3 %) ; elle y est testée chaque lundi dans chaque discipline et n'est gardée que si le gain reste sûr. Quand son n°1 n'est pas parmi les 3 favoris, il gagne 7 % en trot, 8 % en plat, 19 % en obstacle.

## 4. Suivi des sélections par pari (reconstitué, 5 965 courses depuis le 21 août)

Rendement pour 1 € par combinaison (le PMU reprend environ 15 à 30 % des mises : un rendement négatif est la norme).

| Sélection | Courses | Touchées | Rendement | Mêmes paris sur les favoris |
|---|---|---|---|---|
| Quinté+ 8 chevaux (champ total) | 105 | 71 % | −45 % | 72 % · −48 % |
| Tiercé 5 chevaux | 105 | 23 % | −17 % | 22 % · −26 % |
| Quarté+ 6 chevaux | 263 | 42 % | −12 % | 41 % · −13 % |
| Trio 4 chevaux | 4 068 | 22,5 % | −16 % | 22 % · −19 % |
| 2 sur 4 (3 chevaux) | 2 932 | 64 % | −14 % | 64 % · −14 % |
| Couplé gagnant sécurité | 4 204 | 15 % | −10 % | 15 % · −13 % |
| Couplé placé sécurité | 4 206 | 28 % | −7 % | 28 % · −9 % |
| Simple gagnant (base) | 4 649 | 32 % | −10 % | 32 % · −9 % |
| Simple placé (base) | 4 649 | 60 % | −5 % | 61 % · −5 % |
| Simple placé (outsider) | 4 649 | 33 % | −15 % | (favori 61 % · −5 %) |

Ce qu'on en retient :
- En **trot** (modèle adopté), les sélections de l'appli font un peu mieux que les favoris sur la plupart des paris
  (Trio −6 % contre −12 %, couplé gagnant −2 % contre −8 %), sans écart prouvé à ce jour.
- En plat et obstacle, l'appli classe par les cotes : ses sélections sont celles des favoris (normal).
- Le **degré de confiance 🟢** tient ses promesses : les courses « vertes » sont nettement plus souvent touchées
  (ex. simple placé 69 % en 🟢 contre 40 % en 🔴, rendement +1 % contre −19 %).
- Le **Quinté+ en 8 chevaux** (56 combinaisons) touche souvent un petit bonus mais coûte trop cher : −45 %.
  Le champ réduit (2 bases + associés) est plus raisonnable à jouer.
- Aucune sélection n'est rentable de façon prouvée : l'appli aide à **choisir**, elle ne garantit pas de gagner.

## 5. Ce qui a été corrigé cette nuit

- Les rapports officiels qui partagent une même combinaison s'écrasaient en base (Quinté+ ordre remplacé par le
  désordre, Multi en 4/5/6/7 confondus). Corrigé (table `rapports_detail`), rechargé automatiquement depuis l'archive.

## 6. À faire de ton côté

1. Relire puis publier sur GitHub (`git push`) : je ne l'ai pas fait.
2. Sur le serveur : `./install.sh --seed` (premier démarrage) ; ensuite `./update.sh` pour chaque mise à jour.
3. Ouvrir l'appli via Tailscale (HTTPS) sur le téléphone, puis « Ajouter à l'écran d'accueil ».
4. Onglet Sauvegarde : régler la sauvegarde Nextcloud, jours et heure compris (bandeau vert = OK).
5. Sur toute autre copie du dépôt : `git config core.hooksPath .githooks` (version automatique à chaque commit).

Le suivi **en direct** démarre dès que le collecteur tourne sur le serveur : chaque course y sera ajoutée 3 min avant
le départ, puis évaluée après l'arrivée.

## 7. Études sur l'historique (décembre 2026)

Question de départ : « puisqu'on a un an d'historique, ne peut-on pas trouver les courses ou les chevaux qui valent le
coup ? ». Deux recherches, avec la même règle : **chercher sur une période, contrôler sur une autre jamais regardée**,
et ne retenir que ce qui reste gagnant avec une marge de sécurité (IC 95 % entièrement positif). Scripts en lecture
seule : `outils/etude_niches.py`, `outils/etude_signaux_outsiders.py`.

**Le constat de base** (215 000 partants, simple gagnant) :

| Cote | Part des victoires | Rendement |
|---|---|---|
| ≤ 3 (favoris) | 26 % | −12 % |
| 3 à 6 | 32 % | −11 % |
| 6 à 10 | 21 % | −11 % |
| 10 à 20 | 13 % | −16 % |
| 20 à 50 | 6,5 % | −24 % |
| > 50 (tocards) | 1,4 % | −43 % |

Une course sur cinq est gagnée par un cheval à plus de 10 contre 1, mais jouer les outsiders « en général » est le pire
choix : le public les surjoue.

**Niches** (types de course × pari, sélections de l'appli ou des favoris, 5 965 courses, 1 958 cases) : 6 cases
« sûres », soit ce que le hasard produit avec autant d'essais. La meilleure (couplé gagnant des 2 favoris en trot 🟢,
+24 % sur 489 courses) perd **20 % sur les 1 152 courses** des 8 mois plus anciens. **Aucune niche prouvée.**

**Signaux sur les outsiders** (100 620 chevaux à 10–50 contre 1, 21 signaux et leurs paires) : aucun signal sûr.
Quelques-uns perdent moins que la moyenne des outsiders (−20 %) : cote en baisse de 30 % depuis la cote de référence (−14 / −6 %),
déferré alors qu'il ne l'était pas (−9 / −14 %), descente de catégorie (−11 / −9 %), entraîneur en forme sur 30 jours
(−17 / −6 %). Les signaux visibles de tous sont **surjoués** : avis PMU positif (−28 / −34 %), placé à sa dernière
course (−26 / −33 %).

**Ce qui en est fait dans l'appli** (2.0.22) : un 💡 conseil par course (simple placé et couplé placé perdent le
moins ; Mini Multi, Quinté+ et couplé ordre le plus) et des repères 🔎/⚠️ sur les outsiders, formulés comme des
tendances, jamais comme des promesses de gain.

**Suite des études (2.0.24) : dénicher la grosse cote placée.** Au moins un outsider (≥ 10 contre 1) finit dans les
3 premiers dans 81 % des courses, mais il y en a 8 par course en moyenne : pris au hasard, un outsider se place
16 fois sur 100. Les indices utiles, à cote égale : la vitesse déjà montrée au trot (top 3 des réductions km du lot,
×1,15 environ), la cote en baisse depuis la cote de référence (~30 min avant), le déferrage nouveau. Une vitesse corrigée (piste, distance,
départ) ne fait pas mieux que la réduction brute. En combinant tout, l'outsider désigné se place 28 fois sur 100,
contre 27 pour le simple « outsider le moins coté » : **la foule voit presque tout**. Les « délaissés par les
parieurs » gagnent exactement autant que leur cote l'annonce. Pour un joueur occasionnel, le pari le plus sûr reste
le simple placé sur le favori au trot (placé 61 fois sur 100, perte moyenne 1 % ; gagnant après 10 paris 47 fois sur
100).

**Ce qui en est fait dans l'appli** (2.0.24) : l'encadré 🎯 « Pari qui perd le moins » (simple placé sur le favori,
avec ses chiffres) et le repère 🔎 « Parmi les plus rapides du lot ».

**Pour aller plus loin** : 3 à 5 ans d'historique permettraient de trancher les signaux rares ; les vrais pronostics
accumulés dans le Bilan confirmeront (ou non) ces chiffres sur les courses réellement suivies.

