# Guide de déploiement — serveur Docker (Proxmox)

Cible : votre hôte Docker existant (ex. 192.168.0.59, VM ou LXC sous Proxmox sur l'EliteDesk).
Ressources constatées : ~150–300 Mo de RAM au total, CPU quasi nul (quelques secondes le lundi pour le réentraînement),
~200 à 400 Mo de disque pour 12 mois (archive brute compressée + base).

## 1. Publier le dépôt (sur votre PC)

Le dépôt git est prêt dans `pmu_tracker_v2/` (rien n'a été poussé). Vérifiez, puis :

```bash
git remote add origin https://github.com/<vous>/pmu-tracker.git
git push -u origin main
```

`data/` (base, archives, modèles) est exclu par `.gitignore` : rien de volumineux ni de personnel n'est publié.

## 2. Installer sur le serveur

```bash
ssh <utilisateur>@192.168.0.59
git clone https://github.com/<vous>/pmu-tracker.git
cd pmu-tracker
./install.sh                 # port 8502 par défaut (8501 reste libre pour l'ancienne appli)
```

### Option : démarrer avec l'historique déjà téléchargé sur le PC

Évite 3 à 4 h de téléchargement. Depuis le PC (PowerShell) :

```powershell
scp -r "C:\…\pmu_tracker_v2\data" <utilisateur>@192.168.0.59:~/pmu-seed
```

puis sur le serveur : `./install.sh --seed ~/pmu-seed`

### Option : Portainer

*Stacks → Add stack → Repository* : URL du dépôt, fichier `docker-compose.yml`. Variables facultatives :
`PMU_PORT` (8502), `PMU_HISTORIQUE_JOURS` (365). Portainer construit l'image et démarre les deux services ;
l'historique se télécharge tout seul. Pour mettre à jour : *Pull and redeploy*.

### Mettre à jour

```bash
cd pmu-tracker && ./update.sh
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
1. copie de la base dans le volume (`/data/backups`, 7 copies) : protège contre une erreur ou une base abîmée ;
2. copie compressée **hors du volume**, dans `PMU_SAUVEGARDE_DOSSIER` (30 copies, ~5–15 Mo chacune) :
   protège contre la perte du volume. Par défaut `./sauvegardes/quotidiennes` à côté de l'appli.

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

**Option Nextcloud (réglée dans l'appli, facultative) :** onglet **Santé → Sauvegarde quotidienne sur Nextcloud**.
1. Dans Nextcloud : *Paramètres personnels → Sécurité → Créer un mot de passe d'application* (nom : « PMU Tracker »).
2. Dans l'appli : adresse du Nextcloud, utilisateur, ce mot de passe d'application, dossier (`PMU-Tracker` par défaut),
   nombre de copies gardées (30). **Tester**, cocher **Activer**, **Enregistrer**.
3. Chaque nuit à 03:00 la base est compressée et envoyée ; les plus anciennes au-delà du nombre choisi sont supprimées.
   **Sauvegarder maintenant** fait un envoi immédiat. Le résultat du dernier envoi s'affiche sous le formulaire ; un échec
   apparaît aussi dans le journal de l'onglet Santé.

Le mot de passe est stocké dans `/data/reglages.json` (hors base), n'est jamais renvoyé par l'appli, et il est effacé si
l'adresse ou l'utilisateur change (il ne peut pas être envoyé vers un autre serveur). Un mot de passe d'application se
révoque à tout moment depuis Nextcloud sans toucher à votre mot de passe principal.

**À la demande :** `./backup.sh` → `sauvegardes/pmu_AAAAMMJJ_HHMM.tar.gz`.

**Restaurer une sauvegarde quotidienne :**
```bash
docker compose down
gunzip -c sauvegardes/quotidiennes/pmu_AAAAMMJJ_0300.db.gz > /tmp/pmu.db
docker run --rm -v pmu_data:/data -v /tmp:/r --user 0 pmu-tracker:latest   sh -c 'cp /r/pmu.db /data/pmu.db && rm -f /data/pmu.db-wal /data/pmu.db-shm && chown 1000:1000 /data/pmu.db'
docker compose up -d
```
Au redémarrage, les jours manquants depuis la date de la sauvegarde sont retéléchargés automatiquement.

## 6. Réinstallation : que se passe-t-il ?

À chaque démarrage, le collecteur regarde les 365 derniers jours et ne télécharge **que les jours qui manquent**
(ni dans l'archive brute, ni dans la base). L'appli reste utilisable pendant ce temps.

| Situation | Ce qui est téléchargé | Durée |
|---|---|---|
| Mise à jour (`./update.sh`) ou réinstallation en gardant le volume `pmu_data` | rien (sauf les jours où le serveur était éteint) | immédiat |
| Réinstallation avec `--seed` (copie du dossier `data/`) ou restauration d'une sauvegarde | seulement les jours postérieurs à la copie | quelques minutes |
| Serveur neuf, sans rien | les 12 mois | ≈ 3 à 4 h, en arrière-plan |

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
