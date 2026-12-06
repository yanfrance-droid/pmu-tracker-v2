# Guide de déploiement — serveur Docker (Proxmox)

Cible : votre hôte Docker existant (ex. 192.168.0.59, VM ou LXC sous Proxmox sur l'EliteDesk).
Ressources constatées : ~150–300 Mo de RAM au total, CPU quasi nul (quelques secondes le lundi pour le réentraînement),
≈ 350 Mo de disque par année d'historique (archive brute ≈ 190 Mo + base ≈ 160 Mo), **sans limite** : rien n'est
jamais effacé, chaque jour s'ajoute.

Utilisation de l'appli au quotidien : voir le [mode d'emploi](MODE_EMPLOI.md).

## 1. Dépôt

Dépôt public : https://github.com/yanfrance-droid/pmu-tracker-v2. `data/` (base, archives, modèles, réglages) est
exclu par `.gitignore` : rien de volumineux ni de personnel n'est publié.

## 2. Installer sur le serveur

```bash
ssh <utilisateur>@192.168.0.59
git clone https://github.com/yanfrance-droid/pmu-tracker-v2.git
cd pmu-tracker-v2
./install.sh                 # port 8502 par défaut (8501 reste libre pour l'ancienne appli)
```

Sans autre option, le collecteur télécharge seul 12 mois d'historique (≈ 3 h, voir section 6) ; l'appli est
utilisable tout de suite et l'onglet Santé affiche l'avancement.

### Option : démarrer avec l'historique déjà téléchargé sur le PC

Évite les ≈ 3 h de téléchargement. Depuis le PC (PowerShell) :

```powershell
scp -r "C:\…\pmu_tracker_v2\data" <utilisateur>@192.168.0.59:~/pmu-seed
```

puis sur le serveur : `./install.sh --seed ~/pmu-seed` (le chemin du dossier copié est obligatoire après `--seed`).

### Option : Portainer

*Stacks → Add stack → Repository* : URL du dépôt, fichier `docker-compose.yml`. Variables facultatives :
`PMU_PORT` (8502), `PMU_HISTORIQUE_JOURS` (365). Portainer construit l'image et démarre les deux services ;
l'historique se télécharge tout seul. Pour mettre à jour : *Pull and redeploy*.

### Mettre à jour

```bash
cd ~/pmu-tracker-v2 && ./update.sh
```
Le script récupère la dernière version (et affiche ce qui change), reconstruit l'image à partir d'une image de base
à jour **sans cache**, redémarre les deux services, puis lance `./nettoyage.sh` : l'ancienne image de l'appli et le
cache de construction sont supprimés, **aucune image n'est gardée en stock**. Les données du volume `pmu_data` sont
conservées. Le nettoyage n'utilise pas `prune -a` : les images de vos autres conteneurs ne sont jamais supprimées.

## 3. Vérifier

- `http://192.168.0.59:8502` → programme du jour ;
- onglet **Santé** : « ✅ En marche » (le collecteur donne signe de vie chaque minute) ;
- `docker compose ps` → `web` et `collector` en `healthy` ;
- `docker compose logs -f collector` → instantanés de cotes, arrivées, amorçage.

## 4. Utiliser sur le téléphone (et l'installer comme une appli)

Sur le Wi-Fi de la maison, `http://192.168.0.59:8502` fonctionne directement dans le navigateur.

Pour **l'installer** (icône sur l'écran d'accueil, plein écran, mode hors ligne) et pour l'utiliser **dehors**
(au point PMU), il faut une adresse **HTTPS**. La solution recommandée, sans ouvrir de port sur votre box :

### Tailscale (gratuit, privé)

1. Installez Tailscale sur le serveur Docker (ou sur un LXC du même réseau) et sur le téléphone, même compte.
2. Dans la console Tailscale : *DNS → activer MagicDNS et HTTPS Certificates*.
3. Sur le serveur :
   ```bash
   sudo tailscale serve --bg 8502
   ```
   → l'appli est disponible sur `https://<nom-machine>.<votre-tailnet>.ts.net`, **uniquement pour vos appareils**.
4. Sur le téléphone, ouvrez cette adresse puis :
   - **iPhone (Safari)** : bouton Partager → « Sur l'écran d'accueil » ;
   - **Android (Chrome)** : menu ⋮ → « Installer l'application ».

Alternative si vous avez déjà un reverse proxy (Nginx Proxy Manager, Traefik, Caddy) avec certificat :
pointez-le vers `http://192.168.0.59:8502`, **en le protégeant** (liste d'accès / authentification).

### Sécurité

L'appli n'a **pas de mot de passe** : ne l'exposez **jamais** directement sur Internet (pas de redirection de port
sur la box). Tailscale ou un proxy authentifié uniquement.

## 5. Sauvegardes et restauration

**Automatique, chaque nuit à 03:00 :**
1. copie compressée de la base dans le volume (`/data/backups`, 7 copies) : protège contre une erreur ou une base abîmée ;
2. copie compressée de la base et du modèle **hors du volume**, dans `PMU_SAUVEGARDE_DOSSIER` (`PMU_SAUVEGARDE_JOURS` copies, **7** par défaut) :
   protège contre la perte du volume. Par défaut `./sauvegardes/quotidiennes` à côté de l'appli.

**« N copies gardées »** = les N dernières nuits, pas N jours de courses : **chaque copie contient tout l'historique**
(≈ 55 Mo compressés par année d'historique : 7 copies ≈ 0,4 Go la 1ʳᵉ année, ≈ 0,8 Go la 2ᵉ, pour chacun des deux
endroits).

**Passer de 30 à 7 copies (installations d'avant la 2.0.35)** : le fichier `.env` créé à l'installation contient encore
`PMU_SAUVEGARDE_JOURS=30`. Sur le serveur :
```bash
cd /root/pmu-tracker-v2 && sed -i 's/^PMU_SAUVEGARDE_JOURS=.*/PMU_SAUVEGARDE_JOURS=7/' .env && docker compose up -d
```
Les copies en trop du dossier externe sont effacées à la sauvegarde de la nuit suivante (les 7 plus récentes restent). Toutes les copies sont compressées (gzip, sans perte) et relues après écriture pour vérifier
qu'elles sont intactes. Une seule copie suffit
pour restaurer ; les autres servent à revenir en arrière.

**Ce qui n'est sauvegardé que dans le volume** : l'archive brute `raw/` (réponses PMU d'origine, ≈ 190 Mo/an). Elle
n'est pas nécessaire pour faire tourner l'appli après une restauration ; elle sert seulement à reconstruire la base à
partir des fichiers d'origine. Pour la protéger aussi : sauvegarde Proxmox de la VM/LXC (vzdump / PBS).

**Pour être protégé d'une panne du disque**, faites pointer ce dossier vers un autre support, par exemple un
partage NAS monté sur l'hôte Docker :
```bash
# exemple : partage NAS monté sur /mnt/nas
mkdir -p /mnt/nas/pmu-tracker && sudo chown 1000:1000 /mnt/nas/pmu-tracker
sed -i 's#^PMU_SAUVEGARDE_DOSSIER=.*#PMU_SAUVEGARDE_DOSSIER=/mnt/nas/pmu-tracker#' .env
docker compose up -d
```
Si la copie externe échoue (dossier absent, droits), l'onglet **Santé** l'affiche dans le journal.
La sauvegarde Proxmox de la VM/LXC Docker (vzdump / PBS) reste la protection la plus complète (archive brute incluse).

**Option Nextcloud (réglée dans l'appli, facultative) :** onglet **Sauvegarde → Sauvegarde sur Nextcloud** (jours et heure au choix, par défaut chaque jour à 03:00)
(pas à pas détaillé, double authentification et messages d'erreur : [mode d'emploi, section 7](MODE_EMPLOI.md#7-sauvegarde-automatique-sur-nextcloud-facultative)).
1. Dans Nextcloud : *Paramètres personnels → Sécurité → Appareils et sessions → Créer un nouveau mot de passe
   d'application* (nom : « PMU Tracker »). **Indispensable avec la double authentification (2FA)** : le mot de passe
   habituel et le code 2FA ne fonctionnent pas pour une connexion automatique.
2. Dans l'appli : adresse du Nextcloud (ou, plus simple, le lien du dossier voulu copié depuis la barre d'adresse du
   navigateur : l'adresse et le dossier sont remplis tout seuls), **nom d'utilisateur** affiché par Nextcloud (pas forcément l'e-mail), ce mot de
   passe d'application, dossier (`PMU-Tracker` par défaut), nombre de copies gardées (30 par défaut, 7 à 14 suffisent), jours et heure d'envoi.
   **Tester**, cocher **Activer**, **Enregistrer**.
3. Chaque nuit à 03:00 la base est compressée et envoyée ; les plus anciennes au-delà du nombre choisi sont supprimées.
   **Sauvegarder maintenant** fait un envoi immédiat (copie temporaire : les copies de la nuit ne bougent pas). Le résultat du dernier envoi s'affiche sous le formulaire ; un échec
   apparaît aussi dans le journal de l'onglet Santé.

Le mot de passe est stocké dans `/data/reglages.json` (hors base), n'est jamais renvoyé par l'appli, et il est effacé si
l'adresse ou l'utilisateur change (il ne peut pas être envoyé vers un autre serveur). Un mot de passe d'application se
révoque à tout moment depuis Nextcloud sans toucher à votre mot de passe principal.

**À la demande :** `./backup.sh` → `sauvegardes/pmu_AAAAMMJJ_HHMM.tar.gz`.

**Sur votre ordinateur ou téléphone, sans ligne de commande :** onglet **Sauvegarde → ⬇️ Télécharger une sauvegarde
maintenant**. Le navigateur enregistre `pmu_sauvegarde_AAAAMMJJ_HHMM.db.gz` (copie à jour de la base, ≈ 55 Mo par
année).

**Restaurer depuis l'appli (recommandé) :** onglet **Sauvegarde → ♻️ Restaurer une sauvegarde**. Trois sources : un fichier
de l'appareil (celui du bouton Télécharger, ou une copie récupérée sur Nextcloud), une copie de la nuit présente sur le
serveur (volume et dossier `sauvegardes/quotidiennes`, monté en lecture seule dans le conteneur web), ou une copie du
dossier Nextcloud (récupérée par le serveur). Déroulé :
1. la copie est **vérifiée** (intégrité SQLite, tables PMU Tracker, aucune vue ni déclencheur, au moins une course) puis
   décrite à côté de la base actuelle ; rien n'est modifié avant confirmation ;
2. à la confirmation : les pronostics figés, sélections figées et instantanés de cotes **plus récents** que la copie
   sont repris de la base actuelle (données réelles impossibles à recréer), une **copie de sécurité**
   `avant_restauration_AAAAMMJJ_HHMM.db.gz` est faite (les 2 dernières sont gardées et apparaissent dans la liste : c'est
   le moyen d'annuler), puis la base est remplacée sans arrêter l'appli ;
3. le collecteur recharge les jours manquants depuis l'archive brute (sinon les retélécharge), réentraîne le modèle et
   reconstitue le suivi ; l'avancement s'affiche dans les onglets Sauvegarde et Santé.

**Restaurer en ligne de commande (si l'appli ne démarre plus) :**
```bash
docker compose down
gunzip -c sauvegardes/quotidiennes/pmu_AAAAMMJJ_0300.db.gz > /tmp/pmu.db
docker run --rm -v pmu_data:/data -v /tmp:/r --user 0 pmu-tracker:latest   sh -c 'cp /r/pmu.db /data/pmu.db && rm -f /data/pmu.db-wal /data/pmu.db-shm && chown 1000:1000 /data/pmu.db'
docker compose up -d
```
Une sauvegarde Nextcloud (`pmu_AAAAMMJJ_HHMM.db.gz`, téléchargée depuis Nextcloud) ou téléchargée depuis l'onglet Sauvegarde
(`pmu_sauvegarde_….db.gz`) se restaure de la même façon.
Au redémarrage, les jours manquants depuis la date de la sauvegarde sont rechargés depuis l'archive brute du volume, ou
retéléchargés s'ils n'y sont pas. Contrairement à la restauration depuis l'appli, les pronostics figés plus récents que
la copie sont perdus. Pour un fichier téléchargé sur votre PC, copiez-le d'abord sur le serveur, par ex. depuis
PowerShell : `scp pmu_sauvegarde_AAAAMMJJ_HHMM.db.gz root@192.168.0.59:/tmp/`.

## 6. Réinstallation : que se passe-t-il ?

À chaque démarrage, le collecteur regarde les **365 jours qui précèdent** (d'hier à la même date l'an dernier ; ex.
installation le 10/12/2026 → du 09/12/2026 au 10/12/2025, en commençant par les plus récents) et ne télécharge **que les
jours qui manquent** (ni dans l'archive brute, ni dans la base). Le jour même est suivi en direct. L'appli reste
utilisable pendant ce temps (avancement dans l'onglet Santé).

Durée : ≈ 30 s par jour de courses, soit ≈ 3 h pour 12 mois. C'est volontaire : l'appli se limite à 6 demandes par
seconde (`PMU_RATE_PER_SECOND`) pour ne pas se faire bloquer par le PMU (API non officielle).

Réglage dans `.env` : `PMU_HISTORIQUE_JOURS=365` (730 = 2 ans à la première installation ; 0 = rien au démarrage).
Ce réglage ne limite **pas** la durée conservée : rien n'est jamais effacé, la base grandit d'environ 350 Mo par an.

| Situation | Ce qui est téléchargé | Durée |
|---|---|---|
| Mise à jour (`./update.sh`) ou réinstallation en gardant le volume `pmu_data` | rien (sauf les jours où le serveur était éteint) | immédiat |
| Réinstallation avec `--seed` (copie du dossier `data/`) ou restauration d'une sauvegarde | seulement les jours postérieurs à la copie | quelques minutes |
| Serveur neuf, sans rien, ou volume `pmu_data` supprimé | les 12 mois | ≈ 3 h, en arrière-plan |

Ce qui ne se retélécharge **jamais** : les pronostics figés avant départ (onglet Bilan) et les instantanés de cotes.
Ils ne vivent que dans `pmu.db` : c'est la partie à sauvegarder en priorité.

## 7. Dépannage

| Symptôme | Cause probable / action |
|---|---|
| Santé : « Arrêté ou en retard » | `docker compose logs collector` ; `docker compose restart collector` |
| Message « Service PMU indisponible » | l'API PMU ne répond pas (maintenance) : l'appli réessaie seule ; les dernières données restent affichées hors ligne |
| Probabilités = cotes | normal tant que le modèle n'est pas **adopté** (voir Santé) : il ne bat pas le marché de façon prouvée |
| Le bilan reste vide | il se remplit au fil des jours : un pronostic n'est compté que s'il a été figé **avant** le départ |
| Changer de port | modifier `PMU_PORT` dans `.env`, puis `docker compose up -d` |
| `install.sh` : « --seed demande le dossier… » | donner le chemin du dossier `data` copié : `./install.sh --seed ~/pmu-seed`, ou lancer `./install.sh` sans option |
| Nextcloud : bandeau rouge | voir le tableau des messages dans le [mode d'emploi](MODE_EMPLOI.md#en-cas-de-bandeau-rouge) (2FA : mot de passe d'application obligatoire) |
| Après une mise à jour, l'ancienne interface s'affiche | fermer et rouvrir l'appli sur le téléphone ; la version est en bas de l'onglet Santé (sur ordinateur : en bas du menu) |
