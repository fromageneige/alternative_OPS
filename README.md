# alternative_OPS

**Une alternative pour les blasters NERF Laser Ops Pro, dont l'application officielle est abandonnée.**

Un PC connecte les blasters en Bluetooth, arbitre la partie et affiche les scores en direct sur
l'ordinateur, la TV et les téléphones, avec un commentateur de combat.

![Partie en cours par équipes](docs/images/direct.jpg)

> Projet personnel et non officiel, sans lien avec Hasbro. NERF et Laser Ops Pro sont des marques
> de leurs propriétaires.

## Ce que ça fait

- **Parties** en chacun pour soi ou par équipes, au temps ou au score.
- **Réglages par joueur** : PV, vies, dégâts, réapparition, chargeur.
- **Écran de suivi** : PV, vies, munitions, éliminations, précision, batterie et signal.
- **Zooms automatiques** sur un joueur quand il se passe quelque chose.
- **Écran de victoire** avec le classement, les statistiques et des badges.
- **Commentateur** avec des voix créées par IA, prénoms compris.
- **5 langues** pour l'interface et les voix : français, anglais, espagnol, allemand, italien.
- **TV et téléphones** sur le même Wi-Fi, sans rien installer.
- **Mode démonstration** avec 4 faux joueurs, sans blaster.

| Zoom sur un joueur | Fin de partie |
|---|---|
| ![Zoom sur un joueur](docs/images/zoom.jpg) | ![Écran de victoire](docs/images/victoire.jpg) |

![Réglages : langue, voix et temps restant](docs/images/reglages.jpg)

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

1. Allumer les blasters, puis cliquer sur **Scan** et **Connecter**.
2. Onglet **Joueurs** : prénom, équipe, avatar.
3. Onglet **Réglages** : durée, score, langue, voix.
4. **Lancer**.

Pour la TV et les téléphones, taper l'adresse affichée dans la fenêtre noire (elle finit par
`/tv`). Au premier lancement, autoriser l'accès au réseau privé si Windows le demande.

## État du projet

Version **0.1**. Elle a été vérifiée en simulation, avec un faux service vocal. La liaison
Bluetooth a été essayée sur de vrais blasters avec une version précédente. Restent à confirmer :
les vrais blasters avec cette version, la création des voix dans chaque langue, la TV et le
programme Windows compilé.

Prochaine étape envisagée : une borne autonome à base de deux ESP32-S3, qui servira aussi
d'objectif de jeu.

## Vie privée

Les voix sont créées par un service de Microsoft (bibliothèque `edge-tts`, accès non officiel) :
les phrases, **prénoms des joueurs compris**, lui sont envoyées. La page est visible par les
appareils du réseau local (`--local` pour l'empêcher).

## Documentation

Langues, voix, fichiers personnels, options et compilation : [docs/GUIDE.md](docs/GUIDE.md).

## Crédits et licence

- Les recherches de [rschoene/Laser_0ps_bluetooth](https://github.com/rschoene/Laser_0ps_bluetooth)
  sur le protocole Bluetooth ont été le point de départ.
- Images créées avec des outils d'IA.
- Code sous licence [GNU GPL v3](LICENSE). Composants utilisés : [THIRD_PARTY.md](THIRD_PARTY.md).

---

## In English

**alternative_OPS** is an unofficial, fan-made alternative for **NERF Laser Ops Pro** blasters,
whose official app is no longer maintained. A Windows PC connects the blasters over Bluetooth,
runs the match and shows live scores on the PC, TV and phones, with an AI-voiced announcer.
Interface and voices in English, French, Spanish, German and Italian (change it in Settings).
Try it without blasters with `Simulation.bat`. Not affiliated with Hasbro.
