# Mode d'emploi — PMU Tracker v2

L'appli aide à **choisir les chevaux**. Elle ne s'occupe pas des mises et **ne garantit aucun gain** : elle dit
honnêtement, chiffres à l'appui, quand elle fait mieux que le favori et quand elle ne fait pas mieux.

Installation sur le serveur : voir le [guide de déploiement](GUIDE_DEPLOIEMENT.md).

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

Puis, pour chaque cheval (du plus probable au moins probable ; selon l'historique quand les cotes manquent) :

| Élément | Signification |
|---|---|
| **Rôle** | 🛡️ Base solide · ⚡ Challenger · 💣 Outsider spéculatif · 📋 Chance régulière · 🎲 Coup de poker · 📉 Second choix |
| **Gagnant x %** | chance de gagner la course |
| **Placé y %** | chance de finir dans les places payées (3 premiers, 2 de 4 à 7 partants) |
| **📚 Historique** | chance selon l'historique seul, **sans regarder la cote** (forme, carrière, jockey/entraîneur, ferrure…), et son rang |
| **Délaissé par les parieurs** | dans le top 3 de l'historique mais au-delà du 5ᵉ rang des cotes : un cheval à regarder |
| **Sous-coté / Surcoté** | selon le modèle, la cote paie plus (ou moins) que le risque réel (seulement si le modèle est validé) |
| **▼ / ▲ x %** | la cote a baissé (cheval joué) ou monté depuis le matin |
| **Cote** | cote PMU en direct, et cote « tabac » en dessous |

Un appui sur un cheval ouvre sa fiche : points forts, points de vigilance, musique décodée, dernières courses connues,
entraîneur, âge.

Le bouton **+** ajoute le cheval au ticket.

### Les trois boutons de la page

- **🎯 Sélections par pari** : les chevaux proposés pour chaque pari réellement ouvert sur la course
  (Quinté+ 8 chevaux avec champ réduit « 2 bases + associés », Tiercé 5, Quarté+ 6, Trio 4, 2 sur 4, couplés,
  simples, Multi, Super 4…), avec la chance d'obtenir un rapport et un bouton **Mettre dans mon ticket**.
  Ce bouton n'apparaît pas tant que les cotes ne sont pas publiées.
- **💡 Favoris & mouvements du marché** : les 3 favoris (cotes PMU.fr et tabac, poids, driver, musique, ferrure)
  et les 3 chevaux les plus soutenus (plus forte baisse de cote depuis le matin).
- **📚 Ce que dit l'historique** : le classement selon l'historique seul, comparé au rang des cotes, avec sa
  fiabilité mesurée (sur 12 mois, le n°1 de l'historique gagne moins souvent que le favori : c'est un second avis).

### Actualisation

- La page d'une course se met à jour **toute seule chaque minute** jusqu'à l'arrivée (cotes, non-partants, arrivée).
- Le bouton **⟳** en haut à droite actualise tout de suite.
- Dans les deux cas, vous **restez où vous êtes** : panneaux ouverts, fiches dépliées et position dans la page sont gardés.

---

## 3. Ticket

1. Ajoutez des chevaux avec **+** (ou « Mettre dans mon ticket » depuis les sélections).
2. Choisissez le pari : seuls ceux **proposés sur cette course** sont listés.
3. L'appli affiche la **chance d'obtenir un rapport** (avec le détail ordre / désordre / bonus) et le nombre de
   combinaisons.
4. Les numéros s'affichent **en très gros** pour les dicter ou les montrer au comptoir.

---

## 4. Bilan : l'appli tombe-t-elle juste ?

**Le Bilan ne parle pas de la course que vous regardez.** C'est le **carnet de notes** de l'appli sur les courses
passées : il dit si ses pronostics valent quelque chose.

**Comment il est rempli** (tout seul, sans rien jouer) :
1. 3 minutes avant chaque départ, l'appli note son pronostic. Il ne peut plus être changé.
2. Après l'arrivée, elle le compare au résultat et aux vrais rapports du PMU.
3. Elle fait comme si on avait misé **1 €** à chaque fois, pour voir ce que ça aurait rapporté.

**La référence, c'est le favori du PMU** (la plus petite cote) : c'est ce que ferait quelqu'un sans appli. La seule
question qui compte : **l'appli fait-elle mieux que le favori ?**

**Ce que vous voyez, de haut en bas :**
- **7 jours / 30 jours / 90 jours / Tout** : la période regardée.
- **En résumé** : la réponse en une phrase. 🟢 mieux que le favori · 🟡 à peu près pareil · 🔴 moins bien ·
  ⏳ trop tôt pour conclure (moins de 300 courses : le hasard pèse trop). Puis deux chiffres :
  - « le n°1 de l'appli a gagné **34 fois sur 100** ; le favori **35 fois sur 100** » ;
  - « pour 100 € joués, l'appli en aurait rendu **92 €**, le favori **94 €** ».
- **Trois cartes** : 🎯 on mise toujours sur le n°1 de l'appli · ⭐ toujours sur le favori · 💎 seulement sur les
  chevaux « sous-cotés » (la cote paie nettement plus que la chance estimée). Pour chacune : courses jouées, % gagnées,
  et ce qu'on aurait récupéré pour 100 € joués (gagnant, puis placé).
- **Dernières courses** : le n°1 de l'appli et le favori, en vert quand il a gagné, et l'arrivée.
- **🎯 Les sélections par pari ont-elles marché ?** La même chose pour les sélections de chaque pari (Quinté+, Tiercé,
  Couplé…) : % de courses où le pari a été touché, ce qu'on aurait récupéré pour 100 €, et le même pari fait avec les
  favoris (« mieux », « pareil » ou « moins bien que les favoris »). Un appui sur une carte ouvre :
  - la **courbe** : ce qu'on aurait gagné ou perdu au total, course après course ;
  - le résultat selon le **degré de confiance** de la course 🟢/🟡/🔴 (les 🟢 devraient mieux réussir) ;
  - ce qui a été touché (ordre, désordre, bonus…) ;
  - le verdict : ✅ gagnant de façon sûre · ❌ perdant de façon sûre · ❔ impossible de trancher (le hasard peut
    suffire à expliquer le résultat), avec une fourchette probable.
  - **Depuis l'installation** : les courses réellement suivies. **Mois passés (recalculés)** : les mêmes calculs refaits
    sur des courses passées que l'appli n'avait jamais vues, comme si elle avait joué ces jours-là, pour avoir des
    chiffres dès le premier jour.

**Pourquoi presque tout est sous 100 € ?** Le PMU garde 15 à 30 % des mises : en moyenne, on récupère moins que ce
qu'on joue. Ce n'est pas un défaut de l'appli. Ce qui compte, c'est l'écart avec le favori.

Un rappel en haut de page (« Comment lire cette page ? ») résume tout cela.

---

## 5. Santé

Ce qu'on **regarde** : l'appli fonctionne-t-elle ?

- **Collecteur automatique** : « ✅ En marche » s'il a donné signe de vie depuis moins de 5 minutes. C'est lui qui
  relève les cotes, fige les pronostics 3 min avant chaque départ et récupère les arrivées.
- **Base de données** : nombre de courses connues, pronostics figés et période couverte. Après une installation neuve,
  une ligne « ⏳ Téléchargement de l'historique en cours : x/365 jours » montre l'avancement (≈ 3 h ; l'appli marche
  pendant ce temps).
- **Le calcul des chances (modèle)** : la « formule » de l'appli, qui mélange la cote, la forme, le jockey, la ferrure…
  Chaque lundi, elle est retestée sur les 3 derniers mois de courses qu'elle n'a pas apprises. Pour chaque discipline :
  - **✅ L'appli calcule ses propres chances** : la formule a passé le test (ses chances sont plus justes que celles
    des cotes) ;
  - **📊 Chances tirées des cotes** : elle n'a pas prouvé qu'elle faisait mieux ; l'appli affiche alors simplement les
    chances données par les cotes.

  Puis : combien de fois sur 100 son n°1 a gagné, contre le favori, et ce qu'on aurait récupéré pour 100 € misés.
  **Attention** : « ✅ » ne veut pas dire que son n°1 gagne plus souvent que le favori. Le test regarde si les chances
  de **tous** les chevaux sont plus justes ; l'appli le signale par une ligne 👉 quand son n°1 ne fait pas mieux.
  Les chiffres bruts sont sous « Détails techniques ».
- **Journal** : les derniers événements et erreurs.
- Le numéro de **version** est en bas de page (sur ordinateur : en bas du menu).

---

## 6. Sauvegarde

Ce qu'on **fait** : copier, restaurer, régler Nextcloud.

- **État des sauvegardes** (en haut) : ✅ si une copie de la nuit a moins d'un jour, ⚠️ sinon (voir alors Santé →
  collecteur). Trois cases : copies **sur le serveur** (x/7), dans le **dossier externe** (x/30, s'il est visible), et
  état de **Nextcloud** (dernier envoi ✅ / ❌, ou « Off »). Toutes les copies sont compressées (≈ 55 Mo par année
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
- **Sauvegarde quotidienne sur Nextcloud** : réglage ci-dessous.

---

## 7. Sauvegarde quotidienne sur Nextcloud (facultative)

Chaque nuit vers 3 h, l'appli envoie dans votre Nextcloud **une copie complète** de la base, compressée
(≈ 55 Mo par année d'historique). Elle garde les **N dernières nuits** (30 par défaut) et supprime les plus anciennes.

> « 30 copies » = les 30 dernières nuits, pas 30 jours de courses : **chaque copie contient tout l'historique**.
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

Onglet **Sauvegarde** → **Sauvegarde quotidienne sur Nextcloud** (l'aide « ❓ Comment faire ? » reprend ces étapes) :

| Champ | Quoi mettre |
|---|---|
| Adresse | la page d'accueil de votre Nextcloud, ex. `https://cloud.exemple.fr` (l'adresse copiée depuis la barre du navigateur ou l'adresse WebDAV est acceptée et nettoyée) |
| Utilisateur | le nom d'utilisateur affiché à l'étape 1 — **pas forcément votre e-mail**. En cas de doute : Fichiers → **Paramètres de Fichiers** (en bas à gauche) → WebDAV : l'identifiant est à la fin de l'adresse |
| Mot de passe | le mot de passe d'application (une fois enregistré, il n'est plus jamais affiché) |
| Dossier | `PMU-Tracker` par défaut (créé tout seul) |
| Copies gardées | 30 par défaut (de 1 à 365) |

Puis **Tester** → bandeau **vert** = tout va bien. Cochez **Activer**, **Enregistrer**, et éventuellement
**Sauvegarder maintenant** pour un premier envoi immédiat. Le résultat de chaque envoi (✅ vert / ❌ rouge) s'affiche
sous le formulaire et dans le journal.

### En cas de bandeau rouge

| Message | Que faire |
|---|---|
| Identifiants refusés | mot de passe habituel utilisé au lieu d'un mot de passe d'application (cas classique avec la 2FA), ou identifiant ≠ nom d'utilisateur Nextcloud |
| Accès refusé (trop d'essais) | Nextcloud ralentit après plusieurs échecs : attendez quelques minutes, corrigez, retestez |
| Adresse introuvable | adresse ou identifiant faux : prenez l'adresse de la page d'accueil et l'identifiant de l'écran WebDAV |
| Certificat HTTPS refusé | certificat non valide (auto-signé) : utilisez une adresse avec un vrai certificat, ou l'adresse `http://` du réseau local |
| Nextcloud injoignable | le serveur de l'appli n'atteint pas l'adresse (DNS, pare-feu, Nextcloud éteint) |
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

**L'appli peut-elle me faire gagner à coup sûr ?** Non. Elle aide à choisir et mesure honnêtement sa propre fiabilité
dans l'onglet Bilan. Jouez avec modération.
