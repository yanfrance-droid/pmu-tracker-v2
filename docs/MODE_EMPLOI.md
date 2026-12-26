# Mode d'emploi — PMU Tracker v2

L'appli aide à **choisir les chevaux**. Elle ne s'occupe pas des mises et **ne garantit aucun gain** : elle dit
honnêtement, chiffres à l'appui, quand elle fait mieux que le favori et quand elle ne fait pas mieux.

Installation sur le serveur : voir le [guide de déploiement](GUIDE_DEPLOIEMENT.md).
Tous les paramètres sur lesquels l'appli se base, et la mise à jour des drivers et entraîneurs : voir la
[section 9](#9-sur-quoi-lappli-se-base--tous-les-paramètres).

---

## 1. Installer l'appli sur le téléphone

Ouvrez l'adresse de l'appli (à la maison `http://IP-DU-SERVEUR:8502`, dehors l'adresse Tailscale en `https://…`), puis :

- **iPhone (Safari)** : bouton Partager → **Sur l'écran d'accueil** ;
- **Android (Chrome)** : menu ⋮ → **Installer l'application**.

L'icône s'utilise ensuite comme une appli. Sans réseau, la dernière page vue reste consultable (bandeau « hors ligne »).

Cinq onglets en bas, à portée de pouce : **Courses**, **Ticket**, **Bilan**, **Sauvegarde**, **Santé**.

**Sur ordinateur** (écran large et souris), la même adresse s'affiche en mise en page de bureau : menu à gauche,
contenu en colonnes, et l'onglet **Courses en deux volets**. La liste des courses reste à gauche et la course choisie
s'affiche à droite : on passe d'une course à l'autre d'un clic, sans bouton retour. Les données et le ticket sont les
mêmes ; sur une tablette tactile, c'est la mise en page téléphone.

---

## 2. Courses

<p align="center"><img src="captures/01_programme.png" width="230" alt="Programme du jour"> <img src="captures/02_course.png" width="230" alt="Page d'une course"> <img src="captures/03_chevaux.png" width="230" alt="Chevaux d'une course"></p>

### Le programme du jour

- Flèches ◀ ▶ ou calendrier pour changer de jour.
- **⭐ Quinté+ du jour** en haut : un appui ouvre directement la course.
- Une ligne par réunion (R1, R2…), puis une ligne par course : heure de départ (heure française, même pour
  l'étranger), discipline, distance, nombre de partants.
- **Pastille de potentiel** de la course (même formule que l'ancienne appli) :
  🟢 haut potentiel · 🟠 intermédiaire · 🔴 faible. Elle tient compte du Quinté+, du nombre de partants,
  de l'allocation, des paris proposés et de la discipline.

### La page d'une course

En haut : heure, discipline, distance, terrain, allocation, bandeau **Quinté+** le cas échéant, et :

- **Degré de confiance** : 🟢 Élevé (bases solides, course lisible) · 🟡 Moyen (bataille entre favoris) ·
  🔴 Spéculatif (course très ouverte). Le suivi de l'onglet Bilan montre que les courses 🟢 sont nettement plus
  souvent touchées que les 🔴.
- Le **message du modèle** : soit « probabilités du modèle (validé) », soit « probabilités du marché » quand le modèle
  ne fait pas mieux que les cotes pour cette discipline (aujourd'hui : modèle validé en **trot**, marché en plat et
  obstacle).
- **⏳ Cotes pas encore publiées** (courses de demain ou des jours suivants, parfois tôt le matin) : ce bandeau
  remplace le message du modèle. Les cotes du PMU n'apparaissent qu'à l'approche de la course ; sans elles, l'appli
  ne donne ni « Gagnant » ni « Placé » (affichés « – ») et pas de sélections. Les chevaux sont alors rangés d'après
  leur **📚 Historique**. Revenez le jour de la course pour les chances et les sélections.

- **💡 Conseil** (avant le départ) : quels paris perdent le moins sur ce type de course, d'après l'historique.
  🟢 lisible : simple placé et couplé placé sur les premiers de l'appli ; 🟡 disputée : jouer petit ; 🔴 très ouverte :
  même les favoris y perdent beaucoup. Aucun pari n'est gagnant à coup sûr : le conseil dit seulement où l'on perd le
  moins.

- **🎯 Pari qui perd le moins** (avant le départ, quand les cotes sont publiées) : le **simple placé sur le favori des
  parieurs**, nommé avec son numéro. L'encadré rappelle ce qu'il a donné sur l'année d'historique (au trot, il finit
  dans les 3 premiers **61 fois sur 100**, pour une perte moyenne d'environ **2 %** des mises ; en plat 60 fois sur
  100 et −9 % ; en obstacle 61 fois sur 100 et −6 %) et la chance d'être placé que l'appli lui donne pour cette
  course. C'est le pari le moins coûteux, pas un pari gagnant.

- **Les 4 premiers selon…** : trois lignes de numéros pour voir d'un coup d'œil qui pense quoi.

  | Ligne | Les 4 chevaux classés en tête par… |
  |---|---|
  | ⭐ Favoris | la cote, la plus petite d'abord : ce que joue la foule |
  | 🎯 Appli | la chance « Gagnant x % » de l'appli (cote corrigée par la valeur du cheval) |
  | 📚 Historique | la note 📚 Historique, la valeur des chevaux seule, sans la cote |

  - **Entouré d'or** : cheval absent des 4 favoris des parieurs. Sur la ligne 📚 Historique, ce sont les chevaux que
    l'historique remonte et que la foule délaisse : **l'avis qui diffère des autres**.
  - **Fond vert** (course terminée) : cheval arrivé dans les 3 premiers.
  - Une phrase dessous résume : « l'appli classe comme les parieurs », ou quel cheval l'historique remonte.
  - Touchez un numéro : la page descend jusqu'à la carte de ce cheval.
  - En plat et en obstacle (formule non adoptée), les lignes ⭐ et 🎯 sont identiques : l'appli affiche les chances des
    cotes. Sans cotes publiées, seule la ligne 📚 Historique est remplie.
  - Sur quel rang se fier, en moyenne : Bilan → 🔢 Les 4 premiers du classement.

Puis, pour chaque cheval (du plus probable au moins probable ; selon l'historique quand les cotes manquent) :

| Élément | Signification |
|---|---|
| **Rôle** | 🛡️ Base solide · ⚡ Challenger · 💣 Outsider spéculatif · 📋 Chance régulière · 🎲 Coup de poker · 📉 Second choix |
| **Gagnant x %** | chance de gagner la course |
| **Placé y %** | chance de finir dans les places payées : les 3 premiers à partir de 8 chevaux déclarés, les 2 premiers de 4 à 7. Un non-partant ne change rien : avec 8 déclarés et 7 au départ, 3 places sont payées. Au trot et en plat, le chiffre est corrigé d'après les arrivées réelles |
| **📚 Historique** | chance selon l'historique seul, **sans regarder la cote** (forme, carrière, jockey/entraîneur, ferrure… et, au trot, les chronos récents comparés au reste du lot), et son rang |
| **Délaissé par les parieurs** | dans le top 3 de l'historique mais au-delà du 5ᵉ rang des cotes : un cheval à regarder |
| **Sous-coté / Surcoté** | selon le modèle, la cote paie plus (ou moins) que le risque réel (seulement si le modèle est validé). **Sous-coté est masqué** tant que l'appli n'a pas prouvé que ces chevaux rapportent : au 27 décembre 2026, ce n'est pas le cas |
| **▼ / ▲ x %** | la cote a baissé (cheval joué) ou monté par rapport à la cote de référence du PMU, relevée environ 30 minutes avant le départ |
| **Cote** | cote PMU en direct, et cote « tabac » en dessous |

**Repères** tirés d'études sur l'année d'historique. Ce sont des tendances mesurées, **pas des promesses**. Au trot
avec départ autostart, la place derrière l'autostart (« autostart n°x » sur la carte) concerne **tous les chevaux** :

| Repère | Ce que dit l'historique |
|---|---|
| 🔎 **Bien placé à l'autostart** (n°4 à 6) | la place la plus sous-estimée : ils gagnent 10 à 15 % plus souvent que leur cote ne l'annonce |
| ⚠️ **Corde 2-3 surjouée** | les parieurs croient la corde idéale ; ces chevaux restent souvent enfermés et gagnent moins souvent que leur cote ne l'annonce |
| ⚠️ **2ᵉ ligne à l'autostart** (n°10 et plus) | vrai handicap : placés 15 à 19 fois sur 100, contre environ 30 en 1ʳᵉ ligne |
| ⚠️ **Regarni** (trot) | ferré alors qu'il courait déferré à sa dernière course : placé environ 1 fois sur 10, et la foule le surjoue nettement |
| 🔎 **Déferré pour le jour J** (trot) | déferré alors qu'il ne l'était pas, chez un entraîneur qui déferre rarement : il « vise » cette course (effet fort, mesuré sur peu de cas) |

Les autres repères concernent les outsiders (cote de 10 à 50) et les tocards (au-delà de 50) :

| Repère | Ce que dit l'historique |
|---|---|
| 🔎 **Cote en forte baisse** (−30 % par rapport à la cote de référence du PMU, environ 30 minutes avant le départ) | ces outsiders gagnent un peu plus souvent que les autres |
| 🔎 **Déferré pour l'occasion** | déferré alors qu'il ne l'était pas à sa dernière course : un peu favorable |
| 🔎 **Entraîneur en forme** (≥ 20 % de victoires sur 30 jours) | un peu favorable |
| 🔎 **Parmi les plus rapides du lot** (trot) | une des 3 meilleures réductions kilométriques récentes de la course : à cote égale, ces outsiders finissent dans les 3 premiers environ 15 % plus souvent |
| ⚠️ **Souvent surjoué** | avis PMU positif ou placé à sa dernière course : tout le monde le voit, il gagne **moins** souvent que sa cote ne l'annonce |
| ⚠️ **Tocard surjoué** | cote au-delà de 50 : les plus surjoués de tous (−43 % en moyenne) |

Même avec un 🔎, jouer un outsider reste perdant en moyenne : le repère dit seulement qu'il est « moins mal coté ».
Le détail de chaque repère est dans la fiche du cheval.

Un appui sur un cheval ouvre sa fiche : points forts, points de vigilance, musique décodée, dernières courses connues,
entraîneur, âge.

Le bouton **+** ajoute le cheval au ticket.

### Les trois boutons de la page

- **🎯 Sélections par pari** : les chevaux proposés pour chaque pari réellement ouvert sur la course
  (Quinté+ 8 chevaux avec champ réduit « 2 bases + associés », Tiercé 5, Quarté+ 6, Trio 4, 2 sur 4, couplés,
  simples, Multi, Super 4…), avec la chance d'obtenir un rapport et un bouton **Mettre dans mon ticket**.
  Ce bouton n'apparaît pas tant que les cotes ne sont pas publiées.
- **💡 Favoris & mouvements du marché** : les 3 favoris (cotes PMU.fr et tabac, poids, driver, musique, ferrure)
  et les 3 chevaux les plus soutenus (plus forte baisse par rapport à la cote de référence du PMU, relevée
  environ 30 minutes avant le départ).
- **📚 Ce que dit l'historique** : le classement selon l'historique seul, comparé au rang des cotes, avec sa
  fiabilité mesurée (sur 12 mois, le n°1 de l'historique gagne moins souvent que le favori : c'est un second avis).

### Actualisation

- La page d'une course se met à jour **toute seule chaque minute** jusqu'à l'arrivée (cotes, non-partants, arrivée).
- Le bouton **⟳** en haut à droite actualise tout de suite.
- Dans les deux cas, vous **restez où vous êtes** : panneaux ouverts, fiches dépliées et position dans la page sont gardés.

---

## 3. Ticket

<p align="center"><img src="captures/04_selections.png" width="230" alt="Sélections par pari"> <img src="captures/05_ticket.png" width="230" alt="Mon ticket"></p>

1. Ajoutez des chevaux avec **+** (ou « Mettre dans mon ticket » depuis les sélections).
2. Choisissez le pari : seuls ceux **proposés sur cette course** sont listés.
3. L'appli affiche la **chance d'obtenir un rapport** (avec le détail ordre / désordre / bonus) et le nombre de
   combinaisons. Au Quinté+, le bonus 4 sur 5 compte : il suffit de 4 chevaux parmi les 5 premiers.
4. Les numéros s'affichent **en très gros** pour les dicter ou les montrer au comptoir.

---

## 4. Bilan : l'appli tombe-t-elle juste ?

<p align="center"><img src="captures/06_bilan.png" width="230" alt="Bilan"> <img src="captures/07_bilan_paris.png" width="230" alt="Bilan par pari"></p>

**Une seule question : si je suivais le n°1 de l'appli, gagnerais-je plus souvent qu'en jouant le favori du PMU**
(la plus petite cote) ? Le Bilan ne parle pas de la course du jour : c'est le **carnet de notes** de l'appli.

Il y a deux façons de la noter, l'une sous l'autre :

**1. 📅 Les vrais pronostics, depuis l'installation** (en haut)
Notés 3 minutes avant chaque départ sur votre serveur, sans pouvoir être changés, puis comparés à l'arrivée. C'est
la preuve la plus sûre, mais elle se remplit petit à petit (quelques dizaines de courses par jour). Tant qu'il y a
moins de 300 courses, l'appli affiche ⏳ et une jauge : trop tôt pour conclure, regardez l'examen en attendant.
Boutons 7 jours / 30 jours / 90 jours / Tout pour la période. « Voir le détail » ouvre les cartes n°1 de l'appli,
favori, chevaux sous-cotés, et le tableau des dernières courses (gagnant en vert).

**2. 📚 L'examen sur l'historique** (des milliers de courses dès le premier jour)
On cache à l'appli les derniers mois de l'année d'historique téléchargée, puis on lui demande de pronostiquer ces
courses **sans connaître les résultats**, et on corrige. Refait chaque lundi.
- Grande phrase : « Son n°1 a gagné **33 %** des courses, le favori **33 %** : pareil que le favori. »
- Tableau par discipline (Trot, Plat, Obstacle, Toutes) : % de courses gagnées par le n°1 de l'appli et par le
  favori (Trot = attelé + monté ; Obstacle = haies + steeple-chase + cross), et un verdict 🟢 mieux · 🟡 pareil · 🔴 moins bien (écart de plus d'un point).
- ⚠️ **Ses chiffres sont un peu flatteurs** : il utilise les cotes finales, connues seulement au départ. En vrai, il faut
  choisir avant, et les cotes bougent encore beaucoup à la fin. En décembre 2026, sur 1 178 vraies courses, le favori
  choisi 3 minutes avant a gagné environ 3 courses de moins sur 100 que le favori des cotes finales. La comparaison entre
  l'appli et le favori reste utile ; les pourcentages, eux, sont trop hauts.

> **Pourquoi « une vingtaine de courses » alors qu'on a un an d'historique ?** L'historique contient les résultats,
> pas de pronostics : l'appli n'était pas installée l'an dernier et n'a rien prévu. C'est comme juger un
> météorologue : il faut ses prévisions faites la veille. L'examen (2) rejoue le passé pour avoir des chiffres tout de
> suite ; les vrais pronostics (1) s'accumulent depuis l'installation.

**3. 🔢 Les 4 premiers du classement : gagnent-ils, se placent-ils ?**
L'appli classe les chevaux 1, 2, 3, 4… Ce tableau dit, **rang par rang**, combien de fois ce cheval finit dans les
**3 premiers** (bouton « Placé ») ou **gagne** (bouton « Gagnant »), à côté du 1er, 2ᵉ, 3ᵉ et 4ᵉ **favori des
parieurs** et du classement **📚 Historique** (la valeur des chevaux seule, sans regarder la cote).


| Colonne | Comment les chevaux sont classés |
|---|---|
| 🎯 **Appli** | par la chance de gagner affichée dans la fiche de course (« Gagnant x % »), qui mélange la cote et la valeur du cheval (forme, jockey, ferrure…) |
| ⭐ **Favoris** | par la cote, la plus petite d'abord (1er favori, 2ᵉ favori…) : ce que jouent les parieurs |
| 📚 **Historique** | par la note 📚 Historique de la fiche : la valeur des chevaux seule (forme, carrière, régularité, jockey et entraîneur sur 90 jours, chronos au trot…), **sans jamais regarder la cote** — le classement « au mérite » |

> **Plat et obstacle (aujourd'hui)** : la formule de l'appli n'a pas encore prouvé qu'elle faisait mieux que les cotes
> (onglet Santé : « 📊 Chances tirées des cotes »). La fiche de course affiche alors les chances des cotes, et le
> classement de l'appli est celui des favoris. Dans **📚 Examen**, la colonne Appli mesure quand même sa propre
> formule, pour voir si elle progresse ; dans **📅 Vrais pronostics**, elle montre ce qui était affiché à l'écran.
> Dans l'appli, « Que veulent dire Appli, Favoris, Historique ? » sous le tableau rappelle tout cela.

- Exemple de lecture : « n°2 · Appli 52 % » = le cheval que l'appli classe 2ᵉ finit dans les 3 premiers 52 fois sur 100.
- En vert : la colonne qui devance les autres d'au moins un point sur ce rang. Phrase en dessous : 🟢 l'appli fait un
  peu mieux que les parieurs en moyenne sur les 4 rangs, 🟡 pareil, 🔴 un peu moins bien (⏳ sous 300 courses).
- Repère « au hasard » : avec 14 partants, un cheval pris au hasard finit dans les 3 premiers environ 21 fois sur 100.
- Boutons 📅 Vrais pronostics (figés avant le départ ; pas de colonne Historique ; affichés d'abord dès 300 courses) /
  📚 Examen (courses jamais vues, refait chaque lundi, un peu flatteur), et Toutes / Trot / Plat / Obstacle.
- Utile pour les jeux à plusieurs chevaux (couplé, trio, 2 sur 4, multi) : on voit jusqu'à quel rang le classement
  reste fiable.

**4. 🎯 Et les sélections par pari ?** La même chose pour les sélections Quinté+, Tiercé, Couplé…, avec les mêmes
deux boutons (📅 Vrais pronostics, 📚 Examen sur l'historique) et un filtre par discipline : % de courses où le pari
a été touché, rendement, comparaison avec le même pari fait sur les favoris (« mieux / pareil / moins bien »). Un appui
sur une carte ouvre la courbe, le résultat selon le degré de confiance 🟢/🟡/🔴, ce qui a été touché, et le verdict
✅ gagnant de façon sûre · ❌ perdant de façon sûre · ❔ impossible de trancher (le hasard peut suffire à l'expliquer).

**Rendement** : ce qu'on aurait gagné ou perdu en misant 1 € à chaque fois. « -8 % » = 8 % des mises perdues. Il est
presque toujours négatif, car le PMU garde 15 à 30 % des mises : comparez-le à celui du favori.

---

## 5. Santé

<p align="center"><img src="captures/08_sante.png" width="230" alt="Santé"></p>

Ce qu'on **regarde** : l'appli fonctionne-t-elle ?

- **Collecteur automatique** : « ✅ En marche » s'il a donné signe de vie depuis moins de 5 minutes. C'est lui qui
  relève les cotes, fige les pronostics 3 min avant chaque départ et récupère les arrivées.
- **Base de données** : nombre de courses connues, pronostics figés et période couverte. Après une installation neuve,
  une ligne « ⏳ Téléchargement de l'historique en cours : x/365 jours » montre l'avancement (≈ 3 h ; l'appli marche
  pendant ce temps).
- **Le calcul des chances (modèle)** : la « formule » de l'appli, qui mélange la cote, la forme, le jockey, la ferrure…
  Chaque lundi, elle est retestée sur les 3 derniers mois de courses qu'elle n'a pas apprises. Pour chaque discipline
  (Trot = attelé + monté ; Obstacle = haies + steeple-chase + cross) :
  - **✅ L'appli calcule ses propres chances** : la formule a passé le test (ses chances sont plus justes que celles
    des cotes) ;
  - **📊 Chances tirées des cotes** : elle n'a pas prouvé qu'elle faisait mieux ; l'appli affiche alors simplement les
    chances données par les cotes.
  - **⏱️ Chronos du trot** : chaque lundi, l'appli essaie aussi la formule avec les chronos (réductions kilométriques).
    « Pris en compte » : elle fait mieux à coup sûr, l'appli s'en sert. « Pas encore pris en compte » : pas de gain
    prouvé pour l'instant ; le test recommence chaque semaine avec plus de courses.
  - **🏁 Place à l'autostart** : même test pour le numéro derrière l'autostart. Au 5 décembre 2026, il est **pris en
    compte** (gain sûr), alors que les chronos ne le sont pas encore.
  - **🔧 Regarni et déferrage jour J** : même test pour la ferrure. Au 5 décembre 2026 : pas encore pris en compte
    (gain tout juste à la limite) ; les repères ⚠️/🔎 s'affichent quand même sur les chevaux concernés.
  - **♀️ Femelle face aux mâles** (chaque discipline) : même test, mais pour la note 📚 Historique. « Prise en compte » :
    elle trie mieux les chevaux sur les courses récentes. Au 5 décembre 2026 : prise en compte en plat seulement.
  - **💎 Badge « Sous-coté »** (trot) : chaque lundi, l'appli vérifie si ces chevaux rapportent vraiment. « Masqué » : pas
    de gain prouvé, le badge n'apparaît pas dans les courses.

    Règle de l'appli : un paramètre qui n'apporte pas de plus-value prouvée n'est pas utilisé.

  Puis : le % de courses gagnées par son n°1, contre le favori, et le rendement de chacun (1 € misé gagnant à chaque
  course).
  **Attention** : « ✅ » ne veut pas dire que son n°1 gagne plus souvent que le favori. Le test regarde si les chances
  de **tous** les chevaux sont plus justes ; l'appli le signale par une ligne 👉 quand son n°1 ne fait pas mieux.
  Les chiffres bruts sont sous « Détails techniques ».
- **Journal** : les derniers événements et erreurs. Chaque nuit : « Sauvegarde et rattrapage effectués » (03:00), puis
  « Sauvegarde envoyée sur Nextcloud » si elle est activée ; le lundi, « Réentraînement ». Une ERREUR isolée suivie
  d'un fonctionnement normal n'est pas grave ; si elle se répète, regardez la ligne du collecteur en haut.
- Le numéro de **version** est en bas de page (sur ordinateur : en bas du menu).

---

## 6. Sauvegarde

Ce qu'on **fait** : copier, restaurer, régler Nextcloud.

- **État des sauvegardes** (en haut) : ✅ si une copie de la nuit a moins d'un jour, ⚠️ sinon (voir alors Santé →
  collecteur). Trois cases : copies **sur le serveur** (x/7) et dans le **dossier externe**
  (x/7, s'il est visible), une par nuit à 3 h ; et **Nextcloud** : dernier envoi ✅ / ❌ (ou « Off »), nombre de copies
  gardées et date du prochain envoi. « 4/7 » se lit « 4 copies présentes sur 7 gardées » ; au-delà, les plus anciennes
  sont effacées. Toutes les copies sont compressées (≈ 55 Mo par année
  d'historique) et vérifiées après écriture.
- **Sauvegarde sur cet appareil** : le bouton **⬇️ Télécharger une sauvegarde maintenant** enregistre une copie à jour
  de la base (historique, sélections figées, suivi) dans les Téléchargements de l'ordinateur ou du téléphone, quand vous
  voulez. Fichier `pmu_sauvegarde_AAAAMMJJ_HHMM.db.gz`, prêt en quelques secondes.
- **♻️ Restaurer une sauvegarde** (bloc à déplier) : remet la base dans l'état d'une copie, sans ligne de commande.
  Choisissez un **fichier** de l'appareil (« Vérifier ce fichier »), une **copie de la nuit** sur le serveur, ou une
  **copie Nextcloud** (« Afficher les copies Nextcloud »). L'appli vérifie la copie et l'affiche à côté de la base
  actuelle (nombre de courses, période, pronostics) : rien ne change tant que vous n'avez pas appuyé sur
  **Restaurer cette copie** puis confirmé. Ensuite :
  - les pronostics figés plus récents que la copie sont **gardés**, et rien de ce que le collecteur écrit pendant
    l'opération n'est perdu ;
  - la base d'avant est gardée en **copie de sécurité** (« Copie de sécurité (avant restauration) » dans la liste) :
    pour annuler, restaurez-la ;
  - les jours manquants sont rechargés tout seuls, puis le modèle est réentraîné (bandeau ♻️, environ 2 minutes).
  - Pour vérifier sans risque qu'une copie est bonne : choisissez-la, regardez sa description, puis **Abandonner**.
- **Sauvegarde automatique sur Nextcloud** : réglage ci-dessous (jours et heure au choix).

---

## 7. Sauvegarde automatique sur Nextcloud (facultative)

<p align="center"><img src="captures/09_sauvegarde.png" width="230" alt="Réglage Nextcloud"></p>

Aux **jours** et à l'**heure** que vous choisissez (par défaut **tous les jours à 03:00**), l'appli envoie dans votre
Nextcloud **une copie complète** de la base, compressée (≈ 55 Mo par année d'historique). Elle garde les **N dernières
copies** (30 par défaut) et supprime les plus anciennes.

- **Jours** : touchez Lun … Dim pour les cocher (vert) ou les décocher ; au moins un jour.
- **Heure** : ex. `03:00`. Si le serveur est éteint à cette heure-là, l'envoi se fait à son retour, le même jour
  (jamais deux fois le même jour).
- Les 7 copies de la nuit sur le serveur (3 h) ne changent pas ; ce réglage ne concerne que Nextcloud.

> « 30 copies » = les 30 derniers envois, pas 30 jours de courses : **chaque copie contient tout l'historique**.
> Une seule suffit pour restaurer ; les autres permettent de revenir en arrière si un problème passe inaperçu.
> Place prise : environ 55 Mo × nombre de copies × années d'historique (30 copies ≈ 1,7 Go la 1ʳᵉ année).
> 7 à 14 copies suffisent largement.

### Étape 1 — Créer un mot de passe d'application dans Nextcloud

**Obligatoire si la double authentification (2FA) est activée** sur votre compte, et conseillé dans tous les cas :
votre mot de passe habituel et le code de votre téléphone **ne marchent pas** pour une appli qui se connecte seule
la nuit. Le mot de passe d'application, lui, ne demande pas de code et se révoque en un clic.

1. Ouvrez Nextcloud dans un navigateur et connectez-vous (avec votre code 2FA si vous en avez un).
2. Avatar en haut à droite → **Paramètres personnels** → **Sécurité**.
3. En bas, section **Appareils et sessions** : tapez `PMU Tracker` dans le champ du nom, puis
   **Créer un nouveau mot de passe d'application**.
4. Nextcloud affiche un **nom d'utilisateur** et un **mot de passe** (5 groupes de 5 caractères, ex.
   `AbCdE-fGhIj-KlMnO-pQrSt-UvWxY`). **Copiez-les tout de suite** : le mot de passe ne sera plus affiché.

### Étape 2 — Régler l'appli

Onglet **Sauvegarde** → **Sauvegarde sur Nextcloud** (l'aide « ❓ Comment faire ? » reprend ces étapes) :

**Le plus simple** : dans Nextcloud, ouvrez le dossier où ranger les sauvegardes, copiez le lien de la barre
d'adresse du navigateur (ex. `http://192.168.0.59:8080/apps/files/files/54804?dir=/Sauvegarde%20BD/Pmu%20Tracker/Auto`)
et collez-le dans la case **Adresse** : à l'enregistrement, l'appli garde l'adresse du serveur
(`http://192.168.0.59:8080`) et met le dossier (`Sauvegarde BD/Pmu Tracker/Auto`) dans la case **Dossier**.

| Champ | Quoi mettre |
|---|---|
| Adresse | l'adresse du serveur Nextcloud, ex. `http://192.168.0.59:8080` ou `https://cloud.exemple.fr` — ou le lien du dossier collé depuis le navigateur (voir ci-dessus). Jamais le nom du dossier seul : l'appli le refuse avec un message. Sur le réseau local (192.168…), `http://` est ajouté tout seul si on l'oublie |
| Utilisateur | le nom d'utilisateur affiché à l'étape 1 — **pas forcément votre e-mail**. En cas de doute : Fichiers → **Paramètres de Fichiers** (en bas à gauche) → WebDAV : l'identifiant est à la fin de l'adresse |
| Mot de passe | le mot de passe d'application (une fois enregistré, il n'est plus jamais affiché) |
| Dossier | `PMU-Tracker` par défaut, ou le chemin voulu avec de vrais espaces, ex. `Sauvegarde BD/Pmu Tracker/Auto` (créé tout seul s'il n'existe pas ; `%20` est compris comme un espace) |
| Copies gardées | 30 par défaut (de 1 à 365) ; **7 à 14 suffisent** |
| Jours de sauvegarde | tous cochés par défaut ; touchez un jour pour le retirer (au moins un) |
| Heure de sauvegarde | `03:00` par défaut |

Puis **Tester** → bandeau **vert** = tout va bien. Cochez **Activer**, **Enregistrer**, et éventuellement
**Sauvegarder maintenant** pour un premier envoi immédiat (il ne prend pas la place d'une copie de la nuit sur le serveur). Le résultat de chaque envoi (✅ vert / ❌ rouge) s'affiche
sous le formulaire et dans le journal.

### En cas de bandeau rouge

| Message | Que faire |
|---|---|
| Identifiants refusés | mot de passe habituel utilisé au lieu d'un mot de passe d'application (cas classique avec la 2FA), ou identifiant ≠ nom d'utilisateur Nextcloud |
| Accès refusé (trop d'essais) | Nextcloud ralentit après plusieurs échecs : attendez quelques minutes, corrigez, retestez |
| Adresse introuvable | adresse ou identifiant faux : prenez l'adresse de la page d'accueil et l'identifiant de l'écran WebDAV |
| Certificat HTTPS refusé | certificat non valide (auto-signé) : utilisez une adresse avec un vrai certificat, ou l'adresse `http://` du réseau local |
| Nextcloud injoignable | le serveur de l'appli n'atteint pas l'adresse (DNS, pare-feu, Nextcloud éteint) |
| Réglage invalide : la case « Adresse » attend l'adresse du serveur | le nom du dossier a été mis dans la case Adresse : mettez-y `http://…:port` (ou collez le lien du dossier) et le dossier dans la case Dossier |
| Réglage invalide : cochez au moins un jour / l'heure doit être de la forme 03:00 | cochez un jour, ou corrigez l'heure |
| Espace plein | quota atteint : libérez de la place ou gardez moins de copies |

**Sécurité** : le mot de passe reste sur votre serveur, n'est jamais réaffiché, et il est effacé automatiquement si vous
changez l'adresse ou l'utilisateur. Pour couper l'accès : Nextcloud → Sécurité → supprimez « PMU Tracker ».

Restaurer une sauvegarde Nextcloud : onglet Sauvegarde → **♻️ Restaurer une sauvegarde** → **Afficher les copies Nextcloud**
→ **Choisir** (voir section 6). Si l'appli ne démarre plus : [guide de déploiement](GUIDE_DEPLOIEMENT.md#5-sauvegardes-et-restauration).

---

## 8. Questions fréquentes

**Combien d'historique l'appli garde-t-elle ?** Tout, sans limite : 12 mois sont téléchargés à la première
installation, puis chaque jour s'ajoute (≈ 350 Mo de plus par an sur le serveur). Le modèle s'entraîne chaque lundi
sur tout l'historique.

**Pourquoi « Cotes pas encore publiées » sur une course de demain ?** Les cotes du PMU n'apparaissent qu'à
l'approche de la course. Sans cotes, l'appli ne donne ni chances de gain ni sélections (elle ne les inventerait pas) :
les chevaux sont classés d'après leur historique seulement. Revenez le jour de la course.

**Pourquoi les probabilités sont-elles égales aux cotes ?** Le modèle n'est utilisé que s'il fait mieux que les cotes
sur des courses qu'il n'a jamais vues. Sinon l'appli affiche les cotes et le dit (aujourd'hui en plat et en obstacle).

**Comment dénicher la grosse cote qui va se placer ?** Dans 8 courses sur 10 (9 sur 10 à partir de 14 partants), au
moins un cheval à plus de 10 contre 1 finit dans les 3 premiers ; la difficulté est de savoir lequel (il y en a 8 en
moyenne par course). Pris au hasard, un outsider se place 16 fois sur 100. Les repères 🔎 aident un peu : au trot,
privilégiez un outsider entre 10 et 20 contre 1, **parmi les plus rapides du lot**, dont la cote baisse dans la
dernière demi-heure ; évitez ceux qui reviennent d'une longue absence ou montent de catégorie. On atteint alors environ 28 fois sur
100, mais la cote seule en donne déjà 27 : les parieurs voient presque tout. Les « délaissés par les parieurs » gagnent
autant que leur cote l'annonce, pas plus.

**Les drivers et les écuries comptent-ils ?** Le % de victoires du driver et de l'entraîneur sur 90 jours est dans le
calcul, mis à jour chaque jour. Une étude montre que ce qui compte surtout, c'est le **changement** : un driver qui
réussit mieux que le précédent est un bon signe (au trot, environ 10 % de victoires en plus à cote égale) ; un grand
driver qui prend un outsider est un piège (la foule le surjoue). Les chevaux « en écurie » (deux chevaux du même
propriétaire couplés) sont un peu surjoués. Comment ces statistiques se mettent à jour : voir la
[section 9](#comment-se-mettent-à-jour-les-drivers-jockeys-entraîneurs-et-écuries).

**Le déferrage est-il pris en compte ?** Oui : déferré des 4 pieds, déferré partiel, et premier déferrage des 4 pieds
entrent dans le calcul. Deux repères s'y ajoutent au trot : ⚠️ **Regarni** (le cheval était déferré la dernière fois
et ne l'est plus : très mauvais signe, et la foule ne le voit pas assez) et 🔎 **Déferré pour le jour J** (un
entraîneur qui déferre rarement le fait pour cette course). La ferrure est relue chaque minute avant le départ.

**Je ne joue que de temps en temps : est-ce différent ?** La moyenne de chaque pari est la même, mais le hasard pèse
plus sur peu de paris. Avec le simple placé sur le favori au trot, on finit gagnant environ 47 fois sur 100 après 10
paris, 43 après 100. Avec un tocard (> 50), 24 fois sur 100 après 10 paris, presque jamais après 100.

**Et le Quinté+, les Multi, le Tiercé ?** Plus un pari est combiné, plus le PMU garde une grosse part : en jouant les
favoris toute l'année, on perd environ 4 % au simple placé, 15 % au 2 sur 4, 20 % au trio, 30 à 40 % au Multi et 20 à
60 % au Quinté+, Quarté+ et Tiercé. Au Quinté+, les 5 premiers ne sont dans les 8 favoris qu'une fois sur 5. Surtout,
un seul gros rapport dans l'année fait tout le résultat : une méthode qui paraît gagnante redevient perdante dès qu'on
retire ce coup-là. À jouer comme un loto, avec un petit budget. Les combinés qui perdent le moins : 2 sur 4 en 3
chevaux, trio en 4 (au trot, dans les grands pelotons), Multi en 6 ou 7 plutôt qu'en 4 ou 5.

**Existe-t-il une niche gagnante ?** Pas de façon prouvée. Plus de quinze études ont été faites : presque tout ce qui
se voit est déjà dans la cote. Le pari qui perd le moins est le simple placé sur le favori au trot (environ −1 à
−2 %). Une seule piste sérieuse : 🔎 **Déferré pour le jour J** au trot, qui a gagné nettement plus souvent que sa
cote l'annonçait sur un an, mais son résultat tient à quelques gros rapports ; il faudra un à deux ans pour savoir si
c'est du hasard. Les chiffres sur le passé sont un peu flatteurs (calculés avec les cotes du départ) ; la preuve sans
biais, ce sont les vrais pronostics de l'onglet Bilan.

**L'appli peut-elle me faire gagner à coup sûr ?** Non. Elle aide à choisir et mesure honnêtement sa propre fiabilité
dans l'onglet Bilan. Jouez avec modération.

---

## 9. Sur quoi l'appli se base : tous les paramètres

L'appli ne devine rien : elle compare chaque cheval au reste du lot avec les paramètres ci-dessous, tous tirés des
données du PMU et de l'historique des courses déjà courues (**jamais celles du jour même** : pas de triche avec le
futur). Deux calculs les utilisent :

- **Chances** : le calcul des chances affiché, qui part de la **cote** et la corrige avec l'historique. Il n'est
  utilisé que s'il fait mieux que la cote seule sur des courses qu'il n'a jamais vues (onglet Santé : au 5 décembre
  2026, au **trot** seulement ; en plat et en obstacle, les chances affichées sont celles des cotes).
- **📚 Historique** : la note qui trie les chevaux **sans regarder la cote ni ce que jouent les parieurs**.

Règle de l'appli : **un paramètre n'est utilisé que s'il apporte une plus-value prouvée** sur des courses jamais
vues. Ceux qui sont « testés chaque lundi » ne sont gardés que la semaine où ce gain est sûr (résultat dans Santé).

### Les paramètres utilisés

| Famille | Paramètre | Ce qu'il mesure | Chances | 📚 Historique |
|---|---|---|---|---|
| **Marché** | Cote | chance donnée par les parieurs (cote du moment) | ✅ | ❌ jamais |
| | Mouvement de cote | cote en baisse (cheval « joué ») ou en hausse par rapport à la cote de référence du PMU (environ 30 minutes avant le départ) | ✅ | ❌ jamais |
| **Forme du cheval** (ses courses connues, jusqu'aux 30 dernières) | Nombre de courses connues | cheval connu ou débutant dans nos données | ✅ | ✅ |
| | % de victoires, % de podiums | sa réussite passée (lissée : 1 victoire sur 1 course ne fait pas 100 %) | ✅ | ✅ |
| | Forme récente | ses 5 dernières courses, la plus récente compte le plus | ✅ | ✅ |
| | Repos | jours depuis sa dernière course | ✅ | ✅ |
| | Distance | ses résultats sur une distance proche (± 12 %) | ✅ | ✅ |
| | Hippodrome | ses résultats sur cet hippodrome | ✅ | ✅ |
| | Incidents | disqualifications, arrêts, chutes sur ses 10 dernières courses | ✅ | ✅ |
| **Musique** (6 dernières courses, données PMU) | Forme, victoires, incidents, musique vide | les mêmes idées, lues dans la musique (utile pour un cheval peu connu de nos données) | ✅ | ✅ |
| **Carrière** (données PMU) | % de victoires, % de podiums | sur toute sa carrière | ✅ | ✅ |
| | Gains par course | comparés au reste du lot | ✅ | ✅ |
| **Hommes** | Driver / jockey | son % de victoires sur 90 jours | ✅ | ✅ |
| | Entraîneur | son % de victoires sur 90 jours | ✅ | ✅ |
| | Le driver connaît le cheval | il l'a déjà mené ou monté | ✅ | ✅ |
| **Course** | Âge | âge du cheval | ✅ | ✅ |
| | Poids porté (plat, obstacle) | écart à la moyenne du lot | ✅ | ✅ |
| | Recul (trot) | mètres de recul au départ | ✅ | ✅ |
| | Corde (plat) | numéro de corde | ✅ | ✅ |
| | Œillères | porte des œillères ou non | ✅ | ✅ |
| | Avis PMU | avis positif ou négatif du PMU | ✅ | ✅ |
| **Ferrure** | Déferré des 4 pieds, déferré partiel | ferrure du jour (relue jusqu'au départ) | ✅ | ✅ |
| | Premier déferrage des 4 pieds | jamais vu D4 dans ses courses connues | ✅ | ✅ |
| | Regarni, déferré pour le jour J (trot) | voir les repères ⚠️ / 🔎 | testé chaque lundi : **pas retenu** au 05/12 | ❌ (aucune plus-value) |
| **Vitesse** (trot) | Chronos | meilleure réduction kilométrique des 5 dernières courses de l'année, comparée au lot | testé chaque lundi : **pas retenu** au 05/12 | ✅ |
| **Autostart** (trot) | Place derrière l'autostart | n°2-3, n°4-6, n°9, 2ᵉ ligne | testé chaque lundi : **retenu** au 05/12 | ✅ |
| **Sexe** | Femelle face aux mâles | jument courant contre des mâles ou des hongres | ❌ (aucune plus-value) | testé chaque lundi : **retenu en plat** au 05/12 |

Le poids de chaque paramètre n'est pas fixé à la main : il est **appris chaque lundi** sur les courses connues,
séparément pour chaque famille : **trot** = trot attelé + trot monté (un seul calcul : le monté seul a trop peu de courses, et ce sont souvent les mêmes chevaux) ; **plat** ; **obstacle** = haies + steeple-chase + cross. Le calcul « trot » sert donc surtout à
l'attelé (environ 8 courses de trot sur 9).

### Les paramètres étudiés puis écartés (pas de plus-value prouvée)

Vieux cheval, poids léger en plat (l'âge et le poids sont déjà dans le calcul) ; pose ou retrait des œillères ;
cheval allégé ou alourdi ; météo (pluie, froid, chaleur), y compris avec le déferrage ; aptitude au terrain lourd, à la
PSF, au bon terrain, à la pluie ; chevaux « délaissés par les parieurs » (gagnent autant que leur cote l'annonce).
Changement de driver, grand driver sur un outsider, chevaux en écurie : effets mesurés, **pas encore** dans le calcul.
Non disponibles dans les données du PMU : décharge des apprentis, poids du cheval, terrain au trot.

### Comment se mettent à jour les drivers, jockeys, entraîneurs et écuries

- **Il n'y a pas de liste à tenir à jour.** L'appli lit le nom du driver ou jockey et de l'entraîneur sur chaque
  partant fourni par le PMU. Un nouveau driver est pris en compte **dès sa première course** : son % de victoires part
  d'une valeur moyenne (10 %) et s'ajuste au fil de ses courses (il faut une vingtaine de courses pour que son vrai
  niveau pèse vraiment).
- **Les noms sont uniformisés** : « C.DEMURO », « C. DEMURO » et « c demuro » sont la même personne (accents, points
  et majuscules ignorés). Deux orthographes vraiment différentes d'un même nom restent deux personnes.
- **Chaque jour** : le collecteur récupère les arrivées au fil de la journée ; le % de victoires sur **90 jours**
  glissants est recalculé avec tous les résultats **jusqu'à la veille** (les courses du jour comptent dès le
  lendemain). Les courses de plus de 90 jours sortent du calcul, ce qui suit la forme du moment (un driver qui change
  d'écurie, un entraîneur qui se met à gagner). Le repère « Entraîneur en forme » regarde, lui, les 30 derniers jours.
- **Chaque nuit à 03:00** : rattrapage des 7 derniers jours (arrivées corrigées, courses manquées), puis les
  statistiques sont recalculées si l'historique a changé.
- **Chaque lundi à 04:30** : le calcul réapprend combien chaque paramètre doit peser, et refait les tests de plus-value.
- **Écuries** : pour le PMU, l'« écurie » est seulement la lettre qui couple deux chevaux du même propriétaire dans une
  course. Elle est enregistrée mais n'entre pas dans le calcul (étude : couple un peu surjoué, pas assez net). Le
  propriétaire n'entre pas non plus dans le calcul.
- **Entraîneurs et ferrure** : pour le repère « Déferré pour le jour J », l'appli garde aussi, pour chaque entraîneur,
  la part de ses partants courus déferrés sur **un an**.
