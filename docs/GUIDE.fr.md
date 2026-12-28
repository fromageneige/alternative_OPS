# Guide de alternative_OPS

[English](GUIDE.md) | **Français**

## Allumer les blasters

Pour être trouvé par le programme, un blaster doit être en mode Bluetooth : **maintenir la
gâchette en appuyant sur le bouton power**. Une partie demande au moins 2 blasters, dans des camps
différents.

## Langue et voix

Onglet **Réglages**, partie « Langue et voix » (sur le PC) :

- la langue change tout de suite la page sur tous les écrans, et la voix du commentateur ;
- les annonces manquantes sont créées en tâche de fond, avec une barre et le **temps restant** ;
  le jeu n'attend pas ;
- plusieurs voix sont proposées par langue ; chaque voix garde ses fichiers ;
- il faut Internet pour les créer ; ensuite elles fonctionnent sans.

Le journal technique (onglet Journal) est en anglais.

## Valeurs par défaut

Un nouveau blaster démarre avec 20 PV, 3 vies et des tirs qui enlèvent 1 PV. Les autres réglages
à 0 gardent la valeur d'origine du blaster.

## Vos fichiers personnels

Le dossier `data/` est créé au lancement (avec le programme compilé, à côté de
`alternative_OPS.exe`). Il contient les réglages, les journaux et les voix : ne pas le publier.

| Emplacement | Effet |
|---|---|
| `data/images/logo.png`, `background.jpg`, `blaster.png` | remplacent le titre, le fond, l'image de blaster |
| `data/sirens/nom.mp3` | ajoute une sirène dans la liste |
| `data/music/nom.mp3` (aussi OGG, M4A, WAV) | musique de fond pendant les parties, aucune n'est fournie |
| `data/fx/go.mp3`, `elim.mp3`, `out.mp3`, `respawn.mp3`, `fanfare.mp3`, `beep.mp3`, `siren.mp3` | remplacent un effet sonore |
| `data/lang/fr.json` | corrige des textes sans toucher au programme |

## Options de lancement

`--sim` (démonstration), `--local` (page visible sur ce PC seulement), `--port 8000`,
`--lang fr`, `--no-browser`. Exemple : `alternative_OPS.bat --local`.

## Sécurité

La page est visible par les appareils du réseau local. Ils ne peuvent que la regarder, sauf si
« Télécommande TV et téléphones » est activée (lancer, arrêter, pause, volume). Les réglages ne
se changent que depuis le PC. La commande de sauvegarde en mémoire du blaster n'est jamais
envoyée.

## Compiler le programme Windows

**Sur son PC** : double-cliquer sur `Compiler.bat`. Le résultat est le dossier
`dist\alternative_OPS\`. Recompiler efface ce dossier, `data` compris : jouer depuis une copie.

**Par GitHub** : onglet **Actions**, « Compilation Windows », **Run workflow**. Le programme est
ensuite dans les fichiers (artifacts) de l'exécution. Pousser une étiquette `v0.1.0` crée en plus
une release avec le zip.

## Organisation du code

| Dossier | Contenu |
|---|---|
| `alternative_ops/` | `ble.py` (Bluetooth), `game.py` (règles), `voices.py` (voix), `server.py`, ... |
| `web/` | la page : `index.html`, `style.css`, fichiers `.js` |
| `lang/` | un fichier par langue (textes et phrases du commentateur) |
| `assets/` | avatars, fond, effets sonores |
| `tools/` | `check_lang.py` : vérifie les fichiers de langue |

## Ajouter ou corriger une langue

Copier `lang/en.json` sous un nouveau code (`lang/pt.json`), traduire les textes en gardant les
variables `{entre accolades}`, choisir des voix dans `meta.voices` (liste complète :
`edge-tts --list-voices`), puis lancer `python tools/check_lang.py`.

## Venir d'une version précédente

- **Depuis LaserOps 0.1** : copier son dossier `data` à côté de `alternative_OPS.bat`.
- **Depuis les anciens scripts** : copier `laserops_web_config.json` à côté de
  `alternative_OPS.bat` avant le premier lancement, et le contenu de `voix_cache/` dans
  `data/voice_cache/`.
