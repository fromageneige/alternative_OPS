# alternative_OPS guide

**English** | [Français](GUIDE.fr.md)

## Switching the blasters on

To be found by the program, a blaster must be in Bluetooth mode: **hold the trigger while pressing
the power button**. A match needs at least 2 blasters, on different sides.

## During a match

- **Time**: the -1 min, +30 s and +1 min buttons next to Pause. Bonus time and pauses together are
  limited to about 10 minutes per match; removing time stops at 10 seconds left.
- **Removing a player**: **Players** tab (on the PC), "Remove from match", pressed twice. Their
  blaster is told the match is over, they are left off the victory screen and play again in the next
  match. Their team keeps its points. If only one side is left, the match ends.
- **Out of range**: a small notice and a voice call; the program reconnects the blaster as soon as
  it comes back.
- **Player settings**: locked until the match is over.

## End of a match

If a blaster does not answer, a "Please reconnect" screen names its player. The victory screen
follows as soon as it is back, otherwise after 60 seconds, or with "Show results now".

## Rankings

The **Rankings** tab adds up the matches of players who have a name, for all sessions or for this session
(a session groups the matches of one day, until 6 am the next morning). Names already used are suggested in the Players tab. On the PC you
can delete the last match (a false start) or a name. A match without a single shot is not recorded.

## Language and voices

**Settings** tab, "Language and voice" panel (on the PC):

- the language changes the page on every screen at once, and the announcer's voice;
- missing announcements are created in the background, with a progress bar and the **time left**;
  the game does not wait for them;
- several voices are offered for each language, and each voice keeps its own files;
- an Internet connection is needed to create them; afterwards they work offline.

The technical log (Log tab) is in English.

## Default values

A new blaster starts with 20 HP, 3 lives and shots that remove 1 HP. Other settings left at 0
keep the blaster's own value.

## Your own files

The `data/` folder is created on first launch (with the built program, next to
`alternative_OPS.exe`). It holds your settings, logs, voices and rankings (`history.json`): do not publish it.
When you change version, copy this folder next to the new program.

| Location | Effect |
|---|---|
| `data/images/logo.png`, `background.jpg`, `blaster.png` | replace the title, the background, the blaster picture |
| `data/sirens/name.mp3` | adds a siren to the list |
| `data/music/name.mp3` (also OGG, M4A, WAV) | background music during matches, none is supplied |
| `data/fx/go.mp3`, `elim.mp3`, `out.mp3`, `respawn.mp3`, `fanfare.mp3`, `beep.mp3`, `siren.mp3` | replace a sound effect |
| `data/lang/en.json` | fixes texts without touching the program |

## Launch options

`--sim` (demo), `--local` (page visible on this PC only), `--port 8000`, `--lang en`,
`--no-browser`. Example: `alternative_OPS.bat --local`.

## Security

The page is visible to devices on your local network. They can only watch, unless the TV and
phone remote control is turned on (start, stop, pause, volume). Settings can only be changed from
the PC. The command that saves to the blaster's memory is never sent.

## Building the Windows program

**On your PC**: double-click `Compiler.bat`. The result is the `dist\alternative_OPS\` folder.
Building again erases that folder, `data` included, so play from a copy.

**On GitHub**: **Actions** tab, "Compilation Windows", **Run workflow**. The program is then in
the run's artifacts. Pushing a `v0.1.0` tag also creates a release with the zip.

## Code layout

| Folder | Content |
|---|---|
| `alternative_ops/` | `ble.py` (Bluetooth), `game.py` (rules), `voices.py` (voices), `server.py`, ... |
| `web/` | the page: `index.html`, `style.css`, `.js` files |
| `lang/` | one file per language (texts and announcer phrases) |
| `assets/` | avatars, background, sound effects |
| `tools/` | `check_lang.py`: checks the language files |

## Adding or fixing a language

Copy `lang/en.json` under a new code (`lang/pt.json`), translate the texts while keeping the
`{variables}` in braces, choose voices in `meta.voices` (full list: `edge-tts --list-voices`),
then run `python tools/check_lang.py`.

## Coming from an earlier version

- **From LaserOps 0.1**: copy its `data` folder next to `alternative_OPS.bat`.
- **From the old scripts**: copy `laserops_web_config.json` next to `alternative_OPS.bat` before
  the first launch, and the content of `voix_cache/` into `data/voice_cache/`.
