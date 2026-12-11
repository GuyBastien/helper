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
| Réseau | wifi (mot de passe, ou username + mot de passe pour un wifi d'entreprise), IP fixe / DHCP / DNS, bluetooth, partage de connexion, mots de passe wifi enregistrés, IP publique, test de vitesse |
| Écran et son | fond d'écran, volume, luminosité, capture d'écran, mise en veille, mode sombre, clavier, verrouillage |
| Programmes | mise à jour (apt + Flatpak), installer (apt, sinon Flatpak), supprimer, chercher, ouvrir une app / un fichier / un site, fermer un programme bloqué, applications au démarrage |
| Fichiers | clés USB (voir / éjecter), plus gros fichiers, sauvegarde, nettoyage du disque |
| Système | infos, batterie, température, heure et fuseau, utilisateurs, pare-feu, SSH, erreurs système, éteindre, redémarrer |

`helper aide` affiche toutes les commandes.

Bureaux pris en charge : KDE Plasma, GNOME, Cinnamon, MATE, XFCE, LXQt.

## Installation

```sh
echo "deb [trusted=yes] https://guybastien.github.io/helper/depo/ ./" | sudo tee /etc/apt/sources.list.d/helper.list
sudo apt update
sudo apt install helper
```

Ou avec le fichier `.deb` :

```sh
sudo apt install ./helper_0.3.0_all.deb
```

## Développement

- `src/helper.py` : le programme
- `src/fenet.py` : la fenêtre graphique (GTK 3)
- `src/tradiksyon.py` : tous les textes (créole, français, anglais)
- `./build.sh` : crée le `.deb` et l'index APT dans `depo/`
