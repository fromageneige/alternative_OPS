# alternative_OPS

**English** | [Français](README.fr.md)

**An alternative for NERF Laser Ops Pro blasters, whose official app is no longer maintained.**

A PC connects the blasters over Bluetooth, referees the match and shows live scores on the
computer, the TV and phones, with a combat announcer.

![Team match in progress](docs/images/direct.jpg)

> Unofficial personal project, not affiliated with Hasbro. NERF and Laser Ops Pro are trademarks
> of their owners.

## Features

- **Matches** free for all or in teams, against the clock or to a target score.
- **Per-player settings**: health, lives, damage, respawn, magazine.
- **Live screen**: health, lives, ammo, eliminations, accuracy, battery and signal.
- **Automatic close-ups** on a player when something happens.
- **Victory screen** with ranking, statistics and badges.
- **Rankings across evenings**: wins, eliminations and accuracy for every name.
- **During a match**: pause, bonus time, remove a player, "out of range" notice.
- **Announcer** with AI-generated voices, player names included.
- **5 languages** for the screens and voices: English, French, Spanish, German, Italian.
- **TV and phones** on the same Wi-Fi, nothing to install.
- **Demo mode** with 4 fake players, no blaster needed.

| Player close-up | End of match |
|---|---|
| ![Player close-up](docs/images/zoom.jpg) | ![Victory screen](docs/images/victoire.jpg) |

![Settings: language, voice and time left](docs/images/reglages.jpg)

## Requirements

- A Windows 10 or 11 PC with Bluetooth Low Energy (BLE).
- One or more NERF Laser Ops Pro blasters (not needed for the demo).
- An Internet connection to install and to create the voices.

## Install

### Easiest: the Windows build

If a version is listed on the **Releases** page of this repository, download
`alternative_OPS-windows.zip`, unzip it and run `alternative_OPS.exe` (or `Simulation.bat` to
try it without blasters). Python is not needed.

The program is not signed, so Windows may show a warning ("More info", then "Run anyway").

### From the source code

1. Install [Python](https://www.python.org/downloads/) 3.11 or newer, with
   "Add Python to PATH" ticked.
2. Download this repository (**Code** button, then **Download ZIP**) and unzip it.
3. Double-click `alternative_OPS.bat`, or `Simulation.bat` for the demo.

## First match

1. Turn each blaster on in Bluetooth mode: **hold the trigger while pressing the power button**.
   Then click **Scan** and **Connect**.
2. **Players** tab: name, team, avatar.
3. **Settings** tab: duration, score, language, voice.
4. **Start**.

For the TV and phones, type the address shown in the black window (it ends with `/tv`). On first
launch, allow access on private networks if Windows asks.

## Project status

Version **0.2.0** ([changelog](CHANGELOG.md)). **Played for real with 4 blasters: 3 AlphaPoint and
1 DeltaBurst.** Still to be confirmed: voice creation in every language, the TV display, and what
happens when a blaster goes out of Bluetooth range.

Possible next step: a standalone base station built on two ESP32-S3 boards, which would also be
a game objective.

## Privacy

Voices are created by a Microsoft service (`edge-tts` library, unofficial access): the phrases,
**player names included**, are sent to it. The page is visible to devices on your local network
(use `--local` to prevent it).

## Documentation

Languages, voices, personal files, options and building: [docs/GUIDE.md](docs/GUIDE.md).

## Credits and licence

- The research by [rschoene/Laser_0ps_bluetooth](https://github.com/rschoene/Laser_0ps_bluetooth)
  on the Bluetooth protocol was the starting point.
- Images made with AI tools.
- Code under the [GNU GPL v3](LICENSE). Third-party components: [THIRD_PARTY.md](THIRD_PARTY.md).
