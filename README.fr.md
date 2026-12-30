# alternative_OPS

[English](README.md) | **Français**

**Une alternative pour les blasters NERF Laser Ops Pro, dont l'application officielle est abandonnée.**

Un PC connecte les blasters en Bluetooth, arbitre la partie et affiche les scores en direct sur
l'ordinateur, la TV et les téléphones, avec un commentateur de combat.

![Partie en cours par équipes](docs/images/fr/direct.jpg)

> Projet personnel et non officiel, sans lien avec Hasbro. NERF et Laser Ops Pro sont des marques
> de leurs propriétaires.

## Ce que ça fait

- **Parties** en chacun pour soi ou par équipes, au temps ou au score.
- **Réglages par joueur** : PV, vies, dégâts, réapparition, chargeur.
- **Écran de suivi** : PV, vies, munitions, éliminations, précision, batterie et signal.
- **Zooms automatiques** sur un joueur quand il se passe quelque chose.
- **Écran de victoire** avec le classement, les statistiques et des badges.
- **Classement entre sessions** : victoires, éliminations et précision de chaque prénom.
- **En cours de partie** : pause, temps bonus, retrait d'un joueur, alerte « hors de portée ».
- **Commentateur** avec des voix créées par IA, prénoms compris.
- **5 langues** pour l'interface et les voix : français, anglais, espagnol, allemand, italien.
- **TV et téléphones** sur le même Wi-Fi, sans rien installer.
- **Mode démonstration** avec 4 faux joueurs, sans blaster.

| Zoom sur un joueur | Fin de partie |
|---|---|
| ![Zoom sur un joueur](docs/images/fr/zoom.jpg) | ![Écran de victoire](docs/images/fr/victoire.jpg) |

![Réglages : langue, voix et temps restant](docs/images/fr/reglages.jpg)

## Ce qu'il faut

- Un PC sous Windows 10 ou 11 avec Bluetooth basse consommation (BLE).
- Un ou plusieurs blasters NERF Laser Ops Pro (inutile pour la démonstration).
- Internet pour l'installation et pour créer les voix.

## Installer

### Le plus simple : la version Windows

Si une version est proposée dans la page **Releases** de ce dépôt : télécharger
`alternative_OPS-windows.zip`, le décompresser et lancer `alternative_OPS.exe`
(ou `Simulation.bat` pour essayer sans blaster). Python n'est pas nécessaire.

Le programme n'est pas signé : Windows peut afficher un avertissement
(« Informations complémentaires », puis « Exécuter quand même »).

### Depuis le code

1. Installer [Python](https://www.python.org/downloads/) 3.11 ou plus récent, case
   « Add Python to PATH » cochée.
2. Télécharger ce dépôt (bouton **Code**, puis **Download ZIP**) et le décompresser.
3. Double-cliquer sur `alternative_OPS.bat`, ou sur `Simulation.bat` pour la démonstration.

## Première partie

1. Allumer chaque blaster en mode Bluetooth : **maintenir la gâchette en appuyant sur le bouton
   power**. Puis cliquer sur **Scan** et **Connecter**.
2. Onglet **Joueurs** : prénom, équipe, avatar.
3. Onglet **Réglages** : durée, score, langue, voix.
4. **Lancer**.

Pour la TV et les téléphones, taper l'adresse affichée dans la fenêtre noire (elle finit par
`/tv`). Au premier lancement, autoriser l'accès au réseau privé si Windows le demande.

## État du projet

Version **0.2.0** ([journal des versions](CHANGELOG.md)). **Joué en réel avec 4 blasters : 3 AlphaPoint
et 1 DeltaBurst.** Restent à confirmer : la création des voix dans chaque langue, l'affichage sur
TV, et ce qui se passe quand un blaster sort de la portée Bluetooth.

Piste suivante : une borne autonome à base de deux cartes ESP32-S3, qui servirait aussi d'objectif
de jeu.

## Vie privée

Les voix sont créées par un service de Microsoft (bibliothèque `edge-tts`, accès non officiel) :
les phrases, **prénoms des joueurs compris**, lui sont envoyées. La page est visible par les
appareils du réseau local (`--local` pour l'empêcher).

## Documentation

Langues, voix, fichiers personnels, options et compilation : [docs/GUIDE.fr.md](docs/GUIDE.fr.md).

## Crédits et licence

- Les recherches de [rschoene/Laser_0ps_bluetooth](https://github.com/rschoene/Laser_0ps_bluetooth)
  sur le protocole Bluetooth ont été le point de départ.
- Images créées avec des outils d'IA.
- Code sous licence [GNU GPL v3](LICENSE). Composants utilisés : [THIRD_PARTY.md](THIRD_PARTY.md).
