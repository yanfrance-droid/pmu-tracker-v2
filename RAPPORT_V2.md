# Rapport final — PMU Tracker v2 (5 décembre 2026)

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
ces chiffres. Quand son n°1 n'est pas parmi les 3 favoris, il gagne 7 % en trot, 8 % en plat, 19 % en obstacle.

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
4. Onglet Sauvegarde : régler la sauvegarde Nextcloud (bandeau vert = OK).
5. Sur toute autre copie du dépôt : `git config core.hooksPath .githooks` (version automatique à chaque commit).

Le suivi **en direct** démarre dès que le collecteur tourne sur le serveur : chaque course y sera ajoutée 3 min avant
le départ, puis évaluée après l'arrivée.
