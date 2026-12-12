# helper

Outil pour simplifier les tâches de tous les jours sur Debian (et Ubuntu, Parrot, Kali, Mint...).
Interface en **créole haïtien, français et anglais**.

## Utilisation

- Icône « Helper » dans le menu des applications, ou `helper --gui` : ouvre la fenêtre graphique.
- `helper` dans un terminal : ouvre le menu texte.
- `helper <commande>` : la commande marche dans les trois langues (`helper fon`, `helper fond`, `helper wallpaper`).
- Phrase libre : `helper konekte wifi`, `helper mets le volume à 50`, `helper dark mode`, `helper firefox`.
- `helper lang` : changer de langue.

## Ce qu'il sait faire

| Groupe | Commandes |
|---|---|
| Réseau | wifi (mot de passe, ou username + mot de passe pour un wifi d'entreprise), IP fixe / DHCP / DNS, bluetooth, partage de connexion, mots de passe wifi enregistrés, VPN (WireGuard, OpenVPN), IP publique, test de vitesse, diagnostic Internet (réseau, routeur, Internet, DNS, sites) |
| Écran et son | fond d'écran, volume, réparer le son (redémarrer, haut-parleur, micro, son de test), luminosité, capture d'écran, mise en veille, mode sombre, clavier, verrouillage |
| Programmes | mise à jour (apt + Flatpak), réparer apt, instantanés du système avec Timeshift (avant chaque mise à jour si on veut, retour en arrière), mises à jour automatiques, Flatpak et Flathub, installer (apt, sinon Flatpak), supprimer, chercher, ouvrir une app / un fichier / un site, fermer un programme bloqué, applications au démarrage |
| Fichiers | clés USB (voir / éjecter), plus gros fichiers, santé des disques (SMART), sauvegarde, partage de dossiers sur le réseau (Samba, avec ou sans mot de passe), nettoyage du disque |
| Système | infos, batterie, température, mémoire et processeur, swap et zram, services, imprimantes, pilotes et firmware manquants, heure et fuseau, utilisateurs, pare-feu, serveur SSH (port, mot de passe, root, clés, fail2ban), erreurs système, rapport pour un technicien, éteindre, redémarrer |

`helper aide` affiche toutes les commandes.

Bureaux pris en charge : KDE Plasma, GNOME, Cinnamon, MATE, XFCE, LXQt.

## Installation

```sh
sudo wget -qO /usr/share/keyrings/helper.gpg https://guybastien.github.io/helper/depo/helper.gpg
echo "deb [signed-by=/usr/share/keyrings/helper.gpg] https://guybastien.github.io/helper/depo/ ./" | sudo tee /etc/apt/sources.list.d/helper.list
sudo apt update
sudo apt install helper
```

Le dépôt est signé avec GPG. Empreinte de la clé :

```
C654 A4DC 7D5F 29EA BD6D  AD14 6240 D00D 74B9 3336
```

Vérifier la clé téléchargée : `gpg --show-keys /usr/share/keyrings/helper.gpg`

Ou directement avec le fichier `.deb` :

```sh
sudo apt install ./helper_0.8.0_all.deb
```

## Développement

- `src/helper.py` : le programme
- `src/fenet.py` : la fenêtre graphique (GTK 3)
- `po/` : traductions au format gettext (`helper.pot` = modèle, `ht.po` = créole, `fr.po` = français). Les textes de base sont en anglais dans le code.
- `./build.sh` : compile les traductions (`.mo`), crée le `.deb` et l'index APT dans `depo/`
- `./build.sh pot` : après une modification des textes dans le code, régénère `helper.pot` et met à jour les `.po`

## Ajouter une langue

```sh
msginit -l es -i po/helper.pot -o po/es.po   # puis traduire po/es.po
echo "ht fr es" > po/LINGUAS
./build.sh
```

## Licence

helper est un logiciel libre publié sous la licence **GNU GPL version 3 ou ultérieure** (GPL-3.0-or-later).
Voir le fichier [LICENSE](LICENSE).
